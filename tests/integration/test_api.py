"""API (D1-D3) against a real Postgres, with a fake RagService and an in-test job queue."""

import json
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from docmind.api import deps
from docmind.api.main import app
from docmind.db.models import (
    AuditLog,
    Department,
    Document,
    Job,
    JobType,
    Message,
    Source,
    SourceKind,
)
from docmind.generation.schemas import AnswerEvent, AnswerResult, FinalEvent, TokenEvent, Usage
from docmind.types import Principal
from docmind.worker import jobs
from scripts.seed_users import DEFAULT_PASSWORD, seed
from tests.unit.gen_fixtures import scored

pytestmark = pytest.mark.integration


class FakeRag:
    def __init__(self) -> None:
        self.principals: list[Principal] = []
        self.last_contexts = [scored("Được 12 ngày phép."), scored("Cộng 1 ngày mỗi 5 năm.")]

    def _result(self, query: str) -> AnswerResult:
        return AnswerResult(
            query=query, answer="12 ngày [1]", answerable=True, confidence="high",
            contexts=self.last_contexts,
            usage=Usage(prompt_tokens=100, completion_tokens=10, cost_usd=0.0012),
            latency_ms=42, config_name="fake", trace_id="trace-1",
        )  # fmt: skip

    def ask(self, query: str, principal: Principal) -> AnswerResult:
        self.principals.append(principal)
        return self._result(query)

    def ask_stream(self, query: str, principal: Principal) -> Iterator[AnswerEvent]:
        self.principals.append(principal)
        yield TokenEvent(text="12 ngày ")
        yield TokenEvent(text="[1]")
        yield FinalEvent(result=self._result(query))


class ScoreTracer:
    def __init__(self) -> None:
        self.scores: list[tuple[str, int, str | None]] = []

    def score(self, name: str, value: int, trace_id: str | None = None) -> None:
        self.scores.append((name, value, trace_id))


TRACER = ScoreTracer()


def _enqueue(session: Session, job_type: JobType, payload: BaseModel) -> Job:
    job = Job(type=job_type, payload_json=payload.model_dump(mode="json"))
    session.add(job)
    session.flush()
    return job


