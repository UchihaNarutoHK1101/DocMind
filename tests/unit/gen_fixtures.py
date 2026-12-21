"""Fixture chunks shared by the generation unit tests."""

import uuid

from docmind.types import Chunk, ScoredChunk, make_chunk_id, sha256_hex


def chunk(text: str, title: str = "Quy chế nhân sự", page: int = 1) -> Chunk:
    doc = uuid.uuid5(uuid.NAMESPACE_URL, title)
    return Chunk(
        chunk_id=make_chunk_id(doc, 1, page), document_id=doc, ord=page, doc_version=1,
        title=title, department_id=1, heading_path=("Chương 2", "Điều 5. Nghỉ phép"),
        page_start=page, page_end=page, text=text, token_count=len(text.split()),
        content_hash=sha256_hex(text),
    )  # fmt: skip


def scored(text: str, score: float = 0.9, stage: str = "rerank", page: int = 1) -> ScoredChunk:
    return ScoredChunk(chunk=chunk(text, page=page), score=score, stage=stage)  # type: ignore[arg-type]


CONTEXTS = [
    scored("Nhân viên chính thức được nghỉ phép năm 12 ngày.", page=3),
    scored("Mỗi 5 năm thâm niên được cộng thêm 1 ngày phép.", page=4),
]
