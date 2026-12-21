"""LLM clients (C3) with mocked transports: no network, no API keys."""

import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from docmind.config import LLMConfig, MissingSecretError, Settings
from docmind.generation.llm import AnthropicLLM, ChatMessage, OllamaLLM, build_llm

MSGS = [ChatMessage("system", "sys"), ChatMessage("user", "hi")]
CFG = LLMConfig(provider="ollama", model="qwen3.5:9b", num_ctx=4096, max_tokens=256)


def _ollama(handler: Any) -> OllamaLLM:
    client = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(handler))
    return OllamaLLM(CFG, "http://ollama", client=client)


def test_ollama_generate_sends_schema_and_options() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(
            200,
            json={"message": {"content": '{"a": 1}'}, "prompt_eval_count": 11, "eval_count": 3},
        )

    out = _ollama(handler).generate(MSGS, json_schema={"type": "object"})
    assert out.text == '{"a": 1}' and (out.prompt_tokens, out.completion_tokens) == (11, 3)
    assert seen["format"] == {"type": "object"} and seen["stream"] is False
    assert seen["think"] is False
    assert seen["options"] == {"temperature": 0.0, "num_predict": 256, "num_ctx": 4096}
    assert seen["messages"][0] == {"role": "system", "content": "sys"}


def test_ollama_stream_yields_deltas() -> None:
    lines = [
        {"message": {"content": "Xin "}, "done": False},
        {"message": {"content": "chào"}, "done": False},
        {"message": {"content": ""}, "done": True},
    ]
    body = "\n".join(json.dumps(x) for x in lines)
    llm = _ollama(lambda req: httpx.Response(200, content=body.encode()))
    assert list(llm.stream(MSGS)) == ["Xin ", "chào"]


def test_anthropic_forces_tool_for_json() -> None:
    calls: dict[str, Any] = {}

    def create(**kw: Any) -> SimpleNamespace:
        calls.update(kw)
        return SimpleNamespace(
            content=[SimpleNamespace(type="tool_use", input={"answer": "x"})],
            usage=SimpleNamespace(input_tokens=5, output_tokens=2),
        )

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    cfg = LLMConfig(provider="anthropic", model="claude-haiku-5-5")
    out = AnthropicLLM(cfg, "k", client=client).generate(MSGS, json_schema={"type": "object"})
    assert json.loads(out.text) == {"answer": "x"}
    assert calls["system"] == "sys" and calls["messages"] == [{"role": "user", "content": "hi"}]
    assert calls["tool_choice"]["type"] == "tool"


def test_build_llm() -> None:
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert isinstance(build_llm(CFG, s), OllamaLLM)
    with pytest.raises(MissingSecretError):
        build_llm(LLMConfig(provider="anthropic", model="claude-haiku-5-5"), s)
