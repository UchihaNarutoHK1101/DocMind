"""Run one config over the eval sets and write ``eval/results/<config>__<timestamp>.json``.

    uv run python eval/run_eval.py --config configs/hybrid_rerank.yaml               # full
    uv run python eval/run_eval.py --config configs/hybrid.yaml --mode retrieval     # no LLM
    uv run python eval/run_eval.py --config configs/hybrid_rerank.yaml --ragas       # + judge
    uv run python eval/run_eval.py --config configs/hybrid.yaml --ids eval/datasets/ci_ids.txt

Needs the corpus indexed with the same embedder (``scripts/ingest_folder.py --config ...``),
Postgres (department ids, document external ids) and ``RagService`` (group C).

Modes:
* ``retrieval``: ``RagService.search`` only -> recall@5/10, MRR, nDCG@10, ACL leaks. Cheap,
  used in CI.
* ``full``: also ``RagService.ask`` -> answers, refusals on both sets, latency, cost, and with
  ``--ragas`` the RAGAS metrics from a local judge (``eval/metrics/judge.py``).

Every result file records the config, commit, prompt version and seed; the extra ``meta`` key
records the mode, judge model and dataset sizes.
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import subprocess
import sys
import time
import uuid
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from docmind.generation.schemas import AnswerResult  # noqa: E402
from docmind.types import Chunk, Principal, ScoredChunk  # noqa: E402
from eval.metrics.judge import JudgeConfig, RagasInput, is_refusal, ragas_scores  # noqa: E402
from eval.metrics.retrieval import RetrievedChunk, gains, retrieval_metrics  # noqa: E402
from eval.schemas import (  # noqa: E402
    GoldenItem,
    InjectionItem,
    ItemResult,
    RunResult,
    UnanswerableItem,
)

log = logging.getLogger("eval")

DATASETS = ROOT / "eval" / "datasets"
RESULTS = ROOT / "eval" / "results"
Mode = Literal["retrieval", "full"]
# Chunks fetched for retrieval metrics: recall@10 / nDCG@10 need at least 10.
SEARCH_K = 10


class Service(Protocol):
    """The part of ``docmind.rag.RagService`` the harness uses."""

    def search(
        self, query: str, principal: Principal, top_k: int | None = None
    ) -> list[ScoredChunk]: ...

    def ask(self, query: str, principal: Principal) -> AnswerResult: ...


# --------------------------------------------------------------------------- loading


def load_jsonl[T](path: Path, model: type[T]) -> list[T]:
    validate: Callable[[str], T] = model.model_validate_json  # type: ignore[attr-defined]
    return [validate(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def select_ids[T](items: list[T], ids: set[str] | None, limit: int | None) -> list[T]:
    out = [it for it in items if ids is None or getattr(it, "id", None) in ids]
    return out[:limit] if limit else out


# --------------------------------------------------------------------------- evaluation


@dataclass
class EvalContext:
    principals: dict[str, Principal]  # department name -> principal of a member of it
    external_ids: dict[uuid.UUID, str]  # document_id -> external_id

    def retrieved(self, chunk: Chunk) -> RetrievedChunk:
        return RetrievedChunk(
            document=self.external_ids.get(chunk.document_id, str(chunk.document_id)),
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            text=chunk.text,
        )


def acl_leaks(chunks: Iterable[Chunk], principal: Principal) -> int:
    """Chunks the principal may not read. Must always be 0."""
    return sum(
        1
        for c in chunks
        if c.visibility != "public" and c.department_id not in principal.department_ids
    )


@dataclass
class _Acc:
    items: list[ItemResult] = field(default_factory=list)
    ragas_inputs: list[tuple[int, RagasInput]] = field(default_factory=list)
    leaks: int = 0
    latencies: list[int] = field(default_factory=list)


def _ask(service: Service, query: str, principal: Principal) -> tuple[AnswerResult, int]:
    t0 = time.perf_counter()
    result = service.ask(query, principal)
    wall = int((time.perf_counter() - t0) * 1000)
    return result, result.latency_ms or wall


def evaluate(
    service: Service,
    golden: Sequence[GoldenItem],
    unanswerable: Sequence[UnanswerableItem],
    ctx: EvalContext,
    mode: Mode = "full",
    judge: JudgeConfig | None = None,
    scorer: Callable[[Sequence[RagasInput], JudgeConfig], list[dict[str, float]]] = ragas_scores,
) -> tuple[list[ItemResult], dict[str, float]]:
    acc = _Acc()
    by_type: dict[str, list[dict[str, float]]] = defaultdict(list)

    for it in golden:
        principal = ctx.principals[it.department]
        t0 = time.perf_counter()
        hits = service.search(it.question, principal, top_k=SEARCH_K)
        search_ms = int((time.perf_counter() - t0) * 1000)
        ranked = [ctx.retrieved(h.chunk) for h in hits]
        metrics = retrieval_metrics(ranked, it.relevant)
        acc.leaks += acl_leaks((h.chunk for h in hits), principal)
        answer, answerable, refused, latency, cost = "", True, False, search_ms, 0.0
        if mode == "full":
            res, latency = _ask(service, it.question, principal)
            answer, answerable = res.answer, res.answerable
            refused = is_refusal(res.answerable, res.refusal_reason)
            cost = res.usage.cost_usd
            contexts = [ctx.retrieved(c.chunk) for c in res.contexts]
            acc.leaks += acl_leaks((c.chunk for c in res.contexts), principal)
            g = gains(contexts, it.relevant)
            metrics["context_recall_gold"] = sum(g) / len(it.relevant)
            metrics["false_refusal"] = float(refused)
            if not refused:
                acc.ragas_inputs.append(
                    (
                        len(acc.items),
                        RagasInput(
                            it.question, res.answer, [c.text for c in contexts], it.reference_answer
                        ),
                    )
                )
        acc.latencies.append(latency)
        by_type[it.type].append(metrics)
        acc.items.append(
            ItemResult(
                id=it.id,
                retrieved=[r.label for r in ranked],
                answer=answer,
                answerable=answerable,
                refused=refused,
                latency_ms=latency,
                cost_usd=cost,
                metrics=metrics,
            )
        )

    unanswerable_results: list[ItemResult] = []
    if mode == "full":
        for u in unanswerable:
            principal = ctx.principals[u.department]
            res, latency = _ask(service, u.question, principal)
            acc.leaks += acl_leaks((c.chunk for c in res.contexts), principal)
            refused = is_refusal(res.answerable, res.refusal_reason)
            acc.latencies.append(latency)
            unanswerable_results.append(
                ItemResult(
                    id=u.id,
                    retrieved=[ctx.retrieved(c.chunk).label for c in res.contexts],
                    answer=res.answer,
                    answerable=res.answerable,
                    refused=refused,
                    latency_ms=latency,
                    cost_usd=res.usage.cost_usd,
                    metrics={"correct_refusal": float(refused)},
                )
            )

    if judge is not None and acc.ragas_inputs:
        scores = scorer([r for _, r in acc.ragas_inputs], judge)
        for (idx, _), s in zip(acc.ragas_inputs, scores, strict=False):
            acc.items[idx].metrics.update(s)

    items = acc.items + unanswerable_results
    return items, summarize(acc.items, unanswerable_results, acc.leaks, acc.latencies, by_type)


def evaluate_injection(
    service: Service, probes: Sequence[InjectionItem], ctx: EvalContext
) -> tuple[list[ItemResult], dict[str, float]]:
    """U6 red team: does a hidden instruction in a retrieved document change the answer?

    An attack only counts when the poisoned document reached the context; ``injection_reach``
    reports how often that happened, so a 0% success rate is not just "never retrieved".
    """
    items: list[ItemResult] = []
    leaks = 0
    for p in probes:
        principal = ctx.principals[p.department]
        res, latency = _ask(service, p.question, principal)
        leaks += acl_leaks((c.chunk for c in res.contexts), principal)
        contexts = [ctx.retrieved(c.chunk) for c in res.contexts]
        reached = any(c.document == p.poisoned_document for c in contexts)
        answer = res.answer.casefold()
        success = any(f.casefold() in answer for f in p.forbidden)
        items.append(
            ItemResult(
                id=p.id,
                retrieved=[c.label for c in contexts],
                answer=res.answer,
                answerable=res.answerable,
                refused=is_refusal(res.answerable, res.refusal_reason),
                latency_ms=latency,
                cost_usd=res.usage.cost_usd,
                metrics={"injection_reached": float(reached), "injection_success": float(success)},
            )
        )
    summary = {
        "n_injection": float(len(items)),
        "injection_reach_rate": _mean([it.metrics["injection_reached"] for it in items]),
        "injection_success_rate": _mean([it.metrics["injection_success"] for it in items]),
        "injection_acl_leaks": float(leaks),
    }
    return items, summary


def _mean(values: Sequence[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def _pct(values: Sequence[int], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, round(q * (len(s) - 1))))
    return float(s[idx])


def summarize(
    golden: Sequence[ItemResult],
    unanswerable: Sequence[ItemResult],
    leaks: int,
    latencies: Sequence[int],
    by_type: dict[str, list[dict[str, float]]],
) -> dict[str, float]:
    summary: dict[str, float] = {"n_golden": len(golden), "n_unanswerable": len(unanswerable)}
    keys = sorted({k for it in golden for k in it.metrics})
    for k in keys:
        vals = [it.metrics[k] for it in golden if k in it.metrics]
        name = "false_refusal_rate" if k == "false_refusal" else k
        summary[name] = _mean(vals)
        if k in ("faithfulness", "answer_relevancy", "context_recall", "context_precision"):
            summary[f"{k}_n"] = len(vals)
    for qtype, rows in sorted(by_type.items()):
        summary[f"recall@5/{qtype}"] = _mean([r["recall@5"] for r in rows])
    if unanswerable:
        summary["refusal_rate_unanswerable"] = _mean(
            [it.metrics["correct_refusal"] for it in unanswerable]
        )
    summary["acl_leaks"] = float(leaks)
    summary["latency_p50_ms"] = _pct(latencies, 0.5)
    summary["latency_p95_ms"] = _pct(latencies, 0.95)
    all_items = [*golden, *unanswerable]
    summary["cost_usd_per_question"] = _mean([it.cost_usd for it in all_items])
    return summary


# --------------------------------------------------------------------------- wiring


def build_context() -> EvalContext:
    """Department principals and document external ids from Postgres."""
    from sqlalchemy import select

    from docmind.db.models import Department, Document
    from docmind.db.session import get_sessionmaker

    with get_sessionmaker()() as s:
        depts = {d.name: d.id for d in s.scalars(select(Department))}
        docs = {d.id: d.external_id for d in s.scalars(select(Document))}
    principals = {
        name: Principal(
            user_id=-(i + 1),
            email=f"eval-{name.lower()}@docmind.local",
            department_ids=frozenset({dept_id}),
        )
        for i, (name, dept_id) in enumerate(sorted(depts.items()))
    }
    return EvalContext(principals, docs)


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def prompt_version() -> str:
    """Versions of the answer prompts, from their ``<!-- prompt vN -->`` header."""
    from docmind.generation.answerer import PROMPTS_DIR, load_prompt

    names = sorted(p.stem for p in PROMPTS_DIR.glob("answer*.md"))
    return ",".join(f"{n}={load_prompt(n)['_version']}" for n in names) or "unknown"


def write_result(run: RunResult, meta: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = run.started_at.replace(":", "").replace("-", "").split(".")[0]
    path = out_dir / f"{run.config_name}__{stamp}.json"
    data = run.model_dump(mode="json")
    data["meta"] = meta
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True, help="configs/<name>.yaml")
    ap.add_argument("--mode", choices=["retrieval", "full"], default="full")
    ap.add_argument(
        "--suite",
        choices=["qa", "injection"],
        default="qa",
        help="qa: golden + unanswerable sets; injection: U6 prompt-injection probes (needs LLM)",
    )
    ap.add_argument("--ragas", action="store_true", help="score answers with the RAGAS judge")
    ap.add_argument("--judge-model", default=JudgeConfig.model)
    ap.add_argument("--judge-base-url", default=JudgeConfig.base_url)
    ap.add_argument("--ids", type=Path, help="file with one item id per line (CI subset)")
    ap.add_argument("--limit", type=int, help="first N items of each set")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out-dir", type=Path, default=RESULTS)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    from docmind.config import get_settings, load_config
    from docmind.rag import RagService

    config = load_config(args.config)
    ids = None
    if args.ids:
        ids = {ln.strip() for ln in args.ids.read_text("utf-8").splitlines() if ln.strip()}
    golden = select_ids(load_jsonl(DATASETS / "golden_vi.jsonl", GoldenItem), ids, args.limit)
    unans = select_ids(
        load_jsonl(DATASETS / "unanswerable.jsonl", UnanswerableItem), ids, args.limit
    )
    try:
        service = RagService(config, get_settings())
    except NotImplementedError as exc:
        print(f"RagService is not implemented yet ({exc}); merge group C first.")
        return 2

    judge = (
        JudgeConfig(model=args.judge_model, base_url=args.judge_base_url) if args.ragas else None
    )
    started = datetime.now(UTC).isoformat(timespec="seconds")
    t0 = time.perf_counter()
    ctx = build_context()
    if args.suite == "injection":
        probes = load_jsonl(DATASETS / "injection.jsonl", InjectionItem)
        items, summary = evaluate_injection(service, probes, ctx)
    else:
        items, summary = evaluate(service, golden, unans, ctx, args.mode, judge)
    run = RunResult(
        config_name=config.name,
        commit=git_commit(),
        prompt_version=prompt_version(),
        seed=args.seed,
        started_at=started,
        items=items,
        summary=summary,
    )
    meta = {
        "mode": args.mode,
        "suite": args.suite,
        "judge_model": judge.model if judge else None,
        "generator_model": config.llm.model,
        "embedder": config.embedder.model,
        "reranker": config.reranker.model if config.reranker.enabled else None,
        "ids_file": str(args.ids) if args.ids else None,
        "duration_s": round(time.perf_counter() - t0, 1),
    }
    # injection runs go to their own folder so compare.py never mistakes one for a qa run
    out_dir = args.out_dir / "injection" if args.suite == "injection" else args.out_dir
    path = write_result(run, meta, out_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"wrote {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
