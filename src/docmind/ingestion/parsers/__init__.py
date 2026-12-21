"""Document parsers that keep page numbers and headings (task B2). Owner: group B.

Every parser returns blocks in reading order. Heading levels are normalised across formats:
the document title is level 1 and the first section level is 2 (Markdown ``#`` / ``##``,
DOCX ``Title`` / ``Heading 1``, PDF largest / second-largest heading font).
"""

from __future__ import annotations

import re
import unicodedata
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
    base = mime.split(";", 1)[0].strip().lower()
    if base == MIME_PDF:
        from docmind.ingestion.parsers.pdf import PdfParser

        return PdfParser()
    if base == MIME_DOCX:
        from docmind.ingestion.parsers.docx import DocxParser

        return DocxParser()
    if base in (MIME_MD, "text/x-markdown"):
        from docmind.ingestion.parsers.markdown import MarkdownParser

        return MarkdownParser()
    raise ValueError(f"unsupported MIME type: {mime}")


def mime_for_path(path: Path) -> str:
    try:
        return EXTENSION_MIME[path.suffix.lower()]
    except KeyError:
        raise ValueError(f"unsupported file type: {path.name}") from None


_WS = re.compile(r"[ \t\u00a0\u2009\u200b]+")
# Typographic ligatures emitted by PDF text extraction (U+FB00..U+FB06), e.g. "ﬁ" -> "fi".
_LIGATURES = str.maketrans(
    {chr(c): unicodedata.normalize("NFKC", chr(c)) for c in range(0xFB00, 0xFB07)}
)


def clean_text(text: str) -> str:
    """NFC-normalise (Vietnamese diacritics), expand ligatures, collapse spaces, drop empty
    lines."""
    text = unicodedata.normalize("NFC", text.translate(_LIGATURES))
    lines = [_WS.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def title_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    return re.sub(r"[-_]+", " ", stem).strip() or filename
