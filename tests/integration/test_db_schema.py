"""Round-trip the core rows through the migrated schema."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from docmind.db.models import Chunk, Department, Document, Source, User, Visibility

pytestmark = pytest.mark.integration


def _doc(db: Session) -> Document:
    hr = Department(name="HR-test")
    src = Source(kind="local", name="t")
    db.add_all([hr, src])
    db.flush()
    doc = Document(
        source_id=src.id, external_id="a.pdf", title="A", mime="application/pdf",
        department_id=hr.id, content_hash="0" * 64,
    )  # fmt: skip
    db.add(doc)
    db.flush()
    return doc


def test_user_departments_and_chunks(db: Session) -> None:
    doc = _doc(db)
    user = User(email="t@example.com", password_hash="x", departments=[doc.department])  # type: ignore[list-item]
    db.add(user)
    db.add(Chunk(
        id=uuid.uuid4(), document_id=doc.id, ord=0, page_start=1, page_end=2,
        heading_path=["Chương 1", "Điều 2"], text="xin chào", token_count=2,
        content_hash="1" * 64,
    ))  # fmt: skip
    db.flush()
    got = db.scalars(select(Chunk).where(Chunk.document_id == doc.id)).one()
    assert got.heading_path == ["Chương 1", "Điều 2"]
    assert user.department_ids == [doc.department_id]


def test_duplicate_external_id_rejected(db: Session) -> None:
    doc = _doc(db)
    db.add(Document(
        source_id=doc.source_id, external_id="a.pdf", title="B", mime="x",
        visibility=Visibility.PUBLIC, content_hash="2" * 64,
    ))  # fmt: skip
    with pytest.raises(IntegrityError):
        db.flush()


def test_department_doc_requires_department(db: Session) -> None:
    src = Source(kind="upload")
    db.add(src)
    db.flush()
    db.add(Document(source_id=src.id, external_id="x", title="x", mime="x", content_hash="3" * 64))
    with pytest.raises(IntegrityError):
        db.flush()
