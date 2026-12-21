"""Refusal guard (C4)."""

from docmind.config import GuardConfig
from docmind.generation.guard import check_answer, check_retrieval, refusal_message
from docmind.generation.schemas import Answer
from tests.unit.gen_fixtures import scored

CFG = GuardConfig(min_rerank_score=0.3, min_dense_score=0.5)


def test_no_context() -> None:
    d = check_retrieval([], CFG)
    assert d.refuse and d.reason == "no_context"


def test_low_rerank_score_refuses_on_best_score() -> None:
    d = check_retrieval([scored("a", 0.1), scored("b", 0.29)], CFG)
    assert d.refuse and d.reason == "low_retrieval_score"
    assert not check_retrieval([scored("a", 0.1), scored("b", 0.31)], CFG).refuse


def test_dense_threshold_used_without_reranker() -> None:
    assert check_retrieval([scored("a", 0.4, stage="dense")], CFG).refuse
    assert not check_retrieval([scored("a", 0.6, stage="dense")], CFG).refuse


def test_rank_based_scores_never_refuse_and_none_disables() -> None:
    assert not check_retrieval([scored("a", 0.01, stage="fused")], CFG).refuse
    assert not check_retrieval([scored("a", 0.0)], GuardConfig()).refuse


def test_check_answer() -> None:
    ok = Answer(answer="x [1]", citations=[1], answerable=True, confidence="high")
    assert not check_answer(ok).refuse
    for bad in [
        ok.model_copy(update={"answerable": False}),
        ok.model_copy(update={"citations": []}),
        ok.model_copy(update={"answer": "  "}),
    ]:
        d = check_answer(bad)
        assert d.refuse and d.reason == "not_answerable"


def test_refusal_messages_exist() -> None:
    for r in ("no_context", "low_retrieval_score", "not_answerable"):
        assert len(refusal_message(r)) > 20  # type: ignore[arg-type]
