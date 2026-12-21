"""C3/C4 against the real local LLM (Ollama, config default model). Skips if Ollama is down."""

import httpx
import pytest

from docmind.config import get_settings, load_config
from docmind.generation.answerer import Answerer
from docmind.generation.guard import check_answer
from docmind.generation.llm import build_llm
from tests.unit.gen_fixtures import CONTEXTS

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def answerer() -> Answerer:
    s = get_settings()
    try:
        httpx.get(f"{s.ollama_base_url}/api/tags", timeout=3).raise_for_status()
    except httpx.HTTPError:
        pytest.skip("Ollama not reachable")
    return Answerer(build_llm(load_config("configs/hybrid_rerank.yaml").llm, s))


def test_answers_with_citation(answerer: Answerer) -> None:
    ans, usage = answerer.answer(
        "Nhân viên chính thức được nghỉ phép năm bao nhiêu ngày?", CONTEXTS
    )
    assert ans.answerable and 1 in ans.citations, ans
    assert "12" in ans.answer
    assert not check_answer(ans).refuse
    assert usage.prompt_tokens > 0


def test_refuses_off_topic(answerer: Answerer) -> None:
    ans, _ = answerer.answer("Công ty có bao nhiêu chi nhánh ở Nhật Bản?", CONTEXTS)
    assert check_answer(ans).refuse, ans
