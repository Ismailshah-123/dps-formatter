"""Retention and deletion of stored papers (QA-014).

Purpose: originals and outputs are confidential exam papers; they must not live forever.
  * ``delete_job_objects`` removes a job's source, output and any reserved attempt object
    from private storage, clears the keys and moves the job to ``deleted`` or ``expired``.
    The job row stays as a content-free tombstone (hashes, status, audit trail).
  * ``expire_due_jobs`` applies the tenant retention window (tenants.retention_hours, set as
    jobs.expires_at at upload) and is run periodically by the trusted worker per tenant.
Invariants: jobs that are mid-processing are never expired underneath a worker; storage
deletes use only DB-recorded keys (no listing); every deletion is audited with a reason code.
Tests: tests/unit/test_retention.py, tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine

from ..db.models import Job
from ..db.session import append_audit, tenant_session
from ..storage.backend import configured_storage
from .service import transition_job

EXPIRABLE_STATES = ("uploaded", "complete", "needs_manual_review", "failed")


def delete_job_objects(db: Any, settings: Any, job: Job, *, target: str,
                       actor: uuid.UUID | None, reason: str) -> int:
    """Delete stored bytes for ``job`` and transition it; caller owns the transaction."""
    storage = configured_storage(settings)
    removed = 0
    for key in {job.source_key, job.output_key, job.processing_output_key} - {None}:
        storage.delete(job.tenant_id, key)  # type: ignore[arg-type]
        removed += 1
    job.source_key = None
    job.output_key = None
    job.processing_output_key = None
    if job.status != target:
        transition_job(db, job.tenant_id, job.id, target, actor_user_id=actor,
                       metadata={"reason_code": reason})
    job.deleted_at = datetime.now(UTC)
    append_audit(db, job.tenant_id, f"job.{target}", actor, "job", str(job.id),
                 {"reason_code": reason, "objects_removed": removed})
    return removed


def expire_due_jobs(engine: Engine, settings: Any, tenant_id: uuid.UUID, *,
                    now: datetime | None = None, limit: int = 100) -> int:
    """Expire jobs past their retention time within one tenant; return how many."""
    current = now or datetime.now(UTC)
    expired = 0
    with tenant_session(engine, tenant_id) as db:
        rows = list(db.scalars(
            select(Job).where(Job.tenant_id == tenant_id, Job.status.in_(EXPIRABLE_STATES),
                              Job.expires_at.is_not(None), Job.expires_at <= current)
            .order_by(Job.expires_at).limit(limit).with_for_update(skip_locked=True)))
        for job in rows:
            delete_job_objects(db, settings, job, target="expired", actor=None,
                               reason="RETENTION_EXPIRED")
            expired += 1
    return expired
