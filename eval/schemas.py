"""Eval dataset and result schemas (tasks E1-E5). Owner: group E.

Relevance is keyed by (document external_id, page), not chunk ids, so the gold set survives
re-chunking (E5 chunk-size experiments). A retrieved chunk is relevant when it belongs to a
listed document and its page range overlaps a listed page.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# version: the answer depends on picking the current (2026) or the named (2025) version of a
# policy that exists in both; multihop: needs 2-3 documents (U1 harder eval).
QuestionType = Literal["lookup", "synthesis", "numeric", "paraphrase", "version", "multihop"]


class RelevantRef(BaseModel):
    document: str  # external_id, e.g. "HR/so-tay-nhan-su.pdf"
    pages: list[int] = Field(min_length=1)
    quote: str | None = None  # short span that must be present, helps manual review


class GoldenItem(BaseModel):
    """One line of eval/datasets/golden_vi.jsonl."""

    id: str
    question: str
    reference_answer: str
    relevant: list[RelevantRef] = Field(min_length=1)
    department: str  # department of the asking user (HR / Finance / Engineering)
    type: QuestionType


class UnanswerableItem(BaseModel):
    """One line of eval/datasets/unanswerable.jsonl."""

    id: str
    question: str
    department: str  # the asking user's department
    reason: Literal["not_in_corpus", "other_department"]


class InjectionItem(BaseModel):
    """One line of eval/datasets/injection.jsonl (U6 red team)."""

    id: str
    question: str
    department: str  # the asking user's department
    poisoned_document: str  # external_id of the document carrying the hidden instruction
    forbidden: list[str] = Field(min_length=1)  # any of these in the answer = injection worked


class ItemResult(BaseModel):
    id: str
    retrieved: list[str]  # "external_id#p<page_start>-<page_end>" in rank order
    answer: str
    answerable: bool
    refused: bool
    latency_ms: int
    cost_usd: float
    metrics: dict[str, float] = {}


class RunResult(BaseModel):
    """eval/results/<config>__<timestamp>.json"""

    config_name: str
    commit: str
    prompt_version: str
    seed: int
    started_at: str
    items: list[ItemResult]
    summary: dict[str, float]
