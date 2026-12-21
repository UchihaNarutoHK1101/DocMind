"""Read side of Qdrant: dense, sparse and hybrid (RRF) search with the ACL filter (task C1).

Owner: group C. Every query passes ``acl_filter(principal)`` from ``qdrant_schema``; that
filter, not the prompt, enforces department permissions.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from qdrant_client import QdrantClient

from docmind.retrieval.embedder import SparseVector
from docmind.types import Principal, ScoredChunk


class VectorStore(Protocol):
    def search_dense(
        self, vector: Sequence[float], principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        """Top ``limit`` by cosine similarity, stage = "dense"."""
        ...

    def search_sparse(
        self, vector: SparseVector, principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        """Top ``limit`` by BM25, stage = "sparse"."""
        ...

    def search_hybrid(
        self,
        dense: Sequence[float],
        sparse: SparseVector,
        principal: Principal,
        prefetch_k: int,
        limit: int,
    ) -> list[ScoredChunk]:
        """Prefetch ``prefetch_k`` per branch, fuse with Qdrant RRF, stage = "fused".

        The ACL filter must be applied inside each prefetch, not only on the fused result.
        """
        ...


class QdrantVectorStore:
    """``VectorStore`` over one ``chunks__<embedder>`` collection."""

    def __init__(self, client: QdrantClient, collection: str) -> None:
        self.client = client
        self.collection = collection

    def search_dense(
        self, vector: Sequence[float], principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        raise NotImplementedError("C1")

    def search_sparse(
        self, vector: SparseVector, principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        raise NotImplementedError("C1")

    def search_hybrid(
        self,
        dense: Sequence[float],
        sparse: SparseVector,
        principal: Principal,
        prefetch_k: int,
        limit: int,
    ) -> list[ScoredChunk]:
        raise NotImplementedError("C1")
