"""Postgres job queue (task B6). Owner: group B.

``SELECT ... FOR UPDATE SKIP LOCKED``, exponential backoff, ``dead`` after
``MAX_JOB_ATTEMPTS`` (5). No Redis. Run: ``python -m docmind.worker.jobs``.
"""

from __future__ import annotations

import uuid

from pydantic import BaseModel
from sqlalchemy.orm import Session

from docmind.db.models import Job, JobType


class IngestPayload(BaseModel):
    source_id: int
    external_id: str
    filename: str
    storage_path: str  # where the uploaded / synced bytes are stored
    department_id: int | None
    visibility: str = "department"


class DeletePayload(BaseModel):
    document_id: uuid.UUID


class SyncPayload(BaseModel):
    source_id: int


def enqueue(session: Session, job_type: JobType, payload: BaseModel) -> Job:
    """Insert a queued job (caller commits)."""
    raise NotImplementedError("B6")


def claim_next(session: Session, worker_id: str) -> Job | None:
    """Lock one due job with SKIP LOCKED and mark it running."""
    raise NotImplementedError("B6")


def backoff_seconds(attempts: int) -> float:
    """Delay before the next retry after ``attempts`` failures."""
    raise NotImplementedError("B6")


def run_forever(poll_interval_s: float = 1.0) -> None:
    raise NotImplementedError("B6")


if __name__ == "__main__":
    import logging
    import time

    logging.basicConfig(level=logging.INFO)
    log = logging.getLogger("docmind.worker")
    try:
        run_forever()
    except NotImplementedError:
        log.warning("worker not implemented yet (task B6); idling")
        while True:
            time.sleep(3600)
