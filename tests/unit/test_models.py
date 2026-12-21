"""Schema shape: every table from PLAN.md › Data model exists with its key columns."""

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from docmind.db.models import Base

EXPECTED = {
    "departments": {"id", "name"},
    "users": {"id", "email", "password_hash", "role"},
    "user_departments": {"user_id", "department_id"},
    "sources": {"id", "kind", "config_json", "sync_cursor", "last_synced_at"},
    "documents": {
        "id", "source_id", "external_id", "title", "mime", "department_id",
        "visibility", "content_hash", "version", "status", "updated_at",
    },
    "chunks": {
        "id", "document_id", "ord", "page_start", "page_end", "heading_path",
        "text", "token_count", "content_hash",
    },
    "jobs": {"id", "type", "payload_json", "status", "attempts", "next_run_at", "last_error"},
    "conversations": {"id", "user_id"},
    "messages": {
        "role", "content", "citations_json", "trace_id", "latency_ms", "cost_usd", "feedback",
    },
    "audit_log": {"user_id", "action", "target", "at"},
}  # fmt: skip


def test_all_tables_and_columns_present() -> None:
    tables = Base.metadata.tables
    assert set(EXPECTED) <= set(tables)
    for name, cols in EXPECTED.items():
        assert cols <= set(tables[name].columns.keys()), name


def test_documents_unique_source_external() -> None:
    ddl = str(CreateTable(Base.metadata.tables["documents"]).compile(dialect=postgresql.dialect()))
    assert "UNIQUE (source_id, external_id)" in ddl
