"""Tenant-scoped Redis Streams transport and supervised transactional-outbox relay.

Only opaque tenant/job UUIDs enter Redis. Document bytes and extracted text never do.
The relay never scans across tenants: deployment orchestration supplies each tenant ID,
then all SQL executes under that tenant's RLS context.
``requeue_stranded`` is the safety net for a message that Redis lost after it was published.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import aliased

from apps.api.app.db.models import Job, QueueOutbox
from apps.api.app.db.session import tenant_session
from apps.api.app.jobs.service import transition_job
from apps.api.app.notifications import notify

STREAM = "examformatter:jobs:v1"
GROUP = "docx-workers"
DEAD_LETTER_STREAM = "examformatter:jobs:dead:v1"
MAX_OUTBOX_ATTEMPTS = 12
STRANDED_AFTER = timedelta(minutes=10)


def retry_delay_seconds(attempt: int) -> int:
    """Bounded exponential backoff with a 15-minute ceiling; attempt is 1-based."""
    return min(900, 2 ** min(max(attempt, 1), 10))


def publish_tenant_outbox(engine: Engine, redis_client: Any, tenant_id: uuid.UUID,
                          limit: int = 100) -> int:
    """Publish due tenant events with at-least-once semantics and persisted retry scheduling.

    Redis XADD and SQL commit cannot be one atomic transaction. A crash between them can
    duplicate delivery; worker processing must therefore remain idempotent.
    """
    if limit < 1 or limit > 1000:
        raise ValueError("limit must be between 1 and 1000")
    published = 0
    now = datetime.now(UTC)
    with tenant_session(engine, tenant_id) as db:
        rows = list(db.scalars(select(QueueOutbox).where(
            QueueOutbox.tenant_id == tenant_id,
            QueueOutbox.published_at.is_(None),
            (QueueOutbox.next_attempt_at.is_(None) | (QueueOutbox.next_attempt_at <= now)),
            QueueOutbox.attempts < MAX_OUTBOX_ATTEMPTS,
        ).order_by(QueueOutbox.created_at).limit(limit).with_for_update(skip_locked=True)))
        for row in rows:
            # Increment before attempting. The transaction persists the failure schedule too.
            row.attempts += 1
            try:
                redis_client.xadd(STREAM, {"tenant_id": str(row.tenant_id), "job_id": str(row.job_id)})
            except Exception as exc:
                row.last_error_code = type(exc).__name__[:64]
                row.next_attempt_at = now + timedelta(seconds=retry_delay_seconds(row.attempts))
                continue
            row.published_at = func.now()
            row.next_attempt_at = None
            row.last_error_code = None
            published += 1
    return published


def requeue_stranded(engine: Engine, tenant_id: uuid.UUID, *, limit: int = 100,
                     now: datetime | None = None) -> int:
    """Queue papers again that still wait although their message was published long ago.

    That happens when Redis loses a message (crash before it reached the disk, emptied volume)
    or a delivery was dead-lettered while the database was down. Sending a message twice is
    safe: only a job in ``uploaded`` is ever claimed. When every attempt is used up the paper is
    failed and its uploader told, so nobody waits for ever. Returns the number requeued.
    """
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    current = now or datetime.now(UTC)
    requeued = 0
    newer = aliased(QueueOutbox)
    with tenant_session(engine, tenant_id) as db:
        rows = db.execute(
            select(QueueOutbox, Job).join(Job, Job.id == QueueOutbox.job_id)
            .where(QueueOutbox.tenant_id == tenant_id, Job.tenant_id == tenant_id,
                   Job.status == "uploaded",
                   # published and then nothing happened, or given up before publishing
                   (QueueOutbox.published_at <= current - STRANDED_AFTER)
                   | (QueueOutbox.published_at.is_(None) & (QueueOutbox.attempts >= MAX_OUTBOX_ATTEMPTS)),
                   # an operator retry adds a newer row; only the newest one counts
                   ~select(newer.id).where(newer.job_id == QueueOutbox.job_id,
                                           newer.created_at > QueueOutbox.created_at).exists())
            .order_by(QueueOutbox.created_at).limit(limit).with_for_update(skip_locked=True)).all()
        for row, job in rows:
            if row.attempts >= MAX_OUTBOX_ATTEMPTS:
                transition_job(db, tenant_id, job.id, "failed",
                               metadata={"reason_code": "QUEUE_DELIVERY_FAILED"})
                job.report_json = {"status": "failed", "reason_code": "QUEUE_DELIVERY_FAILED"}
                notify(db, job, "job.failed")
                continue
            row.published_at = None
            row.next_attempt_at = None
            row.last_error_code = "REQUEUED_STRANDED"
            requeued += 1
    return requeued


def ensure_consumer_group(redis_client: Any) -> None:
    try:
        redis_client.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except Exception as exc:
        if "BUSYGROUP" not in str(exc):
            raise
