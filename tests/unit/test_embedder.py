"""B4: embedders behind the protocols (Ollama mocked over HTTP, real FastEmbed BM25)."""

from __future__ import annotations

import json
import math

import httpx
import pytest

from docmind.config import EmbedderConfig, Settings, SparseConfig
from docmind.retrieval.embedder import (
    EmbeddingError,
    OllamaEmbedder,
    SparseEncoder,
    SparseVector,
    build_embedder,
    build_sparse_encoder,
    l2_normalize,
)

CFG = EmbedderConfig(
    provider="ollama",
    model="bge-m3",
    dim=3,
    key="bge_m3",
    batch_size=2,
    query_prefix="q: ",
    document_prefix="d: ",
)


def ollama(handler: httpx.MockTransport, cfg: EmbedderConfig = CFG) -> OllamaEmbedder:
    return OllamaEmbedder(
        cfg, "http://ollama:11434/", client=httpx.Client(transport=handler), sleep=lambda s: None
    )


def test_l2_normalize() -> None:
    assert l2_normalize([3.0, 4.0]) == [0.6, 0.8]
    assert l2_normalize([0.0, 0.0]) == [0.0, 0.0]


def test_ollama_batches_prefixes_and_normalises() -> None:
    seen: list[dict[str, object]] = []

    def handle(req: httpx.Request) -> httpx.Response:
        assert req.url == "http://ollama:11434/api/embed"
        body = json.loads(req.content)
        seen.append(body)
        return httpx.Response(200, json={"embeddings": [[2.0, 0.0, 0.0] for _ in body["input"]]})

    emb = ollama(httpx.MockTransport(handle))
    vecs = emb.embed_documents(["a", "b", "c"])
    assert vecs == [[1.0, 0.0, 0.0]] * 3
    assert [s["input"] for s in seen] == [["d: a", "d: b"], ["d: c"]]
    assert all(s["model"] == "bge-m3" for s in seen)
    assert emb.embed_query("x") == [1.0, 0.0, 0.0]
    assert seen[-1]["input"] == ["q: x"]
    assert (emb.key, emb.dim) == ("bge_m3", 3)
    for v in vecs:
        assert math.isclose(sum(x * x for x in v), 1.0)


def test_ollama_retries_transient_errors() -> None:
    calls = {"n": 0}

    def handle(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, text="loading model")
        return httpx.Response(200, json={"embeddings": [[0.0, 1.0, 0.0]]})

    assert ollama(httpx.MockTransport(handle)).embed_query("x") == [0.0, 1.0, 0.0]
    assert calls["n"] == 3


def test_ollama_gives_up_and_reports_missing_model() -> None:
    def down(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(EmbeddingError, match="Ollama embed failed"):
        ollama(httpx.MockTransport(down)).embed_query("x")

    def missing(req: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    with pytest.raises(EmbeddingError, match="ollama pull bge-m3"):
        ollama(httpx.MockTransport(missing)).embed_query("x")


def test_dimension_mismatch_is_an_error() -> None:
    def handle(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})

    with pytest.raises(EmbeddingError, match="dim 2"):
        ollama(httpx.MockTransport(handle)).embed_query("x")


def test_build_embedder_selects_provider() -> None:
    settings = Settings(ollama_base_url="http://h:1")
    emb = build_embedder(CFG, settings)
    assert isinstance(emb, OllamaEmbedder) and emb.base_url == "http://h:1"
    paid = EmbedderConfig(provider="openai", model="m", dim=3, key="oai")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        build_embedder(paid, Settings(openai_api_key=None))


@pytest.fixture(scope="module")
def bm25() -> SparseEncoder:
    try:
        return build_sparse_encoder(SparseConfig(), Settings())
    except Exception as exc:  # model files not cached and no network
        pytest.skip(f"FastEmbed Qdrant/bm25 unavailable: {exc}")


def test_bm25_sparse_vectors(bm25: SparseEncoder) -> None:
    enc = bm25
    docs = enc.embed_documents(["Nhân viên được nghỉ phép 12 ngày.", "Chi phí cloud quý 3."])
    q = enc.embed_query("nghỉ phép bao nhiêu ngày")
    assert all(isinstance(v, SparseVector) and v.indices for v in docs)
    assert len(docs[0].indices) == len(docs[0].values)
    # the query shares terms with the leave-policy sentence, not with the cloud-cost one
    assert set(q.indices) & set(docs[0].indices)
    assert not set(q.indices) & set(docs[1].indices)
