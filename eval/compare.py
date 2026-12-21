"""Compare result files -> Markdown table + PNG chart (task E5); regression gate for CI (E6).

    uv run python eval/compare.py                         # latest result of every config
    uv run python eval/compare.py eval/results/a.json eval/results/b.json
    uv run python eval/compare.py --baseline eval/results/ci_baseline.json \\
        --candidate eval/results/hybrid_rerank__....json --max-drop 0.05   # exit 1 on drop

Writes ``eval/results/comparison.md`` and ``eval/results/comparison.png`` (unless ``--no-write``).
Committed result files act as the cache: CI only re-runs the cheap retrieval subset and
compares it with the committed baseline instead of re-running every config.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"

# (summary key, column title, higher is better)
COLUMNS: list[tuple[str, str, bool]] = [
    ("recall@5", "recall@5", True),
    ("recall@10", "recall@10", True),
    ("mrr", "MRR", True),
    ("ndcg@10", "nDCG@10", True),
    ("context_recall_gold", "ctx recall (gold)", True),
    ("faithfulness", "faithfulness", True),
    ("answer_relevancy", "answer rel.", True),
    ("context_precision", "ctx precision", True),
    ("context_recall", "ctx recall", True),
    ("false_refusal_rate", "false refusal", False),
    ("refusal_rate_unanswerable", "refusal (unans.)", True),
    ("acl_leaks", "ACL leaks", False),
    ("latency_p50_ms", "p50 ms", False),
    ("latency_p95_ms", "p95 ms", False),
    ("cost_usd_per_question", "USD/q", False),
]
GATED = ("recall@5", "recall@10", "mrr", "ndcg@10")


def load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text("utf-8"))
    data["_path"] = path
    return data


def latest_per_config(results_dir: Path) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for path in sorted(results_dir.glob("*__*.json")):
        run = load(path)
        prev = latest.get(run["config_name"])
        if prev is None or run["started_at"] >= prev["started_at"]:
            latest[run["config_name"]] = run
    return [latest[k] for k in sorted(latest)]


def _fmt(key: str, value: float | None) -> str:
    if value is None:
        return "–"
    if key.endswith("_ms"):
        return f"{value:.0f}"
    if key == "acl_leaks":
        return f"{value:.0f}"
    if key == "cost_usd_per_question":
        return f"{value:.4f}"
    return f"{value:.3f}"


def markdown_table(runs: Sequence[dict[str, Any]]) -> str:
    cols = [c for c in COLUMNS if any(c[0] in r["summary"] for r in runs)]
    best: dict[str, float] = {}
    for key, _, higher in cols:
        vals = [r["summary"][key] for r in runs if key in r["summary"]]
        if len(vals) > 1:
            best[key] = max(vals) if higher else min(vals)
    header = "| config | mode | n | " + " | ".join(t for _, t, _ in cols) + " |"
    sep = "|---|---|---|" + "---|" * len(cols)
    lines = [header, sep]
    for r in runs:
        s = r["summary"]
        cells = []
        for key, _, _ in cols:
            text = _fmt(key, s.get(key))
            if key in best and s.get(key) == best[key]:
                text = f"**{text}**"
            cells.append(text)
        mode = (r.get("meta") or {}).get("mode", "?")
        n = int(s.get("n_golden", 0))
        lines.append(f"| {r['config_name']} | {mode} | {n} | " + " | ".join(cells) + " |")
    notes = sorted(
        {
            f"{r['config_name']}: commit {r['commit']}, judge "
            f"{(r.get('meta') or {}).get('judge_model') or '–'}"
            for r in runs
        }
    )
    return "\n".join(lines) + "\n\n" + "\n".join(f"- {n}" for n in notes) + "\n"


def chart(runs: Sequence[dict[str, Any]], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    keys = [
        k
        for k in ("recall@5", "recall@10", "mrr", "ndcg@10", "faithfulness")
        if any(k in r["summary"] for r in runs)
    ]
    fig, ax = plt.subplots(figsize=(1.6 + 1.4 * len(keys), 3.6), dpi=150)
    width = 0.8 / max(len(runs), 1)
    for i, r in enumerate(runs):
        xs = [j + i * width for j in range(len(keys))]
        ax.bar(xs, [r["summary"].get(k, 0.0) for k in keys], width, label=r["config_name"])
    ax.set_xticks([j + 0.4 - width / 2 for j in range(len(keys))], keys)
    ax.set_ylim(0, 1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def regressions(baseline: dict[str, Any], candidate: dict[str, Any], max_drop: float) -> list[str]:
    out = []
    for key in GATED:
        b, c = baseline["summary"].get(key), candidate["summary"].get(key)
        if b is not None and c is not None and c < b - max_drop:
            out.append(f"{key}: {c:.3f} < baseline {b:.3f} - {max_drop}")
    leaks = candidate["summary"].get("acl_leaks", 0)
    if leaks:
        out.append(f"acl_leaks: {leaks:.0f} (must be 0)")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--results-dir", type=Path, default=RESULTS)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--candidate", type=Path)
    ap.add_argument("--max-drop", type=float, default=0.05)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.baseline or args.candidate:
        if not (args.baseline and args.candidate):
            ap.error("--baseline and --candidate go together")
        base, cand = load(args.baseline), load(args.candidate)
        print(markdown_table([base, cand]))
        problems = regressions(base, cand, args.max_drop)
        for p in problems:
            print(f"REGRESSION {p}")
        return 1 if problems else 0

    runs = [load(p) for p in args.files] if args.files else latest_per_config(args.results_dir)
    if not runs:
        print(f"no result files in {args.results_dir}")
        return 1
    table = markdown_table(runs)
    print(table)
    if not args.no_write:
        args.results_dir.mkdir(parents=True, exist_ok=True)
        (args.results_dir / "comparison.md").write_text(table, encoding="utf-8")
        chart(runs, args.results_dir / "comparison.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
