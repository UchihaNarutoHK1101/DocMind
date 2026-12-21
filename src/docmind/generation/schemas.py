"""Answer schemas (frozen interface).

* ``Answer``: exactly what the LLM must return (JSON), per PLAN.md.
* ``Citation``: a resolved ``[n]`` marker, pointing at a document and page range.
* ``AnswerResult``: what the RAG service returns to the API / CLI / eval.
* ``AnswerEvent``: items of the streaming variant (SSE in the API).
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from docmind.types import ScoredChunk


class Answer(BaseModel):
    """Structured LLM output."""

    answer: str  # with [1], [2] markers referring to the numbered context chunks
    citations: list[int]  # 1-based indices of context chunks actually used
    answerable: bool  # False when the context is not enough evidence
    confidence: Literal["high", "medium", "low"]


class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    n: int = Field(ge=1)  # the [n] marker
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    page_start: int
    page_end: int
    heading_path: tuple[str, ...] = ()
    snippet: str  # chunk text (or an excerpt) shown when the user clicks the citation


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            cost_usd=self.cost_usd + other.cost_usd,
        )


RefusalReason = Literal["low_retrieval_score", "not_answerable", "no_context"]


class AnswerResult(BaseModel):
    query: str
    answer: str  # final text shown to the user (refusal text when refused)
    answerable: bool
    confidence: Literal["high", "medium", "low"]
    citations: list[Citation] = []
    refusal_reason: RefusalReason | None = None
    contexts: list[ScoredChunk] = []  # chunks given to the LLM, in [n] order (for eval / UI)
    usage: Usage = Usage()
    latency_ms: int = 0
    timings_ms: dict[str, int] = {}  # "retrieve", "rerank", "generate"
    config_name: str = ""
    trace_id: str | None = None


class TokenEvent(BaseModel):
    type: Literal["token"] = "token"
    text: str


class FinalEvent(BaseModel):
    type: Literal["final"] = "final"
    result: AnswerResult


AnswerEvent = TokenEvent | FinalEvent
