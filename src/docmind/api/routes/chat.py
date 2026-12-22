"""POST /chat (SSE streaming answer with citations), task D2.

``stream=true`` (default): ``text/event-stream`` of ``AnswerEvent`` JSON objects, one per
``data:`` line: ``TokenEvent``* then one ``FinalEvent``. The conversation id is in the
``X-Conversation-Id`` header. ``stream=false``: one JSON ``ChatResponse``.
Both store the user and assistant ``messages`` rows with latency, tokens, cost and trace id.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from docmind.api.deps import (
    PrincipalDep,
    SessionDep,
    get_rag,
    get_session_factory,
    get_tracer,
)
from docmind.db.models import AuditLog, Conversation, Message, MessageRole
from docmind.generation.schemas import AnswerResult, FinalEvent
from docmind.observability.tracing import Tracer
from docmind.rag import RagService
from docmind.types import Principal

router = APIRouter(tags=["chat"])
log = logging.getLogger(__name__)

RagDep = Annotated[RagService, Depends(get_rag)]
FactoryDep = Annotated[Callable[[], Session], Depends(get_session_factory)]
TracerDep = Annotated[Tracer, Depends(get_tracer)]


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None
    stream: bool = True


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: int
    result: AnswerResult


def _start(session: Session, principal: Principal, body: ChatRequest) -> uuid.UUID:
    """Get or create the conversation and store the user message; returns the conversation id."""
    if body.conversation_id is not None:
        conv = session.get(Conversation, body.conversation_id)
        if conv is None or conv.user_id != principal.user_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "conversation not found")
    else:
        conv = Conversation(user_id=principal.user_id, title=body.query.strip()[:80])
        session.add(conv)
        session.flush()
    session.add(Message(conversation_id=conv.id, role=MessageRole.USER, content=body.query))
    session.commit()
    return conv.id


def _store_answer(
    session: Session, principal: Principal, conversation_id: uuid.UUID, r: AnswerResult
) -> int:
    citations: list[Any] = [c.model_dump(mode="json") for c in r.citations]
    msg = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content=r.answer,
        citations_json=citations,
        answerable=r.answerable,
        config_name=r.config_name or None,
        trace_id=r.trace_id,
        latency_ms=r.latency_ms,
        prompt_tokens=r.usage.prompt_tokens,
        completion_tokens=r.usage.completion_tokens,
        cost_usd=Decimal(str(round(r.usage.cost_usd, 6))),
    )
    session.add(msg)
    session.add(
        AuditLog(
            user_id=principal.user_id,
            action="chat",
            target=r.query[:500],
            details={
                "conversation_id": str(conversation_id),
                "answerable": r.answerable,
                "refusal_reason": r.refusal_reason,
                "documents": sorted({str(c.document_id) for c in r.citations}),
                # every chunk the LLM saw, cited or not: lets an audit replay what it was shown
                "context_chunks": [str(c.chunk.chunk_id) for c in r.contexts],
            },
        )
    )
    session.commit()
    return msg.id


@router.post("/chat", response_model=None)
def chat(
    body: ChatRequest,
    principal: PrincipalDep,
    session: SessionDep,
    rag: RagDep,
    session_factory: FactoryDep,
) -> ChatResponse | StreamingResponse:
    conv_id = _start(session, principal, body)

    if not body.stream:
        result = rag.ask(body.query, principal)
        msg_id = _store_answer(session, principal, conv_id, result)
        return ChatResponse(conversation_id=conv_id, message_id=msg_id, result=result)

    def events() -> Iterator[str]:
        for ev in rag.ask_stream(body.query, principal):
            if isinstance(ev, FinalEvent):
                # The request session may already be closed while streaming; use a fresh one.
                with session_factory() as s:
                    _store_answer(s, principal, conv_id, ev.result)
            yield f"data: {ev.model_dump_json()}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "X-Conversation-Id": str(conv_id),
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


class FeedbackRequest(BaseModel):
    conversation_id: uuid.UUID
    value: Literal[1, -1]


class FeedbackResponse(BaseModel):
    message_id: int
    feedback: int


@router.post("/chat/feedback")
def feedback(
    body: FeedbackRequest, principal: PrincipalDep, session: SessionDep, tracer: TracerDep
) -> FeedbackResponse:
    """Thumbs up / down on the latest assistant message of one of the caller's conversations."""
    conv = session.get(Conversation, body.conversation_id)
    if conv is None or conv.user_id != principal.user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "conversation not found")
    msg = (
        session.query(Message)
        .filter(Message.conversation_id == conv.id, Message.role == MessageRole.ASSISTANT)
        .order_by(Message.id.desc())
        .first()
    )
    if msg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no answer to rate")
    msg.feedback = body.value
    session.add(
        AuditLog(user_id=principal.user_id, action="feedback", target=str(msg.id),
                 details={"value": body.value})
    )  # fmt: skip
    session.commit()
    score = getattr(tracer, "score", None)
    if callable(score) and msg.trace_id:
        try:
            score("user_feedback", body.value, trace_id=msg.trace_id)
        except Exception:  # tracing must never break the request
            log.exception("failed to send feedback score")
    return FeedbackResponse(message_id=msg.id, feedback=body.value)
