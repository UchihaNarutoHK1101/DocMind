"""parse -> chunk -> embed -> upsert; idempotent by ``content_hash`` (task B5). Owner: group B.

Rules:
* Same (source_id, external_id) and same content_hash -> no-op ("unchanged").
* Hash changed -> version += 1, delete old points + chunk rows, index the new version.
* Postgres ``chunks`` and Qdrant points always describe the same version.

Order of a re-index: the new version's points are upserted first (new chunk ids, since ids
include the version), then the Postgres rows are swapped in one transaction, then the old
version's points are deleted. Search keeps returning the old version until the new one is
complete. On failure the new version's points are removed and the document is marked
``failed`` (the worker retries the job).

A document whose content is unchanged is re-indexed anyway (version += 1) when its title,
department, visibility or series changed, or when the last attempt did not finish (status not
``indexed``), so the Qdrant payload used by the ACL filter always matches Postgres.

The pipeline commits the session itself: Qdrant writes cannot be rolled back, so Postgres must
record what was done.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from docmind.config import AppConfig, Settings
from docmind.db.models import Chunk as ChunkRow
from docmind.db.models import Document, DocumentStatus
from docmind.ingestion.chunker import DocumentMeta, chunk_document
from docmind.ingestion.parsers import mime_for_path, parser_for
from docmind.retrieval.embedder import Embedder, SparseEncoder
from docmind.retrieval.qdrant_index import QdrantIndex
from docmind.types import Chunk, Visibility, sha256_hex

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestRequest:
    source_id: int
    external_id: str  # relative path for local/upload, file id for Drive
    filename: str
    data: bytes
    department_id: int | None
    visibility: Visibility = "department"
    title: str | None = None  # defaults to the parsed title
    series: str | None = None  # groups the versions of one document (manifest "series")
    force: bool = False  # skip the "unchanged" short-cut (re-embed after a model change)


@dataclass(frozen=True)
class IngestResult:
    document_id: uuid.UUID
    status: Literal["indexed", "unchanged"]
    version: int
    chunk_count: int


def _chunk_row(c: Chunk) -> ChunkRow:
    return ChunkRow(
        id=c.chunk_id,
        document_id=c.document_id,
        ord=c.ord,
        page_start=c.page_start,
        page_end=c.page_end,
        heading_path=list(c.heading_path),
        text=c.text,
        token_count=c.token_count,
        content_hash=c.content_hash,
    )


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
        self._collection_ready = False

    # ------------------------------------------------------------------ public

    def ingest(self, req: IngestRequest) -> IngestResult:
        if req.visibility == "department" and req.department_id is None:
            raise ValueError("department documents need a department_id")
        mime = mime_for_path(Path(req.filename))
        content_hash = sha256_hex(req.data)

        doc = self.session.scalars(
            select(Document)
            .where(Document.source_id == req.source_id, Document.external_id == req.external_id)
            .with_for_update()
        ).one_or_none()

        if doc is not None and not req.force and self._is_unchanged(doc, req, content_hash):
            self.session.commit()  # release the row lock
            return IngestResult(doc.id, "unchanged", doc.version, self._chunk_count(doc.id))

        parsed = parser_for(mime).parse(req.data, req.filename)
        title = (req.title or parsed.title).strip() or req.filename

        if doc is None:
            doc = Document(
                id=uuid.uuid4(),
                source_id=req.source_id,
                external_id=req.external_id,
                title=title,
                series=req.series,
                mime=mime,
                department_id=req.department_id,
                visibility=req.visibility,
                content_hash=content_hash,
                version=1,
                status=DocumentStatus.INDEXING,
                page_count=parsed.page_count,
            )
            self.session.add(doc)
            self.session.commit()  # the row exists even if indexing fails below
            version = 1
        else:
            version = doc.version + 1

        doc_id = doc.id
        try:
            chunks = chunk_document(
                parsed,
                DocumentMeta(doc_id, version, title, req.department_id, req.visibility, req.series),
                self.config.chunking,
            )
            self._index(chunks)
            doc = self.session.get_one(Document, doc_id, with_for_update=True)
            doc.title = title
            doc.series = req.series
            doc.mime = mime
            doc.department_id = req.department_id
            doc.visibility = req.visibility
            doc.content_hash = content_hash
            doc.version = version
            doc.page_count = parsed.page_count
            doc.status = DocumentStatus.INDEXED
            self.session.execute(delete(ChunkRow).where(ChunkRow.document_id == doc_id))
            self.session.add_all(_chunk_row(c) for c in chunks)
            self.session.commit()
        except Exception:
            self.session.rollback()
            self._safe_cleanup(doc_id, version)
            self._mark_failed(doc_id)
            raise

        self.index.delete_other_versions(doc_id, version)
        log.info("indexed %s v%d: %d chunks", req.external_id, version, len(chunks))
        return IngestResult(doc_id, "indexed", version, len(chunks))

    def delete(self, document_id: uuid.UUID) -> None:
        """Remove points and chunk rows, mark the document ``deleted``."""
        self.index.delete_document(document_id)
        self.session.execute(delete(ChunkRow).where(ChunkRow.document_id == document_id))
        doc = self.session.get(Document, document_id)
        if doc is not None:
            doc.status = DocumentStatus.DELETED
        self.session.commit()

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _is_unchanged(doc: Document, req: IngestRequest, content_hash: str) -> bool:
        return (
            doc.content_hash == content_hash
            and doc.status == DocumentStatus.INDEXED
            and doc.department_id == req.department_id
            and doc.visibility == req.visibility
            and (req.title is None or req.title.strip() == doc.title)
            and doc.series == req.series
        )

    def _chunk_count(self, document_id: uuid.UUID) -> int:
        n = self.session.scalar(
            select(func.count()).select_from(ChunkRow).where(ChunkRow.document_id == document_id)
        )
        return int(n or 0)

    def _index(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        texts = [c.text for c in chunks]
        dense = self.embedder.embed_documents(texts)
        sparse = self.sparse.embed_documents(texts) if self.sparse is not None else None
        if not self._collection_ready:
            self.index.ensure_collection()
            self._collection_ready = True
        self.index.upsert(chunks, dense, sparse)

    def _safe_cleanup(self, doc_id: uuid.UUID, version: int) -> None:
        try:
            self.index.delete_version(doc_id, version)
        except Exception:  # pragma: no cover - best effort, the next attempt cleans up
            log.exception("could not remove points of %s v%d", doc_id, version)

    def _mark_failed(self, doc_id: uuid.UUID) -> None:
        try:
            doc = self.session.get(Document, doc_id)
            if doc is not None and doc.status != DocumentStatus.INDEXED:
                doc.status = DocumentStatus.FAILED
            self.session.commit()
        except Exception:  # pragma: no cover
            self.session.rollback()
            log.exception("could not mark %s failed", doc_id)


def build_pipeline_factory(
    config: AppConfig, settings: Settings
) -> Callable[[Session], IngestionPipeline]:
    """Load the models and Qdrant client once; return ``session -> IngestionPipeline``."""
    from qdrant_client import QdrantClient

    from docmind.retrieval.embedder import build_embedder, build_sparse_encoder

    embedder = build_embedder(config.embedder, settings)
    sparse = build_sparse_encoder(config.sparse, settings) if config.sparse else None
    api_key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None
    client = QdrantClient(url=settings.qdrant_url, api_key=api_key)
    index = QdrantIndex(client, config.collection_name, config.embedder.dim)

    def factory(session: Session) -> IngestionPipeline:
        return IngestionPipeline(config, session, embedder, sparse, index)

    return factory
