"""Tenant-scoped operator recovery service for failed DOCX jobs."""
from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.engine import Engine

from ..core.config import Settings
from ..db.models import Job, QueueOutbox
from ..db.session import append_audit, tenant_session
from ..storage.backend import configured_storage
from .profile_validation import MAX_PROCESSING_ATTEMPTS, profile_for_job


def operator_retry_failed_job(engine: Engine, settings: Settings, tenant_id: uuid.UUID,
                              job_id: uuid.UUID, actor_id: uuid.UUID) -> dict[str, object]:
    """Clean up reserved attempt output and explicitly requeue a failed job, fail closed."""
    storage = configured_storage(settings)
    with tenant_session(engine, tenant_id) as db:
        job = db.scalar(select(Job).where(Job.id == job_id, Job.tenant_id == tenant_id).with_for_update())
        if job is None:
            raise LookupError("Job not found")
        if job.status != "failed":
            raise ValueError("JOB_NOT_RETRYABLE")
        if job.processing_attempts >= MAX_PROCESSING_ATTEMPTS:
            raise ValueError("MAX_ATTEMPTS_EXCEEDED")
        if not job.source_key or not job.source_sha256:
            raise ValueError("SOURCE_MISSING")
        profile = profile_for_job(db, job)
        source = storage.get(tenant_id, job.source_key)
        if hashlib.sha256(source).hexdigest() != job.source_sha256:
            raise ValueError("SOURCE_INTEGRITY_FAILED")
        if job.processing_output_key:
            storage.delete(tenant_id, job.processing_output_key)
            job.processing_output_key = None
        job.output_key = None
        job.output_sha256 = None
        job.engine_version = None
        job.report_json = {"status": "queued_for_retry", "reason_code": "OPERATOR_RETRY"}
        job.processing_lease_owner = None
        job.processing_lease_expires_at = None
        job.status = "uploaded"
        db.add(QueueOutbox(tenant_id=tenant_id, job_id=job.id))
        append_audit(db, tenant_id, "job.operator_retry_requested", actor_id, "job", str(job.id),
                     {"attempts_used": job.processing_attempts,
                      "source_sha256": job.source_sha256,
                      "profile_hash": profile.content_hash(),
                      "orphan_output_removed": True})
        return {"job_id": str(job.id), "status": "uploaded", "attempts_used": job.processing_attempts}
