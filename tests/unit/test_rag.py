"""RagService wiring (C1-C4) with fake retriever, reranker and LLM."""

from collections.abc import Iterator, Sequence
from typing import Any

from docmind.config import Settings, load_config
from docmind.generation.llm import ChatMessage, LLMResponse
from docmind.generation.schemas import FinalEvent, TokenEvent
from docmind.rag import RagService
from docmind.retrieval.reranker import NoopReranker
from docmind.types import Principal, ScoredChunk
from tests.unit.gen_fixtures import CONTEXTS, scored

P = Principal(user_id=1, email="u@x", department_ids=frozenset({1}))
GOOD = '{"answer": "12 ngày [1]", "citations": [1], "answerable": true, "confidence": "high"}'


class FakeRetriever:
    def __init__(self, out: list[ScoredChunk]) -> None:
        self.out = out
        self.principals: list[Principal] = []

    def retrieve(self, query: str, principal: Principal) -> list[ScoredChunk]:
        self.principals.append(principal)
        return self.out


class FakeLLM:
    model = "qwen3.5:9b"

    def __init__(
        self, text: str = GOOD, stream_parts: Sequence[str] = ("12 ngày ", "[1].")
    ) -> None:
        self.text = text
        self.parts = list(stream_parts)
        self.calls = 0

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(self.text, 1000, 100, self.model)

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        self.calls += 1
        yield from self.parts


def _svc(contexts: list[ScoredChunk], llm: FakeLLM) -> RagService:
    cfg = load_config("configs/hybrid_rerank.yaml")
    return RagService(
        cfg, Settings(_env_file=None), retriever=FakeRetriever(contexts),  # type: ignore[call-arg, arg-type]
        reranker=NoopReranker(), llm=llm,
    )  # fmt: skip


def test_ask_answers_with_citations() -> None:
    llm = FakeLLM()
    r = _svc(CONTEXTS, llm).ask("Nghỉ phép bao nhiêu ngày?", P)
    assert r.answerable and r.refusal_reason is None
    assert [c.n for c in r.citations] == [1] and r.citations[0].page_start == 3
    assert r.usage.prompt_tokens == 1000 and r.config_name == "hybrid_rerank"
    assert {"retrieve", "rerank", "generate"} <= r.timings_ms.keys()
    assert len(r.contexts) == 2


def test_ask_refuses_before_llm_on_low_score() -> None:
    llm = FakeLLM()
    r = _svc([scored("x", 0.01)], llm).ask("q", P)
    assert not r.answerable and r.refusal_reason == "low_retrieval_score"
    assert llm.calls == 0 and r.answer


def test_ask_refuses_without_context() -> None:
    r = _svc([], FakeLLM()).ask("q", P)
    assert r.refusal_reason == "no_context"


def test_ask_refuses_when_model_says_not_answerable() -> None:
    llm = FakeLLM(
        '{"answer": "không rõ", "citations": [], "answerable": false, "confidence": "low"}'
    )
    r = _svc(CONTEXTS, llm).ask("q", P)
    assert r.refusal_reason == "not_answerable" and r.citations == []


def test_ask_refuses_when_citations_out_of_range() -> None:
    llm = FakeLLM('{"answer": "x [9]", "citations": [9], "answerable": true, "confidence": "high"}')
    assert _svc(CONTEXTS, llm).ask("q", P).refusal_reason == "not_answerable"


def test_ask_stream_tokens_then_one_final() -> None:
    events = list(_svc(CONTEXTS, FakeLLM()).ask_stream("q", P))
    assert all(isinstance(e, TokenEvent) for e in events[:-1]) and len(events) == 3
    final = events[-1]
    assert isinstance(final, FinalEvent) and final.result.answerable
    assert [c.n for c in final.result.citations] == [1]


def test_ask_stream_refusal_has_only_final() -> None:
    events = list(_svc([scored("x", 0.01)], FakeLLM()).ask_stream("q", P))
    assert len(events) == 1 and isinstance(events[0], FinalEvent)
    assert events[0].result.refusal_reason == "low_retrieval_score"


def test_search_top_k_overrides_config() -> None:
    many = [scored(f"chunk {i}") for i in range(12)]
    svc = _svc(many, FakeLLM())
    assert len(svc.search("q", P)) == svc.config.retrieval.top_k
    assert len(svc.search("q", P, top_k=10)) == 10
