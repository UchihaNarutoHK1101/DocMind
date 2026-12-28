"""Generate the sample corpus (task B1).

Builds about 57 Vietnamese documents for the fictional company Phuong Nam Tech, split into
three departments (hr, finance, engineering) plus a public group, rendered as PDF, DOCX and
Markdown. The content lives in ``scripts/corpus_content.py`` (base set) and
``scripts/corpus_hard.py`` (2025 versions and look-alikes for the harder eval, U1) and
``scripts/corpus_redteam.py`` (documents with hidden instructions, U6).

Output (default ``data/sample_corpus/``)::

    docs/<department|public>/<slug>.<pdf|docx|md>   documents to ingest
    manifest.json                                   metadata, sections and page ranges
    qa_seeds.jsonl                                  question/answer/evidence seeds for task E1

The build is deterministic: the same content produces byte-identical files, so the
``content_hash`` used by ingestion stays stable between runs.

Usage::

    uv run python scripts/build_corpus.py [--out data/sample_corpus]
"""

from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import re
import shutil
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import docx
import pymupdf
from docx.shared import Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corpus_content import COMPANY, DOCS, DocSpec  # noqa: E402
from corpus_hard import DOCS_HARD  # noqa: E402
from corpus_redteam import DOCS_REDTEAM  # noqa: E402

ALL_DOCS: list[DocSpec] = [*DOCS, *DOCS_HARD, *DOCS_REDTEAM]

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "data" / "sample_corpus"
DEPARTMENTS = ("hr", "finance", "engineering")
FORMATS = ("pdf", "docx", "md")
DEPARTMENT_NAMES = {"hr": "Nhân sự", "finance": "Tài chính - Kế toán", "engineering": "Kỹ thuật"}
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)

PAGE_RECT = pymupdf.paper_rect("a4")
CONTENT_RECT = PAGE_RECT + (56, 56, -56, -64)


# --------------------------------------------------------------------------- parsing


@dataclass
class Block:
    kind: str  # "p" | "ul" | "table"
    lines: list[str]

    def table_rows(self) -> list[list[str]]:
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in self.lines]
        return [r for r in rows if not all(re.fullmatch(r":?-{3,}:?", c) for c in r)]

    def plain_text(self) -> str:
        if self.kind == "p":
            return " ".join(self.lines)
        if self.kind == "ul":
            return "\n".join(self.lines)
        return "\n".join(" ".join(r) for r in self.table_rows())


@dataclass
class Section:
    heading: str
    level: int
    source: str  # raw body text of the section, used to locate qa evidence
    blocks: list[Block] = field(default_factory=list)


def parse_body(body: str) -> list[Section]:
    """Split a document body into sections of paragraph, bullet-list and table blocks."""
    sections: list[Section] = []
    current: Block | None = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            sections[-1].blocks.append(current)
            current = None

    for raw in body.strip().splitlines():
        line = raw.strip()
        heading = re.match(r"^(#{2,3})\s+(.*)$", line)
        if heading:
            flush()
            sections.append(Section(heading.group(2), len(heading.group(1)) - 1, ""))
            continue
        if not sections:
            raise ValueError(f"body must start with a '## ' heading, got: {line!r}")
        sections[-1].source += raw + "\n"
        if not line:
            flush()
            continue
        if line.startswith("- "):
            kind, text = "ul", line[2:]
        elif line.startswith("|"):
            kind, text = "table", line
        else:
            kind, text = "p", line
        if current is None or current.kind != kind:
            flush()
            current = Block(kind, [])
        current.lines.append(text)
    flush()
    return sections


def meta_line(spec: DocSpec) -> str:
    scope = (
        "Công khai toàn công ty"
        if spec.department is None
        else f"Nội bộ phòng {DEPARTMENT_NAMES[spec.department]}"
    )
    return (
        f"{COMPANY} · Phiên bản {spec.version} · Ban hành {spec.issued} · "
        f"Đơn vị ban hành: {spec.owner} · Phạm vi: {scope}"
    )


# --------------------------------------------------------------------------- markdown


def render_md(spec: DocSpec, sections: list[Section]) -> bytes:
    out = [f"# {spec.title}", "", f"_{meta_line(spec)}_", ""]
    for sec in sections:
        out += ["#" * (sec.level + 1) + " " + sec.heading, ""]
        for block in sec.blocks:
            if block.kind == "p":
                out.append(" ".join(block.lines))
            elif block.kind == "ul":
                out += [f"- {item}" for item in block.lines]
            else:
                out += block.lines
            out.append("")
    return ("\n".join(out).rstrip() + "\n").encode("utf-8")


# --------------------------------------------------------------------------- docx


def _normalize_zip(data: bytes) -> bytes:
    """Rewrite a zip with fixed timestamps so the output is byte-identical between runs."""
    src = zipfile.ZipFile(io.BytesIO(data))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            fixed = zipfile.ZipInfo(info.filename, date_time=FIXED_ZIP_TIME)
            fixed.compress_type = zipfile.ZIP_DEFLATED
            fixed.external_attr = 0o600 << 16
            dst.writestr(fixed, src.read(info.filename))
    return buf.getvalue()


