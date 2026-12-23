"""Qdrant collection layout: the contract between ingestion (writes) and retrieval (reads).

Implemented now, not a stub, because both groups B and C depend on it. Change it only with a
decisions.md entry.

* One collection per embedder: ``chunks__<embedder.key>`` (see ``docmind.config``).
* Named vectors: ``dense`` (cosine, size = embedder.dim) and sparse ``bm25`` (IDF modifier).
* Point id = ``Chunk.chunk_id``. Payload = ``chunk_payload(chunk)``.
* Keyword payload indexes on ``department_id``, ``visibility``, ``document_id``.
* Every search MUST pass ``acl_filter(principal)``.
"""

from __future__ import annotations

import uuid
from typing import Any

from qdrant_client import models

from docmind.types import Chunk, Principal

DENSE_VECTOR = "dense"
SPARSE_VECTOR = "bm25"

P_CHUNK_ID = "chunk_id"
P_DOCUMENT_ID = "document_id"
P_DEPARTMENT_ID = "department_id"
P_VISIBILITY = "visibility"
P_TITLE = "title"
P_DOC_VERSION = "doc_version"
P_ORD = "ord"
P_PAGE_START = "page_start"
P_PAGE_END = "page_end"
P_HEADING_PATH = "heading_path"
P_TEXT = "text"
P_TOKEN_COUNT = "token_count"
P_CONTENT_HASH = "content_hash"
P_SERIES = "series"

PAYLOAD_INDEXES: dict[str, models.PayloadSchemaType] = {
    P_DEPARTMENT_ID: models.PayloadSchemaType.INTEGER,
    P_VISIBILITY: models.PayloadSchemaType.KEYWORD,
    P_DOCUMENT_ID: models.PayloadSchemaType.KEYWORD,
}


def vectors_config(dim: int) -> dict[str, models.VectorParams]:
    return {DENSE_VECTOR: models.VectorParams(size=dim, distance=models.Distance.COSINE)}


def sparse_vectors_config() -> dict[str, models.SparseVectorParams]:
    return {SPARSE_VECTOR: models.SparseVectorParams(modifier=models.Modifier.IDF)}


def chunk_payload(chunk: Chunk) -> dict[str, Any]:
    """Payload stored with each point. Text is kept so search results need no DB round-trip."""
    return {
        P_CHUNK_ID: str(chunk.chunk_id),
        P_DOCUMENT_ID: str(chunk.document_id),
        P_DEPARTMENT_ID: chunk.department_id,
        P_VISIBILITY: chunk.visibility,
        P_TITLE: chunk.title,
        P_DOC_VERSION: chunk.doc_version,
        P_ORD: chunk.ord,
        P_PAGE_START: chunk.page_start,
        P_PAGE_END: chunk.page_end,
        P_HEADING_PATH: list(chunk.heading_path),
        P_TEXT: chunk.text,
        P_TOKEN_COUNT: chunk.token_count,
        P_CONTENT_HASH: chunk.content_hash,
        P_SERIES: chunk.series,
    }


def chunk_from_payload(payload: dict[str, Any]) -> Chunk:
    """Inverse of ``chunk_payload``."""
    return Chunk(
        chunk_id=uuid.UUID(payload[P_CHUNK_ID]),
        document_id=uuid.UUID(payload[P_DOCUMENT_ID]),
        ord=payload[P_ORD],
        doc_version=payload[P_DOC_VERSION],
        title=payload[P_TITLE],
        department_id=payload[P_DEPARTMENT_ID],
        visibility=payload[P_VISIBILITY],
        heading_path=tuple(payload[P_HEADING_PATH]),
        page_start=payload[P_PAGE_START],
        page_end=payload[P_PAGE_END],
        text=payload[P_TEXT],
        token_count=payload[P_TOKEN_COUNT],
        content_hash=payload[P_CONTENT_HASH],
        series=payload.get(P_SERIES),  # absent in points written before 2026-12-24
    )


def acl_filter(principal: Principal) -> models.Filter:
    """``department_id IN principal.department_ids OR visibility = 'public'``.

    A principal with no departments sees only public chunks. Admins get no bypass.
    """
    should: list[models.Condition] = [
        models.FieldCondition(key=P_VISIBILITY, match=models.MatchValue(value="public"))
    ]
    if principal.department_ids:
        should.append(
            models.FieldCondition(
                key=P_DEPARTMENT_ID,
                match=models.MatchAny(any=sorted(principal.department_ids)),
            )
        )
    return models.Filter(should=should)
