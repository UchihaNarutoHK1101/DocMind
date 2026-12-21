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
    raise NotImplementedError("C1")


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
        raise NotImplementedError("C1")
