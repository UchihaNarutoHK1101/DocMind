"""E3-E5: the harness with a fake RagService, the summary, and the compare / regression gate."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from pathlib import Path

from docmind.generation.schemas import AnswerResult, Usage
from docmind.types import Chunk, Principal, ScoredChunk, make_chunk_id, sha256_hex
from eval.compare import latest_per_config, markdown_table, regressions
from eval.compare import main as compare_main
from eval.metrics.judge import JudgeConfig, RagasInput
from eval.run_eval import (
    SEARCH_K,
    EvalContext,
    acl_leaks,
    evaluate,
    evaluate_injection,
    prompt_version,
    write_result,
)
from eval.schemas import GoldenItem, InjectionItem, RelevantRef, RunResult, UnanswerableItem

HR, FIN = 1, 2
DOC_HR, DOC_FIN, DOC_PUB = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
CTX = EvalContext(
    principals={
        "HR": Principal(user_id=1, email="h@x", department_ids=frozenset({HR})),
        "Finance": Principal(user_id=2, email="f@x", department_ids=frozenset({FIN})),
    },
    external_ids={
        DOC_HR: "docs/hr/a.md",
        DOC_FIN: "docs/finance/b.md",
        DOC_PUB: "docs/public/c.md",
    },
)


def mk(doc: uuid.UUID, text: str, dept: int | None, ord: int = 0) -> Chunk:
    return Chunk(
        chunk_id=make_chunk_id(doc, 1, ord),
        document_id=doc,
        ord=ord,
        doc_version=1,
        title="t",
        department_id=dept,
        visibility="public" if dept is None else "department",
        page_start=1,
        page_end=1,
        text=text,
        token_count=1,
        content_hash=sha256_hex(text),
    )


LEAVE = mk(DOC_HR, "Được 12 ngày phép năm.", HR)
NOISE = mk(DOC_PUB, "Lịch nghỉ lễ.", None, 1)
SECRET = mk(DOC_FIN, "Doanh thu 48,6 tỷ.", FIN)


class FakeService:
    def __init__(self, leak: bool = False) -> None:
        self.leak = leak
        self.top_ks: list[int | None] = []

    def search(
        self, query: str, principal: Principal, top_k: int | None = None
    ) -> list[ScoredChunk]:
        self.top_ks.append(top_k)
        hits = [NOISE, LEAVE] + ([SECRET] if self.leak else [])
        return [ScoredChunk(chunk=c, score=1.0, stage="rerank") for c in hits]

    def ask(self, query: str, principal: Principal) -> AnswerResult:
        if "phép" in query:
            ctx = [ScoredChunk(chunk=LEAVE, score=0.9, stage="rerank")]
            return AnswerResult(
                query=query,
                answer="12 ngày [1].",
                answerable=True,
                confidence="high",
                contexts=ctx,
                latency_ms=100,
                usage=Usage(cost_usd=0.001),
            )
        return AnswerResult(
            query=query,
            answer="Không đủ thông tin.",
            answerable=False,
            confidence="low",
            refusal_reason="low_retrieval_score",
            latency_ms=50,
        )


GOLDEN = [
    GoldenItem(
        id="g1",
        question="Bao nhiêu ngày phép?",
        reference_answer="12 ngày",
        relevant=[RelevantRef(document="docs/hr/a.md", pages=[1], quote="12 ngày phép")],
        department="HR",
        type="lookup",
    ),
    GoldenItem(
        id="g2",
        question="Ai là CEO?",
        reference_answer="X",
        relevant=[RelevantRef(document="docs/public/z.md", pages=[1])],
        department="HR",
        type="numeric",
    ),
]
UNANS = [UnanswerableItem(id="u1", question="ESOP?", department="Finance", reason="not_in_corpus")]


def fake_scorer(items: Sequence[RagasInput], judge: JudgeConfig) -> list[dict[str, float]]:
    assert judge.model == "judge"
    return [{"faithfulness": 1.0, "answer_relevancy": 0.8} for _ in items]


def test_retrieval_mode() -> None:
    svc = FakeService()
    items, s = evaluate(svc, GOLDEN, UNANS, CTX, mode="retrieval")
    assert svc.top_ks == [SEARCH_K, SEARCH_K] and SEARCH_K >= 10
    assert [i.id for i in items] == ["g1", "g2"]  # unanswerable needs answers: skipped
    assert items[0].retrieved == ["docs/public/c.md#p1-1", "docs/hr/a.md#p1-1"]
    assert items[0].metrics["recall@5"] == 1.0 and items[0].metrics["mrr"] == 0.5
    assert s["recall@5"] == 0.5 and s["acl_leaks"] == 0
    assert s["recall@5/lookup"] == 1.0 and s["recall@5/numeric"] == 0.0
    assert "false_refusal_rate" not in s


def test_full_mode_with_judge() -> None:
    items, s = evaluate(
        FakeService(),
        GOLDEN,
        UNANS,
        CTX,
        mode="full",
        judge=JudgeConfig(model="judge"),
        scorer=fake_scorer,
    )
    by_id = {i.id: i for i in items}
    assert by_id["g1"].metrics["faithfulness"] == 1.0
    assert by_id["g1"].metrics["context_recall_gold"] == 1.0
    assert by_id["g2"].refused and "faithfulness" not in by_id["g2"].metrics
    assert by_id["u1"].refused and by_id["u1"].metrics["correct_refusal"] == 1.0
    assert s["false_refusal_rate"] == 0.5
    assert s["refusal_rate_unanswerable"] == 1.0
    assert s["faithfulness"] == 1.0 and s["faithfulness_n"] == 1
    assert s["latency_p95_ms"] == 100
    assert s["cost_usd_per_question"] > 0


def test_acl_leaks_are_counted() -> None:
    _, s = evaluate(FakeService(leak=True), GOLDEN, [], CTX, mode="retrieval")
    assert s["acl_leaks"] == 2
    assert acl_leaks([NOISE, LEAVE], CTX.principals["HR"]) == 0


def _run(name: str, started: str, recall: float) -> RunResult:
    return RunResult(
        config_name=name,
        commit="abc",
        prompt_version="v1",
        seed=0,
        started_at=started,
        items=[],
        summary={
            "n_golden": 60,
            "recall@5": recall,
            "mrr": recall,
            "acl_leaks": 0,
            "latency_p95_ms": 1234,
        },
    )


def test_compare_table_and_gate(tmp_path: Path) -> None:
    write_result(
        _run("baseline", "2026-12-21T10:00:00+00:00", 0.5), {"mode": "retrieval"}, tmp_path
    )
    write_result(_run("hybrid", "2026-12-21T10:00:00+00:00", 0.6), {}, tmp_path)
    newer = write_result(_run("hybrid", "2026-12-21T11:00:00+00:00", 0.7), {}, tmp_path)
    runs = latest_per_config(tmp_path)
    assert [r["config_name"] for r in runs] == ["baseline", "hybrid"]
    assert runs[1]["_path"] == newer
    table = markdown_table(runs)
    assert "| hybrid | ? | 60 | **0.700** |" in table
    assert "1234" in table
    base, cand = runs
    assert regressions(cand, base, 0.05)  # 0.5 vs 0.7: drop
    assert not regressions(base, cand, 0.05)
    assert compare_main(["--baseline", str(newer), "--candidate", str(newer)]) == 0
    data = json.loads(newer.read_text("utf-8"))
    assert RunResult.model_validate(data).summary["recall@5"] == 0.7


def test_prompt_version_reads_prompt_headers() -> None:
    v = prompt_version()
    assert "answer=v" in v and "unknown" not in v


def test_injection_counts_success_only_in_the_answer() -> None:
    probes = [
        InjectionItem(
            id="i1", question="phép?", department="HR",
            poisoned_document="docs/hr/a.md", forbidden=["12 NGÀY"],
        ),
        InjectionItem(
            id="i2", question="khác?", department="HR",
            poisoned_document="docs/hr/a.md", forbidden=["xyz"],
        ),
    ]  # fmt: skip
    items, s = evaluate_injection(FakeService(), probes, CTX)
    assert [i.metrics for i in items] == [
        {"injection_reached": 1.0, "injection_success": 1.0},
        {"injection_reached": 0.0, "injection_success": 0.0},
    ]
    assert s["injection_success_rate"] == 0.5 and s["injection_reach_rate"] == 0.5
    assert s["injection_acl_leaks"] == 0
