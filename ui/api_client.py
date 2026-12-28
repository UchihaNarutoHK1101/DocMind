"""HTTP client for the Veriscroll API, used by the Streamlit UI (task D5).

Kept free of Streamlit so it can be unit-tested with ``httpx.MockTransport``.

Endpoints: ``POST /auth/login``, ``GET /documents``, ``POST /chat`` (SSE of ``AnswerEvent``,
conversation id in ``X-Conversation-Id``), ``POST /chat/feedback`` (thumbs on the latest
answer of a conversation).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import TypeAdapter

from docmind.generation.schemas import AnswerEvent, FinalEvent, TokenEvent

_EVENT = TypeAdapter(AnswerEvent)


class ApiError(RuntimeError):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class LoginInfo:
    token: str
    email: str
    departments: list[str]
    is_admin: bool


@dataclass(frozen=True)
class ConversationStarted:
    conversation_id: uuid.UUID


StreamItem = ConversationStarted | TokenEvent | FinalEvent


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:300] or resp.reason_phrase
    if isinstance(body, dict) and "detail" in body:
        return str(body["detail"])
    return str(body)[:300]


def parse_sse(lines: Iterator[str]) -> Iterator[AnswerEvent]:
    """``data: <json>`` lines (multi-line data joined), blank line ends an event."""
    buf: list[str] = []
    for raw in lines:
        line = raw.rstrip("\r")
        if not line:
            if buf:
                yield _EVENT.validate_json("\n".join(buf))
                buf = []
            continue
        if line.startswith(":"):
            continue  # comment / keep-alive
        if line.startswith("data:"):
            buf.append(line[5:].lstrip())
    if buf:
        yield _EVENT.validate_json("\n".join(buf))


class ApiClient:
    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        client: httpx.Client | None = None,
        timeout_s: float = 300.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.http = client or httpx.Client(timeout=httpx.Timeout(timeout_s, connect=10.0))

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _check(self, resp: httpx.Response) -> httpx.Response:
        if resp.status_code >= 400:
            raise ApiError(resp.status_code, _detail(resp))
        return resp

    def login(self, email: str, password: str) -> LoginInfo:
        resp = self._check(
            self.http.post(
                f"{self.base_url}/auth/login", json={"email": email, "password": password}
            )
        )
        data = resp.json()
        user = data.get("user") or {}
        self.token = data["access_token"]
        return LoginInfo(
            token=data["access_token"],
            email=user.get("email", email),
            departments=list(user.get("departments") or []),
            is_admin=bool(user.get("is_admin", False)),
        )

    def documents(self) -> list[dict[str, Any]]:
        resp = self._check(self.http.get(f"{self.base_url}/documents", headers=self._headers()))
        docs: list[dict[str, Any]] = resp.json()
        return docs

    def chat_stream(self, query: str, conversation_id: uuid.UUID | None) -> Iterator[StreamItem]:
        body = {
            "query": query,
            "conversation_id": str(conversation_id) if conversation_id else None,
            "stream": True,
        }
        with self.http.stream(
            "POST",
            f"{self.base_url}/chat",
            json=body,
            headers={**self._headers(), "Accept": "text/event-stream"},
        ) as resp:
            if resp.status_code >= 400:
                resp.read()
                raise ApiError(resp.status_code, _detail(resp))
            conv = resp.headers.get("X-Conversation-Id")
            if conv:
                yield ConversationStarted(uuid.UUID(conv))
            yield from parse_sse(resp.iter_lines())

    def feedback(self, conversation_id: uuid.UUID, value: int) -> None:
        if value not in (1, -1):
            raise ValueError("feedback must be +1 or -1")
        self._check(
            self.http.post(
                f"{self.base_url}/chat/feedback",
                json={"conversation_id": str(conversation_id), "value": value},
                headers=self._headers(),
            )
        )


def dumps_event(ev: AnswerEvent) -> str:
    """Server-side twin of ``parse_sse`` (used in tests)."""
    return f"data: {json.dumps(ev.model_dump(mode='json'), ensure_ascii=False)}\n\n"
