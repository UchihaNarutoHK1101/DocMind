"""Refusal guard (task C4). Owner: group C.

Refuse before calling the LLM when retrieval is too weak, and after it when the model sets
``answerable=False``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docmind.config import GuardConfig
from docmind.generation.schemas import Answer, RefusalReason
from docmind.types import ScoredChunk


@dataclass(frozen=True)
class GuardDecision:
    refuse: bool
    reason: RefusalReason | None = None


def check_retrieval(contexts: Sequence[ScoredChunk], cfg: GuardConfig) -> GuardDecision:
    """Before generation: no context, or best score under the configured threshold."""
    raise NotImplementedError("C4")


def check_answer(answer: Answer) -> GuardDecision:
    """After generation: ``answerable=False`` or no valid citations."""
    raise NotImplementedError("C4")
