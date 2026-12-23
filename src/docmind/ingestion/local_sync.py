"""Sync a local folder (sample corpus) into Postgres + Qdrant (task B5). Owner: group B.

Used by ``scripts/ingest_folder.py`` (direct, in-process) and by the worker's ``sync`` job for
sources of kind ``local`` (``config_json = {"root": "<abs path>"}``), which enqueues one
``ingest`` job per file and one ``delete`` job per document that disappeared from the folder.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from docmind.db.models import Department, Document, DocumentStatus, Source, SourceKind
from docmind.ingestion.connectors.local_folder import (
    LocalFile,
    manifest_series,
    manifest_titles,
    scan,
)
from docmind.types import DEPARTMENTS


def ensure_departments(session: Session) -> dict[str, int]:
    """``name -> id`` for ``DEPARTMENTS``, creating missing rows (caller commits)."""
    rows = {d.name: d for d in session.scalars(select(Department))}
    for name in DEPARTMENTS:
        if name not in rows:
            dept = Department(name=name)
            session.add(dept)
            rows[name] = dept
    session.flush()
    return {name: d.id for name, d in rows.items()}


def get_or_create_local_source(session: Session, root: Path) -> Source:
    """The ``local`` source for ``root`` (caller commits)."""
    key = str(root.resolve())
    for src in session.scalars(select(Source).where(Source.kind == SourceKind.LOCAL)):
        if (src.config_json or {}).get("root") == key:
            return src
    src = Source(kind=SourceKind.LOCAL, name=root.name, config_json={"root": key})
    session.add(src)
    session.flush()
    return src


@dataclass(frozen=True)
class PlannedFile:
    file: LocalFile
    department_id: int | None
    title: str | None
    series: str | None = None


@dataclass(frozen=True)
class SyncPlan:
    files: list[PlannedFile]
    removed: list[uuid.UUID]  # documents of this source no longer in the folder


def plan_local_sync(session: Session, source: Source, root: Path) -> SyncPlan:
    departments = ensure_departments(session)
    titles = manifest_titles(root)
    series = manifest_series(root)
    files: list[PlannedFile] = []
    for f in scan(root):
        dept_id = departments[f.department] if f.department is not None else None
        # manifest paths are relative to root, like external_id
        files.append(PlannedFile(f, dept_id, titles.get(f.external_id), series.get(f.external_id)))
    present = {p.file.external_id for p in files}
    removed = [
        d.id
        for d in session.scalars(
            select(Document).where(
                Document.source_id == source.id, Document.status != DocumentStatus.DELETED
            )
        )
        if d.external_id not in present
    ]
    return SyncPlan(files, removed)
