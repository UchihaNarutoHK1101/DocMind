"""Heading-aware chunker (task B3). Owner: group B.

300-600 tokens (``ChunkingConfig``), overlap 50, never crosses a top-level heading, keeps
``heading_path`` and ``page_start``/``page_end``.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from docmind.config import ChunkingConfig
from docmind.ingestion.types import ParsedDocument
from docmind.types import Chunk, Visibility


@dataclass(frozen=True)
class DocumentMeta:
    """What the chunker needs to stamp on every chunk (from the ``documents`` row)."""

    document_id: UUID
    doc_version: int
    title: str
    department_id: int | None
    visibility: Visibility


def count_tokens(text: str) -> int:
    """Token estimate used for chunk sizing and ``token_count``."""
    raise NotImplementedError("B3")


def chunk_document(doc: ParsedDocument, meta: DocumentMeta, cfg: ChunkingConfig) -> list[Chunk]:
    """Split into ``Chunk``s with ids from ``make_chunk_id(document_id, version, ord)``."""
    raise NotImplementedError("B3")
