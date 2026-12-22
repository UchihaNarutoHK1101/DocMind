"""B5: idempotent ingestion into real Postgres + Qdrant, with a fake (deterministic) embedder.

Needs `make up-db` and `make migrate`. Postgres changes are rolled back; the Qdrant
collection is a throw-away one.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from docmind.config import get_settings, load_config
from docmind.db.models import Chunk as ChunkRow
from docmind.db.models import Document, Source
from docmind.ingestion.local_sync import ensure_departments, get_or_create_local_source
from docmind.ingestion.pipeline import IngestionPipeline, IngestRequest
from docmind.retrieval.embedder import SparseVector
from docmind.retrieval.qdrant_index import QdrantIndex
from docmind.retrieval.qdrant_schema import acl_filter, chunk_from_payload
from docmind.types import Principal

pytestmark = pytest.mark.integration
DIM = 8
CONFIG = load_config("configs/hybrid_rerank.yaml")


class FakeEmbedder:
    key = "test"
    dim = DIM

    def __init__(self) -> None:
        self.calls = 0

    def _vec(self, text: str) -> list[float]:
        h = hashlib.sha256(text.encode()).digest()
        v = [b / 255 + 0.01 for b in h[:DIM]]
        n = sum(x * x for x in v) ** 0.5
        return [x / n for x in v]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class FakeSparse:
    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]:
        return [SparseVector(indices=[1, 2], values=[1.0, 0.5]) for _ in texts]

    def embed_query(self, text: str) -> SparseVector:
        return SparseVector(indices=[1], values=[1.0])


class Boom(FakeEmbedder):
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        raise RuntimeError("embedder down")


@pytest.fixture
def index() -> Iterator[QdrantIndex]:
    client = QdrantClient(url=get_settings().qdrant_url, timeout=10)
    try:
        client.get_collections()
    except Exception:
        pytest.skip("Qdrant not reachable (docker compose up -d qdrant)")
    idx = QdrantIndex(client, f"test_ingest_{uuid.uuid4().hex[:8]}", DIM)
    yield idx
    if client.collection_exists(idx.collection):
        client.delete_collection(idx.collection)


@pytest.fixture
def source(db: Session, tmp_path: Path) -> Source:
    return get_or_create_local_source(db, tmp_path)


def md(body: str) -> bytes:
    return f"# Quy định\n\n## 1. Phần một\n\n{body}\n\n## 2. Phần hai\n\nNội dung hai.\n".encode()


def req(source: Source, data: bytes, dept: int | None, **kw: object) -> IngestRequest:
    return IngestRequest(
        source_id=source.id,
        external_id="docs/hr/quy-dinh.md",
        filename="quy-dinh.md",
        data=data,
        department_id=dept,
        **kw,  # type: ignore[arg-type]
    )


def points(index: QdrantIndex, doc_id: uuid.UUID) -> list[dict[str, object]]:
    recs, _ = index.client.scroll(
        index.collection,
        scroll_filter=QdrantIndex._doc_filter(doc_id),
        limit=100,
        with_payload=True,
    )
    return [dict(r.payload or {}) for r in recs]


def chunk_rows(db: Session, doc_id: uuid.UUID) -> list[ChunkRow]:
    return list(db.scalars(select(ChunkRow).where(ChunkRow.document_id == doc_id)))


def test_ingest_is_idempotent_and_reindexes_on_change(
    db: Session, index: QdrantIndex, source: Source
) -> None:
    hr = ensure_departments(db)["HR"]
    emb = FakeEmbedder()
    pipe = IngestionPipeline(CONFIG, db, emb, FakeSparse(), index)

    first = pipe.ingest(req(source, md("Nghỉ phép 12 ngày."), hr))
    assert (first.status, first.version, first.chunk_count) == ("indexed", 1, 2)
    doc = db.get_one(Document, first.document_id)
    assert (doc.status, doc.title, doc.department_id) == ("indexed", "Quy định", hr)
    assert index.count_document(doc.id) == 2
    assert {r.id for r in chunk_rows(db, doc.id)} == {
        uuid.UUID(str(p["chunk_id"])) for p in points(index, doc.id)
    }

    again = pipe.ingest(req(source, md("Nghỉ phép 12 ngày."), hr))
    assert (again.status, again.version, again.chunk_count) == ("unchanged", 1, 2)
    assert emb.calls == 1  # nothing re-embedded
    assert db.scalar(select(func.count()).select_from(Document)) is not None

    changed = pipe.ingest(req(source, md("Nghỉ phép 14 ngày."), hr))
    assert (changed.status, changed.version) == ("indexed", 2)
    assert changed.document_id == first.document_id
    pts = points(index, doc.id)
    assert len(pts) == 2 and {p["doc_version"] for p in pts} == {2}  # old version gone
    assert any("14 ngày" in str(p["text"]) for p in pts)
    rows = chunk_rows(db, doc.id)
    assert {r.id for r in rows} == {uuid.UUID(str(p["chunk_id"])) for p in pts}
    assert db.get_one(Document, doc.id).version == 2


def test_metadata_change_updates_acl_payload(
    db: Session, index: QdrantIndex, source: Source
) -> None:
    depts = ensure_departments(db)
    pipe = IngestionPipeline(CONFIG, db, FakeEmbedder(), None, index)
    r1 = pipe.ingest(req(source, md("A."), depts["HR"]))
    r2 = pipe.ingest(req(source, md("A."), None, visibility="public"))
    assert (r2.status, r2.version) == ("indexed", 2)
    payloads = points(index, r1.document_id)
    assert {p["visibility"] for p in payloads} == {"public"}
    # a Finance user now sees it through the ACL filter, as a public document
    fin = Principal(user_id=1, email="f@x", department_ids=frozenset({depts["Finance"]}))
    hits = index.client.query_points(
        index.collection,
        query=FakeEmbedder().embed_query("A."),
        using="dense",
        query_filter=acl_filter(fin),
        limit=10,
        with_payload=True,
    ).points
    assert {chunk_from_payload(dict(h.payload or {})).document_id for h in hits} == {r1.document_id}


def test_failure_keeps_previous_version(db: Session, index: QdrantIndex, source: Source) -> None:
    hr = ensure_departments(db)["HR"]
    ok = IngestionPipeline(CONFIG, db, FakeEmbedder(), None, index).ingest(
        req(source, md("V1."), hr)
    )
    broken = IngestionPipeline(CONFIG, db, Boom(), None, index)
    with pytest.raises(RuntimeError, match="embedder down"):
        broken.ingest(req(source, md("V2."), hr))
    doc = db.get_one(Document, ok.document_id)
    assert (doc.version, doc.status) == (1, "indexed")
    assert {p["doc_version"] for p in points(index, doc.id)} == {1}
    assert len(chunk_rows(db, doc.id)) == ok.chunk_count


def test_new_document_failure_is_recorded(db: Session, index: QdrantIndex, source: Source) -> None:
    hr = ensure_departments(db)["HR"]
    with pytest.raises(RuntimeError):
        IngestionPipeline(CONFIG, db, Boom(), None, index).ingest(req(source, md("X."), hr))
    doc = db.scalars(select(Document).where(Document.source_id == source.id)).one()
    assert doc.status == "failed"
    # the retry succeeds and indexes version 2 cleanly
    res = IngestionPipeline(CONFIG, db, FakeEmbedder(), None, index).ingest(
        req(source, md("X."), hr)
    )
    assert (res.status, res.version) == ("indexed", 2)


def test_delete(db: Session, index: QdrantIndex, source: Source) -> None:
    hr = ensure_departments(db)["HR"]
    pipe = IngestionPipeline(CONFIG, db, FakeEmbedder(), None, index)
    res = pipe.ingest(req(source, md("Xoá."), hr))
    pipe.delete(res.document_id)
    assert index.count_document(res.document_id) == 0
    assert chunk_rows(db, res.document_id) == []
    assert db.get_one(Document, res.document_id).status == "deleted"
    # re-adding the same bytes brings it back
    assert pipe.ingest(req(source, md("Xoá."), hr)).status == "indexed"


def test_sample_corpus_end_to_end(db: Session, index: QdrantIndex, tmp_path: Path) -> None:
    import shutil

    from docmind.ingestion.local_sync import plan_local_sync

    # A copy gets its own source: the real corpus may already be indexed in this database,
    # and then every file would be skipped as unchanged.
    root = tmp_path / "sample_corpus"
    shutil.copytree("data/sample_corpus", root)
    src = get_or_create_local_source(db, root)
    plan = plan_local_sync(db, src, root)
    pipe = IngestionPipeline(CONFIG, db, FakeEmbedder(), FakeSparse(), index)
    total = 0
    for f in plan.files:
        r = pipe.ingest(
            IngestRequest(
                source_id=src.id,
                external_id=f.file.external_id,
                filename=f.file.path.name,
                data=f.file.path.read_bytes(),
                department_id=f.department_id,
                visibility=f.file.visibility,
                title=f.title,
            )
        )
        total += r.chunk_count
    assert len(plan.files) == 52
    count = index.client.count(index.collection, exact=True).count
    assert (
        count
        == total
        == db.scalar(
            select(func.count())
            .select_from(ChunkRow)
            .join(Document)
            .where(Document.source_id == src.id)
        )
    )
    for f in plan.files[:5]:  # second pass is a no-op
        r = pipe.ingest(
            IngestRequest(
                source_id=src.id,
                external_id=f.file.external_id,
                filename=f.file.path.name,
                data=f.file.path.read_bytes(),
                department_id=f.department_id,
                visibility=f.file.visibility,
                title=f.title,
            )
        )
        assert r.status == "unchanged"
