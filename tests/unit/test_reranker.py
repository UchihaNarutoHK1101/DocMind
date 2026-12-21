"""Unit tests for rerankers (C2) with fake models: no network, no model download."""

import uuid
from collections.abc import Iterable
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import SecretStr

from docmind.config import RerankerConfig, Settings
from docmind.retrieval.reranker import (
    CohereReranker,
    FastEmbedReranker,
    NoopReranker,
    build_reranker,
    sigmoid,
)
from docmind.types import Chunk, ScoredChunk, make_chunk_id, sha256_hex


def _cands(texts: list[str]) -> list[ScoredChunk]:
    out = []
    for t in texts:
        doc = uuid.uuid4()
        ch = Chunk(
            chunk_id=make_chunk_id(doc, 1, 0), document_id=doc, ord=0, doc_version=1, title=t,
            department_id=1, page_start=1, page_end=1, text=t, token_count=1,
            content_hash=sha256_hex(t),
        )  # fmt: skip
        out.append(ScoredChunk(chunk=ch, score=0.01, stage="fused"))
    return out


class FakeCrossEncoder:
    def __init__(self, logits: list[float]) -> None:
        self.logits = logits
        self.seen: list[str] = []

    def rerank(self, query: str, documents: Iterable[str], **kwargs: Any) -> Iterable[float]:
        self.seen = list(documents)
        return iter(self.logits)


def test_sigmoid() -> None:
    assert sigmoid(0.0) == 0.5
    assert sigmoid(1000.0) == pytest.approx(1.0)
    assert sigmoid(-1000.0) == pytest.approx(0.0)


def test_fastembed_reranker_orders_by_score_and_cuts() -> None:
    cands = _cands(["a", "b", "c"])
    model = FakeCrossEncoder([-2.0, 3.0, 0.0])
    out = FastEmbedReranker("m", model=model).rerank("q", cands, top_k=2)
    assert model.seen == ["a", "b", "c"]
    assert [c.chunk.text for c in out] == ["b", "c"]
    assert all(c.stage == "rerank" and 0.0 <= c.score <= 1.0 for c in out)
    assert out[0].score == pytest.approx(sigmoid(3.0))


def test_fastembed_reranker_empty() -> None:
    model = FakeCrossEncoder([])
    assert FastEmbedReranker("m", model=model).rerank("q", [], top_k=5) == []


def test_cohere_reranker_maps_indices() -> None:
    cands = _cands(["a", "b", "c"])
    calls: dict[str, Any] = {}

    def rerank(**kw: Any) -> SimpleNamespace:
        calls.update(kw)
        return SimpleNamespace(
            results=[
                SimpleNamespace(index=2, relevance_score=0.9),
                SimpleNamespace(index=0, relevance_score=0.4),
            ]
        )

    out = CohereReranker("rerank-v3.5", "k", client=SimpleNamespace(rerank=rerank)).rerank(
        "q", cands, top_k=2
    )
    assert calls["top_n"] == 2 and calls["documents"] == ["a", "b", "c"]
    assert [(c.chunk.text, c.score, c.stage) for c in out] == [
        ("c", 0.9, "rerank"),
        ("a", 0.4, "rerank"),
    ]


def test_noop_keeps_order() -> None:
    cands = _cands(["a", "b", "c"])
    assert NoopReranker().rerank("q", cands, 2) == cands[:2]


def test_build_reranker_providers() -> None:
    s = Settings(_env_file=None, hf_home="/tmp/hf")  # type: ignore[call-arg]
    assert isinstance(build_reranker(RerankerConfig(), s), NoopReranker)
    fe = build_reranker(
        RerankerConfig(provider="fastembed", model="BAAI/bge-reranker-v2-m3-int8"), s
    )
    assert isinstance(fe, FastEmbedReranker) and fe.cache_dir == "/tmp/hf"
    with pytest.raises(ValueError, match="COHERE_API_KEY"):
        build_reranker(RerankerConfig(provider="cohere", model="rerank-v3.5"), s)
    s2 = Settings(_env_file=None, cohere_api_key=SecretStr("k"))  # type: ignore[call-arg]
    assert isinstance(
        build_reranker(RerankerConfig(provider="cohere", model="rerank-v3.5"), s2), CohereReranker
    )
