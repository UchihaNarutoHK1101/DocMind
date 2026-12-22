"""Prompt building, Answer parsing and citation resolution (C3)."""

import json
from collections.abc import Iterator
from typing import Any

from docmind.generation.answerer import (
    Answerer,
    answer_from_text,
    answer_json_schema,
    build_messages,
    format_contexts,
    load_prompt,
    markers_in,
    parse_answer,
    resolve_citations,
)
from docmind.generation.llm import ChatMessage, LLMResponse
from docmind.generation.schemas import Answer
from tests.unit.gen_fixtures import CONTEXTS


def test_prompt_is_versioned_and_complete() -> None:
    p = load_prompt("answer")
    assert p["_version"] == "v2" and {"system", "user"} <= p.keys()
    assert "{contexts}" in p["user"] and "{question}" in p["user"]
    assert {"system", "user"} <= load_prompt("answer_stream").keys()


def test_format_contexts_numbers_titles_and_pages() -> None:
    text = format_contexts(CONTEXTS)
    assert text.startswith("[1] Quy chế nhân sự › Chương 2 › Điều 5. Nghỉ phép (trang 3)")
    assert "\n\n[2] " in text and "12 ngày" in text


def test_build_messages() -> None:
    msgs = build_messages("Nghỉ phép bao nhiêu ngày?", CONTEXTS)
    assert [m.role for m in msgs] == ["system", "user"]
    assert "CÂU HỎI: Nghỉ phép bao nhiêu ngày?" in msgs[1].content
    assert "{" not in msgs[0].content.replace("{refusal_marker}", "")
    stream_sys = build_messages("q", CONTEXTS, prompt="answer_stream")[0].content
    assert "KHÔNG ĐỦ CĂN CỨ" in stream_sys


def test_schema_matches_answer() -> None:
    s = answer_json_schema()
    assert set(s["required"]) == {"answer", "citations", "answerable", "confidence"}
    assert "title" not in json.dumps(s)


def test_parse_answer_valid_and_merges_markers() -> None:
    raw = json.dumps(
        {"answer": "12 ngày [1], thêm [2] [7]", "citations": [1], "answerable": True,
         "confidence": "high"}
    )  # fmt: skip
    a = parse_answer(raw, n_contexts=2)
    assert a.citations == [1, 2] and a.answerable and a.confidence == "high"


def test_parse_answer_in_code_fence() -> None:
    body = '{"answer": "x [1]", "citations": [1], "answerable": true, "confidence": "low"}'
    raw = f"```json\n{body}\n```"
    assert parse_answer(raw, 1).citations == [1]


def test_parse_answer_garbage_is_unanswerable() -> None:
    a = parse_answer("tôi không biết", 2)
    assert not a.answerable and a.citations == []


def test_markers_and_text_answer() -> None:
    assert markers_in("a [2] b [1][2] c [x]") == [2, 1]
    a = answer_from_text("Được 12 ngày [1].", 2)
    assert a.answerable and a.citations == [1]
    assert not answer_from_text("KHÔNG ĐỦ CĂN CỨ: thiếu thông tin", 2).answerable
    assert not answer_from_text("Không có nguồn nào.", 2).answerable


def test_resolve_citations_drops_out_of_range() -> None:
    a = Answer(answer="x", citations=[2, 0, 5, 2], answerable=True, confidence="high")
    cits = resolve_citations(a, CONTEXTS)
    assert [c.n for c in cits] == [2]
    c = cits[0]
    assert (c.page_start, c.title, c.document_id) == (
        4,
        "Quy chế nhân sự",
        CONTEXTS[1].chunk.document_id,
    )
    assert c.snippet == CONTEXTS[1].chunk.text


class FakeLLM:
    model = "fake"

    def __init__(self, text: str) -> None:
        self.text = text
        self.schema: dict[str, Any] | None = None

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        self.schema = json_schema
        return LLMResponse(self.text, 100, 20, "fake")

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        yield from ["Được ", "12 ngày [1]."]


def test_answerer_end_to_end_with_fake_llm() -> None:
    llm = FakeLLM(
        '{"answer": "12 ngày [1]", "citations": [1], "answerable": true, "confidence": "high"}'
    )
    ans, usage = Answerer(llm).answer("q", CONTEXTS)
    assert ans.citations == [1] and llm.schema is not None
    assert (usage.prompt_tokens, usage.completion_tokens) == (100, 20)
    assert "".join(Answerer(llm).stream("q", CONTEXTS)) == "Được 12 ngày [1]."
