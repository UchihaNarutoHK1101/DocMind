"""Local folder connector for the sample corpus (tasks B1/B5). Owner: group B.

Layout (from ``scripts/build_corpus.py``): ``<root>/docs/<hr|finance|engineering|public>/<file>``
with ``.pdf``, ``.docx`` or ``.md`` files. The folder maps case-insensitively to
``docmind.types.DEPARTMENTS``; ``public`` means visibility = public. ``manifest.json`` next to
``docs/`` carries per-document metadata.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from docmind.types import Visibility


@dataclass(frozen=True)
class LocalFile:
    path: Path
    external_id: str  # path relative to root, forward slashes
    department: str | None  # department name, None when public
    visibility: Visibility


def scan(root: Path) -> Iterator[LocalFile]:
    raise NotImplementedError("B5")
