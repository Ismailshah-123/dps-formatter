"""Tenant-scoped fail-closed recovery for expired DOCX processing leases.

A stale processing attempt is marked failed, not automatically retried: the worker may have
written an object before crashing, so retrying could leave orphaned or ambiguous output. A later
operator-controlled retry must first reconcile/delete any attempt output and revalidate source.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.engine import Engine

from apps.api.app.db.models import Job
from apps.api.app.db.session import append_audit, tenant_session
from apps.api.app.jobs.service import transition_job
from apps.api.app.notifications import notify

PROCESSING_STATES = ("scanning", "inspecting", "analyzing", "formatting", "validating")
TERMINAL_STATES = {"complete", "needs_manual_review", "failed", "expired", "deleted"}


def recover_stale_leases(engine: Engine, tenant_id: uuid.UUID, *, limit: int = 50,
                         now: datetime | None = None) -> int:
    """Mark expired leases failed within one RLS tenant; return number recovered.

    Uses row locks with SKIP LOCKED so concurrent recovery workers do not race. No cross-tenant
    scans, no RLS bypass, and only content-free reason codes enter the audit chain.
    """
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    current = now or datetime.now(UTC)
    recovered = 0
    with tenant_session(engine, tenant_id) as db:
        rows = list(db.scalars(
            select(Job)
            .where(Job.tenant_id == tenant_id, Job.status.in_(PROCESSING_STATES),
                   Job.processing_lease_expires_at.is_not(None),
                   Job.processing_lease_expires_at <= current)
            .order_by(Job.processing_lease_expires_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ))
        for job in rows:
            # A processing job without a lease is ambiguous and not auto-retried either.
            if job.status in TERMINAL_STATES:
                continue
            transition_job(db, tenant_id, job.id, "failed", metadata={"reason_code": "STALE_LEASE_EXPIRED"})
            job.report_json = {"status": "failed", "reason_code": "STALE_LEASE_EXPIRED"}
            job.processing_lease_owner = None
            job.processing_lease_expires_at = None
            # Keep processing_output_key as a durable pointer to any partial/orphan output.
            # Explicit reconciliation must delete it before an operator retry is permitted.
            append_audit(db, tenant_id, "job.stale_lease_recovered", None, "job", str(job.id),
                         {"reason_code": "STALE_LEASE_EXPIRED", "attempt": job.processing_attempts})
            notify(db, job, "job.failed")  # the uploader must not wait for a paper that stopped
            recovered += 1
    return recovered
