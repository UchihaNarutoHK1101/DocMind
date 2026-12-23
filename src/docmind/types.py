"""Core types shared by every layer (frozen interface — change only with a decisions.md entry).

* ``Chunk``: one indexed piece of a document; the same object goes to Postgres (``chunks``),
  to Qdrant (point id + payload) and into the LLM context.
* ``ScoredChunk``: a chunk plus the score of the stage that produced it.
* ``Principal``: who is asking, and which departments they may read. ACL is enforced with a
  Qdrant filter built from this, never by the prompt.
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Department names used by the seed users, the sample corpus folders and the eval sets.
DEPARTMENTS: tuple[str, ...] = ("HR", "Finance", "Engineering")
PUBLIC_FOLDER = "public"  # data/sample_corpus/docs/public/* -> visibility = public

# Namespace for deterministic chunk ids (uuid5). Never change it: ids are Qdrant point ids.
CHUNK_ID_NAMESPACE = uuid.UUID("6f0c7b52-4a7e-4e43-9d0e-2b1a0d6c9e11")

Visibility = Literal["department", "public"]
ScoreStage = Literal["dense", "sparse", "fused", "rerank"]


def sha256_hex(data: bytes | str) -> str:
    """``content_hash`` for documents (raw bytes) and chunks (text)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def make_chunk_id(document_id: uuid.UUID, doc_version: int, ord: int) -> uuid.UUID:
    """Deterministic chunk id, so re-running ingestion of the same version is idempotent."""
    return uuid.uuid5(CHUNK_ID_NAMESPACE, f"{document_id}:{doc_version}:{ord}")


class Chunk(BaseModel):
    """One retrievable unit. Pages are 1-based and inclusive."""

    model_config = ConfigDict(frozen=True)

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    ord: int = Field(ge=0)  # position within the document
    doc_version: int = Field(ge=1)
    title: str  # document title, shown in citations
    department_id: int | None  # None only when visibility == "public"
    visibility: Visibility = "department"
    heading_path: tuple[str, ...] = ()  # e.g. ("Chương 2", "Điều 5. Nghỉ phép")
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    text: str
    token_count: int = Field(ge=0)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")  # sha256_hex(text)
    series: str | None = None  # versions of one document share it, e.g. "chinh-sach-nghi-phep"

    @model_validator(mode="after")
    def _check(self) -> Chunk:
        if self.page_end < self.page_start:
            raise ValueError("page_end must be >= page_start")
        if self.visibility == "department" and self.department_id is None:
            raise ValueError("department chunks need a department_id")
        return self

    @property
    def heading(self) -> str:
        return " › ".join(self.heading_path)


class ScoredChunk(BaseModel):
    """A chunk with the score from the stage named in ``stage`` (higher is better)."""

    model_config = ConfigDict(frozen=True)

    chunk: Chunk
    score: float
    stage: ScoreStage


class Principal(BaseModel):
    """The caller, resolved from the JWT. Admins get no ACL bypass in retrieval."""

    model_config = ConfigDict(frozen=True)

    user_id: int
    email: str
    department_ids: frozenset[int]
    is_admin: bool = False
