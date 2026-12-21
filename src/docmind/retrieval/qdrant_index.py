"""Write side of Qdrant: create collections, upsert and delete chunks (task B5). Owner: group B.

Uses the layout in ``docmind.retrieval.qdrant_schema``.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from qdrant_client import QdrantClient, models

from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.qdrant_schema import (
    DENSE_VECTOR,
    P_DOC_VERSION,
    P_DOCUMENT_ID,
    PAYLOAD_INDEXES,
    SPARSE_VECTOR,
    chunk_payload,
    sparse_vectors_config,
    vectors_config,
)
from docmind.types import Chunk

UPSERT_BATCH = 128


class CollectionMismatchError(RuntimeError):
    """The collection exists with a different dense vector size than the embedder's."""


class QdrantIndex:
    def __init__(self, client: QdrantClient, collection: str, dim: int) -> None:
        self.client = client
        self.collection = collection
        self.dim = dim

    def ensure_collection(self) -> None:
        """Create the collection (dense + sparse vectors) and payload indexes if missing."""
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=vectors_config(self.dim),
                sparse_vectors_config=sparse_vectors_config(),
            )
        info = self.client.get_collection(self.collection)
        vectors = info.config.params.vectors
        size = vectors[DENSE_VECTOR].size if isinstance(vectors, dict) else None
        if size is not None and size != self.dim:
            raise CollectionMismatchError(
                f"{self.collection} has dense size {size}, embedder dim is {self.dim}"
            )
        existing = info.payload_schema or {}
        for key, schema in PAYLOAD_INDEXES.items():
            if key not in existing:
                self.client.create_payload_index(
                    collection_name=self.collection, field_name=key, field_schema=schema
                )

    def upsert(
        self,
        chunks: Sequence[Chunk],
        dense: Sequence[Sequence[float]],
        sparse: Sequence[SparseVector] | None,
    ) -> None:
        """Upsert points with id = chunk_id and payload = chunk_payload(chunk)."""
        if len(dense) != len(chunks) or (sparse is not None and len(sparse) != len(chunks)):
            raise ValueError("chunks, dense and sparse must have the same length")
        points: list[models.PointStruct] = []
        for i, chunk in enumerate(chunks):
            vector: dict[str, list[float] | models.SparseVector] = {
                DENSE_VECTOR: [float(x) for x in dense[i]]
            }
            if sparse is not None:
                vector[SPARSE_VECTOR] = models.SparseVector(
                    indices=list(sparse[i].indices), values=list(sparse[i].values)
                )
            points.append(
                models.PointStruct(
                    id=str(chunk.chunk_id),
                    vector=vector,  # type: ignore[arg-type]
                    payload=chunk_payload(chunk),
                )
            )
        for start in range(0, len(points), UPSERT_BATCH):
            self.client.upsert(
                collection_name=self.collection,
                points=points[start : start + UPSERT_BATCH],
                wait=True,
            )

    def delete_document(self, document_id: uuid.UUID) -> None:
        """Delete every point of a document (called before re-indexing a new version)."""
        self._delete(self._doc_filter(document_id))

    def delete_other_versions(self, document_id: uuid.UUID, keep_version: int) -> None:
        """Delete a document's points except those of ``keep_version``.

        Lets the pipeline upsert the new version first and drop the old one after, so the
        document never disappears from search while it is being re-indexed.
        """
        flt = self._doc_filter(document_id)
        flt.must_not = [
            models.FieldCondition(key=P_DOC_VERSION, match=models.MatchValue(value=keep_version))
        ]
        self._delete(flt)

    def delete_version(self, document_id: uuid.UUID, version: int) -> None:
        """Delete the points of one version (cleanup after a failed re-index)."""
        flt = self._doc_filter(document_id)
        assert flt.must is not None and isinstance(flt.must, list)
        flt.must.append(
            models.FieldCondition(key=P_DOC_VERSION, match=models.MatchValue(value=version))
        )
        self._delete(flt)

    def count_document(self, document_id: uuid.UUID) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        res = self.client.count(
            collection_name=self.collection, count_filter=self._doc_filter(document_id), exact=True
        )
        return int(res.count)

    @staticmethod
    def _doc_filter(document_id: uuid.UUID) -> models.Filter:
        return models.Filter(
            must=[
                models.FieldCondition(
                    key=P_DOCUMENT_ID, match=models.MatchValue(value=str(document_id))
                )
            ]
        )

    def _delete(self, flt: models.Filter) -> None:
        if not self.client.collection_exists(self.collection):
            return
        self.client.delete(
            collection_name=self.collection,
            points_selector=models.FilterSelector(filter=flt),
            wait=True,
        )