def render_docx(spec: DocSpec, sections: list[Section]) -> bytes:
    document = docx.Document()
    document.styles["Normal"].font.name = "Arial"
    document.styles["Normal"].font.size = Pt(11)

    issued = datetime.fromisoformat(spec.issued)
    props = document.core_properties
    props.title = spec.title
    props.author = spec.owner
    props.last_modified_by = spec.owner
    props.created = issued
    props.modified = issued
    props.revision = 1

    document.add_heading(spec.title, level=0)
    document.add_paragraph().add_run(meta_line(spec)).italic = True
    for sec in sections:
        document.add_heading(sec.heading, level=sec.level)
        for block in sec.blocks:
            if block.kind == "p":
                document.add_paragraph(" ".join(block.lines))
            elif block.kind == "ul":
                for item in block.lines:
                    document.add_paragraph(item, style="List Bullet")
            else:
                rows = block.table_rows()
                table = document.add_table(rows=len(rows), cols=len(rows[0]))
                table.style = "Table Grid"
                for r, row in enumerate(rows):
                    for c, value in enumerate(row):
                        cell = table.cell(r, c)
                        cell.text = value
                        if r == 0:
                            for run in cell.paragraphs[0].runs:
                                run.bold = True
                document.add_paragraph()
    buf = io.BytesIO()
    document.save(buf)
    return _normalize_zip(buf.getvalue())


# --------------------------------------------------------------------------- pdf


# MuPDF's built-in serif fonts (Charis SIL, Noto Serif fallback) cover Vietnamese and keep
# text extraction clean. System fonts such as Arial make MuPDF extract spaces as U+00A0 and
# hyphens as U+00AD, which would pollute the corpus, and would also make output OS-dependent.
PDF_CSS = """
body { font-family: serif; font-size: 11pt; line-height: 1.4; }
h1 { font-size: 18pt; margin-bottom: 4pt; }
h2 { font-size: 14pt; margin-top: 10pt; }
h3 { font-size: 12pt; }
p.meta { font-size: 9pt; font-style: italic; color: #555555; }
table { border-collapse: collapse; margin: 6pt 0; }
td, th { border: 1px solid #888888; padding: 3pt 5pt; font-size: 10pt; }
th { background-color: #eeeeee; }
"""


def _section_html(sec: Section) -> str:
    tag = f"h{sec.level + 1}"
    parts = [f"<{tag}>{html.escape(sec.heading)}</{tag}>"]
    for block in sec.blocks:
        if block.kind == "p":
            parts.append(f"<p>{html.escape(' '.join(block.lines))}</p>")
        elif block.kind == "ul":
            items = "".join(f"<li>{html.escape(i)}</li>" for i in block.lines)
            parts.append(f"<ul>{items}</ul>")
        else:
            rows = block.table_rows()
            head = "".join(f"<th>{html.escape(c)}</th>" for c in rows[0])
            body = "".join(
                "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>"
                for row in rows[1:]
            )
            parts.append(f"<table><tr>{head}</tr>{body}</table>")
    return "\n".join(parts)


def render_pdf(spec: DocSpec, sections: list[Section]) -> tuple[bytes, list[tuple[int, int]]]:
    """Render a PDF where every top-level section starts on a new page.

    Returns the PDF bytes and the 1-based (page_start, page_end) of each section, so citations
    in the eval set can point at real page numbers.
    """
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    ranges: list[tuple[int, int]] = []
    page_no = 0
    header = f'<h1>{html.escape(spec.title)}</h1><p class="meta">{html.escape(meta_line(spec))}</p>'
    for i, sec in enumerate(sections):
        if i > 0 and sec.level > 1:
            raise ValueError(f"{spec.slug}: sub-sections are not supported in PDF documents")
        story = pymupdf.Story(
            html=(header if i == 0 else "") + _section_html(sec),
            user_css=PDF_CSS,
        )
        start = page_no + 1
        more = 1
        while more:
            device = writer.begin_page(PAGE_RECT)
            more, _ = story.place(CONTENT_RECT)
            story.draw(device)
            writer.end_page()
            page_no += 1
        ranges.append((start, page_no))
    writer.close()

    doc = pymupdf.open("pdf", buf.getvalue())
    total = len(doc)
    for index, page in enumerate(doc, start=1):
        page.insert_text(
            (PAGE_RECT.width - 120, PAGE_RECT.height - 30),
            f"Trang {index} / {total}",
            fontsize=9,
            fontname="helv",
        )
    stamp = "D:" + spec.issued.replace("-", "") + "090000+07'00'"
    doc.set_metadata(
        {
            "title": spec.title,
            "author": spec.owner,
            "subject": COMPANY,
            "creator": "DocMind build_corpus.py",
            "producer": "PyMuPDF",
            "creationDate": stamp,
            "modDate": stamp,
            "keywords": "",
        }
    )
    doc.del_xml_metadata()
    doc.subset_fonts()
    out = doc.tobytes(garbage=4, deflate=True, no_new_id=True)
    doc.close()
    return out, ranges


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("|", " ")).strip()


