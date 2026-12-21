"""RAGAS metrics with a local judge (task E4), and refusal checks. Owner: group E.

RAGAS metrics, scored per answered golden question:

* ``faithfulness``: claims in the answer supported by the retrieved contexts
* ``answer_relevancy``: the answer addresses the question (uses embeddings)
* ``context_recall``: the reference answer is covered by the contexts
* ``context_precision``: relevant contexts are ranked above irrelevant ones

The judge is an OpenAI-compatible chat endpoint, Ollama's ``/v1`` by default, so it costs
nothing. Defaults: judge ``qwen3.5:9b``, embeddings ``bge-m3``. PLAN.md asks for a judge that is
different from the generator; with only one local chat model that is not possible yet, so the
judge model is a flag (``--judge-model``) and is written into every result file. Swap it as soon
as a second model is pulled.

Refusal: the system refused when ``AnswerResult.answerable`` is False (the guard or the LLM said
the context is not enough). On the golden set a refusal is a false refusal; on the
unanswerable set it is the correct behaviour.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

RAGAS_METRICS = ("faithfulness", "answer_relevancy", "context_recall", "context_precision")


@dataclass(frozen=True)
class JudgeConfig:
    model: str = "qwen3.5:9b"
    embed_model: str = "bge-m3"
    base_url: str = "http://localhost:11434/v1"  # Ollama's OpenAI-compatible API
    api_key: str = "ollama"  # ignored by Ollama, required by the client
    timeout_s: float = 180.0
    max_workers: int = 2  # the local GPU serves one request at a time anyway


@dataclass(frozen=True)
class RagasInput:
    question: str
    answer: str
    contexts: list[str]
    reference: str


def is_refusal(answerable: bool, refusal_reason: str | None = None) -> bool:
    return (not answerable) or refusal_reason is not None


def _clean(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def ragas_scores(items: Sequence[RagasInput], judge: JudgeConfig) -> list[dict[str, float]]:
    """Score each item; a metric the judge could not compute (bad JSON, timeout) is left out."""
    if not items:
        return []
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    from ragas import EvaluationDataset, RunConfig, SingleTurnSample, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import (
        Faithfulness,
        LLMContextPrecisionWithReference,
        LLMContextRecall,
        ResponseRelevancy,
    )

    llm = LangchainLLMWrapper(
        ChatOpenAI(
            model=judge.model,
            base_url=judge.base_url,
            api_key=judge.api_key,  # type: ignore[arg-type]
            temperature=0.0,
            timeout=judge.timeout_s,
            extra_body={"reasoning_effort": "none"},  # Qwen 3.x: no thinking
            model_kwargs={"response_format": {"type": "json_object"}},  # RAGAS parses JSON
        )
    )
    embeddings = LangchainEmbeddingsWrapper(
        OpenAIEmbeddings(
            model=judge.embed_model,
            base_url=judge.base_url,
            api_key=judge.api_key,  # type: ignore[arg-type]
            check_embedding_ctx_length=False,  # send raw text, Ollama tokenizes itself
        )
    )
    dataset = EvaluationDataset(
        samples=[
            SingleTurnSample(
                user_input=it.question,
                response=it.answer,
                retrieved_contexts=it.contexts or [""],
                reference=it.reference,
            )
            for it in items
        ]
    )
    metrics = [
        Faithfulness(),
        ResponseRelevancy(),
        LLMContextRecall(),
        LLMContextPrecisionWithReference(),
    ]
    result = evaluate(
        dataset,
        metrics=metrics,
        llm=llm,
        embeddings=embeddings,
        run_config=RunConfig(timeout=int(judge.timeout_s), max_workers=judge.max_workers),
        show_progress=True,
        raise_exceptions=False,
    )
    frame = result.to_pandas()  # type: ignore[union-attr]  # not return_executor
    columns = {
        "faithfulness": "faithfulness",
        "answer_relevancy": "answer_relevancy",
        "context_recall": "context_recall",
        "context_precision": "llm_context_precision_with_reference",
    }
    out: list[dict[str, float]] = []
    for _, row in frame.iterrows():
        scores: dict[str, float] = {}
        for name, col in columns.items():
            value = _clean(row.get(col))
            if value is not None:
                scores[name] = value
        out.append(scores)
    return out
