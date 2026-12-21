"""Integration fixtures: need `docker compose up -d postgres qdrant` and `make migrate`."""

from collections.abc import Iterator

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from docmind.db.session import get_engine


@pytest.fixture
def db() -> Iterator[Session]:
    """A session inside a transaction that is always rolled back."""
    engine = get_engine()
    try:
        conn = engine.connect()
    except OperationalError:
        pytest.skip("Postgres not reachable (docker compose up -d postgres)")
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()