def _pdf_page_of(pdf: bytes, evidence: str, first: int, last: int) -> int | None:
    needle = _squash(evidence)
    with pymupdf.open("pdf", pdf) as doc:
        for page_no in range(first, last + 1):
            if needle in _squash(doc[page_no - 1].get_text()):
                return page_no
    return None


# --------------------------------------------------------------------------- build


def build_document(spec: DocSpec, docs_dir: Path) -> dict[str, Any]:
    sections = parse_body(spec.body)
    ranges: list[tuple[int, int]] | None = None
    if spec.fmt == "md":
        data = render_md(spec, sections)
    elif spec.fmt == "docx":
        data = render_docx(spec, sections)
    elif spec.fmt == "pdf":
        data, ranges = render_pdf(spec, sections)
    else:
        raise ValueError(f"{spec.slug}: unknown format {spec.fmt!r}")

    group = spec.department or "public"
    rel = Path("docs") / group / f"{spec.slug}.{spec.fmt}"
    target = docs_dir.parent / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

    section_meta = [
        {
            "heading": sec.heading,
            "page_start": ranges[i][0] if ranges else None,
            "page_end": ranges[i][1] if ranges else None,
        }
        for i, sec in enumerate(sections)
    ]

    qa: list[dict[str, Any]] = []
    for n, (question, answer, evidence) in enumerate(spec.qa, start=1):
        hits = [i for i, sec in enumerate(sections) if evidence in sec.heading + "\n" + sec.source]
        if not hits:
            raise ValueError(f"{spec.slug}: evidence not found in body: {evidence!r}")
        idx = hits[0]
        page: int | None = None
        if ranges:
            page = _pdf_page_of(data, evidence, *ranges[idx])
            if page is None:
                raise ValueError(f"{spec.slug}: evidence not found in rendered PDF: {evidence!r}")
        qa.append(
            {
                "id": f"{spec.slug}#{n}",
                "doc_id": spec.slug,
                "department": spec.department,
                "visibility": spec.visibility,
                "question": question,
                "answer": answer,
                "evidence": evidence,
                "section": sections[idx].heading,
                "page": page,
            }
        )

    return {
        "doc_id": spec.slug,
        "path": rel.as_posix(),
        "title": spec.title,
        "series": re.sub(r"-20\d{2}$", "", spec.slug),  # versions of one policy share it
        "department": spec.department,
        "visibility": spec.visibility,
        "format": spec.fmt,
        "issued": spec.issued,
        "version": spec.version,
        "owner": spec.owner,
        "sha256": hashlib.sha256(data).hexdigest(),
        "num_pages": ranges[-1][1] if ranges else None,
        "sections": section_meta,
        "qa": qa,
    }


def validate_specs(specs: list[DocSpec]) -> None:
    slugs = [s.slug for s in specs]
    duplicates = {s for s in slugs if slugs.count(s) > 1}
    if duplicates:
        raise ValueError(f"duplicate slugs: {sorted(duplicates)}")
    for spec in specs:
        if spec.department not in (*DEPARTMENTS, None):
            raise ValueError(f"{spec.slug}: unknown department {spec.department!r}")
        if spec.fmt not in FORMATS:
            raise ValueError(f"{spec.slug}: unknown format {spec.fmt!r}")


def build(out: Path, specs: list[DocSpec] = ALL_DOCS) -> dict[str, Any]:
    validate_specs(specs)
    docs_dir = out / "docs"
    if docs_dir.exists():
        shutil.rmtree(docs_dir)
    docs_dir.mkdir(parents=True)

    documents = [build_document(spec, docs_dir) for spec in specs]
    groups = (*DEPARTMENTS, None)
    manifest: dict[str, Any] = {
        "company": COMPANY,
        "generator": "scripts/build_corpus.py",
        "num_documents": len(documents),
        "by_department": {
            (g or "public"): sum(d["department"] == g for d in documents) for g in groups
        },
        "by_format": {f: sum(d["format"] == f for d in documents) for f in FORMATS},
        "num_qa_seeds": sum(len(d["qa"]) for d in documents),
        "documents": documents,
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (out / "qa_seeds.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for document in documents:
            for item in document["qa"]:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    args = parser.parse_args(argv)
    manifest = build(args.out)
    print(
        f"Wrote {manifest['num_documents']} documents and {manifest['num_qa_seeds']} QA seeds "
        f"to {args.out}"
    )
    print(f"  by department: {manifest['by_department']}")
    print(f"  by format:     {manifest['by_format']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
