"""Upload / list / delete documents (task D3).

Uploads are stored under ``UPLOAD_DIR`` and indexed by the worker (``ingest`` job). Listing
uses the same rule as retrieval: own departments or public.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import ColumnElement, or_
from sqlalchemy.orm import Session

from docmind.api.deps import PrincipalDep, SessionDep
from docmind.db.models import (
    AuditLog,
    Department,
    Document,
    DocumentStatus,
    JobType,
    Source,
    SourceKind,
    Visibility,
)
from docmind.types import Principal
from docmind.worker import jobs

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".docx", ".md", ".markdown"}


def upload_dir() -> Path:
    return Path(os.environ.get("UPLOAD_DIR", "data/uploads"))


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    mime: str
    department_id: int | None
    department: str | None
    visibility: str
    status: str
    version: int
    page_count: int | None
    updated_at: datetime


class JobAccepted(BaseModel):
    job_id: int
    external_id: str | None = None


def visible_filter(principal: Principal) -> ColumnElement[bool]:
    """SQL twin of ``acl_filter``: own departments or public. Admins get no bypass."""
    conds = [Document.visibility == Visibility.PUBLIC]
    if principal.department_ids:
        conds.append(Document.department_id.in_(sorted(principal.department_ids)))
    return or_(*conds)


def can_manage(principal: Principal, department_id: int | None, visibility: str) -> bool:
    """Upload / delete rights: admins anywhere, members only in their departments."""
    if principal.is_admin:
        return True
    return visibility == Visibility.DEPARTMENT and department_id in principal.department_ids


def _upload_source(session: Session) -> Source:
    src = session.query(Source).filter(Source.kind == SourceKind.UPLOAD).first()
    if src is None:
        src = Source(kind=SourceKind.UPLOAD, name="uploads")
        session.add(src)
        session.flush()
    return src


@router.get("")
def list_documents(
    principal: PrincipalDep, session: SessionDep, include_deleted: bool = False
) -> list[DocumentOut]:
    q = session.query(Document).filter(visible_filter(principal))
    if not include_deleted:
        q = q.filter(Document.status != DocumentStatus.DELETED)
    out = []
    for d in q.order_by(Document.title):
        out.append(
            DocumentOut(
                id=d.id,
                title=d.title,
                mime=d.mime,
                department_id=d.department_id,
                department=d.department.name if d.department else None,
                visibility=d.visibility,
                status=d.status,
                version=d.version,
                page_count=d.page_count,
                updated_at=d.updated_at,
            )  # fmt: skip
        )
    return out


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def upload_document(
    principal: PrincipalDep,
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    department_id: Annotated[int | None, Form()] = None,
    visibility: Annotated[str, Form()] = Visibility.DEPARTMENT.value,
) -> JobAccepted:
    if visibility not in {v.value for v in Visibility}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "bad visibility")
    if visibility == Visibility.PUBLIC:
        department_id = None
    elif department_id is None:
        if len(principal.department_ids) != 1:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "department_id required")
        department_id = next(iter(principal.department_ids))
    if department_id is not None and session.get(Department, department_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown department")
    if not can_manage(principal, department_id, visibility):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "no upload rights for this department")

    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() not in ALLOWED_EXT:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "only PDF, DOCX, Markdown")
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "file larger than 20 MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "empty file")

    # Same name in the same department = new version of the same document.
    scope = "public" if department_id is None else f"dept{department_id}"
    external_id = f"{scope}/{filename}"
    path = upload_dir() / scope / uuid.uuid4().hex / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    src = _upload_source(session)
    payload = jobs.IngestPayload(
        source_id=src.id, external_id=external_id, filename=filename,
        storage_path=str(path), department_id=department_id, visibility=visibility,
    )  # fmt: skip
    job = jobs.enqueue(session, JobType.INGEST, payload)
    session.add(
        AuditLog(user_id=principal.user_id, action="upload", target=external_id,
                 details={"bytes": len(data)})
    )  # fmt: skip
    session.commit()
    return JobAccepted(job_id=job.id, external_id=external_id)


@router.delete("/{document_id}", status_code=status.HTTP_202_ACCEPTED)
def delete_document(
    document_id: uuid.UUID, principal: PrincipalDep, session: SessionDep
) -> JobAccepted:
    doc = session.get(Document, document_id)
    if doc is None or doc.status == DocumentStatus.DELETED:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    visible = doc.visibility == Visibility.PUBLIC or doc.department_id in principal.department_ids
    if not visible and not principal.is_admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    if not can_manage(principal, doc.department_id, doc.visibility):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "no delete rights for this document")
    job = jobs.enqueue(session, JobType.DELETE, jobs.DeletePayload(document_id=doc.id))
    session.add(AuditLog(user_id=principal.user_id, action="delete", target=str(doc.id)))
    session.commit()
    return JobAccepted(job_id=job.id)
