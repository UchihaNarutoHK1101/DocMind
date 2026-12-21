"""ACL filter against a real Qdrant: users never get other departments' chunks."""

import uuid
from collections.abc import Iterator

import pytest
from qdrant_client import QdrantClient, models

from docmind.config import get_settings
from docmind.retrieval.qdrant_schema import (
    DENSE_VECTOR,
    PAYLOAD_INDEXES,
    acl_filter,
    chunk_from_payload,
    chunk_payload,
    vectors_config,
)
from docmind.types import Chunk, Principal, make_chunk_id, sha256_hex

pytestmark = pytest.mark.integration
HR, FIN, ENG = 1, 2, 3


@pytest.fixture
def client() -> Iterator[tuple[QdrantClient, str]]:
    c = QdrantClient(url=get_settings().qdrant_url, timeout=5)
    try:
        c.get_collections()
    except Exception:
        pytest.skip("Qdrant not reachable (docker compose up -d qdrant)")
    name = f"test_acl_{uuid.uuid4().hex[:8]}"
    c.create_collection(name, vectors_config=vectors_config(4))
    for field, schema in PAYLOAD_INDEXES.items():
        c.create_payload_index(name, field, schema)
    yield c, name
    c.delete_collection(name)


def _chunk(i: int, dept: int | None) -> Chunk:
    doc = uuid.uuid4()
    return Chunk(
        chunk_id=make_chunk_id(doc, 1, 0), document_id=doc, ord=0, doc_version=1, title=f"d{i}",
        department_id=dept, visibility="public" if dept is None else "department",
        page_start=1, page_end=1, text=f"t{i}", token_count=1, content_hash=sha256_hex(f"t{i}"),
    )  # fmt: skip


def test_hr_user_never_sees_finance(client: tuple[QdrantClient, str]) -> None:
    c, name = client
    depts = [HR, FIN, ENG, None] * 5
    chunks = [_chunk(i, d) for i, d in enumerate(depts)]
    c.upsert(name, [
        models.PointStruct(id=str(ch.chunk_id), vector={DENSE_VECTOR: [1.0, 0.1 * i, 0.0, 1.0]},
                           payload=chunk_payload(ch))
        for i, ch in enumerate(chunks)
    ], wait=True)  # fmt: skip

    for user_depts, allowed in [
        ({HR}, {HR, None}),
        ({FIN, ENG}, {FIN, ENG, None}),
        (set(), {None}),
    ]:
        p = Principal(user_id=1, email="u@x", department_ids=frozenset(user_depts))
        res = c.query_points(name, query=[1.0, 0.5, 0.0, 1.0], using=DENSE_VECTOR,
                             query_filter=acl_filter(p), limit=100).points  # fmt: skip
        got = {chunk_from_payload(pt.payload or {}).department_id for pt in res}
        assert got == allowed
