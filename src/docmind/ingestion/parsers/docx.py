"""DOCX parser via python-docx.

Walks the body in document order (paragraphs and tables interleaved). ``Title`` style is
heading level 1 and ``Heading N`` is level N + 1, matching Markdown's ``#`` / ``##``.
Consecutive list paragraphs form one block; a table is one block with one line per row and
cells joined by `` | ``. DOCX has no fixed pages: explicit page breaks and Word's
``lastRenderedPageBreak`` markers advance the page counter, otherwise everything is page 1.
"""

from __future__ import annotations

import io
import re
from typing import Any

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from docmind.ingestion.parsers import MIME_DOCX, clean_text, title_from_filename
from docmind.ingestion.types import Block, ParsedDocument

_HEADING_STYLE = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


def _style_name(paragraph: Paragraph) -> str:
    style = paragraph.style
    return (style.name or "") if style is not None else ""


def _heading_level(style_name: str) -> int | None:
    if style_name.lower() == "title":
        return 1
    m = _HEADING_STYLE.match(style_name.strip())
    return min(int(m.group(1)) + 1, 6) if m else None


def _page_breaks(element: Any) -> int:
    count = 0
    for node in element.iter():
        is_break = node.tag == qn("w:br") and node.get(qn("w:type")) == "page"
        if is_break or node.tag == qn("w:lastRenderedPageBreak"):
            count += 1
    return count


def _table_text(table: Table) -> str:
    rows: list[str] = []
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            text = clean_text(cell.text).replace("\n", " ")
            if not cells or cells[-1] != text:  # merged cells repeat their text
                cells.append(text)
        if any(cells):
            rows.append(" | ".join(cells))
    return "\n".join(rows)


class DocxParser:
    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        document = docx.Document(io.BytesIO(data))
        blocks: list[Block] = []
        page = 1
        list_buf: list[str] = []
        list_page = 1

        def flush_list() -> None:
            nonlocal list_buf
            if list_buf:
                blocks.append(Block(text="\n".join(list_buf), page=list_page))
                list_buf = []

        for child in document.element.body.iterchildren():
            if child.tag == qn("w:p"):
                para = Paragraph(child, document)
                breaks = _page_breaks(child)
                text = clean_text(para.text).replace("\n", " ")
                if text:
                    style = _style_name(para)
                    level = _heading_level(style)
                    is_list = level is None and (
                        "list" in style.lower() or child.find(".//" + qn("w:numPr")) is not None
                    )
                    if is_list:
                        if not list_buf:
                            list_page = page
                        list_buf.append(text)
                    else:
                        flush_list()
                        blocks.append(Block(text=text, page=page, heading_level=level))
                page += breaks
            elif child.tag == qn("w:tbl"):
                flush_list()
                text = _table_text(Table(child, document))
                if text:
                    blocks.append(Block(text=text, page=page))
                page += _page_breaks(child)
        flush_list()

        props_title = (document.core_properties.title or "").strip()
        title = props_title or next(
            (b.text for b in blocks if b.heading_level == 1), title_from_filename(filename)
        )
        page_count = max([b.page for b in blocks], default=1)
        return ParsedDocument(
            title=title, mime=MIME_DOCX, page_count=page_count, blocks=tuple(blocks)
        )
