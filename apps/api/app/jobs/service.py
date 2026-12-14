"""Persistence adapter for legal job state transitions.

Call only from trusted queue/worker code after the relevant processing stage has completed.
The function never accepts a tenant ID from document content and never stores extracted text.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import Job
from ..db.session import append_audit
from .state_machine import validate_transition


def transition_job(session: Session, tenant_id: uuid.UUID, job_id: uuid.UUID,
                   target: str, actor_user_id: uuid.UUID | None = None,
                   metadata: dict | None = None) -> Job:
    """Transition a tenant-scoped job, audit it, and return the row; caller owns transaction/RLS."""
    job = session.scalar(select(Job).where(Job.id == job_id, Job.tenant_id == tenant_id).with_for_update())
    if job is None:
        raise LookupError("Job not found")
    old = job.status
    validate_transition(old, target)
    job.status = target
    audit_meta = {"from": old, "to": target}
    if metadata:
        # Deliberately permit only scalar operational metadata; callers must never pass content.
        for key, value in metadata.items():
            if key in {"reason_code", "attempt", "engine_version", "profile_version"} and isinstance(value, (str, int, float, bool)):
                audit_meta[key] = value
    append_audit(session, tenant_id, "job.state_changed", actor_user_id, "job", str(job.id), audit_meta)
    return job
