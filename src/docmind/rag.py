"""End-to-end question answering: retrieve -> rerank -> guard -> generate. Owner: group C.

This is the single entry point used by the API (group D), the CLI and eval (group E).
Each step is traced as a span (group D adds tracing through ``observability.tracing``).
"""

from __future__ import annotations

from collections.abc import Iterator

from docmind.config import AppConfig, Settings
from docmind.generation.schemas import AnswerEvent, AnswerResult
from docmind.observability.tracing import Tracer
from docmind.types import Principal, ScoredChunk


class RagService:
    def __init__(self, config: AppConfig, settings: Settings, tracer: Tracer | None = None) -> None:
        """Build embedder, sparse encoder, store, reranker and LLM from the config."""
        self.config = config
        self.settings = settings
        self.tracer = tracer
        raise NotImplementedError("C1-C4")

    def search(self, query: str, principal: Principal) -> list[ScoredChunk]:
        """Retrieval + rerank only (CLI ``docmind search``, retrieval metrics in eval)."""
        raise NotImplementedError("C1-C2")

    def ask(self, query: str, principal: Principal) -> AnswerResult:
        raise NotImplementedError("C3-C4")

    def ask_stream(self, query: str, principal: Principal) -> Iterator[AnswerEvent]:
        """TokenEvent* then exactly one FinalEvent."""
        raise NotImplementedError("C3-C4")
