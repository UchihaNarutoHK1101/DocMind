"""Build the prompt from numbered contexts and parse the ``Answer`` (task C3). Owner: group C.

Prompts live in ``generation/prompts/*.md`` and are versioned (``<!-- prompt vN -->``).
A prompt file has ``## <section>`` headings; ``answer.md`` has ``system`` and ``user``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from docmind.generation.llm import LLM, ChatMessage
from docmind.generation.schemas import Answer, Citation, Usage
from docmind.types import ScoredChunk

PROMPTS_DIR = Path(__file__).parent / "prompts"
# Line the streaming prompt asks the model to start with when it cannot answer.
REFUSAL_MARKER = "KHÔNG ĐỦ CĂN CỨ"
_MARKER_RE = re.compile(r"\[(\d{1,3})\]")
_VERSION_RE = re.compile(r"<!--\s*prompt\s+(v\d+)")


@cache
def load_prompt(name: str) -> dict[str, str]:
    """Sections of ``prompts/<name>.md`` keyed by ``## <section>`` heading."""
    text = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    m = _VERSION_RE.search(text)
    sections["_version"] = m.group(1) if m else "v0"
    for part in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        head, _, body = part.partition("\n")
        sections[head.strip()] = body.strip()
    return sections


def format_contexts(contexts: Sequence[ScoredChunk]) -> str:
    """``[n] <title> › <heading> (trang a–b)`` then the chunk text, one block per context."""
    blocks = []
    for n, sc in enumerate(contexts, start=1):
        ch = sc.chunk
        pages = (
            f"trang {ch.page_start}"
            if ch.page_start == ch.page_end
            else (f"trang {ch.page_start}–{ch.page_end}")
        )
        head = " › ".join([ch.title, *ch.heading_path])
        blocks.append(f"[{n}] {head} ({pages})\n{ch.text.strip()}")
    return "\n\n".join(blocks)


def build_messages(
    query: str, contexts: Sequence[ScoredChunk], prompt: str = "answer"
) -> list[ChatMessage]:
    p = load_prompt(prompt)
    system = p["system"].replace("{refusal_marker}", REFUSAL_MARKER)
    user = (
        p["user"]
        .replace("{contexts}", format_contexts(contexts))
        .replace("{question}", query.strip())
    )
    return [ChatMessage("system", system), ChatMessage("user", user)]


def answer_json_schema() -> dict[str, Any]:
    """JSON schema for ``Answer`` without titles (smaller, accepted by Ollama/OpenAI/Claude)."""
    schema = Answer.model_json_schema()

    def strip(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node

    out: dict[str, Any] = strip(schema)
    out["additionalProperties"] = False
    return out


def markers_in(text: str) -> list[int]:
    """Distinct ``[n]`` markers in order of first appearance."""
    seen: list[int] = []
    for m in _MARKER_RE.finditer(text):
        n = int(m.group(1))
        if n not in seen:
            seen.append(n)
    return seen


def _loads_answer(raw: str) -> Answer | None:
    try:
        return Answer.model_validate_json(raw)
    except ValidationError:
        pass
    m = re.search(r"\{.*\}", raw, flags=re.DOTALL)  # JSON wrapped in prose or a code fence
    if not m:
        return None
    try:
        return Answer.model_validate(json.loads(m.group(0)))
    except (ValueError, ValidationError):
        return None


def parse_answer(text: str, n_contexts: int) -> Answer:
    """Parse the model's JSON into ``Answer``; fall back to a refusal on garbage.

    Citations are the union of the ``citations`` field and the ``[n]`` markers in the text,
    restricted to 1..n_contexts.
    """
    ans = _loads_answer(text.strip())
    if ans is None:
        return Answer(answer="", citations=[], answerable=False, confidence="low")
    cited = [n for n in [*ans.citations, *markers_in(ans.answer)] if 1 <= n <= n_contexts]
    return ans.model_copy(update={"citations": list(dict.fromkeys(cited))})


def answer_from_text(text: str, n_contexts: int) -> Answer:
    """Build an ``Answer`` from streamed plain text (``answer_stream`` prompt)."""
    body = text.strip()
    if not body or body.upper().startswith(REFUSAL_MARKER):
        return Answer(answer=body, citations=[], answerable=False, confidence="low")
    cited = [n for n in markers_in(body) if 1 <= n <= n_contexts]
    return Answer(answer=body, citations=cited, answerable=bool(cited), confidence="medium")


class Answerer:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def answer(self, query: str, contexts: Sequence[ScoredChunk]) -> tuple[Answer, Usage]:
        """Ask the LLM for a JSON ``Answer`` over contexts numbered [1]..[n]."""
        resp = self.llm.generate(build_messages(query, contexts), json_schema=answer_json_schema())
        usage = Usage(prompt_tokens=resp.prompt_tokens, completion_tokens=resp.completion_tokens)
        return parse_answer(resp.text, len(contexts)), usage

    def stream(self, query: str, contexts: Sequence[ScoredChunk]) -> Iterator[str]:
        """Stream answer text deltas (the API wraps them as ``TokenEvent``).

        Use ``answer_from_text`` on the joined deltas to get the final ``Answer``.
        """
        yield from self.llm.stream(build_messages(query, contexts, prompt="answer_stream"))


def resolve_citations(answer: Answer, contexts: Sequence[ScoredChunk]) -> list[Citation]:
    """Map ``answer.citations`` (1-based) to ``Citation`` objects; drop out-of-range ones."""
    out: list[Citation] = []
    for n in dict.fromkeys(answer.citations):
        if not 1 <= n <= len(contexts):
            continue
        ch = contexts[n - 1].chunk
        out.append(
            Citation(
                n=n,
                chunk_id=ch.chunk_id,
                document_id=ch.document_id,
                title=ch.title,
                page_start=ch.page_start,
                page_end=ch.page_end,
                heading_path=ch.heading_path,
                snippet=ch.text,
            )
        )
    return out
