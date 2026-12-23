"""Postgres job queue (task B6). Owner: group B.

``SELECT ... FOR UPDATE SKIP LOCKED``, exponential backoff, ``dead`` after
``MAX_JOB_ATTEMPTS`` (5). No Redis. Run: ``python -m docmind.worker.jobs``.

Lifecycle: ``queued`` -> (claimed) ``running`` -> ``done``; on error ``failed`` with
``next_run_at = now + backoff`` and it is claimed again later; after ``MAX_JOB_ATTEMPTS``
starts it becomes ``dead``. ``attempts`` counts starts (incremented when claimed), so a job
whose worker crashed is reclaimed after ``STALE_AFTER`` and still ends up ``dead`` if it keeps
killing workers. The claim is committed right away, so no transaction stays open while a job
runs.
"""

from __future__ import annotations

import logging
import os
import socket
import time
import traceback
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, sessionmaker

from docmind.db.models import MAX_JOB_ATTEMPTS, Job, JobStatus, JobType, Source, SourceKind
from docmind.types import Visibility

log = logging.getLogger("docmind.worker")

BACKOFF_BASE_S = 30.0
BACKOFF_CAP_S = 3600.0
STALE_AFTER = timedelta(minutes=30)
MAX_ERROR_CHARS = 4000


class IngestPayload(BaseModel):
    source_id: int
    external_id: str
    filename: str
    storage_path: str  # where the uploaded / synced bytes are stored
    department_id: int | None
    visibility: str = "department"
    title: str | None = None  # optional; defaults to the parsed title
    series: str | None = None  # versions of one document share it
    force: bool = False  # re-index even if unchanged (e.g. after an embedding model change)


class DeletePayload(BaseModel):
    document_id: uuid.UUID


class SyncPayload(BaseModel):
    source_id: int


def _now() -> datetime:
    return datetime.now(UTC)


def enqueue(
    session: Session, job_type: JobType, payload: BaseModel, run_at: datetime | None = None
) -> Job:
    """Insert a queued job (caller commits)."""
    job = Job(
        type=JobType(job_type).value,
        payload_json=payload.model_dump(mode="json"),
        status=JobStatus.QUEUED,
        attempts=0,
        next_run_at=run_at or _now(),
    )
    session.add(job)
    session.flush()
    return job


