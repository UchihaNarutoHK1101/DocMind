"""Local folder connector for the sample corpus (tasks B1/B5). Owner: group B.

Layout: ``<root>/<HR|Finance|Engineering|public>/<file.pdf|docx|md>``. The first folder is
the department name; ``public`` means visibility = public.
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
