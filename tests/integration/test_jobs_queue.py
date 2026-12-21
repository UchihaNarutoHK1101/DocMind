"""B6: Postgres job queue with SKIP LOCKED, retries and dead jobs.

Jobs are scheduled in the year 2000 and the worker clock is pinned there, so a real worker
running against the same database never sees them and these tests never pick up its jobs.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from docmind.db.models import MAX_JOB_ATTEMPTS, Job, JobStatus, JobType
from docmind.db.session import get_engine
from docmind.worker.jobs import (
    DeletePayload,
    SyncPayload,
    claim_next,
    enqueue,
    process_one,
)

pytestmark = pytest.mark.integration
T0 = datetime(2000, 1, 1, tzinfo=UTC)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def test_claim_order_and_skip_locked() -> None:
    """Two sessions claiming at once get different jobs (real commits, cleaned up after)."""
    engine = get_engine()
    try:
        engine.connect().close()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    ids: list[int] = []
    try:
        with Session(engine) as s:
            for i in range(3):
                ids.append(enqueue(s, JobType.SYNC, SyncPayload(source_id=i), run_at=at(i)).id)
            s.commit()
        with Session(engine) as a, Session(engine) as b:
            ja = claim_next(a, "a", now=at(10))
            jb = claim_next(b, "b", now=at(10))  # first row is locked by a: skipped
            assert ja is not None and jb is not None
            assert (ja.id, jb.id) == (ids[0], ids[1])
            assert (ja.status, ja.attempts, ja.locked_by) == (JobStatus.RUNNING, 1, "a")
            a.commit()
            b.commit()
        with Session(engine) as c:
            assert claim_next(c, "c", now=at(1)) is None  # job 3 not due yet at minute 1
            jc = claim_next(c, "c", now=at(10))
            assert jc is not None and jc.id == ids[2]
            # a running job whose worker died is reclaimed once stale
            stale = claim_next(c, "c", now=at(10) + timedelta(hours=1))
            assert stale is not None and stale.id in ids[:2] and stale.attempts == 2
            c.rollback()
    finally:
        with Session(engine) as s:
            s.execute(delete(Job).where(Job.id.in_(ids)))
            s.commit()


@pytest.fixture
def factory(db: Session) -> Iterator[Callable[[], Session]]:
    conn = db.connection()
    yield lambda: Session(bind=conn, join_transaction_mode="create_savepoint")


def test_process_one_success_retry_and_dead(db: Session, factory: Callable[[], Session]) -> None:
    calls: list[dict[str, Any]] = []

    def ok(session: Session, payload: dict[str, Any]) -> None:
        calls.append(payload)

    def bad(session: Session, payload: dict[str, Any]) -> None:
        raise RuntimeError("cannot parse")

    done = enqueue(db, JobType.SYNC, SyncPayload(source_id=7), run_at=at(0))
    db.commit()
    clock = [at(1)]
    handlers = {"sync": ok, "delete": bad}
    assert process_one(factory, handlers, "w", now=lambda: clock[0])
    db.expire_all()
    job = db.get_one(Job, done.id)
    assert (job.status, job.attempts) == (JobStatus.DONE, 1)
    assert calls == [{"source_id": 7}]

    failing = enqueue(
        db,
        JobType.DELETE,
        DeletePayload(document_id="00000000-0000-0000-0000-000000000001"),
        run_at=at(2),
    )
    db.commit()
    clock[0] = at(3)
    for attempt in range(1, MAX_JOB_ATTEMPTS + 1):
        assert process_one(factory, handlers, "w", now=lambda: clock[0])
        db.expire_all()
        job = db.get_one(Job, failing.id)
        assert job.attempts == attempt and "cannot parse" in (job.last_error or "")
        if attempt < MAX_JOB_ATTEMPTS:
            assert job.status == JobStatus.FAILED
            assert not process_one(factory, handlers, "w", now=lambda: clock[0])  # backoff
            clock[0] = job.next_run_at
        else:
            assert job.status == JobStatus.DEAD
    clock[0] = at(10_000)
    assert not process_one(factory, handlers, "w", now=lambda: clock[0])  # dead stays dead
