"""D4: cost from the pricing table, no-op without keys, Langfuse calls with a fake client."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any

import pytest
from pydantic import SecretStr

from docmind.config import ModelPrice, Settings
from docmind.observability.tracing import (
    LangfuseTracer,
    NoopTracer,
    build_tracer,
    compute_cost,
)


def test_compute_cost() -> None:
    pricing = {"claude-haiku": ModelPrice(input_per_mtok=1.0, output_per_mtok=5.0)}
    assert compute_cost(pricing, "claude-haiku", 1_000_000, 200_000) == pytest.approx(2.0)
    assert compute_cost(pricing, "qwen3.5:9b", 10_000, 10_000) == 0.0  # local, not priced
    assert compute_cost({}, "x", 0, 0) == 0.0


def test_noop_without_keys() -> None:
    tracer = build_tracer(Settings(langfuse_public_key=None, langfuse_secret_key=None))
    assert isinstance(tracer, NoopTracer)
    with tracer.trace("chat", input="q") as t, tracer.span("retrieve") as s:
        s.update(output=[1])
        t.update(output="a")
    assert tracer.current_trace_id is None


class FakeObservation:
    def __init__(self, log: list[tuple[str, Any]], name: str) -> None:
        self.log = log
        self.name = name

    def update(self, **kw: Any) -> None:
        self.log.append(("update", (self.name, kw)))


class FakeLangfuse:
    def __init__(self) -> None:
        self.log: list[tuple[str, Any]] = []
        self.stack: list[str] = []

    @contextmanager
    def _cm(self, name: str) -> Any:
        self.stack.append(name)
        try:
            yield FakeObservation(self.log, name)
        finally:
            self.stack.pop()
            self.log.append(("end", name))

    def start_as_current_observation(self, **kw: Any) -> Any:
        self.log.append(("start", kw))
        return self._cm(kw["name"])

    def get_current_trace_id(self) -> str | None:
        return "trace-123" if self.stack else None

    def create_score(self, **kw: Any) -> None:
        self.log.append(("score", kw))

    def flush(self) -> None:
        self.log.append(("flush", None))


def test_langfuse_spans_types_and_metadata() -> None:
    lf = FakeLangfuse()
    tracer = LangfuseTracer(lf)
    with tracer.trace("chat", input="q", user_id=7):
        assert tracer.current_trace_id == "trace-123"
        with tracer.span("retrieve", input="q") as s:
            s.update(output=["c1"], n=3)
        with tracer.span("generate", model="qwen") as s:
            s.update(usage_details={"input": 10, "output": 2}, cost_details={"total": 0.0})
        with tracer.span("rerank", model="bge"):  # model is generation-only -> metadata
            pass
    starts = [kw for ev, kw in lf.log if ev == "start"]
    assert [(k["name"], k["as_type"]) for k in starts] == [
        ("chat", "span"),
        ("retrieve", "retriever"),
        ("generate", "generation"),
        ("rerank", "span"),
    ]
    assert starts[0]["metadata"] == {"user_id": 7}
    assert starts[2]["model"] == "qwen"
    assert starts[3]["metadata"] == {"model": "bge"} and "model" not in starts[3]
    updates = [kw for ev, kw in lf.log if ev == "update"]
    assert updates[0] == ("retrieve", {"output": ["c1"], "metadata": {"n": 3}})
    assert updates[1][1]["usage_details"] == {"input": 10, "output": 2}


def test_errors_mark_span_and_propagate() -> None:
    lf = FakeLangfuse()
    tracer = LangfuseTracer(lf)
    with pytest.raises(ValueError), tracer.trace("chat"):
        raise ValueError("boom")
    assert ("update", ("chat", {"level": "ERROR", "status_message": "ValueError: boom"})) in lf.log
    assert ("end", "chat") in lf.log


def test_score_and_flush() -> None:
    lf = FakeLangfuse()
    tracer = LangfuseTracer(lf)
    tracer.score("user_feedback", 1, trace_id="t1", comment="good")
    tracer.score("user_feedback", -1, trace_id=None)  # no trace: ignored
    tracer.flush()
    scores = [kw for ev, kw in lf.log if ev == "score"]
    assert scores == [
        {
            "name": "user_feedback",
            "value": 1,
            "trace_id": "t1",
            "data_type": "NUMERIC",
            "comment": "good",
        }
    ]


def test_build_tracer_with_keys() -> None:
    settings = Settings(
        langfuse_public_key=SecretStr("pk-lf-test"),
        langfuse_secret_key=SecretStr("sk-lf-test"),
        langfuse_host="http://localhost:1",
    )
    tracer = build_tracer(settings)
    assert isinstance(tracer, LangfuseTracer | NoopTracer)
