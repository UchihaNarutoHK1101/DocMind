"""C5: a user in department A never receives department B chunks, for many random queries.

Seeded random search over dense, sparse and hybrid paths (and the Retriever on top), against
a real Qdrant. Property: every result is public or in one of the principal's departments, and
nothing the principal may read is hidden when the limit covers the whole collection.
"""

import random
import uuid
from collections.abc import Iterator, Sequence

import pytest
from qdrant_client import QdrantClient

from docmind.config import RetrievalConfig, get_settings
from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.hybrid import Retriever
from docmind.retrieval.vector_store import QdrantVectorStore
from docmind.types import Principal, ScoredChunk
from tests.integration.qdrant_seed import (
    DIM,
    create_collection,
    make_chunk,
    random_dense,
    random_sparse,
    upsert,
)

pytestmark = pytest.mark.integration
HR, FIN, ENG = 1, 2, 3
DEPTS: list[int | None] = [HR, FIN, ENG, None]
N_PER_DEPT = 25
N_QUERIES = 60

PRINCIPALS = [
    Principal(user_id=1, email="hr@x", department_ids=frozenset({HR})),
    Principal(user_id=2, email="fin@x", department_ids=frozenset({FIN})),
    Principal(user_id=3, email="eng@x", department_ids=frozenset({ENG})),
    Principal(user_id=4, email="multi@x", department_ids=frozenset({FIN, ENG})),
    Principal(user_id=5, email="none@x", department_ids=frozenset()),
    Principal(user_id=6, email="admin@x", department_ids=frozenset({HR}), is_admin=True),
    Principal(user_id=7, email="ghost@x", department_ids=frozenset({99})),
]


@pytest.fixture(scope="module")
def store() -> Iterator[QdrantVectorStore]:
    c = QdrantClient(url=get_settings().qdrant_url, timeout=10)
    try:
        c.get_collections()
    except Exception:
        pytest.skip("Qdrant not reachable (docker compose up -d qdrant)")
    name = f"test_aclprop_{uuid.uuid4().hex[:8]}"
    create_collection(c, name)
    rng = random.Random(1234)
    chunks, dense, sparse = [], [], []
    for d in DEPTS:
        for i in range(N_PER_DEPT):
            chunks.append(make_chunk(f"{d}-{i}", d))
            dense.append(random_dense(rng))
            sparse.append(random_sparse(rng))
    upsert(c, name, chunks, dense, sparse)
    yield QdrantVectorStore(c, name)
    c.delete_collection(name)


def _allowed(p: Principal) -> set[int | None]:
    return {None, *p.department_ids}


def _check(p: Principal, res: Sequence[ScoredChunk]) -> None:
    allowed = _allowed(p)
    bad = [r.chunk.text for r in res if r.chunk.department_id not in allowed]
    assert not bad, f"{p.email} got forbidden chunks: {bad}"
    for r in res:
        if r.chunk.department_id is None:
            assert r.chunk.visibility == "public"


def _queries() -> list[tuple[list[float], SparseVector]]:
    rng = random.Random(42)
    out = []
    for _ in range(N_QUERIES):
        idx, vals = random_sparse(rng, n=rng.randint(1, 6))
        out.append((random_dense(rng), SparseVector(idx, vals)))
    return out


@pytest.mark.parametrize("p", PRINCIPALS, ids=lambda p: p.email)
def test_store_never_leaks(store: QdrantVectorStore, p: Principal) -> None:
    for dense, sparse in _queries():
        _check(p, store.search_dense(dense, p, limit=20))
        _check(p, store.search_sparse(sparse, p, limit=20))
        _check(p, store.search_hybrid(dense, sparse, p, prefetch_k=20, limit=20))


@pytest.mark.parametrize("p", PRINCIPALS, ids=lambda p: p.email)
def test_full_limit_returns_exactly_allowed(store: QdrantVectorStore, p: Principal) -> None:
    total = len(DEPTS) * N_PER_DEPT
    dense, _ = _queries()[0]
    got = {r.chunk.department_id for r in store.search_dense(dense, p, limit=total)}
    seeded = set(DEPTS)
    assert got == _allowed(p) & seeded
    n = len(store.search_dense(dense, p, limit=total))
    assert n == N_PER_DEPT * len(_allowed(p) & seeded)


class _VecEmbedder:
    key = "fake"
    dim = DIM

    def __init__(self) -> None:
        self.rng = random.Random(7)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [random_dense(self.rng) for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return random_dense(random.Random(text))


class _VecSparse:
    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text: str) -> SparseVector:
        idx, vals = random_sparse(random.Random(text))
        return SparseVector(idx, vals)


@pytest.mark.parametrize("mode", ["dense", "sparse", "hybrid"])
def test_retriever_never_leaks(store: QdrantVectorStore, mode: str) -> None:
    cfg = RetrievalConfig(mode=mode, prefetch_k=30, fusion_k=30)  # type: ignore[arg-type]
    r = Retriever(cfg, _VecEmbedder(), _VecSparse(), store)
    questions = [f"câu hỏi số {i} về lương thưởng nghỉ phép" for i in range(30)]
    for p in PRINCIPALS:
        for q in questions:
            _check(p, r.retrieve(q, p))
