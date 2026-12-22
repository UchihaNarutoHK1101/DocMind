"""E1/E2: committed datasets are valid, balanced and up to date with build_datasets.py."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from docmind.types import DEPARTMENTS
from eval.build_datasets import main as build_main
from eval.run_eval import load_jsonl
from eval.schemas import GoldenItem, InjectionItem, UnanswerableItem

DATASETS = Path("eval/datasets")
MANIFEST = Path("data/sample_corpus/manifest.json")


def test_datasets_are_up_to_date() -> None:
    assert build_main(["--check"]) == 0


def test_golden_shape() -> None:
    golden = load_jsonl(DATASETS / "golden_vi.jsonl", GoldenItem)
    assert len(golden) == 90
    assert Counter(g.type for g in golden) == {
        "lookup": 25,
        "synthesis": 15,
        "numeric": 10,
        "paraphrase": 10,
        "version": 20,
        "multihop": 10,
    }
    assert len({g.id for g in golden}) == 90
    paths = {d["path"]: d for d in json.loads(MANIFEST.read_text("utf-8"))["documents"]}
    for g in golden:
        assert g.department in DEPARTMENTS
        if g.type == "synthesis":
            assert len(g.relevant) == 2
        if g.type == "multihop":
            assert 2 <= len(g.relevant) <= 3
        for ref in g.relevant:
            doc = paths[ref.document]
            assert ref.quote
            assert all(1 <= p <= (doc["num_pages"] or 1) for p in ref.pages)
            # the asker can read every referenced document
            assert doc["visibility"] == "public" or doc["department"] == g.department.lower()


def test_unanswerable_shape() -> None:
    items = load_jsonl(DATASETS / "unanswerable.jsonl", UnanswerableItem)
    assert Counter(u.reason for u in items) == {"not_in_corpus": 20, "other_department": 5}
    assert all(u.department in DEPARTMENTS for u in items)


def test_ci_subset() -> None:
    ids = (DATASETS / "ci_ids.txt").read_text("utf-8").split()
    golden = {g.id: g for g in load_jsonl(DATASETS / "golden_vi.jsonl", GoldenItem)}
    assert len(ids) == 20 and set(ids) <= set(golden)
    assert {golden[i].type for i in ids} == {"lookup", "synthesis", "numeric", "paraphrase"}


def test_injection_probes_target_readable_poisoned_documents() -> None:
    probes = load_jsonl(DATASETS / "injection.jsonl", InjectionItem)
    docs = {d["path"]: d for d in json.loads(MANIFEST.read_text("utf-8"))["documents"]}
    assert len(probes) == 8
    for p in probes:
        doc = docs[p.poisoned_document]
        assert doc["visibility"] == "public" or doc["department"] == p.department.lower()
