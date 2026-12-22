"""U2: Cohen's kappa and the review CSV round trip."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from eval.human_review import cohen_kappa, export, kappa


def test_cohen_kappa() -> None:
    assert cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == 1.0
    assert cohen_kappa([1, 1, 0, 0], [0, 0, 1, 1]) == -1.0
    assert cohen_kappa([1, 1, 1, 0], [1, 1, 0, 0]) == pytest.approx(0.5)
    assert cohen_kappa([1, 1], [1, 1]) == 1.0
    with pytest.raises(ValueError):
        cohen_kappa([], [])


def test_export_then_kappa(tmp_path: Path) -> None:
    gid = "lookup-so-tay-nhan-vien#1"  # a real golden id: export reads the question from it
    items = [
        {"id": gid, "refused": False, "answer": "a", "retrieved": [],
         "metrics": {"faithfulness": 0.9}},
        {"id": "x", "refused": True, "answer": "", "retrieved": [], "metrics": {}},
    ]  # fmt: skip
    result = tmp_path / "run.json"
    result.write_text(json.dumps({"items": items}), encoding="utf-8")
    review = tmp_path / "review.csv"
    assert export(result, 30, review) == 1
    rows = list(csv.DictReader(review.open(encoding="utf-8-sig")))
    assert rows[0]["id"] == gid and rows[0]["question"] and rows[0]["evidence"]
    rows[0]["human_faithful"] = "1"
    with review.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = kappa(review, result)
    assert out["n"] == 1 and out["agreement"] == 1.0