@pytest.fixture
def client(
    db: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[tuple[TestClient, Session, FakeRag]]:
    seed(db)
    db.flush()
    rag = FakeRag()

    @contextmanager
    def factory() -> Iterator[Session]:
        yield db

    monkeypatch.setattr(jobs, "enqueue", _enqueue)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    app.dependency_overrides[deps.get_session] = lambda: db
    app.dependency_overrides[deps.get_session_factory] = lambda: factory
    app.dependency_overrides[deps.get_rag] = lambda: rag
    app.dependency_overrides[deps.get_tracer] = lambda: TRACER
    try:
        yield TestClient(app), db, rag
    finally:
        app.dependency_overrides.clear()


def _login(c: TestClient, email: str) -> dict[str, str]:
    r = c.post("/auth/login", json={"email": email, "password": DEFAULT_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _dept(db: Session, name: str) -> int:
    return db.query(Department).filter(Department.name == name).one().id


def test_login_and_me(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, _, _ = client
    assert (
        c.post("/auth/login", json={"email": "hr1@docmind.local", "password": "x"}).status_code
        == 401
    )
    h = _login(c, "HR1@docmind.local ")
    me = c.get("/auth/me", headers=h).json()
    assert me["email"] == "hr1@docmind.local" and me["departments"] == ["HR"]
    assert not me["is_admin"]
    assert c.get("/auth/me").status_code == 401
    assert c.get("/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.get("/admin/jobs", headers=h).status_code == 403


def test_chat_stream_stores_messages(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, db, rag = client
    h = _login(c, "finance1@docmind.local")
    with c.stream("POST", "/chat", json={"query": "Nghỉ phép?"}, headers=h) as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        conv_id = uuid.UUID(r.headers["x-conversation-id"])
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    assert [e["type"] for e in events] == ["token", "token", "final"]
    assert rag.principals[-1].department_ids == frozenset({_dept(db, "Finance")})
    msgs = db.query(Message).filter(Message.conversation_id == conv_id).order_by(Message.id).all()
    assert [m.role for m in msgs] == ["user", "assistant"]
    a = msgs[1]
    assert (a.latency_ms, a.trace_id, a.prompt_tokens, float(a.cost_usd or 0)) == (
        42,
        "trace-1",
        100,
        0.0012,
    )
    audit = db.query(AuditLog).filter(AuditLog.action == "chat").order_by(AuditLog.id.desc())
    assert audit.first().details["context_chunks"] == [  # type: ignore[union-attr]
        str(c.chunk.chunk_id) for c in rag.last_contexts
    ]


def test_chat_non_stream_and_conversation_ownership(
    client: tuple[TestClient, Session, FakeRag],
) -> None:
    c, _, _ = client
    h = _login(c, "hr1@docmind.local")
    r = c.post("/chat", json={"query": "q", "stream": False}, headers=h)
    assert r.status_code == 200 and r.json()["result"]["answerable"]
    conv = r.json()["conversation_id"]
    again = c.post(
        "/chat", json={"query": "q2", "stream": False, "conversation_id": conv}, headers=h
    )
    assert again.json()["conversation_id"] == conv
    other = _login(c, "hr2@docmind.local")
    stolen = c.post(
        "/chat", json={"query": "q", "stream": False, "conversation_id": conv}, headers=other
    )
    assert stolen.status_code == 404


def _doc(db: Session, title: str, dept: int | None) -> Document:
    src = Source(kind=SourceKind.LOCAL, name="t")
    db.add(src)
    db.flush()
    d = Document(
        source_id=src.id, external_id=f"{title}-{uuid.uuid4().hex}", title=title,
        mime="text/markdown",
        department_id=dept, visibility="public" if dept is None else "department",
        content_hash="0" * 64, status="indexed", storage_path=f"/tmp/{title}.md",
    )  # fmt: skip
    db.add(d)
    db.flush()
    return d


def test_documents_list_by_permission(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, db, _ = client
    hr, fin = _dept(db, "HR"), _dept(db, "Finance")
    _doc(db, "hr-doc", hr)
    _doc(db, "fin-doc", fin)
    _doc(db, "pub-doc", None)
    titles = {
        d["title"] for d in c.get("/documents", headers=_login(c, "hr1@docmind.local")).json()
    }
    assert {"hr-doc", "pub-doc"} <= titles and "fin-doc" not in titles
    admin = {
        d["title"] for d in c.get("/documents", headers=_login(c, "admin@docmind.local")).json()
    }
    assert "hr-doc" not in admin and "pub-doc" in admin  # no admin bypass


def test_upload_rules(client: tuple[TestClient, Session, FakeRag], tmp_path: Path) -> None:
    c, db, _ = client
    h = _login(c, "hr1@docmind.local")
    files = {"file": ("quy-che.md", b"# Quy che\n\nNghi phep 12 ngay.", "text/markdown")}
    r = c.post("/documents", files=files, headers=h)
    assert r.status_code == 202, r.text
    job = db.get(Job, r.json()["job_id"])
    assert job is not None and job.type == "ingest"
    assert job.payload_json["department_id"] == _dept(db, "HR")
    assert Path(job.payload_json["storage_path"]).read_bytes().startswith(b"# Quy che")

    fin = _dept(db, "Finance")
    assert (
        c.post("/documents", files=files, data={"department_id": str(fin)}, headers=h).status_code
        == 403
    )
    assert (
        c.post("/documents", files=files, data={"visibility": "public"}, headers=h).status_code
        == 403
    )
    bad = {"file": ("x.exe", b"MZ", "application/octet-stream")}
    assert c.post("/documents", files=bad, headers=h).status_code == 415
    admin = _login(c, "admin@docmind.local")
    assert (
        c.post("/documents", files=files, data={"visibility": "public"}, headers=admin).status_code
        == 202
    )


def test_delete_rules(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, db, _ = client
    fin_doc = _doc(db, "fin-doc", _dept(db, "Finance"))
    pub_doc = _doc(db, "pub-doc", None)
    hr = _login(c, "hr1@docmind.local")
    assert c.delete(f"/documents/{fin_doc.id}", headers=hr).status_code == 404
    assert c.delete(f"/documents/{pub_doc.id}", headers=hr).status_code == 403
    r = c.delete(f"/documents/{fin_doc.id}", headers=_login(c, "finance2@docmind.local"))
    assert r.status_code == 202 and db.get(Job, r.json()["job_id"]).type == "delete"  # type: ignore[union-attr]


def test_admin_reindex_and_jobs(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, db, _ = client
    d = _doc(db, "hr-doc", _dept(db, "HR"))
    admin = _login(c, "admin@docmind.local")
    r = c.post("/admin/reindex", json={"document_id": str(d.id)}, headers=admin)
    assert r.status_code == 202 and len(r.json()["job_ids"]) == 1
    assert (
        c.post("/admin/reindex", json={"document_id": str(uuid.uuid4())}, headers=admin).status_code
        == 404
    )
    jobs_out = c.get("/admin/jobs", headers=admin).json()
    assert jobs_out["counts"].get("queued", 0) >= 1
    assert (
        c.post("/admin/reindex", json={}, headers=_login(c, "hr1@docmind.local")).status_code == 403
    )


def test_feedback(client: tuple[TestClient, Session, FakeRag]) -> None:
    c, db, _ = client
    h = _login(c, "eng1@docmind.local")
    conv = c.post("/chat", json={"query": "q", "stream": False}, headers=h).json()
    r = c.post("/chat/feedback", json={"conversation_id": conv["conversation_id"], "value": -1},
               headers=h)  # fmt: skip
    assert r.status_code == 200, r.text
    assert db.get(Message, conv["message_id"]).feedback == -1  # type: ignore[union-attr]
    assert TRACER.scores[-1] == ("user_feedback", -1, "trace-1")
    body = {"conversation_id": conv["conversation_id"], "value": 1}
    assert (
        c.post("/chat/feedback", json=body, headers=_login(c, "hr1@docmind.local")).status_code
        == 404
    )
    bad = {"conversation_id": conv["conversation_id"], "value": 5}
    assert c.post("/chat/feedback", json=bad, headers=h).status_code == 422
