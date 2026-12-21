"""Admin: re-index and job status (task D3)."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func

from docmind.api.deps import AdminDep, SessionDep
from docmind.db.models import AuditLog, Document, DocumentStatus, Job, JobType
from docmind.worker import jobs

router = APIRouter(prefix="/admin", tags=["admin"])


class ReindexRequest(BaseModel):
    document_id: uuid.UUID | None = None  # None: every stored document
    force: bool = True  # re-embed even if the file is unchanged


class ReindexResponse(BaseModel):
    job_ids: list[int]
    skipped: int  # documents without a stored original (nothing to re-read)


class JobOut(BaseModel):
    id: int
    type: str
    status: str
    attempts: int
    last_error: str | None
    created_at: datetime
    finished_at: datetime | None


class JobsResponse(BaseModel):
    counts: dict[str, int]
    recent: list[JobOut]


@router.post("/reindex", status_code=status.HTTP_202_ACCEPTED)
def reindex(body: ReindexRequest, admin: AdminDep, session: SessionDep) -> ReindexResponse:
    q = session.query(Document).filter(Document.status != DocumentStatus.DELETED)
    if body.document_id is not None:
        q = q.filter(Document.id == body.document_id)
    docs = q.all()
    if body.document_id is not None and not docs:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    job_ids, skipped = [], 0
    for d in docs:
        if not d.storage_path:
            skipped += 1
            continue
        payload = jobs.IngestPayload(
            source_id=d.source_id, external_id=d.external_id,
            filename=d.storage_path.replace("\\", "/").rsplit("/", 1)[-1],
            storage_path=d.storage_path, department_id=d.department_id, visibility=d.visibility,
            force=body.force,
        )  # fmt: skip
        job_ids.append(jobs.enqueue(session, JobType.INGEST, payload).id)
    session.add(
        AuditLog(user_id=admin.user_id, action="reindex",
                 target=str(body.document_id or "all"), details={"jobs": len(job_ids)})
    )  # fmt: skip
    session.commit()
    return ReindexResponse(job_ids=job_ids, skipped=skipped)


@router.get("/jobs")
def list_jobs(admin: AdminDep, session: SessionDep, limit: int = 50) -> JobsResponse:
    counts = dict(session.query(Job.status, func.count()).group_by(Job.status).all())
    recent = session.query(Job).order_by(Job.id.desc()).limit(min(limit, 500)).all()
    return JobsResponse(
        counts={str(k): int(v) for k, v in counts.items()},
        recent=[
            JobOut(id=j.id, type=j.type, status=j.status, attempts=j.attempts,
                   last_error=j.last_error, created_at=j.created_at, finished_at=j.finished_at)
            for j in recent
        ],
    )  # fmt: skip
