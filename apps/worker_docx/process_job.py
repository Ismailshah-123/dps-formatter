"""Trusted single-job processing adapter for the API database and encrypted storage.

This module is intentionally invoked by a trusted queue consumer, never by a browser. It
loads all records under the supplied tenant RLS context, pins the job to an approved/active
profile version (or the sole confirmed baseline rule), runs the deterministic DOCX engine,
and stores output only when independent verification reports `ready`.

The queue transport is deliberately separate: a future Redis consumer can call
`process_job(engine, settings, tenant_id, job_id)` after claiming a job. The function is
idempotency-aware by refusing jobs that are no longer in `uploaded` state.
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import UTC, datetime, timedelta

from docx_engine import LayoutMeta, baseline_calibri_12, process_docx  # noqa: F401 - baseline re-exported for tests
from sqlalchemy import select
from sqlalchemy.engine import Engine

from apps.api.app.core.config import Settings
from apps.api.app.db.models import Job, Tenant
from apps.api.app.db.session import append_audit, tenant_session
from apps.api.app.jobs.profile_validation import MAX_PROCESSING_ATTEMPTS, profile_for_job
from apps.api.app.jobs.service import transition_job
from apps.api.app.notifications import notify, release_reviewers
from apps.api.app.storage.backend import configured_storage
from apps.worker_docx.heartbeat import JOB_TIMEOUT_SECONDS

_profile_for_job = profile_for_job


# Twice the hard time limit of one paper (heartbeat.job_time_limit), so a live worker never
# loses its lease and a paper from a crashed worker is reported after minutes, not half an hour.
LEASE_SECONDS = 2 * JOB_TIMEOUT_SECONDS
log = logging.getLogger("worker.process_job")


def process_job(engine: Engine, settings: Settings, tenant_id: uuid.UUID,
                job_id: uuid.UUID) -> dict[str, object]:
    """Process one previously malware-scanned job; return content-free operational metadata."""
    storage = configured_storage(settings)
    lease_owner = f"worker-{uuid.uuid4()}"
    lease_expiry = datetime.now(UTC) + timedelta(seconds=LEASE_SECONDS)
    with tenant_session(engine, tenant_id) as db:
        job = db.scalar(select(Job).where(Job.id == job_id, Job.tenant_id == tenant_id).with_for_update())
        if job is None:
            raise LookupError("Job not found")
        if job.status != "uploaded":
            return {"job_id": str(job.id), "status": job.status, "skipped": True}
        if job.processing_attempts >= MAX_PROCESSING_ATTEMPTS:
            transition_job(db, tenant_id, job.id, "failed", metadata={"reason_code": "MAX_ATTEMPTS_EXCEEDED"})
            job.report_json = {"status": "failed", "reason_code": "MAX_ATTEMPTS_EXCEEDED"}
            return {"job_id": str(job.id), "status": "failed", "reason_code": "MAX_ATTEMPTS_EXCEEDED"}
        job.processing_lease_owner = lease_owner
        job.processing_lease_expires_at = lease_expiry
        job.processing_attempts += 1
        if not job.source_key or not job.source_sha256:
            transition_job(db, tenant_id, job.id, "failed", metadata={"reason_code": "SOURCE_MISSING"})
            job.processing_lease_owner = None
            job.processing_lease_expires_at = None
            return {"job_id": str(job.id), "status": "failed", "reason_code": "SOURCE_MISSING"}
        source_key = job.source_key
        expected_source_hash = job.source_sha256
        header_title = getattr(job, "header_title", None)  # read inside the session
        try:
            profile = _profile_for_job(db, job)
        except (ValueError, TypeError):
            transition_job(db, tenant_id, job.id, "failed", metadata={"reason_code": "PROFILE_INVALID"})
            job.report_json = {"status": "failed", "reason_code": "PROFILE_INVALID"}
            job.processing_lease_owner = None
            job.processing_lease_expires_at = None
            return {"job_id": str(job.id), "status": "failed", "reason_code": "PROFILE_INVALID"}
        # Reserve only after source/profile preflight passes, but before any output bytes
        # can be written. This avoids stale cleanup pointers on preflight failures while
        # retaining crash reconciliation for an output write followed by a DB failure.
        job.processing_output_key = (f"{tenant_id}/job-attempts/{job.id}/attempt-{job.processing_attempts}.enc")
        reserved_output_key = job.processing_output_key
        # Commit the claim before CPU work so another consumer sees a non-uploaded state.
        transition_job(db, tenant_id, job.id, "scanning", metadata={"reason_code": "INTAKE_SCAN_PASSED"})
        transition_job(db, tenant_id, job.id, "inspecting")
        transition_job(db, tenant_id, job.id, "analyzing")
        transition_job(db, tenant_id, job.id, "formatting", metadata={"profile_version": profile.version})

    output_key: str | None = None
    storage_cleanup_succeeded = False
    try:
        source = storage.get(tenant_id, source_key)
        actual_source_hash = hashlib.sha256(source).hexdigest()
        if actual_source_hash != expected_source_hash:
            raise ValueError("SOURCE_INTEGRITY_FAILED")
        result = process_docx(source, profile,
                              meta=LayoutMeta(title=header_title))
        report = result.report.to_dict()
        with tenant_session(engine, tenant_id) as db:
            job = db.scalar(select(Job).where(Job.id == job_id, Job.tenant_id == tenant_id).with_for_update())
            if job is None:
                raise LookupError("Job not found")
            if job.status != "formatting" or job.processing_lease_owner != lease_owner:
                return {"job_id": str(job_id), "status": job.status, "skipped": True}
            if job.processing_lease_expires_at is None or job.processing_lease_expires_at <= datetime.now(UTC):
                raise RuntimeError("PROCESSING_LEASE_EXPIRED")
            transition_job(db, tenant_id, job_id, "validating", metadata={"engine_version": result.report.engine_version})
            if result.report.status != "ready" or result.output is None:
                transition_job(db, tenant_id, job_id, "needs_manual_review",
                               metadata={"reason_code": "VERIFICATION_REQUIRES_REVIEW"})
                job.report_json = report
                job.engine_version = result.report.engine_version
                # A3: keep the formatted draft instead of throwing it away, so a reviewer
                # can open it beside the original. It does NOT become generally
                # downloadable: release_status "pending" limits it to people who may
                # release (release_blocks_download), and ordinary staff only get it once a
                # reviewer approves. A failed verification still yields no output at all,
                # so the fail-closed guarantee is unchanged.
                if result.output is not None:
                    job.output_key = storage.put_at_key(tenant_id, reserved_output_key,
                                                        result.output)
                    job.output_sha256 = hashlib.sha256(result.output).hexdigest()
                    job.release_status = "pending"
                job.processing_lease_owner = None
                job.processing_lease_expires_at = None
                job.processing_output_key = None
                notify(db, job, "job.needs_review")
                if result.output is not None:
                    notify(db, job, "release.pending", release_reviewers(db, job))
                needs_review = True
            else:
                needs_review = False
                output_key = storage.put_at_key(tenant_id, reserved_output_key, result.output)
                job.output_key = output_key
                job.processing_output_key = None
                job.output_sha256 = hashlib.sha256(result.output).hexdigest()
                job.report_json = report
                job.engine_version = result.report.engine_version
                transition_job(db, tenant_id, job_id, "complete",
                               metadata={"engine_version": result.report.engine_version})
                job.processing_lease_owner = None
                job.processing_lease_expires_at = None
                append_audit(db, tenant_id, "job.processing_completed", None, "job", str(job_id),
                             {"source_sha256": expected_source_hash, "output_sha256": job.output_sha256,
                              "profile_hash": profile.content_hash()})
                tenant = db.get(Tenant, tenant_id)
                if tenant is not None and tenant.require_release_approval:
                    job.release_status = "pending"
                    notify(db, job, "job.ready_pending_release")
                    notify(db, job, "release.pending", release_reviewers(db, job))
                else:
                    notify(db, job, "job.ready")
        # Notification e-mails are queued in the rows above and sent by the API's dispatcher:
        # this worker runs on an internal network without SMTP access.
        if needs_review:
            return {"job_id": str(job_id), "status": "needs_manual_review"}
        return {"job_id": str(job_id), "status": "complete", "report_status": report["status"]}
    except Exception as exc:
        # Content-free operational log: exception type only, never messages or document data.
        log.error("job processing failed", extra={"ctx": {"job_id": str(job_id),
                                                           "error_type": type(exc).__name__}})
        # Delete only the exact DB-reserved attempt key, never enumerate a tenant's objects.
        reserved = locals().get("reserved_output_key")
        if reserved:
            try:
                storage.delete(tenant_id, reserved)
                storage_cleanup_succeeded = True
            except Exception:
                # Preserve processing_output_key in the DB for explicit operator reconciliation.
                storage_cleanup_succeeded = False
        reason = str(exc) if str(exc) in {
            "SOURCE_INTEGRITY_FAILED", "APPROVED_PROFILE_UNAVAILABLE", "PROFILE_HASH_MISMATCH"
        } else "PROCESSING_FAILED"
        with tenant_session(engine, tenant_id) as db:
            job = db.scalar(select(Job).where(Job.id == job_id, Job.tenant_id == tenant_id).with_for_update())
            if job and job.status not in {"complete", "needs_manual_review", "failed", "expired", "deleted"} \
                    and job.processing_lease_owner == lease_owner:
                transition_job(db, tenant_id, job_id, "failed", metadata={"reason_code": reason})
                job.report_json = {"status": "failed", "reason_code": reason}
                job.processing_lease_owner = None
                job.processing_lease_expires_at = None
                # Clear the pointer only when cleanup succeeded; otherwise operator recovery
                # needs the exact key to safely reconcile the orphan.
                if not reserved or storage_cleanup_succeeded:
                    job.processing_output_key = None
                notify(db, job, "job.failed")
        return {"job_id": str(job_id), "status": "failed", "reason_code": reason}
