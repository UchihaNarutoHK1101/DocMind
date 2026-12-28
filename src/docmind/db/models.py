"""SQLAlchemy models (PLAN.md › Data model).

Tables: departments, users, user_departments, sources, documents, chunks, jobs,
conversations, messages, audit_log.

Postgres is the source of truth; Qdrant only holds vectors plus the payload used for filtering.
``chunks.id`` is the Qdrant point id. Enumerations are stored as short strings guarded by CHECK
constraints (simpler migrations than native PG enums).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB}


def _check_in(column: str, values: type[StrEnum], name: str) -> CheckConstraint:
    allowed = ", ".join(f"'{v.value}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=name)


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ----------------------------------------------------------------------------- enums


class UserRole(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class SourceKind(StrEnum):
    GDRIVE = "gdrive"
    NOTION = "notion"
    UPLOAD = "upload"
    LOCAL = "local"  # local folder connector (dev / sample corpus)


class Visibility(StrEnum):
    DEPARTMENT = "department"
    PUBLIC = "public"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    INDEXING = "indexing"
    INDEXED = "indexed"
    FAILED = "failed"
    DELETED = "deleted"


class JobType(StrEnum):
    INGEST = "ingest"
    DELETE = "delete"
    SYNC = "sync"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"  # will be retried at next_run_at
    DEAD = "dead"  # gave up after MAX_JOB_ATTEMPTS


MAX_JOB_ATTEMPTS = 5


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


# ----------------------------------------------------------------------------- ACL

user_departments = Table(
    "user_departments",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("department_id", ForeignKey("departments.id", ondelete="CASCADE"), primary_key=True),
)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)

    users: Mapped[list[User]] = relationship(
        secondary=user_departments, back_populates="departments"
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (_check_in("role", UserRole, "role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default=UserRole.MEMBER)
    created_at: Mapped[datetime] = _now()

    departments: Mapped[list[Department]] = relationship(
        secondary=user_departments, back_populates="users", lazy="selectin"
    )

    @property
    def department_ids(self) -> list[int]:
        return sorted(d.id for d in self.departments)


# ----------------------------------------------------------------------------- content


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (_check_in("kind", SourceKind, "kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(255), default="")
    config_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    sync_cursor: Mapped[str | None] = mapped_column(Text)  # e.g. Drive changes pageToken
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_documents_source_external"),
        _check_in("visibility", Visibility, "visibility"),
        _check_in("status", DocumentStatus, "status"),
        CheckConstraint(
            "visibility = 'public' OR department_id IS NOT NULL", name="department_or_public"
        ),
        Index("ix_documents_department_id", "department_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(512))  # path / Drive file id
    title: Mapped[str] = mapped_column(String(512))
    series: Mapped[str | None] = mapped_column(String(255))  # shared by versions of one document
    mime: Mapped[str] = mapped_column(String(128))
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    visibility: Mapped[str] = mapped_column(String(16), default=Visibility.DEPARTMENT)
    content_hash: Mapped[str] = mapped_column(String(64))  # sha256 hex of the raw bytes
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default=DocumentStatus.PENDING)
    page_count: Mapped[int | None] = mapped_column(Integer)
    storage_path: Mapped[str | None] = mapped_column(Text)  # where the original file is kept
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    source: Mapped[Source] = relationship()
    department: Mapped[Department | None] = relationship()
    chunks: Mapped[list[Chunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="Chunk.ord"
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "ord", name="uq_chunks_document_ord"),
        CheckConstraint("page_end >= page_start", name="page_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)  # = Qdrant id
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    ord: Mapped[int] = mapped_column(Integer)
    page_start: Mapped[int] = mapped_column(Integer)  # 1-based
    page_end: Mapped[int] = mapped_column(Integer)
    heading_path: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    text: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64))  # sha256 hex of ``text``

    document: Mapped[Document] = relationship(back_populates="chunks")


# ----------------------------------------------------------------------------- jobs


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        _check_in("type", JobType, "type"),
        _check_in("status", JobStatus, "status"),
        # Worker poll: WHERE status IN ('queued','failed') AND next_run_at <= now() ORDER BY ...
        Index("ix_jobs_status_next_run_at", "status", "next_run_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    type: Mapped[str] = mapped_column(String(16))
    payload_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default=JobStatus.QUEUED)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    locked_by: Mapped[str | None] = mapped_column(String(128))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ----------------------------------------------------------------------------- chat


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = _now()

    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="Message.id"
    )


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        _check_in("role", MessageRole, "role"),
        CheckConstraint("feedback IS NULL OR feedback IN (-1, 1)", name="feedback"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    # [{"n": 1, "chunk_id": "...", "document_id": "...", "title": "...", "page_start": 3, ...}]
    citations_json: Mapped[list[Any]] = mapped_column(default=list)
    answerable: Mapped[bool | None] = mapped_column()
    config_name: Mapped[str | None] = mapped_column(String(64))
    trace_id: Mapped[str | None] = mapped_column(String(64))  # Langfuse trace
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    feedback: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = _now()

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(64))  # e.g. "chat", "view_document", "upload"
    target: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)
    at: Mapped[datetime] = _now()
