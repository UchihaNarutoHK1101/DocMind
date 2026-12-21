"""B6: retry schedule and failure bookkeeping (no database needed)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from docmind.db.models import MAX_JOB_ATTEMPTS, Job, JobStatus
from docmind.worker.jobs import backoff_seconds, mark_done, mark_failed


class _NoSession:
    def flush(self) -> None:
        pass


NOW = datetime(2026, 12, 21, tzinfo=UTC)


def test_backoff_doubles_and_caps() -> None:
    assert [backoff_seconds(n) for n in range(0, 5)] == [0.0, 30.0, 60.0, 120.0, 240.0]
    assert backoff_seconds(50) == 3600.0


@pytest.mark.parametrize("attempts", range(1, MAX_JOB_ATTEMPTS))
def test_failure_schedules_retry(attempts: int) -> None:
    job = Job(status=JobStatus.RUNNING, attempts=attempts, locked_by="w")
    mark_failed(_NoSession(), job, "boom", NOW)  # type: ignore[arg-type]
    assert job.status == JobStatus.FAILED
    assert job.next_run_at == NOW + timedelta(seconds=backoff_seconds(attempts))
    assert job.locked_by is None and job.last_error == "boom"


def test_dead_after_max_attempts() -> None:
    job = Job(status=JobStatus.RUNNING, attempts=MAX_JOB_ATTEMPTS)
    mark_failed(_NoSession(), job, "x" * 10_000, NOW)  # type: ignore[arg-type]
    assert job.status == JobStatus.DEAD and job.finished_at == NOW
    assert job.last_error is not None and len(job.last_error) == 4000


def test_done() -> None:
    job = Job(status=JobStatus.RUNNING, attempts=2, last_error="old")
    mark_done(_NoSession(), job, NOW)  # type: ignore[arg-type]
    assert (job.status, job.finished_at, job.last_error) == (JobStatus.DONE, NOW, None)
