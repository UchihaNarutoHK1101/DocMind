"""Local folder connector for the sample corpus (tasks B1/B5). Owner: group B.

Layout (from ``scripts/build_corpus.py``): ``<root>/docs/<hr|finance|engineering|public>/<file>``
with ``.pdf``, ``.docx`` or ``.md`` files. The folder maps case-insensitively to
``docmind.types.DEPARTMENTS``; ``public`` means visibility = public. ``manifest.json`` next to
``docs/`` carries per-document metadata.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docmind.ingestion.parsers import EXTENSION_MIME
from docmind.types import DEPARTMENTS, PUBLIC_FOLDER, Visibility


@dataclass(frozen=True)
class LocalFile:
    path: Path
    external_id: str  # path relative to root, forward slashes
    department: str | None  # department name, None when public
    visibility: Visibility


_DEPARTMENT_BY_FOLDER = {d.lower(): d for d in DEPARTMENTS}


def scan(root: Path) -> Iterator[LocalFile]:
    """Supported files under ``<root>/docs/<department|public>/``, sorted by path.

    Files directly in ``docs/`` or in an unknown folder are skipped (no owner to assign).
    """
    docs = root / "docs"
    if not docs.is_dir():
        raise FileNotFoundError(f"{docs} does not exist")
    for path in sorted(docs.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in EXTENSION_MIME:
            continue
        if path.name.startswith((".", "~$")):
            continue
        rel = path.relative_to(docs)
        if len(rel.parts) < 2:
            continue
        folder = rel.parts[0].lower()
        external_id = path.relative_to(root).as_posix()
        if folder == PUBLIC_FOLDER:
            yield LocalFile(path, external_id, None, "public")
        elif folder in _DEPARTMENT_BY_FOLDER:
            yield LocalFile(path, external_id, _DEPARTMENT_BY_FOLDER[folder], "department")


def manifest_series(root: Path) -> dict[str, str]:
    """``external_id -> series`` from ``manifest.json``: versions of one document share it."""
    path = root / "manifest.json"
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(d["path"]): str(d["series"])
        for d in data.get("documents", [])
        if d.get("path") and d.get("series")
    }


def manifest_titles(root: Path) -> dict[str, str]:
    """``external_id -> title`` from ``manifest.json`` (empty when there is none)."""
    path = root / "manifest.json"
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(d["path"]): str(d["title"])
        for d in data.get("documents", [])
        if d.get("path") and d.get("title")
    }
