"""Tracing and cost (task D4). Owner: group D.

``Tracer`` wraps Langfuse; ``NoopTracer`` is used when LANGFUSE_* keys are unset, so nothing
else needs to check whether tracing is on.

Usage in ``RagService`` (one trace per question, one span per step)::

    with tracer.trace("chat", input=query, user_id=principal.user_id):
        with tracer.span("retrieve", input=query) as s:
            hits = retriever.retrieve(query, principal)
            s.update(output=[str(h.chunk.chunk_id) for h in hits], metadata={"n": len(hits)})
        with tracer.span("rerank") as s: ...
        with tracer.span("generate", model=cfg.llm.model) as s:
            ...
            s.update(output=answer, usage_details={"input": p, "output": c},
                     cost_details={"total": compute_cost(cfg.pricing, model, p, c)})
        result.trace_id = tracer.current_trace_id

Span names map to Langfuse observation types: ``retrieve`` -> retriever, ``generate`` ->
generation (shows model, tokens and cost), anything else -> span. Keyword fields that Langfuse
does not know go into ``metadata``. Tracing never breaks a request: Langfuse errors are logged
and swallowed.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from typing import Any, Protocol

from docmind.config import ModelPrice, Settings

log = logging.getLogger(__name__)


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

    def score(
        self, name: str, value: float, trace_id: str | None = None, comment: str | None = None
    ) -> None:
        return None

    def flush(self) -> None:
        return None


def compute_cost(
    pricing: dict[str, ModelPrice], model: str, prompt_tokens: int, completion_tokens: int
) -> float:
    """USD for one call from the config's pricing table; unknown models cost 0."""
    price = pricing.get(model)
    if price is None:
        return 0.0
    return (
        price.input_per_mtok * max(prompt_tokens, 0)
        + price.output_per_mtok * max(completion_tokens, 0)
    ) / 1_000_000


# --------------------------------------------------------------------------- Langfuse

# Arguments of Langfuse.start_as_current_observation / LangfuseSpan.update.
_LANGFUSE_FIELDS = frozenset(
    {
        "input",
        "output",
        "metadata",
        "version",
        "level",
        "status_message",
        "model",
        "model_parameters",
        "usage_details",
        "cost_details",
        "completion_start_time",
    }
)
_GENERATION_ONLY = frozenset(
    {"model", "model_parameters", "usage_details", "cost_details", "completion_start_time"}
)
_OBSERVATION_TYPE = {"retrieve": "retriever", "generate": "generation"}


def _split(fields: dict[str, Any], generation: bool) -> dict[str, Any]:
    """Known Langfuse kwargs pass through; the rest is merged into ``metadata``."""
    allowed = _LANGFUSE_FIELDS if generation else _LANGFUSE_FIELDS - _GENERATION_ONLY
    out = {k: v for k, v in fields.items() if k in allowed}
    extra = {k: v for k, v in fields.items() if k not in allowed}
    if extra:
        meta = dict(out.get("metadata") or {})
        meta.update(extra)
        out["metadata"] = meta
    return out


class _LangfuseSpan:
    def __init__(self, inner: Any, generation: bool) -> None:
        self._inner = inner
        self._generation = generation

    def update(self, **fields: Any) -> None:
        try:
            self._inner.update(**_split(fields, self._generation))
        except Exception:  # pragma: no cover - never fail a request because of tracing
            log.exception("langfuse span update failed")


class LangfuseTracer:
    def __init__(self, client: Any) -> None:
        self.client = client

    @contextmanager
    def _observe(self, name: str, as_type: str, fields: dict[str, Any]) -> Iterator[Span]:
        generation = as_type == "generation"
        try:
            cm = self.client.start_as_current_observation(
                name=name, as_type=as_type, **_split(fields, generation)
            )
            inner = cm.__enter__()
        except Exception:
            log.exception("langfuse: could not start %s", name)
            yield _NoopSpan()
            return
        try:
            yield _LangfuseSpan(inner, generation)
        except BaseException as exc:
            with suppress(Exception):
                inner.update(level="ERROR", status_message=f"{type(exc).__name__}: {exc}")
            cm.__exit__(type(exc), exc, exc.__traceback__)
            raise
        else:
            cm.__exit__(None, None, None)

    def trace(self, name: str, **fields: Any) -> AbstractContextManager[Span]:
        return self._observe(name, "span", fields)

    def span(self, name: str, **fields: Any) -> AbstractContextManager[Span]:
        return self._observe(name, _OBSERVATION_TYPE.get(name, "span"), fields)

    @property
    def current_trace_id(self) -> str | None:
        try:
            tid = self.client.get_current_trace_id()
        except Exception:  # pragma: no cover
            return None
        return str(tid) if tid else None

    def score(
        self, name: str, value: float, trace_id: str | None = None, comment: str | None = None
    ) -> None:
        """Attach a score (e.g. user feedback +1 / -1) to a trace."""
        if not trace_id:
            return
        try:
            self.client.create_score(
                name=name, value=value, trace_id=trace_id, data_type="NUMERIC", comment=comment
            )
        except Exception:  # pragma: no cover
            log.exception("langfuse score failed")

    def flush(self) -> None:
        try:
            self.client.flush()
        except Exception:  # pragma: no cover
            log.exception("langfuse flush failed")


def build_tracer(settings: Settings | None = None) -> Tracer:
    """Langfuse tracer if keys are set, else ``NoopTracer``."""
    if settings is None:
        from docmind.config import get_settings

        settings = get_settings()
    if not settings.tracing_enabled:
        return NoopTracer()
    assert settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None
    try:
        from langfuse import Langfuse

        client = Langfuse(
            public_key=settings.langfuse_public_key.get_secret_value(),
            secret_key=settings.langfuse_secret_key.get_secret_value(),
            host=settings.langfuse_host,
        )
    except Exception:
        log.exception("langfuse unavailable, tracing disabled")
        return NoopTracer()
    return LangfuseTracer(client)
