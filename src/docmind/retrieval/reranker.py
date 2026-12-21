"""Rerankers (task C2). Owner: group C.

Providers (``AppConfig.reranker.provider``): ``none`` (pass-through), ``fastembed``
(bge-reranker-v2-m3 ONNX, default), ``cohere`` (paid), ``sentence_transformers`` (P1,
Vietnamese_Reranker).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any, Protocol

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


def sigmoid(x: float) -> float:
    """Numerically stable logistic function (cross-encoder logit -> 0..1)."""
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    z = math.exp(x)
    return z / (1.0 + z)


def _top_k(
    candidates: Sequence[ScoredChunk], scores: Sequence[float], top_k: int
) -> list[ScoredChunk]:
    order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    return [
        ScoredChunk(chunk=candidates[i].chunk, score=float(scores[i]), stage="rerank")
        for i in order[:top_k]
    ]


class _CrossEncoderModel(Protocol):
    def rerank(self, query: str, documents: Iterable[str], **kwargs: Any) -> Iterable[float]: ...


class FastEmbedReranker:
    """Local ONNX cross-encoder via FastEmbed (default ``BAAI/bge-reranker-v2-m3-int8``).

    The model is loaded on first use, so building the RAG service stays cheap.
    """

    def __init__(
        self,
        model_name: str,
        cache_dir: str | None = None,
        batch_size: int = 16,
        model: _CrossEncoderModel | None = None,
    ) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.batch_size = batch_size
        self._model = model

    def _load(self) -> _CrossEncoderModel:
        if self._model is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._model = TextCrossEncoder(model_name=self.model_name, cache_dir=self.cache_dir)
        return self._model

    def rerank(
        self, query: str, candidates: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates or top_k <= 0:
            return []
        logits = self._load().rerank(
            query, [c.chunk.text for c in candidates], batch_size=self.batch_size
        )
        scores = [sigmoid(float(x)) for x in logits]
        return _top_k(candidates, scores, top_k)


class CohereReranker:
    """Cohere Rerank API (paid; ``rerank-v3.5``). Scores are already 0..1."""

    def __init__(self, model_name: str, api_key: str, client: Any | None = None) -> None:
        self.model_name = model_name
        if client is None:
            import cohere

            client = cohere.ClientV2(api_key=api_key)
        self._client = client

    def rerank(
        self, query: str, candidates: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates or top_k <= 0:
            return []
        resp = self._client.rerank(
            model=self.model_name,
            query=query,
            documents=[c.chunk.text for c in candidates],
            top_n=min(top_k, len(candidates)),
        )
        return [
            ScoredChunk(
                chunk=candidates[r.index].chunk, score=float(r.relevance_score), stage="rerank"
            )
            for r in sorted(resp.results, key=lambda r: r.relevance_score, reverse=True)
        ]


class SentenceTransformersReranker:
    """Hugging Face cross-encoder via sentence-transformers (P1, optional ``local`` extra)."""

    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model: Any | None = None

    def rerank(
        self, query: str, candidates: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        if not candidates or top_k <= 0:
            return []
        if self._model is None:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name, cache_folder=self.cache_dir)
        logits = self._model.predict(
            [(query, c.chunk.text) for c in candidates], activation_fn=None
        )
        scores = [sigmoid(float(x)) for x in logits]
        return _top_k(candidates, scores, top_k)


def build_reranker(cfg: RerankerConfig, settings: Settings) -> Reranker:
    """Return the reranker for ``cfg.provider``."""
    if cfg.provider == "none":
        return NoopReranker()
    assert cfg.model is not None  # enforced by RerankerConfig
    if cfg.provider == "fastembed":
        return FastEmbedReranker(cfg.model, cache_dir=settings.hf_home)
    if cfg.provider == "cohere":
        if settings.cohere_api_key is None:
            raise ValueError("reranker.provider=cohere needs COHERE_API_KEY")
        return CohereReranker(cfg.model, settings.cohere_api_key.get_secret_value())
    if cfg.provider == "sentence_transformers":
        return SentenceTransformersReranker(cfg.model, cache_dir=settings.hf_home)
    raise ValueError(f"unknown reranker provider: {cfg.provider!r}")
