"""Refusal guard (task C4). Owner: group C.

Refuse before calling the LLM when retrieval is too weak, and after it when the model sets
``answerable=False``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from docmind.config import GuardConfig
from docmind.generation.schemas import Answer, RefusalReason
from docmind.types import ScoredChunk

_REFUSE_PROMPT = Path(__file__).parent / "prompts" / "refuse.md"


@dataclass(frozen=True)
class GuardDecision:
    refuse: bool
    reason: RefusalReason | None = None


OK = GuardDecision(refuse=False)


def check_retrieval(contexts: Sequence[ScoredChunk], cfg: GuardConfig) -> GuardDecision:
    """Before generation: no context, or best score under the configured threshold.

    The threshold is picked by the stage of the scores: ``min_rerank_score`` for reranked
    contexts, ``min_dense_score`` for dense-only ones. Fused (RRF) and BM25 scores are rank
    based, not comparable to a threshold, so they never trigger a refusal here.
    """
    if not contexts:
        return GuardDecision(True, "no_context")
    best = max(contexts, key=lambda c: c.score)
    threshold = {"rerank": cfg.min_rerank_score, "dense": cfg.min_dense_score}.get(best.stage)
    if threshold is not None and best.score < threshold:
        return GuardDecision(True, "low_retrieval_score")
    return OK


def check_answer(answer: Answer) -> GuardDecision:
    """After generation: ``answerable=False`` or no valid citations."""
    if not answer.answerable or not answer.answer.strip():
        return GuardDecision(True, "not_answerable")
    if not any(n >= 1 for n in answer.citations):
        return GuardDecision(True, "not_answerable")
    return OK


@cache
def _refusals() -> dict[str, str]:
    text = _REFUSE_PROMPT.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for part in text.split("\n## ")[1:]:
        head, _, body = part.partition("\n")
        out[head.strip()] = body.strip()
    return out


def refusal_message(reason: RefusalReason) -> str:
    """User-facing refusal text from ``prompts/refuse.md``."""
    return _refusals()[reason]
