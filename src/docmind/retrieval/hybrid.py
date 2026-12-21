"""Retriever: query -> candidates per ``AppConfig.retrieval.mode`` (task C1). Owner: group C.

``rrf_fuse`` is the reference RRF used by unit tests and eval; production hybrid search uses
Qdrant's server-side RRF via ``VectorStore.search_hybrid``.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence

from docmind.config import RetrievalConfig
from docmind.retrieval.embedder import Embedder, SparseEncoder
from docmind.retrieval.vector_store import VectorStore
from docmind.types import Principal, ScoredChunk


def rrf_fuse[K: Hashable](rankings: Sequence[Sequence[K]], k: int = 60) -> list[tuple[K, float]]:
    """Reciprocal Rank Fusion: score(d) = sum over lists of 1 / (k + rank), rank from 1.

    Returns (item, score) sorted by score desc; ties keep first-seen order.
    """
    scores: dict[K, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    # sorted() is stable, so equal scores keep first-seen (dict insertion) order.
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


class Retriever:
    def __init__(
        self,
        cfg: RetrievalConfig,
        embedder: Embedder,
        sparse: SparseEncoder | None,
        store: VectorStore,
    ) -> None:
        self.cfg = cfg
        self.embedder = embedder
        self.sparse = sparse
        self.store = store

    def retrieve(self, query: str, principal: Principal) -> list[ScoredChunk]:
        """Return up to ``cfg.fusion_k`` ACL-filtered candidates (input to the reranker)."""
        query = query.strip()
        if not query:
            return []
        mode = self.cfg.mode
        if mode == "dense":
            return self.store.search_dense(
                self.embedder.embed_query(query), principal, self.cfg.fusion_k
            )
        if self.sparse is None:
            raise ValueError(f"retrieval.mode={mode!r} needs a sparse encoder")
        sparse_vec = self.sparse.embed_query(query)
        if mode == "sparse":
            return self.store.search_sparse(sparse_vec, principal, self.cfg.fusion_k)
        return self.store.search_hybrid(
            self.embedder.embed_query(query),
            sparse_vec,
            principal,
            prefetch_k=self.cfg.prefetch_k,
            limit=self.cfg.fusion_k,
        )
