"""LLM clients (task C3). Owner: group C.

Providers (``AppConfig.llm.provider``): ``ollama`` (Qwen 3 on the host, default),
``anthropic`` (Claude Haiku / Sonnet, paid), ``openai`` (paid).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from docmind.config import LLMConfig, Settings


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMResponse:
    text: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class LLM(Protocol):
    @property
    def model(self) -> str: ...

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        """One completion. With ``json_schema`` the output must be JSON matching it
        (Ollama ``format=<schema>``, Anthropic tool / structured output)."""
        ...

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        """Text deltas of one completion."""
        ...


class OllamaLLM:
    """Ollama ``/api/chat`` (default: qwen3.5:9b on the host). Structured output via
    ``format=<json schema>``; ``think`` is passed through (off by default for clean JSON)."""

    def __init__(self, cfg: LLMConfig, base_url: str, client: httpx.Client | None = None) -> None:
        self.cfg = cfg
        self._client = client or httpx.Client(base_url=base_url, timeout=cfg.timeout_s)

    @property
    def model(self) -> str:
        return self.cfg.model

    def _body(self, messages: list[ChatMessage], stream: bool) -> dict[str, Any]:
        return {
            "model": self.cfg.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": stream,
            "think": self.cfg.think,
            "options": {
                "temperature": self.cfg.temperature,
                "num_predict": self.cfg.max_tokens,
                "num_ctx": self.cfg.num_ctx,
            },
        }

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        body = self._body(messages, stream=False)
        if json_schema is not None:
            body["format"] = json_schema
        resp = self._client.post("/api/chat", json=body)
        resp.raise_for_status()
        data = resp.json()
        return LLMResponse(
            text=data.get("message", {}).get("content", ""),
            prompt_tokens=int(data.get("prompt_eval_count", 0)),
            completion_tokens=int(data.get("eval_count", 0)),
            model=self.cfg.model,
        )

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        with self._client.stream("POST", "/api/chat", json=self._body(messages, True)) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.strip():
                    continue
                data = json.loads(line)
                delta = data.get("message", {}).get("content", "")
                if delta:
                    yield delta
                if data.get("done"):
                    break


def _split_system(messages: list[ChatMessage]) -> tuple[str, list[dict[str, str]]]:
    system = "\n\n".join(m.content for m in messages if m.role == "system")
    rest = [{"role": m.role, "content": m.content} for m in messages if m.role != "system"]
    return system, rest


class AnthropicLLM:
    """Claude via the Messages API (paid, optional). JSON output is forced with a single
    tool whose input schema is ``json_schema``."""

    _TOOL = "submit_answer"

    def __init__(self, cfg: LLMConfig, api_key: str, client: Any | None = None) -> None:
        self.cfg = cfg
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key, timeout=cfg.timeout_s)
        self._client = client

    @property
    def model(self) -> str:
        return self.cfg.model

    def _kwargs(self, messages: list[ChatMessage]) -> dict[str, Any]:
        system, rest = _split_system(messages)
        kw: dict[str, Any] = {
            "model": self.cfg.model,
            "max_tokens": self.cfg.max_tokens,
            "temperature": self.cfg.temperature,
            "messages": rest,
        }
        if system:
            kw["system"] = system
        return kw

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        kw = self._kwargs(messages)
        if json_schema is not None:
            kw["tools"] = [
                {
                    "name": self._TOOL,
                    "description": "Return the answer.",
                    "input_schema": json_schema,
                }
            ]
            kw["tool_choice"] = {"type": "tool", "name": self._TOOL}
        msg = self._client.messages.create(**kw)
        text = ""
        for block in msg.content:
            if block.type == "tool_use":
                text = json.dumps(block.input, ensure_ascii=False)
                break
            if block.type == "text":
                text += block.text
        return LLMResponse(
            text=text,
            prompt_tokens=int(msg.usage.input_tokens),
            completion_tokens=int(msg.usage.output_tokens),
            model=self.cfg.model,
        )

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        with self._client.messages.stream(**self._kwargs(messages)) as s:
            yield from s.text_stream


class OpenAILLM:
    """OpenAI Chat Completions (paid, optional), ``response_format=json_schema``."""

    def __init__(self, cfg: LLMConfig, api_key: str, client: Any | None = None) -> None:
        self.cfg = cfg
        if client is None:
            import openai

            client = openai.OpenAI(api_key=api_key, timeout=cfg.timeout_s)
        self._client = client

    @property
    def model(self) -> str:
        return self.cfg.model

    def _kwargs(self, messages: list[ChatMessage]) -> dict[str, Any]:
        return {
            "model": self.cfg.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": self.cfg.temperature,
            "max_completion_tokens": self.cfg.max_tokens,
        }

    def generate(
        self, messages: list[ChatMessage], json_schema: dict[str, Any] | None = None
    ) -> LLMResponse:
        kw = self._kwargs(messages)
        if json_schema is not None:
            kw["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": json_schema},
            }
        resp = self._client.chat.completions.create(**kw)
        usage = resp.usage
        return LLMResponse(
            text=resp.choices[0].message.content or "",
            prompt_tokens=int(usage.prompt_tokens) if usage else 0,
            completion_tokens=int(usage.completion_tokens) if usage else 0,
            model=self.cfg.model,
        )

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        for ev in self._client.chat.completions.create(**self._kwargs(messages), stream=True):
            if ev.choices and ev.choices[0].delta.content:
                yield ev.choices[0].delta.content


def build_llm(cfg: LLMConfig, settings: Settings) -> LLM:
    """Return the LLM client for ``cfg.provider``."""
    if cfg.provider == "ollama":
        return OllamaLLM(cfg, settings.ollama_base_url)
    if cfg.provider == "anthropic":
        return AnthropicLLM(cfg, settings.require_secret("anthropic_api_key"))
    if cfg.provider == "openai":
        return OpenAILLM(cfg, settings.require_secret("openai_api_key"))
    raise ValueError(f"unknown llm provider: {cfg.provider!r}")
