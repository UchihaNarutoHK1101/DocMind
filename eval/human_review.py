"""Check the LLM judge against a person (upgrade U2).

1. ``export``: take N answered golden items from a result file and write a CSV a person fills
   in: ``human_faithful`` is 1 when every claim in the answer is backed by the gold evidence
   (the quoted passage of the source document), else 0. The result files keep only chunk
   labels, not chunk text, so the gold evidence stands in for the retrieved context.
2. ``kappa``: read the filled CSV back and report Cohen's kappa between the person and the
   judge (judge faithfulness >= threshold counts as faithful), plus raw agreement.

Usage::

    uv run python eval/human_review.py export eval/results/<run>.json --n 30 --out review.csv
    uv run python eval/human_review.py kappa review.csv eval/results/<run>.json
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

FIELDS = ["id", "question", "answer", "evidence", "reference", "human_faithful", "note"]
GOLDEN = Path(__file__).resolve().parent / "datasets" / "golden_vi.jsonl"


def load_golden() -> dict[str, dict[str, Any]]:
    rows = (json.loads(ln) for ln in GOLDEN.read_text("utf-8").splitlines() if ln.strip())
    return {r["id"]: r for r in rows}


def load_items(result: Path) -> list[dict[str, Any]]:
    data = json.loads(result.read_text(encoding="utf-8"))
    return [
        it for it in data["items"] if not it["refused"] and "faithfulness" in it.get("metrics", {})
    ]


def export(result: Path, n: int, out: Path, seed: int = 0) -> int:
    items = load_items(result)
    golden = load_golden()
    random.Random(seed).shuffle(items)
    picked = sorted(items[:n], key=lambda it: it["id"])
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for it in picked:
            w.writerow(
                {
                    "id": it["id"],
                    "question": golden[it["id"]]["question"],
                    "answer": it["answer"],
                    "evidence": " | ".join(
                        f"{r['document']} p{r['pages']}: {r.get('quote', '')}"
                        for r in golden[it["id"]]["relevant"]
                    ),
                    "reference": golden[it["id"]]["reference_answer"],
                    "human_faithful": "",
                    "note": "",
                }
            )
    return len(picked)


def cohen_kappa(a: Sequence[int], b: Sequence[int]) -> float:
    """Cohen's kappa for two raters and binary labels."""
    if len(a) != len(b) or not a:
        raise ValueError("need two label lists of the same, non-zero length")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    if expected == 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1 - expected)


def kappa(review: Path, result: Path, threshold: float = 0.5) -> dict[str, float]:
    judge = {it["id"]: it["metrics"]["faithfulness"] for it in load_items(result)}
    human: list[int] = []
    model: list[int] = []
    with review.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            label = row["human_faithful"].strip()
            if label not in ("0", "1") or row["id"] not in judge:
                continue
            human.append(int(label))
            model.append(int(judge[row["id"]] >= threshold))
    agree = sum(h == m for h, m in zip(human, model, strict=True)) / len(human)
    return {
        "n": float(len(human)),
        "kappa": cohen_kappa(human, model),
        "agreement": agree,
        "human_faithful_rate": sum(human) / len(human),
        "judge_faithful_rate": sum(model) / len(model),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("result", type=Path)
    ex.add_argument("--n", type=int, default=30)
    ex.add_argument("--out", type=Path, default=Path("eval/results/human_review.csv"))
    ex.add_argument("--seed", type=int, default=0)
    kp = sub.add_parser("kappa")
    kp.add_argument("review", type=Path)
    kp.add_argument("result", type=Path)
    kp.add_argument("--threshold", type=float, default=0.5)
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.cmd == "export":
        n = export(args.result, args.n, args.out, args.seed)
        print(f"wrote {n} rows to {args.out}; fill human_faithful with 0 or 1")
    else:
        print(json.dumps(kappa(args.review, args.result, args.threshold), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
