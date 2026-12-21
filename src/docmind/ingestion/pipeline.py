"""parse -> chunk -> embed -> upsert; idempotent by ``content_hash`` (task B5). Owner: group B.

Rules:
* Same (source_id, external_id) and same content_hash -> no-op ("unchanged").
* Hash changed -> version += 1, delete old points + chunk rows, index the new version.
* Postgres ``chunks`` and Qdrant points always describe the same version.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from docmind.config import AppConfig
from docmind.retrieval.embedder import Embedder, SparseEncoder
from docmind.retrieval.qdrant_index import QdrantIndex
from docmind.types import Visibility


@dataclass(frozen=True)
class IngestRequest:
    source_id: int
    external_id: str  # relative path for local/upload, file id for Drive
    filename: str
    data: bytes
    department_id: int | None
    visibility: Visibility = "department"
    title: str | None = None  # defaults to the parsed title


@dataclass(frozen=True)
class IngestResult:
    document_id: uuid.UUID
    status: Literal["indexed", "unchanged"]
    version: int
    chunk_count: int


class IngestionPipeline:
    def __init__(
        self,
        config: AppConfig,
        session: Session,
        embedder: Embedder,
        sparse: SparseEncoder | None,
        index: QdrantIndex,
    ) -> None:
        self.config = config
        self.session = session
        self.embedder = embedder
        self.sparse = sparse
        self.index = index

    def ingest(self, req: IngestRequest) -> IngestResult:
        raise NotImplementedError("B5")

    def delete(self, document_id: uuid.UUID) -> None:
        """Remove points and chunk rows, mark the document ``deleted``."""
        raise NotImplementedError("B5")
