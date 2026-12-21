"""LLM clients (task C3). Owner: group C.

Providers (``AppConfig.llm.provider``): ``ollama`` (Qwen 3 on the host, default),
``anthropic`` (Claude Haiku / Sonnet, paid), ``openai`` (paid).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Literal, Protocol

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


def build_llm(cfg: LLMConfig, settings: Settings) -> LLM:
    raise NotImplementedError("C3")
