"""E3: relevance by (document, page, quote) and the ranking metrics."""

from __future__ import annotations

import math

import pytest

from eval.metrics.retrieval import (
    RetrievedChunk,
    gains,
    matches,
    mrr,
    ndcg_at_k,
    recall_at_k,
    retrieval_metrics,
)
from eval.schemas import RelevantRef

A = RelevantRef(document="docs/hr/a.pdf", pages=[2], quote="12 ngày phép")
B = RelevantRef(document="docs/hr/b.md", pages=[1], quote="Senior, Lead | 10.000.000 đồng")


def chunk(doc: str, p0: int, p1: int, text: str = "") -> RetrievedChunk:
    return RetrievedChunk(doc, p0, p1, text)


def test_matches_document_page_and_quote() -> None:
    assert matches(chunk("docs/hr/a.pdf", 1, 3, "được 12  NGÀY phép năm"), A)
    assert not matches(chunk("docs/hr/a.pdf", 3, 4, "12 ngày phép"), A)  # wrong page
    assert not matches(chunk("docs/hr/x.pdf", 2, 2, "12 ngày phép"), A)  # wrong document
    assert not matches(chunk("docs/hr/a.pdf", 2, 2, "nghỉ ốm"), A)  # quote missing
    # markdown table evidence vs parser's " | " joined cells
    assert matches(chunk("docs/hr/b.md", 1, 1, "Cấp bậc\n| Senior, Lead | 10.000.000 đồng |"), B)
    assert matches(chunk("docs/hr/a.pdf", 2, 2), RelevantRef(document="docs/hr/a.pdf", pages=[2]))


def test_each_reference_counts_once() -> None:
    hit = chunk("docs/hr/a.pdf", 2, 2, "12 ngày phép")
    assert gains([hit, hit, chunk("x", 1, 1)], [A]) == [1, 0, 0]


def test_metric_values() -> None:
    g = [0, 1, 0, 1]
    assert recall_at_k(g, 2, 1) == 0.0
    assert recall_at_k(g, 2, 5) == 1.0
    assert mrr(g) == 0.5
    assert mrr([0, 0]) == 0.0
    dcg = 1 / math.log2(3) + 1 / math.log2(5)
    idcg = 1 + 1 / math.log2(3)
    assert ndcg_at_k(g, 2, 10) == pytest.approx(dcg / idcg)
    assert ndcg_at_k([1], 1, 10) == 1.0
    assert ndcg_at_k([], 0, 10) == 0.0


def test_retrieval_metrics_two_refs() -> None:
    ranked = [
        chunk("noise", 1, 1),
        chunk("docs/hr/b.md", 1, 1, "Senior, Lead | 10.000.000 đồng"),
        *[chunk("noise", 1, 1)] * 5,
        chunk("docs/hr/a.pdf", 2, 2, "12 ngày phép"),
    ]
    m = retrieval_metrics(ranked, [A, B])
    assert m["recall@5"] == 0.5
    assert m["recall@10"] == 1.0
    assert m["mrr"] == 0.5
    assert 0 < m["ndcg@10"] < 1