def claim_next(session: Session, worker_id: str, now: datetime | None = None) -> Job | None:
    """Lock one due job with SKIP LOCKED and mark it running.

    Due = ``queued``/``failed`` with ``next_run_at <= now``, or ``running`` but locked longer
    than ``STALE_AFTER`` ago (its worker died). The caller commits to publish the claim.
    """
    now = now or _now()
    stmt = (
        select(Job)
        .where(
            or_(
                and_(
                    Job.status.in_([JobStatus.QUEUED, JobStatus.FAILED]),
                    Job.next_run_at <= now,
                ),
                and_(Job.status == JobStatus.RUNNING, Job.locked_at < now - STALE_AFTER),
            )
        )
        .order_by(Job.next_run_at, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.scalars(stmt).first()
    if job is None:
        return None
    job.status = JobStatus.RUNNING
    job.locked_by = worker_id
    job.locked_at = now
    job.attempts = (job.attempts or 0) + 1
    session.flush()
    return job


def backoff_seconds(attempts: int) -> float:
    """Delay before the next retry after ``attempts`` failures: 30s, 60s, 120s ... max 1h."""
    if attempts < 1:
        return 0.0
    return float(min(BACKOFF_BASE_S * 2 ** (attempts - 1), BACKOFF_CAP_S))


def mark_done(session: Session, job: Job, now: datetime | None = None) -> None:
    job.status = JobStatus.DONE
    job.finished_at = now or _now()
    job.locked_by = None
    job.locked_at = None
    job.last_error = None
    session.flush()


def mark_failed(session: Session, job: Job, error: str, now: datetime | None = None) -> None:
    """Schedule a retry with backoff, or give up (``dead``) after ``MAX_JOB_ATTEMPTS``."""
    now = now or _now()
    job.last_error = error[-MAX_ERROR_CHARS:]
    job.locked_by = None
    job.locked_at = None
    if job.attempts >= MAX_JOB_ATTEMPTS:
        job.status = JobStatus.DEAD
        job.finished_at = now
    else:
        job.status = JobStatus.FAILED
        job.next_run_at = now + timedelta(seconds=backoff_seconds(job.attempts))
    session.flush()


Handler = Callable[[Session, dict[str, Any]], None]


def process_one(
    session_factory: Callable[[], Session],
    handlers: Mapping[str, Handler],
    worker_id: str,
    now: Callable[[], datetime] = _now,
) -> bool:
    """Claim and run one job. Returns False when nothing was due."""
    with session_factory() as session:
        job = claim_next(session, worker_id, now())
        if job is None:
            session.rollback()
            return False
        job_id, job_type, payload = job.id, job.type, dict(job.payload_json or {})
        session.commit()

    log.info("job %d (%s) started", job_id, job_type)
    error: str | None = None
    with session_factory() as session:
        try:
            handler = handlers.get(job_type)
            if handler is None:
                raise ValueError(f"no handler for job type {job_type!r}")
            handler(session, payload)
            session.commit()
        except Exception as exc:
            session.rollback()
            error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
            log.warning("job %d (%s) failed: %s", job_id, job_type, exc)

    with session_factory() as session:
        job = session.get_one(Job, job_id, with_for_update=True)
        if error is None:
            mark_done(session, job, now())
        else:
            mark_failed(session, job, error, now())
            if job.status == JobStatus.DEAD:
                log.error("job %d is dead after %d attempts", job_id, job.attempts)
        session.commit()
    return True


# --------------------------------------------------------------------------- handlers


@dataclass
class IngestionHandlers:
    """Job handlers backed by one set of models (built once per worker process)."""

    pipeline_factory: Callable[[Session], Any]  # Session -> IngestionPipeline

    def ingest(self, session: Session, payload: dict[str, Any]) -> None:
        from docmind.ingestion.pipeline import IngestRequest

        p = IngestPayload.model_validate(payload)
        data = Path(p.storage_path).read_bytes()
        visibility: Visibility = "public" if p.visibility == "public" else "department"
        self.pipeline_factory(session).ingest(
            IngestRequest(
                source_id=p.source_id,
                external_id=p.external_id,
                filename=p.filename,
                data=data,
                department_id=p.department_id,
                visibility=visibility,
                title=p.title,
                series=p.series,
                force=p.force,
            )
        )

    def delete(self, session: Session, payload: dict[str, Any]) -> None:
        p = DeletePayload.model_validate(payload)
        self.pipeline_factory(session).delete(p.document_id)

    def sync(self, session: Session, payload: dict[str, Any]) -> None:
        from docmind.ingestion.local_sync import plan_local_sync

        p = SyncPayload.model_validate(payload)
        source = session.get_one(Source, p.source_id)
        if source.kind != SourceKind.LOCAL:
            raise NotImplementedError(f"sync for {source.kind} sources is not implemented")
        root = Path(str((source.config_json or {}).get("root", "")))
        plan = plan_local_sync(session, source, root)
        for f in plan.files:
            enqueue(
                session,
                JobType.INGEST,
                IngestPayload(
                    source_id=source.id,
                    external_id=f.file.external_id,
                    filename=f.file.path.name,
                    storage_path=str(f.file.path),
                    department_id=f.department_id,
                    visibility=f.file.visibility,
                    title=f.title,
                    series=f.series,
                ),
            )
        for doc_id in plan.removed:
            enqueue(session, JobType.DELETE, DeletePayload(document_id=doc_id))
        source.last_synced_at = _now()

    def as_mapping(self) -> dict[str, Handler]:
        return {
            JobType.INGEST.value: self.ingest,
            JobType.DELETE.value: self.delete,
            JobType.SYNC.value: self.sync,
        }


def run_forever(poll_interval_s: float = 1.0) -> None:
    from docmind.config import get_config, get_settings
    from docmind.db.session import get_sessionmaker
    from docmind.ingestion.pipeline import build_pipeline_factory

    settings, config = get_settings(), get_config()
    factory: sessionmaker[Session] = get_sessionmaker()
    handlers = IngestionHandlers(build_pipeline_factory(config, settings)).as_mapping()
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    log.info("worker %s started (config %s)", worker_id, config.name)
    while True:
        try:
            busy = process_one(factory, handlers, worker_id)
        except Exception:  # database hiccup: keep the worker alive
            log.exception("worker loop error")
            busy = False
        if not busy:
            time.sleep(poll_interval_s)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run_forever()
    except KeyboardInterrupt:
        log.info("worker stopped")
