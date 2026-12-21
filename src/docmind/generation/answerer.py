"""Build the prompt from numbered contexts and parse the ``Answer`` (task C3). Owner: group C.

Prompts live in ``generation/prompts/*.md`` and are versioned (``<!-- prompt vN -->``).
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from docmind.generation.llm import LLM
from docmind.generation.schemas import Answer, Citation, Usage
from docmind.types import ScoredChunk


class Answerer:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def answer(self, query: str, contexts: Sequence[ScoredChunk]) -> tuple[Answer, Usage]:
        """Ask the LLM for a JSON ``Answer`` over contexts numbered [1]..[n]."""
        raise NotImplementedError("C3")

    def stream(self, query: str, contexts: Sequence[ScoredChunk]) -> Iterator[str]:
        """Stream answer text deltas (the API wraps them as ``TokenEvent``)."""
        raise NotImplementedError("C3")


def resolve_citations(answer: Answer, contexts: Sequence[ScoredChunk]) -> list[Citation]:
    """Map ``answer.citations`` (1-based) to ``Citation`` objects; drop out-of-range ones."""
    raise NotImplementedError("C3")
