"""PDF parser via PyMuPDF; keeps the 1-based page of every block.

Headings are found by font size: the body size is the most common size by character count,
and every larger size used by short lines is a heading level (largest = level 1, the title).
Lines of one text block that share a baseline are table cells, joined by `` | ``; consecutive
table-row blocks on a page are merged into one table block. Page-number footers
("Trang 2 / 4", "Page 2 of 4", a bare "2") are dropped.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

import pymupdf

from docmind.ingestion.parsers import MIME_PDF, clean_text, title_from_filename
from docmind.ingestion.types import Block, ParsedDocument

_PAGE_NUMBER = re.compile(r"^(trang|page)?\s*\d+\s*((/|of|trên)\s*\d+)?$", re.IGNORECASE)
_MAX_HEADING_CHARS = 200
_SAME_ROW_PT = 2.0


@dataclass
class _Line:
    text: str
    size: float
    x: float
    y: float


@dataclass
class _RawBlock:
    page: int
    lines: list[_Line]

    @property
    def size(self) -> float:
        return max(ln.size for ln in self.lines)

    def rows(self) -> list[list[_Line]]:
        rows: list[list[_Line]] = []
        for ln in sorted(self.lines, key=lambda ln: (ln.y, ln.x)):
            if rows and abs(rows[-1][0].y - ln.y) <= _SAME_ROW_PT:
                rows[-1].append(ln)
            else:
                rows.append([ln])
        return [sorted(r, key=lambda ln: ln.x) for r in rows]

    @property
    def is_table(self) -> bool:
        return any(len(r) > 1 for r in self.rows())

    def text(self) -> str:
        if self.is_table:
            return "\n".join(" | ".join(ln.text for ln in row) for row in self.rows())
        return " ".join(ln.text for ln in self.lines)


def _extract(doc: Any) -> list[_RawBlock]:
    out: list[_RawBlock] = []
    for pno in range(1, doc.page_count + 1):
        page = doc[pno - 1]
        data: dict[str, Any] = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
        for block in data["blocks"]:
            if block.get("type") != 0:
                continue
            lines: list[_Line] = []
            for line in block["lines"]:
                spans = [s for s in line["spans"] if s["text"].strip()]
                if not spans:
                    continue
                text = clean_text("".join(s["text"] for s in line["spans"]))
                if not text or _PAGE_NUMBER.match(text):
                    continue
                size = round(max(s["size"] for s in spans) * 2) / 2
                lines.append(_Line(text, size, line["bbox"][0], line["bbox"][1]))
            if lines:
                out.append(_RawBlock(pno, lines))
    return out


def _heading_levels(blocks: list[_RawBlock]) -> dict[float, int]:
    chars: Counter[float] = Counter()
    for b in blocks:
        for ln in b.lines:
            chars[ln.size] += len(ln.text)
    if not chars:
        return {}
    body = chars.most_common(1)[0][0]
    sizes = {
        b.size
        for b in blocks
        if b.size > body + 0.5 and len(b.text()) <= _MAX_HEADING_CHARS and not b.is_table
    }
    return {size: min(i + 1, 6) for i, size in enumerate(sorted(sizes, reverse=True))}


class PdfParser:
    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        with pymupdf.open(stream=data, filetype="pdf") as doc:  # type: ignore[no-untyped-call]
            raw = _extract(doc)
            page_count = max(doc.page_count, 1)
            meta_title = ((doc.metadata or {}).get("title") or "").strip()

        levels = _heading_levels(raw)
        blocks: list[Block] = []
        prev_table = False
        for b in raw:
            text = b.text()
            level = levels.get(b.size) if len(text) <= _MAX_HEADING_CHARS else None
            if level is not None and not b.is_table:
                blocks.append(Block(text=text, page=b.page, heading_level=level))
                prev_table = False
                continue
            is_table = b.is_table
            last = blocks[-1] if blocks else None
            if is_table and prev_table and last is not None and last.page == b.page:
                blocks[-1] = Block(text=f"{last.text}\n{text}", page=last.page)
            else:
                blocks.append(Block(text=text, page=b.page))
            prev_table = is_table

        title = meta_title or next(
            (b.text for b in blocks if b.heading_level == 1), title_from_filename(filename)
        )
        return ParsedDocument(
            title=title, mime=MIME_PDF, page_count=page_count, blocks=tuple(blocks)
        )
