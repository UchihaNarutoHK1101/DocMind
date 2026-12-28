"""D5: drive the Streamlit app end to end against a fake API server (skipped without streamlit)."""

from __future__ import annotations

import json
import socket
import threading
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from docmind.generation.schemas import AnswerResult, Citation, FinalEvent, TokenEvent

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

CONV = uuid.uuid4()
FEEDBACK: list[dict[str, object]] = []


def _result(query: str) -> AnswerResult:
    if "ESOP" in query:
        return AnswerResult(
            query=query,
            answer="Mình không tìm thấy thông tin này.",
            answerable=False,
            confidence="low",
            refusal_reason="low_retrieval_score",
            latency_ms=300,
        )
    cite = Citation(
        n=1,
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        title="Chính sách nghỉ phép năm 2026",
        page_start=1,
        page_end=1,
        heading_path=("2. Số ngày phép năm",),
        snippet="Mỗi nhân viên chính thức được hưởng 12 ngày phép năm.",
    )
    return AnswerResult(
        query=query,
        answer="Bạn có 12 ngày phép năm [1][1].",
        answerable=True,
        confidence="high",
        citations=[cite],
        latency_ms=1200,
        config_name="hybrid_rerank",
    )


class FakeApi(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def _json(self, code: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        self._json(200, [{"title": "Chính sách nghỉ phép năm 2026", "department": "HR"}])

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/auth/login":
            if body["password"] != "pw":
                self._json(401, {"detail": "wrong email or password"})
                return
            self._json(
                200,
                {
                    "access_token": "tok",
                    "user": {"email": body["email"], "departments": ["HR"], "is_admin": False},
                },
            )
        elif self.path == "/chat":
            result = _result(body["query"])
            events = [TokenEvent(text=w + " ") for w in result.answer.split()]
            payload = "".join(
                f"data: {e.model_dump_json()}\n\n" for e in [*events, FinalEvent(result=result)]
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("X-Conversation-Id", str(CONV))
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        elif self.path == "/chat/feedback":
            FEEDBACK.append(body)
            self.send_response(204)
            self.end_headers()


@pytest.fixture
def api_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = ThreadingHTTPServer(("127.0.0.1", port), FakeApi)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("API_BASE_URL", url)
    yield url
    server.shutdown()


def test_login_chat_citation_refusal(api_url: str) -> None:
    at = AppTest.from_file(str(Path("ui/app.py").resolve()), default_timeout=30)
    at.run()
    assert at.title[0].value.startswith("📄 Veriscroll")
    at.text_input[1].input("bad")
    at.button[0].click().run()
    assert "Sai email" in at.error[0].value

    at.text_input[1].input("pw")
    at.button[0].click().run()
    assert at.title[0].value == "Hỏi tài liệu nội bộ"
    assert any("Phòng ban: HR" in c.value for c in at.caption)

    at.chat_input[0].set_value("Bao nhiêu ngày phép?").run()
    md = " ".join(m.value for m in at.markdown)
    assert "**[1][1]**" in md and "****" not in md and "12 ngày phép năm" in md
    assert any("Chính sách nghỉ phép năm 2026 · trang 1" in e.label for e in at.expander)
    assert any("độ tin cậy cao" in c.value for c in at.caption)

    at.chat_input[0].set_value("Có ESOP không?").run()
    assert any("không tìm thấy" in w.value.lower() for w in at.warning)
