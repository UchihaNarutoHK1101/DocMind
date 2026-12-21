"""D5: the UI's API client (login, SSE chat stream, feedback) against a mocked API."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import httpx
import pytest

from docmind.generation.schemas import AnswerResult, FinalEvent, TokenEvent

sys.path.insert(0, str(Path("ui").resolve()))
from api_client import (  # noqa: E402
    ApiClient,
    ApiError,
    ConversationStarted,
    dumps_event,
    parse_sse,
)

CONV = uuid.UUID("11111111-1111-1111-1111-111111111111")
RESULT = AnswerResult(query="q", answer="12 ngày [1].", answerable=True, confidence="high")


def handler(req: httpx.Request) -> httpx.Response:
    if req.url.path == "/auth/login":
        body = json.loads(req.content)
        if body["password"] != "pw":
            return httpx.Response(401, json={"detail": "wrong email or password"})
        return httpx.Response(
            200,
            json={
                "access_token": "tok",
                "token_type": "bearer",
                "user": {
                    "email": body["email"],
                    "is_admin": False,
                    "department_ids": [1],
                    "departments": ["HR"],
                },
            },
        )
    assert req.headers.get("Authorization") == "Bearer tok"
    if req.url.path == "/documents":
        return httpx.Response(200, json=[{"title": "Sổ tay", "department": "HR"}])
    if req.url.path == "/chat":
        body = json.loads(req.content)
        assert body["stream"] is True and body["conversation_id"] is None
        sse = (
            ": keep-alive\n\n"
            + dumps_event(TokenEvent(text="12 "))
            + dumps_event(TokenEvent(text="ngày"))
            + dumps_event(FinalEvent(result=RESULT))
        )
        return httpx.Response(
            200,
            text=sse,
            headers={"X-Conversation-Id": str(CONV), "Content-Type": "text/event-stream"},
        )
    if req.url.path == "/chat/feedback":
        body = json.loads(req.content)
        assert body == {"conversation_id": str(CONV), "value": -1}
        return httpx.Response(204)
    return httpx.Response(404, json={"detail": "nope"})


def api() -> ApiClient:
    return ApiClient(
        "http://api:8000/", client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_login_documents_chat_feedback() -> None:
    c = api()
    with pytest.raises(ApiError) as err:
        c.login("hr1@docmind.local", "bad")
    assert err.value.status == 401 and "wrong" in err.value.detail
    info = c.login("hr1@docmind.local", "pw")
    assert (info.token, info.departments, info.is_admin) == ("tok", ["HR"], False)
    assert c.documents()[0]["title"] == "Sổ tay"
    items = list(c.chat_stream("Bao nhiêu ngày phép?", None))
    assert items[0] == ConversationStarted(CONV)
    assert [i.text for i in items if isinstance(i, TokenEvent)] == ["12 ", "ngày"]
    final = items[-1]
    assert isinstance(final, FinalEvent) and final.result.answer == "12 ngày [1]."
    c.feedback(CONV, -1)
    with pytest.raises(ValueError):
        c.feedback(CONV, 0)


def test_errors_and_sse_parsing() -> None:
    c = ApiClient(
        "http://api:8000",
        token="tok",
        client=httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(500, text="boom"))
        ),
    )
    with pytest.raises(ApiError) as err:
        list(c.chat_stream("q", CONV))
    assert err.value.status == 500
    events = list(
        parse_sse(
            iter(
                [
                    'data: {"type": "token",',
                    'data:  "text": "a"}',
                    "",
                    'data: {"type":"token","text":"b"}',
                ]
            )
        )
    )
    assert [e.text for e in events if isinstance(e, TokenEvent)] == ["a", "b"]
