"""Heading-aware chunker (task B3). Owner: group B.

300-600 tokens (``ChunkingConfig``), overlap 50, never crosses a top-level heading, keeps
``heading_path`` and ``page_start``/``page_end``.

How it works:

* The document title heading (the first heading, when it equals the title) is not part of
  ``heading_path``; it is stored on every chunk as ``Chunk.title`` already.
* "Top-level" is the shallowest heading level left after that (``##`` in Markdown, ``Heading 1``
  in DOCX). A chunk never spans two top-level sections, so a citation never mixes them. Text
  before the first top-level heading (the preamble) is its own group.
* Inside a top-level section, blocks are split into sentence-sized units (table and list rows
  stay whole lines) and packed greedily up to ``max_tokens``. A sub-heading starts a new chunk
  only once the current one has reached ``min_tokens``, so small subsections are merged.
  Short top-level sections stay short: sections are never merged across a top-level heading.
* When a section is too long for one chunk, the next chunk repeats the last
  ``overlap_tokens`` of the previous one.
* Each chunk starts with its heading line(s), so the heading is embedded with the text; the
  preamble chunk starts with the document title.

Token counts are an estimate (words plus punctuation marks), not a specific model's tokenizer,
so no model name is hard-coded here. For Vietnamese it is close to one token per syllable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from docmind.config import ChunkingConfig
from docmind.ingestion.types import ParsedDocument
from docmind.types import Chunk, Visibility, make_chunk_id, sha256_hex

HEADING_SEPARATOR = " › "
_TOKEN = re.compile(r"\w+|[^\w\s]")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+(?=\S)")


@dataclass(frozen=True)
class DocumentMeta:
    """What the chunker needs to stamp on every chunk (from the ``documents`` row)."""

    document_id: UUID
    doc_version: int
    title: str
    department_id: int | None
    visibility: Visibility
    series: str | None = None


def count_tokens(text: str) -> int:
    """Token estimate used for chunk sizing and ``token_count``: words plus punctuation."""
    return len(_TOKEN.findall(text))


@dataclass(frozen=True)
class _Unit:
    text: str
    tokens: int
    page: int
    block: int  # index of the source block; units of one block are joined by ``sep``
    sep: str  # " " between sentences of a paragraph, "\n" between table / list rows
    section: int  # index of the (sub)section the unit belongs to
    path: tuple[str, ...]


def _split_long(text: str, limit: int) -> list[str]:
    """Split a unit that alone exceeds ``limit`` tokens on word boundaries."""
    words = text.split()
    pieces: list[str] = []
    cur: list[str] = []
    cur_tokens = 0
    for w in words:
        t = count_tokens(w)
        if cur and cur_tokens + t > limit:
            pieces.append(" ".join(cur))
            cur, cur_tokens = [], 0
        cur.append(w)
        cur_tokens += t
    if cur:
        pieces.append(" ".join(cur))
    return pieces


def _block_units(text: str, limit: int) -> list[tuple[str, str]]:
    """(unit text, separator) pairs for one block."""
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if len(lines) > 1:  # table, list or code: keep rows whole
        parts, sep = lines, "\n"
    else:
        parts, sep = [p for p in _SENTENCE_END.split(text.strip()) if p], " "
    out: list[tuple[str, str]] = []
    for part in parts:
        if count_tokens(part) > limit:
            out.extend((p, " ") for p in _split_long(part, limit))
        else:
            out.append((part, sep))
    return out


def _heading_lines(prev: tuple[str, ...] | None, path: tuple[str, ...]) -> list[str]:
    """Heading lines to print before a unit whose section path is ``path``."""
    if prev is None:  # first unit of a chunk: the whole path on one line
        return [HEADING_SEPARATOR.join(path)] if path else []
    common = 0
    while common < min(len(prev), len(path)) and prev[common] == path[common]:
        common += 1
    return list(path[common:])


def _render(units: list[_Unit], preamble_title: str | None) -> str:
    parts: list[str] = []
    if preamble_title:
        parts.append(preamble_title)
    prev_path: tuple[str, ...] | None = None
    prev_unit: _Unit | None = None
    for u in units:
        if prev_unit is None or u.section != prev_unit.section:
            heads = _heading_lines(prev_path, u.path)
            parts.extend(heads)
            parts.append(u.text)
            prev_path = u.path
        elif u.block == prev_unit.block:
            parts[-1] = f"{parts[-1]}{u.sep}{u.text}"
        else:
            parts.append(u.text)
        prev_unit = u
    return "\n\n".join(p for p in parts if p)


def _common_prefix(paths: list[tuple[str, ...]]) -> tuple[str, ...]:
    first = paths[0]
    n = len(first)
    for p in paths[1:]:
        n = min(n, len(p))
        for i in range(n):
            if p[i] != first[i]:
                n = i
                break
    return first[:n]


def _overlap_tail(units: list[_Unit], budget: int, next_section: int) -> list[_Unit]:
    """Trailing units of the previous chunk (same section) worth at most ``budget`` tokens."""
    if budget <= 0:
        return []
    tail: list[_Unit] = []
    total = 0
    for u in reversed(units):
        if u.section != next_section or total + u.tokens > budget:
            break
        tail.insert(0, u)
        total += u.tokens
    if tail or not units or units[-1].section != next_section or units[-1].sep == "\n":
        return tail
    # The last sentence alone is longer than the budget: keep its last words (never for table
    # or list rows, which stay whole).
    last = units[-1]
    words = last.text.split()
    kept: list[str] = []
    for w in reversed(words):
        if count_tokens(" ".join([w, *kept])) > budget:
            break
        kept.insert(0, w)
    if not kept:
        return []
    text = " ".join(kept)
    return [
        _Unit(text, count_tokens(text), last.page, last.block, last.sep, last.section, last.path)
    ]


def _pack(units: list[_Unit], cfg: ChunkingConfig, preamble: str | None) -> list[list[_Unit]]:
    """Greedy packing of one top-level group into chunks, sized on the rendered text."""

    def size(us: list[_Unit]) -> int:
        return count_tokens(_render(us, preamble))

    chunks: list[list[_Unit]] = []
    cur: list[_Unit] = []
    for u in units:
        if cur:
            too_big = size([*cur, u]) > cfg.max_tokens
            section_break = u.section != cur[-1].section and size(cur) >= cfg.min_tokens
            if too_big or section_break:
                chunks.append(cur)
                cur = _overlap_tail(cur, cfg.overlap_tokens, u.section) if too_big else []
                while cur and size([*cur, u]) > cfg.max_tokens:
                    cur.pop(0)  # keep the overlap small enough for the new unit to fit
        cur.append(u)
    if cur:
        chunks.append(cur)
    return chunks


def chunk_document(doc: ParsedDocument, meta: DocumentMeta, cfg: ChunkingConfig) -> list[Chunk]:
    """Split into ``Chunk``s with ids from ``make_chunk_id(document_id, version, ord)``."""
    blocks = list(doc.blocks)
    titles = {doc.title.strip(), meta.title.strip()}
    first_heading = next((i for i, b in enumerate(blocks) if b.heading_level is not None), None)
    if first_heading is not None and blocks[first_heading].text.strip() in titles:
        blocks.pop(first_heading)

    levels = [b.heading_level for b in blocks if b.heading_level is not None]
    top_level = min(levels) if levels else None
    # Leave room for heading lines and the title line inside max_tokens.
    unit_limit = max(cfg.max_tokens - 64, cfg.max_tokens // 2, 1)

    groups: list[list[_Unit]] = [[]]  # groups[0] is the preamble
    stack: dict[int, str] = {}
    section = 0
    path: tuple[str, ...] = ()
    for bi, block in enumerate(blocks):
        if block.heading_level is not None:
            level = block.heading_level
            stack = {k: v for k, v in stack.items() if k < level}
            stack[level] = block.text.strip()
            path = tuple(stack[k] for k in sorted(stack))
            section += 1
            if level == top_level:
                groups.append([])
            continue
        for text, sep in _block_units(block.text, unit_limit):
            groups[-1].append(_Unit(text, count_tokens(text), block.page, bi, sep, section, path))

    chunks: list[Chunk] = []
    for gi, group in enumerate(groups):
        if not group:
            continue
        preamble = meta.title if gi == 0 else None
        for units in _pack(group, cfg, preamble):
            text = _render(units, preamble)
            ord_ = len(chunks)
            chunks.append(
                Chunk(
                    chunk_id=make_chunk_id(meta.document_id, meta.doc_version, ord_),
                    document_id=meta.document_id,
                    ord=ord_,
                    doc_version=meta.doc_version,
                    title=meta.title,
                    department_id=meta.department_id,
                    visibility=meta.visibility,
                    series=meta.series,
                    heading_path=_common_prefix([u.path for u in units]),
                    page_start=min(u.page for u in units),
                    page_end=max(u.page for u in units),
                    text=text,
                    token_count=count_tokens(text),
                    content_hash=sha256_hex(text),
                )
            )
    return chunks
