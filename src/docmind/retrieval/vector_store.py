"""Read side of Qdrant: dense, sparse and hybrid (RRF) search with the ACL filter (task C1).

Owner: group C. Every query passes ``acl_filter(principal)`` from ``qdrant_schema``; that
filter, not the prompt, enforces department permissions.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from qdrant_client import QdrantClient, models

from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.qdrant_schema import (
    DENSE_VECTOR,
    SPARSE_VECTOR,
    acl_filter,
    chunk_from_payload,
)
from docmind.types import Principal, ScoredChunk, ScoreStage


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


def _to_qdrant_sparse(vector: SparseVector) -> models.SparseVector:
    return models.SparseVector(indices=list(vector.indices), values=list(vector.values))


def _scored(points: Sequence[models.ScoredPoint], stage: ScoreStage) -> list[ScoredChunk]:
    return [
        ScoredChunk(chunk=chunk_from_payload(p.payload or {}), score=float(p.score), stage=stage)
        for p in points
    ]


class QdrantVectorStore:
    """``VectorStore`` over one ``chunks__<embedder>`` collection.

    ``rrf_k`` is the RRF constant used by Qdrant's server-side fusion in ``search_hybrid``.
    """

    def __init__(self, client: QdrantClient, collection: str, rrf_k: int = 60) -> None:
        self.client = client
        self.collection = collection
        self.rrf_k = rrf_k

    def search_dense(
        self, vector: Sequence[float], principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        res = self.client.query_points(
            self.collection,
            query=list(vector),
            using=DENSE_VECTOR,
            query_filter=acl_filter(principal),
            limit=limit,
            with_payload=True,
        )
        return _scored(res.points, "dense")

    def search_sparse(
        self, vector: SparseVector, principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        if not vector.indices:
            return []
        res = self.client.query_points(
            self.collection,
            query=_to_qdrant_sparse(vector),
            using=SPARSE_VECTOR,
            query_filter=acl_filter(principal),
            limit=limit,
            with_payload=True,
        )
        return _scored(res.points, "sparse")

    def search_hybrid(
        self,
        dense: Sequence[float],
        sparse: SparseVector,
        principal: Principal,
        prefetch_k: int,
        limit: int,
    ) -> list[ScoredChunk]:
        acl = acl_filter(principal)
        prefetch = [
            models.Prefetch(query=list(dense), using=DENSE_VECTOR, filter=acl, limit=prefetch_k)
        ]
        if sparse.indices:
            prefetch.append(
                models.Prefetch(
                    query=_to_qdrant_sparse(sparse),
                    using=SPARSE_VECTOR,
                    filter=acl,
                    limit=prefetch_k,
                )
            )
        res = self.client.query_points(
            self.collection,
            prefetch=prefetch,
            query=models.RrfQuery(rrf=models.Rrf(k=self.rrf_k)),
            query_filter=acl,  # belt and braces: the fused result is filtered again
            limit=limit,
            with_payload=True,
        )
        return _scored(res.points, "fused")
