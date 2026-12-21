"""QdrantVectorStore (C1) against a real Qdrant: dense, sparse and hybrid RRF search."""

import uuid
from collections.abc import Iterator

import pytest
from qdrant_client import QdrantClient

from docmind.config import get_settings
from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.vector_store import QdrantVectorStore
from docmind.types import Principal
from tests.integration.qdrant_seed import create_collection, make_chunk, upsert

pytestmark = pytest.mark.integration
HR, FIN = 1, 2
ALL = Principal(user_id=1, email="u@x", department_ids=frozenset({HR, FIN}))


@pytest.fixture
def store() -> Iterator[QdrantVectorStore]:
    c = QdrantClient(url=get_settings().qdrant_url, timeout=5)
    try:
        c.get_collections()
    except Exception:
        pytest.skip("Qdrant not reachable (docker compose up -d qdrant)")
    name = f"test_vs_{uuid.uuid4().hex[:8]}"
    create_collection(c, name, dim=4)
    # "dense_hit" wins on dense only, "sparse_hit" on BM25 only, "both" is 2nd on each.
    chunks = [
        make_chunk("dense_hit", HR),
        make_chunk("sparse_hit", HR),
        make_chunk("both", FIN),
        make_chunk("noise", FIN),
    ]
    dense = [[1, 0, 0, 0], [0, 0, 1, 0], [0.9, 0.3, 0, 0], [0, 0, 0, 1]]
    sparse = [([1], [0.1]), ([7], [3.0]), ([7], [1.0]), ([9], [1.0])]
    upsert(c, name, chunks, dense, sparse)
    yield QdrantVectorStore(c, name, rrf_k=60)
    c.delete_collection(name)


def test_dense(store: QdrantVectorStore) -> None:
    res = store.search_dense([1, 0, 0, 0], ALL, limit=2)
    assert [r.chunk.text for r in res] == ["dense_hit", "both"]
    assert all(r.stage == "dense" for r in res)
    assert res[0].score == pytest.approx(1.0, abs=1e-5)


def test_sparse(store: QdrantVectorStore) -> None:
    res = store.search_sparse(SparseVector([7], [1.0]), ALL, limit=5)
    assert [r.chunk.text for r in res] == ["sparse_hit", "both"]
    assert all(r.stage == "sparse" for r in res)
    assert store.search_sparse(SparseVector(), ALL, limit=5) == []


def test_hybrid_rrf_rewards_agreement(store: QdrantVectorStore) -> None:
    res = store.search_hybrid([1, 0, 0, 0], SparseVector([7], [1.0]), ALL, prefetch_k=2, limit=3)
    texts = [r.chunk.text for r in res]
    assert texts[0] == "both"  # rank 2 in both lists beats rank 1 in one list
    assert set(texts) == {"both", "dense_hit", "sparse_hit"}
    assert all(r.stage == "fused" for r in res)
    assert res[0].score > res[1].score


def test_hybrid_without_sparse_terms_falls_back_to_dense(store: QdrantVectorStore) -> None:
    res = store.search_hybrid([1, 0, 0, 0], SparseVector(), ALL, prefetch_k=2, limit=2)
    assert [r.chunk.text for r in res] == ["dense_hit", "both"]


def test_payload_round_trip(store: QdrantVectorStore) -> None:
    res = store.search_dense([0, 0, 0, 1], ALL, limit=1)
    ch = res[0].chunk
    assert (ch.text, ch.department_id, ch.page_start, ch.visibility) == (
        "noise",
        FIN,
        1,
        "department",
    )
