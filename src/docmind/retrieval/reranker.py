"""Rerankers (task C2). Owner: group C.

Providers (``AppConfig.reranker.provider``): ``none`` (pass-through), ``fastembed``
(bge-reranker-v2-m3 ONNX, default), ``cohere`` (paid), ``sentence_transformers`` (P1,
Vietnamese_Reranker).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from docmind.config import RerankerConfig, Settings
from docmind.types import ScoredChunk


class Reranker(Protocol):
    def rerank(
        self, query: str, candidates: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        """Return the best ``top_k`` with stage = "rerank" and a relevance score.

        Scores should be comparable to ``GuardConfig.min_rerank_score`` (sigmoid, 0..1).
        """
        ...


class NoopReranker:
    """Keeps the incoming order and scores (reranker disabled)."""

    def rerank(
        self, query: str, candidates: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        return list(candidates[:top_k])


def build_reranker(cfg: RerankerConfig, settings: Settings) -> Reranker:
    raise NotImplementedError("C2")
