"""LLM answer schema."""

from typing import Literal

from pydantic import BaseModel


class Answer(BaseModel):
    answer: str  # with [1], [2] markers
    citations: list[int]  # indices of context chunks used
    answerable: bool  # False when evidence is insufficient
    confidence: Literal["high", "medium", "low"]
