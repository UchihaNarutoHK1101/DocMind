"""End-to-end question answering: retrieve -> rerank -> guard -> generate. Owner: group C.

This is the single entry point used by the API (group D), the CLI and eval (group E).
Each step is traced as a span (group D adds tracing through ``observability.tracing``).
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager

from docmind.config import AppConfig, Settings
from docmind.generation.answerer import Answerer, answer_from_text, resolve_citations
from docmind.generation.guard import (
    GuardDecision,
    check_answer,
    check_retrieval,
    refusal_message,
)
from docmind.generation.llm import LLM, build_llm
from docmind.generation.schemas import (
    Answer,
    AnswerEvent,
    AnswerResult,
    FinalEvent,
    TokenEvent,
    Usage,
)
from docmind.observability.tracing import Tracer, build_tracer, compute_cost
from docmind.retrieval.hybrid import Retriever
from docmind.retrieval.reranker import Reranker, build_reranker
from docmind.retrieval.versions import latest_only, prefer_current
from docmind.types import Principal, ScoredChunk


def _cost(config: AppConfig, model: str, usage: Usage) -> float:
    return compute_cost(config.pricing, model, usage.prompt_tokens, usage.completion_tokens)


class _Clock:
    def __init__(self) -> None:
        self.start = time.perf_counter()
        self.timings: dict[str, int] = {}

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        t = time.perf_counter()
        try:
            yield
        finally:
            self.timings[name] = int((time.perf_counter() - t) * 1000)

    @property
    def total_ms(self) -> int:
        return int((time.perf_counter() - self.start) * 1000)


class RagService:
    def __init__(
        self,
        config: AppConfig,
        settings: Settings,
        tracer: Tracer | None = None,
        *,
        retriever: Retriever | None = None,
        reranker: Reranker | None = None,
        llm: LLM | None = None,
    ) -> None:
        """Build embedder, sparse encoder, store, reranker and LLM from the config.

        ``retriever``, ``reranker`` and ``llm`` can be injected (tests, eval).
        """
        self.config = config
        self.settings = settings
        self.tracer: Tracer = tracer or build_tracer(settings)
        self.retriever = retriever or self._build_retriever()
        self.reranker = reranker or build_reranker(config.reranker, settings)
        self.llm = llm or build_llm(config.llm, settings)
        self.answerer = Answerer(self.llm)

    def _build_retriever(self) -> Retriever:
        from qdrant_client import QdrantClient

        from docmind.retrieval.embedder import build_embedder, build_sparse_encoder
        from docmind.retrieval.vector_store import QdrantVectorStore

        cfg, s = self.config, self.settings
        client = QdrantClient(
            url=s.qdrant_url,
            api_key=s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None,
        )
        sparse = build_sparse_encoder(cfg.sparse, s) if cfg.sparse else None
        store = QdrantVectorStore(client, cfg.collection_name, rrf_k=cfg.retrieval.rrf_k)
        return Retriever(cfg.retrieval, build_embedder(cfg.embedder, s), sparse, store)

    # ------------------------------------------------------------------ retrieval

    def _search(
        self, query: str, principal: Principal, clock: _Clock, top_k: int | None = None
    ) -> list[ScoredChunk]:
        top_k = top_k or self.config.retrieval.top_k
        with clock.step("retrieve"), self.tracer.span("retrieve", input=query) as sp:
            candidates = self.retriever.retrieve(query, principal)
            sp.update(output={"n": len(candidates)})
        with clock.step("rerank"), self.tracer.span("rerank") as sp:
            contexts = self.reranker.rerank(query, candidates, top_k)
            if self.config.retrieval.prefer_latest:
                if self.config.retrieval.drop_older:
                    contexts = latest_only(query, contexts)
                else:
                    contexts = prefer_current(query, contexts)
            sp.update(output={"scores": [round(c.score, 4) for c in contexts]})
        return contexts

    def search(
        self, query: str, principal: Principal, top_k: int | None = None
    ) -> list[ScoredChunk]:
        """Retrieval + rerank only (CLI ``docmind search``, retrieval metrics in eval).

        ``top_k`` overrides ``retrieval.top_k``; eval asks for 10 so recall@10 means something.
        """
        return self._search(query, principal, _Clock(), top_k)

    # ------------------------------------------------------------------ answering

    def _refused(
        self,
        query: str,
        decision: GuardDecision,
        contexts: list[ScoredChunk],
        usage: Usage,
        clock: _Clock,
    ) -> AnswerResult:
        assert decision.reason is not None
        return AnswerResult(
            query=query,
            answer=refusal_message(decision.reason),
            answerable=False,
            confidence="low",
            refusal_reason=decision.reason,
            contexts=contexts,
            usage=usage,
            latency_ms=clock.total_ms,
            timings_ms=clock.timings,
            config_name=self.config.name,
            trace_id=self.tracer.current_trace_id,
        )

    def _finish(
        self,
        query: str,
        answer: Answer,
        contexts: list[ScoredChunk],
        usage: Usage,
        clock: _Clock,
    ) -> AnswerResult:
        decision = check_answer(answer)
        citations = resolve_citations(answer, contexts)
        if not decision.refuse and not citations:
            decision = GuardDecision(True, "not_answerable")
        if decision.refuse:
            return self._refused(query, decision, contexts, usage, clock)
        return AnswerResult(
            query=query,
            answer=answer.answer,
            answerable=True,
            confidence=answer.confidence,
            citations=citations,
            contexts=contexts,
            usage=usage,
            latency_ms=clock.total_ms,
            timings_ms=clock.timings,
            config_name=self.config.name,
            trace_id=self.tracer.current_trace_id,
        )

    def _usage(self, usage: Usage) -> Usage:
        return usage.model_copy(update={"cost_usd": _cost(self.config, self.llm.model, usage)})

    def ask(self, query: str, principal: Principal) -> AnswerResult:
        clock = _Clock()
        with self.tracer.trace("ask", input=query, user_id=principal.user_id) as root:
            contexts = self._search(query, principal, clock)
            pre = check_retrieval(contexts, self.config.guard)
            if pre.refuse:
                result = self._refused(query, pre, contexts, Usage(), clock)
            else:
                with clock.step("generate"), self.tracer.span("generate") as sp:
                    answer, usage = self.answerer.answer(query, contexts)
                    usage = self._usage(usage)
                    sp.update(output=answer.model_dump(), usage=usage.model_dump())
                result = self._finish(query, answer, contexts, usage, clock)
            root.update(output={"answerable": result.answerable})
        return result

    def ask_stream(self, query: str, principal: Principal) -> Iterator[AnswerEvent]:
        """TokenEvent* then exactly one FinalEvent.

        On a refusal after generation, the streamed tokens are superseded by the refusal
        text in ``FinalEvent.result.answer``.
        """
        clock = _Clock()
        with self.tracer.trace("ask_stream", input=query, user_id=principal.user_id) as root:
            contexts = self._search(query, principal, clock)
            pre = check_retrieval(contexts, self.config.guard)
            if pre.refuse:
                result = self._refused(query, pre, contexts, Usage(), clock)
            else:
                parts: list[str] = []
                with clock.step("generate"), self.tracer.span("generate") as sp:
                    for delta in self.answerer.stream(query, contexts):
                        parts.append(delta)
                        yield TokenEvent(text=delta)
                    answer = answer_from_text("".join(parts), len(contexts))
                    sp.update(output=answer.model_dump())
                # Streaming APIs do not all report token counts; usage stays 0 here.
                result = self._finish(query, answer, contexts, Usage(), clock)
            root.update(output={"answerable": result.answerable})
        yield FinalEvent(result=result)
