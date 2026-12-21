"""B3: heading-aware chunking with page ranges, size bounds and overlap."""

from __future__ import annotations

import uuid

import pytest

from docmind.config import ChunkingConfig
from docmind.ingestion.chunker import DocumentMeta, chunk_document, count_tokens
from docmind.ingestion.types import Block, ParsedDocument
from docmind.types import make_chunk_id, sha256_hex

DOC_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
META = DocumentMeta(DOC_ID, 2, "Sổ tay", 1, "department")
CFG = ChunkingConfig(min_tokens=30, max_tokens=60, overlap_tokens=10)


def sentence(i: int, words: int = 9) -> str:
    return " ".join(f"từ{i}_{j}" for j in range(words)) + "."  # words + 1 tokens


def doc(*blocks: Block, title: str = "Sổ tay") -> ParsedDocument:
    pages = max((b.page for b in blocks), default=1)
    return ParsedDocument(title=title, mime="text/markdown", page_count=pages, blocks=blocks)


def H(text: str, level: int, page: int = 1) -> Block:  # noqa: N802
    return Block(text=text, page=page, heading_level=level)


def P(text: str, page: int = 1) -> Block:  # noqa: N802
    return Block(text=text, page=page)


def test_count_tokens() -> None:
    assert count_tokens("") == 0
    assert count_tokens("Nghỉ phép 12 ngày/năm.") == 7  # Nghỉ phép 12 ngày / năm .


def test_ids_meta_and_hash() -> None:
    chunks = chunk_document(doc(H("Sổ tay", 1), H("1. A", 2), P(sentence(0))), META, CFG)
    assert len(chunks) == 1
    c = chunks[0]
    assert c.chunk_id == make_chunk_id(DOC_ID, 2, 0)
    assert (c.ord, c.doc_version, c.title, c.department_id) == (0, 2, "Sổ tay", 1)
    assert c.heading_path == ("1. A",)  # the title heading is not part of the path
    assert c.text.startswith("1. A\n\n")
    assert c.content_hash == sha256_hex(c.text)
    assert c.token_count == count_tokens(c.text)


def test_never_crosses_top_level_heading_and_keeps_pages() -> None:
    d = doc(
        H("Sổ tay", 1),
        P("Lời nói đầu."),
        H("1. A", 2),
        P(sentence(1), page=1),
        H("2. B", 2, page=2),
        P(sentence(2), page=2),
        P(sentence(3), page=3),
    )
    chunks = chunk_document(d, META, CFG)
    assert [c.heading_path for c in chunks] == [(), ("1. A",), ("2. B",)]
    assert chunks[0].text == "Sổ tay\n\nLời nói đầu."  # preamble starts with the title
    assert [(c.page_start, c.page_end) for c in chunks] == [(1, 1), (1, 1), (2, 3)]
    assert [c.ord for c in chunks] == [0, 1, 2]


def test_small_subsections_are_merged_under_their_parent() -> None:
    d = doc(
        H("1. A", 2),
        H("1.1 x", 3),
        P(sentence(1, 5)),
        H("1.2 y", 3),
        P(sentence(2, 5)),
        H("2. B", 2),
        P(sentence(3, 5)),
    )
    chunks = chunk_document(d, META, CFG)
    assert len(chunks) == 2
    assert chunks[0].heading_path == ("1. A",)  # common prefix of the merged subsections
    assert chunks[0].text.splitlines()[0] == "1. A › 1.1 x"
    assert "\n\n1.2 y\n\n" in chunks[0].text


def test_subsection_starts_new_chunk_once_min_reached() -> None:
    d = doc(H("1. A", 2), H("1.1 x", 3), P(sentence(1, 30)), H("1.2 y", 3), P(sentence(2, 5)))
    chunks = chunk_document(d, META, CFG)
    assert [c.heading_path for c in chunks] == [("1. A", "1.1 x"), ("1. A", "1.2 y")]
    assert not chunks[1].text.count(sentence(1, 30))  # no overlap across sections


def test_long_section_is_split_with_overlap_within_bounds() -> None:
    body = " ".join(sentence(i, 7) for i in range(20))  # 20 sentences x 8 tokens
    chunks = chunk_document(doc(H("1. A", 2), P(body)), META, CFG)
    assert len(chunks) > 2
    for c in chunks:
        assert c.token_count <= CFG.max_tokens
        assert c.heading_path == ("1. A",)
        assert c.text.startswith("1. A\n\n")  # heading repeated on continuation chunks
    for prev, nxt in zip(chunks, chunks[1:], strict=False):
        last_sentence = prev.text.rsplit(". ", 1)[-1]
        assert last_sentence in nxt.text  # overlap carries the tail over
    every = " ".join(c.text for c in chunks)
    assert all(sentence(i, 7) in every for i in range(20))  # nothing lost


def test_oversized_sentence_is_split_on_words() -> None:
    giant = " ".join(f"w{i}" for i in range(200))
    chunks = chunk_document(doc(H("1. A", 2), P(giant)), META, CFG)
    assert all(c.token_count <= CFG.max_tokens for c in chunks)
    assert "w0" in chunks[0].text and "w199" in chunks[-1].text


def test_table_rows_stay_whole() -> None:
    rows = "\n".join(f"Hàng {i} | giá trị {i} | ghi chú dài {i}" for i in range(15))
    chunks = chunk_document(doc(H("1. Bảng", 2), P(rows)), META, CFG)
    assert len(chunks) > 1
    for c in chunks:
        for line in c.text.splitlines()[2:]:
            assert line.startswith("Hàng ")


def test_public_chunks_and_empty_document() -> None:
    meta = DocumentMeta(DOC_ID, 1, "T", None, "public")
    chunks = chunk_document(doc(P("Xin chào.")), meta, CFG)
    assert chunks[0].visibility == "public" and chunks[0].department_id is None
    assert chunk_document(doc(H("Only heading", 2)), meta, CFG) == []


@pytest.mark.parametrize("cfg", [ChunkingConfig(), CFG])
def test_deterministic(cfg: ChunkingConfig) -> None:
    d = doc(H("1. A", 2), P(" ".join(sentence(i) for i in range(30))))
    assert chunk_document(d, META, cfg) == chunk_document(d, META, cfg)
