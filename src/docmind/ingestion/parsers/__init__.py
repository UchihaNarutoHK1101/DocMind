"""Document parsers that keep page numbers and headings (task B2). Owner: group B."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from docmind.ingestion.types import ParsedDocument

MIME_PDF = "application/pdf"
MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME_MD = "text/markdown"

EXTENSION_MIME = {".pdf": MIME_PDF, ".docx": MIME_DOCX, ".md": MIME_MD}


class Parser(Protocol):
    def parse(self, data: bytes, filename: str) -> ParsedDocument: ...


def parser_for(mime: str) -> Parser:
    """Parser for a MIME type; raise ``ValueError`` for unsupported types."""
    raise NotImplementedError("B2")


def mime_for_path(path: Path) -> str:
    try:
        return EXTENSION_MIME[path.suffix.lower()]
    except KeyError:
        raise ValueError(f"unsupported file type: {path.name}") from None
