"""Unit tests for RRF fusion and the Retriever (C1), with fake embedders and store."""

import uuid
from collections.abc import Sequence

import pytest

from docmind.config import RetrievalConfig
from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.hybrid import Retriever, rrf_fuse
from docmind.types import Chunk, Principal, ScoredChunk, make_chunk_id, sha256_hex

P = Principal(user_id=1, email="u@x", department_ids=frozenset({1}))


def test_rrf_scores_and_order() -> None:
    fused = rrf_fuse([["a", "b", "c"], ["b", "c", "d"]], k=60)
    scores = dict(fused)
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["a"] == pytest.approx(1 / 61)
    assert [x for x, _ in fused] == ["b", "c", "a", "d"]


def test_rrf_ties_keep_first_seen_order() -> None:
    assert [x for x, _ in rrf_fuse([["a", "b"], ["b", "a"]])] == ["a", "b"]
    assert [x for x, _ in rrf_fuse([["x"], ["y"]])] == ["x", "y"]


def test_rrf_empty() -> None:
    assert rrf_fuse([]) == []
    assert rrf_fuse([[], []]) == []


def _sc(stage: str) -> ScoredChunk:
    doc = uuid.uuid4()
    ch = Chunk(
        chunk_id=make_chunk_id(doc, 1, 0), document_id=doc, ord=0, doc_version=1, title="t",
        department_id=1, page_start=1, page_end=1, text="x", token_count=1,
        content_hash=sha256_hex("x"),
    )  # fmt: skip
    return ScoredChunk(chunk=ch, score=1.0, stage=stage)  # type: ignore[arg-type]


class FakeEmbedder:
    key = "fake"
    dim = 2

    def __init__(self) -> None:
        self.queries: list[str] = []

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return [1.0, 0.0]


class FakeSparse:
    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]:
        return [SparseVector([1], [1.0]) for _ in texts]

    def embed_query(self, text: str) -> SparseVector:
        return SparseVector([1], [1.0])


class FakeStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Principal, int, int | None]] = []

    def search_dense(
        self, vector: Sequence[float], principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        self.calls.append(("dense", principal, limit, None))
        return [_sc("dense")]

    def search_sparse(
        self, vector: SparseVector, principal: Principal, limit: int
    ) -> list[ScoredChunk]:
        self.calls.append(("sparse", principal, limit, None))
        return [_sc("sparse")]

    def search_hybrid(
        self,
        dense: Sequence[float],
        sparse: SparseVector,
        principal: Principal,
        prefetch_k: int,
        limit: int,
    ) -> list[ScoredChunk]:
        self.calls.append(("hybrid", principal, limit, prefetch_k))
        return [_sc("fused")]


@pytest.mark.parametrize(
    ("mode", "stage"), [("dense", "dense"), ("sparse", "sparse"), ("hybrid", "fused")]
)
def test_retriever_dispatches_by_mode(mode: str, stage: str) -> None:
    store = FakeStore()
    cfg = RetrievalConfig(mode=mode, prefetch_k=40, fusion_k=20)  # type: ignore[arg-type]
    r = Retriever(cfg, FakeEmbedder(), FakeSparse(), store)
    out = r.retrieve("  nghỉ phép  ", P)
    assert [c.stage for c in out] == [stage]
    name, principal, limit, prefetch = store.calls[0]
    assert (name, principal, limit) == (mode, P, 20)
    assert prefetch == (40 if mode == "hybrid" else None)


def test_retriever_empty_query_skips_search() -> None:
    store = FakeStore()
    assert Retriever(RetrievalConfig(), FakeEmbedder(), FakeSparse(), store).retrieve(" ", P) == []
    assert store.calls == []


def test_retriever_hybrid_without_sparse_fails() -> None:
    r = Retriever(RetrievalConfig(mode="hybrid"), FakeEmbedder(), None, FakeStore())
    with pytest.raises(ValueError):
        r.retrieve("q", P)
