"""B2: parsers keep headings, page numbers and reading order."""

from __future__ import annotations

import io
import json
from pathlib import Path

import docx
import pymupdf
import pytest

from docmind.ingestion.parsers import (
    MIME_DOCX,
    MIME_MD,
    MIME_PDF,
    clean_text,
    mime_for_path,
    parser_for,
)
from docmind.ingestion.types import ParsedDocument

CORPUS = Path("data/sample_corpus")


def _headings(doc: ParsedDocument) -> list[tuple[str, int, int]]:
    return [(b.text, b.page, b.heading_level) for b in doc.blocks if b.heading_level is not None]


def test_parser_for_and_mime() -> None:
    assert mime_for_path(Path("a/B.PDF")) == MIME_PDF
    assert type(parser_for(MIME_PDF)).__name__ == "PdfParser"
    assert type(parser_for(MIME_DOCX)).__name__ == "DocxParser"
    assert type(parser_for(MIME_MD + "; charset=utf-8")).__name__ == "MarkdownParser"
    with pytest.raises(ValueError):
        parser_for("image/png")
    with pytest.raises(ValueError):
        mime_for_path(Path("x.txt"))


def test_clean_text() -> None:
    # NFD "ệ" -> NFC, ligature, non-breaking spaces, blank lines
    assert clean_text("Hotﬁx  ke\u0302\u0323\u00a0x\n\n  y ") == "Hotfix kệ x\ny"


def test_markdown_blocks() -> None:
    md = """---
author: x
---
# Tiêu đề

Đoạn **một** dòng 1
dòng 2 với [link](http://x).

## 1. Mục

- mục a
  tiếp a
- mục b

| Cột A | Cột B |
|---|---|
| 1 | 2 |

```
code  giữ nguyên
```
"""
    doc = parser_for(MIME_MD).parse(md.encode(), "t.md")
    assert doc.title == "Tiêu đề"
    assert doc.page_count == 1
    texts = [(b.text, b.heading_level) for b in doc.blocks]
    assert texts == [
        ("Tiêu đề", 1),
        ("Đoạn một dòng 1 dòng 2 với link.", None),
        ("1. Mục", 2),
        ("- mục a tiếp a\n- mục b", None),
        ("Cột A | Cột B\n1 | 2", None),
        ("code  giữ nguyên", None),
    ]


def test_markdown_title_falls_back_to_filename() -> None:
    doc = parser_for(MIME_MD).parse(b"plain text", "quy-trinh-mua-sam.md")
    assert doc.title == "quy trinh mua sam"


def _make_docx() -> bytes:
    d = docx.Document()
    d.add_heading("Chính sách", level=0)
    d.add_paragraph("Mở đầu")
    d.add_heading("1. Phạm vi", level=1)
    d.add_paragraph("Áp dụng cho mọi người.")
    d.add_paragraph("điểm một", style="List Bullet")
    d.add_paragraph("điểm hai", style="List Bullet")
    d.add_page_break()
    d.add_heading("1.1 Chi tiết", level=2)
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Loại", "Số ngày"
    t.cell(1, 0).text, t.cell(1, 1).text = "Phép năm", "12"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_docx_blocks_and_page_breaks() -> None:
    doc = parser_for(MIME_DOCX).parse(_make_docx(), "x.docx")
    assert doc.title == "Chính sách"
    assert [(b.text, b.page, b.heading_level) for b in doc.blocks] == [
        ("Chính sách", 1, 1),
        ("Mở đầu", 1, None),
        ("1. Phạm vi", 1, 2),
        ("Áp dụng cho mọi người.", 1, None),
        ("điểm một\nđiểm hai", 1, None),
        ("1.1 Chi tiết", 2, 3),
        ("Loại | Số ngày\nPhép năm | 12", 2, None),
    ]
    assert doc.page_count == 2


def _make_pdf() -> bytes:
    pdf = pymupdf.open()
    for i, (head, body) in enumerate(
        [("1. One", "Body text of page one. "), ("2. Two", "Body text of page two. ")], start=1
    ):
        page = pdf.new_page()
        if i == 1:
            page.insert_text((72, 60), "Big Title", fontsize=18)
        page.insert_text((72, 100), head, fontsize=14)
        page.insert_text((72, 130), body * 3, fontsize=11)
        page.insert_text((72, 150), body * 3, fontsize=11)
        page.insert_text((400, 800), f"Trang {i} / 2", fontsize=9)  # footer, dropped
    data: bytes = pdf.tobytes()
    return data


def test_pdf_headings_pages_and_footer() -> None:
    doc = parser_for(MIME_PDF).parse(_make_pdf(), "x.pdf")
    assert doc.page_count == 2
    assert doc.title == "Big Title"
    assert _headings(doc) == [("Big Title", 1, 1), ("1. One", 1, 2), ("2. Two", 2, 2)]
    assert not any("Trang" in b.text for b in doc.blocks)
    assert {b.page for b in doc.blocks if b.heading_level is None} == {1, 2}


def _manifest() -> list[dict[str, object]]:
    data = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    docs: list[dict[str, object]] = data["documents"]
    return docs


@pytest.mark.skipif(not (CORPUS / "manifest.json").exists(), reason="sample corpus missing")
@pytest.mark.parametrize("entry", _manifest(), ids=lambda e: str(e["doc_id"]))
def test_sample_corpus_matches_manifest(entry: dict[str, object]) -> None:
    path = CORPUS / str(entry["path"])
    doc = parser_for(mime_for_path(path)).parse(path.read_bytes(), path.name)
    assert doc.title == entry["title"]
    sections = entry["sections"]
    assert isinstance(sections, list)
    got = [(t, p) for t, p, level in _headings(doc) if level != 1]
    assert [t for t, _ in got] == [s["heading"] for s in sections]
    if entry["format"] == "pdf":
        assert [p for _, p in got] == [s["page_start"] for s in sections]
        assert doc.page_count == entry["num_pages"]
