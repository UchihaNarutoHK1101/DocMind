"""Markdown parser.

ATX headings (``#`` .. ``######``) become heading blocks; each paragraph, list, table and fenced
code block becomes one block. Markdown has no pages, so every block is on page 1. YAML front
matter is skipped and inline emphasis / link markup is removed from the text.
"""

from __future__ import annotations

import re

from docmind.ingestion.parsers import MIME_MD, clean_text, title_from_filename
from docmind.ingestion.types import Block, ParsedDocument

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^(```|~~~)")
_LIST = re.compile(r"^([-*+]|\d+[.)])\s+")
_TABLE_SEP = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")


def strip_inline(text: str) -> str:
    """Drop emphasis markers, code ticks and link targets; keep the visible text."""
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"\1", text)
    return text.replace("`", "")


def _table_text(lines: list[str]) -> str:
    rows = []
    for ln in lines:
        if _TABLE_SEP.match(ln.strip()):
            continue
        cells = [strip_inline(c.strip()) for c in ln.strip().strip("|").split("|")]
        rows.append(" | ".join(cells))
    return "\n".join(rows)


def _skip_front_matter(lines: list[str]) -> list[str]:
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return lines[i + 1 :]
    return lines


class MarkdownParser:
    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        text = data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
        lines = _skip_front_matter(text.split("\n"))

        blocks: list[Block] = []
        buf: list[str] = []
        kind = "p"

        def flush() -> None:
            nonlocal buf
            if not buf:
                return
            if kind == "code":
                body = "\n".join(buf).strip("\n")
            elif kind == "table":
                body = clean_text(_table_text(buf))
            elif kind == "list":
                body = clean_text("\n".join(strip_inline(ln) for ln in buf))
            else:
                body = clean_text(strip_inline(" ".join(buf)))
            if body.strip():
                blocks.append(Block(text=body, page=1))
            buf = []

        in_code = False
        for raw in lines:
            line = raw.rstrip()
            stripped = line.strip()
            if in_code:
                if _FENCE.match(stripped):
                    flush()
                    in_code = False
                else:
                    buf.append(line)
                continue
            if _FENCE.match(stripped):
                flush()
                in_code, kind = True, "code"
                continue
            heading = _HEADING.match(stripped)
            if heading:
                flush()
                title = clean_text(strip_inline(heading.group(2)))
                if title:
                    blocks.append(Block(text=title, page=1, heading_level=len(heading.group(1))))
                continue
            if not stripped:
                flush()
                continue
            if stripped.startswith("|"):
                new_kind = "table"
            elif _LIST.match(stripped):
                new_kind = "list"
            elif kind == "list" and buf:
                new_kind = "list"  # lazy continuation line of a list item
                buf[-1] = f"{buf[-1]} {stripped}"
                continue
            else:
                new_kind = "p"
            if buf and new_kind != kind:
                flush()
            if not buf:
                kind = new_kind
            buf.append(stripped)
        flush()

        title = next(
            (b.text for b in blocks if b.heading_level == 1), title_from_filename(filename)
        )
        return ParsedDocument(title=title, mime=MIME_MD, page_count=1, blocks=tuple(blocks))
