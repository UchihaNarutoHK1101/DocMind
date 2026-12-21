"""Tracing and cost (task D4). Owner: group D.

``Tracer`` wraps Langfuse; ``NoopTracer`` is used when LANGFUSE_* keys are unset, so nothing
else needs to check whether tracing is on.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Any, Protocol

from docmind.config import ModelPrice


class Span(Protocol):
    def update(self, **fields: Any) -> None:
        """Attach output / metadata / usage to the span."""
        ...


class Tracer(Protocol):
    def trace(self, name: str, **fields: Any) -> AbstractContextManager[Span]:
        """Root span for one request; its id becomes ``messages.trace_id``."""
        ...

    def span(self, name: str, **fields: Any) -> AbstractContextManager[Span]:
        """Child span: "retrieve", "rerank", "generate"."""
        ...

    @property
    def current_trace_id(self) -> str | None: ...


class _NoopSpan:
    def update(self, **fields: Any) -> None:
        return None


class NoopTracer:
    @contextmanager
    def trace(self, name: str, **fields: Any) -> Iterator[Span]:
        yield _NoopSpan()

    @contextmanager
    def span(self, name: str, **fields: Any) -> Iterator[Span]:
        yield _NoopSpan()

    @property
    def current_trace_id(self) -> str | None:
        return None


def compute_cost(
    pricing: dict[str, ModelPrice], model: str, prompt_tokens: int, completion_tokens: int
) -> float:
    """USD for one call from the config's pricing table; unknown models cost 0."""
    raise NotImplementedError("D4")


def build_tracer() -> Tracer:
    """Langfuse tracer if keys are set, else ``NoopTracer``."""
    raise NotImplementedError("D4")
