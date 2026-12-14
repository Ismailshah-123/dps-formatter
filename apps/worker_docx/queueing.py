"""Tenant-scoped Redis Streams transport and supervised transactional-outbox relay.

Only opaque tenant/job UUIDs enter Redis. Document bytes and extracted text never do.
The relay never scans across tenants: deployment orchestration supplies each tenant ID,
then all SQL executes under that tenant's RLS context.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from apps.api.app.db.models import QueueOutbox
from apps.api.app.db.session import tenant_session

STREAM = "examformatter:jobs:v1"
GROUP = "docx-workers"
DEAD_LETTER_STREAM = "examformatter:jobs:dead:v1"
MAX_OUTBOX_ATTEMPTS = 12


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


def ensure_consumer_group(redis_client: Any) -> None:
    try:
        redis_client.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except Exception as exc:
        if "BUSYGROUP" not in str(exc):
            raise
