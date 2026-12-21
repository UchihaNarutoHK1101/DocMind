"""Write side of Qdrant: create collections, upsert and delete chunks (task B5). Owner: group B.

Uses the layout in ``docmind.retrieval.qdrant_schema``.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from qdrant_client import QdrantClient

from docmind.retrieval.embedder import SparseVector
from docmind.types import Chunk


class QdrantIndex:
    def __init__(self, client: QdrantClient, collection: str, dim: int) -> None:
        self.client = client
        self.collection = collection
        self.dim = dim

    def ensure_collection(self) -> None:
        """Create the collection (dense + sparse vectors) and payload indexes if missing."""
        raise NotImplementedError("B5")

    def upsert(
        self,
        chunks: Sequence[Chunk],
        dense: Sequence[Sequence[float]],
        sparse: Sequence[SparseVector] | None,
    ) -> None:
        """Upsert points with id = chunk_id and payload = chunk_payload(chunk)."""
        raise NotImplementedError("B5")

    def delete_document(self, document_id: uuid.UUID) -> None:
        """Delete every point of a document (called before re-indexing a new version)."""
        raise NotImplementedError("B5")
