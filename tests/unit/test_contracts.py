"""Shared contracts: chunk ids, chunk validation, Qdrant payload, ACL filter, no-op stages."""

import uuid

import pytest
from pydantic import ValidationError
from qdrant_client import models

from docmind.observability.tracing import NoopTracer
from docmind.retrieval.qdrant_schema import (
    P_DEPARTMENT_ID,
    P_VISIBILITY,
    acl_filter,
    chunk_from_payload,
    chunk_payload,
)
from docmind.retrieval.reranker import NoopReranker
from docmind.types import Chunk, Principal, ScoredChunk, make_chunk_id, sha256_hex

DOC = uuid.UUID("00000000-0000-0000-0000-000000000001")


def make_chunk(ord: int = 0, dept: int | None = 1, vis: str = "department") -> Chunk:
    text = f"chunk {ord}"
    return Chunk(
        chunk_id=make_chunk_id(DOC, 1, ord), document_id=DOC, ord=ord, doc_version=1,
        title="Sổ tay", department_id=dept, visibility=vis, heading_path=("Chương 1",),  # type: ignore[arg-type]
        page_start=1, page_end=2, text=text, token_count=2, content_hash=sha256_hex(text),
    )  # fmt: skip


def test_chunk_id_is_deterministic_and_version_scoped() -> None:
    assert make_chunk_id(DOC, 1, 0) == make_chunk_id(DOC, 1, 0)
    assert make_chunk_id(DOC, 1, 0) != make_chunk_id(DOC, 2, 0)
    assert make_chunk_id(DOC, 1, 0) != make_chunk_id(DOC, 1, 1)


def test_chunk_validation() -> None:
    with pytest.raises(ValidationError, match="department_id"):
        make_chunk(dept=None)
    assert make_chunk(dept=None, vis="public").department_id is None


def test_payload_round_trip() -> None:
    c = make_chunk()
    assert chunk_from_payload(chunk_payload(c)) == c


def _conditions(f: models.Filter) -> list[models.FieldCondition]:
    assert f.must is None and f.must_not is None
    assert isinstance(f.should, list)
    return [c for c in f.should if isinstance(c, models.FieldCondition)]


def test_acl_filter_departments_or_public() -> None:
    p = Principal(user_id=1, email="a@x", department_ids=frozenset({3, 1}))
    conds = {c.key: c.match for c in _conditions(acl_filter(p))}
    assert conds[P_VISIBILITY] == models.MatchValue(value="public")
    assert conds[P_DEPARTMENT_ID] == models.MatchAny(any=[1, 3])


def test_acl_filter_no_departments_means_public_only() -> None:
    p = Principal(user_id=1, email="a@x", department_ids=frozenset(), is_admin=True)
    assert [c.key for c in _conditions(acl_filter(p))] == [P_VISIBILITY]


def test_noop_reranker_and_tracer() -> None:
    cands = [ScoredChunk(chunk=make_chunk(i), score=1 / (i + 1), stage="fused") for i in range(4)]
    assert NoopReranker().rerank("q", cands, 2) == cands[:2]
    tracer = NoopTracer()
    with tracer.trace("chat") as root, tracer.span("retrieve") as span:
        root.update(x=1)
        span.update(y=2)
    assert tracer.current_trace_id is None
