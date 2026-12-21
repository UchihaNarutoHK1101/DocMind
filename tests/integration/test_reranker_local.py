"""Smoke test of the default local reranker (C2): real bge-reranker-v2-m3 int8 from HF_HOME."""

import pytest

from docmind.config import RerankerConfig, get_settings
from docmind.retrieval.reranker import FastEmbedReranker, build_reranker
from docmind.types import ScoredChunk
from tests.integration.qdrant_seed import make_chunk

pytestmark = pytest.mark.integration


def test_bge_reranker_prefers_relevant_vietnamese_passage() -> None:
    rr = build_reranker(
        RerankerConfig(provider="fastembed", model="BAAI/bge-reranker-v2-m3-int8"),
        get_settings(),
    )
    assert isinstance(rr, FastEmbedReranker)

    texts = [
        "Quy trình triển khai mã nguồn lên môi trường production qua CI/CD.",
        "Nhân viên chính thức được nghỉ phép năm 12 ngày, cộng thêm 1 ngày cho mỗi 5 năm.",
        "Báo cáo tài chính quý được nộp trước ngày 15 của tháng kế tiếp.",
    ]
    cands = [ScoredChunk(chunk=make_chunk(t, 1), score=0.0, stage="fused") for t in texts]
    try:
        out = rr.rerank("Nhân viên được nghỉ phép bao nhiêu ngày một năm?", cands, top_k=3)
    except Exception as e:  # model not cached and no network
        pytest.skip(f"reranker model unavailable: {e}")
    assert out[0].chunk.text == texts[1]
    assert out[0].score > 0.5 > out[-1].score
    assert all(0.0 <= c.score <= 1.0 and c.stage == "rerank" for c in out)
