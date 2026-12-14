"""Redis Streams worker with pending-entry recovery, bounded retries and periodic maintenance.

Loop: every EXAM_OUTBOX_RELAY_INTERVAL_SECONDS run ``maintenance_cycle`` (outbox relay, stale
lease recovery, retention expiry) for each active tenant; reclaim abandoned deliveries; then
block on XREADGROUP and process one job at a time via ``process_job``.
Run: ``python -m apps.worker_docx.consumer`` (worker container entrypoint).
Tests: tests/unit/test_queue_consumer.py, tests/integration/test_api_pg.py.

Queue messages contain only tenant/job UUIDs. Failures never log message payloads or document data.
"""
from __future__ import annotations

import logging
import os
import socket
import time
import uuid
from typing import Any

from apps.api.app.core.config import Settings
from apps.api.app.db.session import make_engine
from apps.api.app.jobs.retention import expire_due_jobs
from apps.worker_docx.leases import recover_stale_leases
from apps.worker_docx.process_job import process_job
from apps.worker_docx.queueing import (
    DEAD_LETTER_STREAM,
    GROUP,
    STREAM,
    ensure_consumer_group,
    publish_tenant_outbox,
)

log = logging.getLogger("worker.consumer")
MAX_DELIVERIES = int(os.environ.get("EXAM_QUEUE_MAX_DELIVERIES", "5"))
CLAIM_IDLE_MS = int(os.environ.get("EXAM_QUEUE_CLAIM_IDLE_MS", "60000"))
RETRY_DELAY_SECONDS = 2
OUTBOX_RELAY_INTERVAL_SECONDS = int(os.environ.get("EXAM_OUTBOX_RELAY_INTERVAL_SECONDS", "15"))


def _delivery_count(client: Any, message_id: str) -> int:
    """Return Redis pending delivery count; fall back to 1 if server omits the row."""
    pending = client.xpending_range(STREAM, GROUP, min=message_id, max=message_id, count=1)
    if not pending:
        return 1
    row = pending[0]
    return int(row.get("times_delivered", row.get(b"times_delivered", 1)))


def _dead_letter(client: Any, message_id: str, payload: dict[str, Any], reason: str) -> None:
    # Do not copy arbitrary payload keys to the dead-letter stream.
    client.xadd(DEAD_LETTER_STREAM, {
        "source_message_id": message_id,
        "tenant_id": str(payload.get("tenant_id", ""))[:36],
        "job_id": str(payload.get("job_id", ""))[:36],
        "reason_code": reason[:64],
    })
    client.xack(STREAM, GROUP, message_id)


def handle_message(client: Any, engine: Any, settings: Settings,
                   message_id: str, payload: dict[str, Any]) -> str:
    """Process one delivery. Returns acked, retry, or dead_letter for observable tests."""
    try:
        tenant_id = uuid.UUID(str(payload["tenant_id"]))
        job_id = uuid.UUID(str(payload["job_id"]))
    except (KeyError, ValueError, TypeError):
        _dead_letter(client, message_id, {}, "INVALID_QUEUE_MESSAGE")
        return "dead_letter"
    try:
        result = process_job(engine, settings, tenant_id, job_id)
        # process_job returns terminal metadata for handled processing failures. A thrown error
        # means infrastructure/transient failure and is eligible for bounded redelivery.
        if result.get("status") in {"complete", "failed", "needs_manual_review", "expired", "deleted"} \
                or result.get("skipped"):
            client.xack(STREAM, GROUP, message_id)
            return "acked"
        raise RuntimeError("NONTERMINAL_JOB_RESULT")
    except Exception as exc:
        try:
            deliveries = _delivery_count(client, message_id)
        except Exception:
            deliveries = MAX_DELIVERIES
        if deliveries >= MAX_DELIVERIES:
            _dead_letter(client, message_id, payload, type(exc).__name__)
            log.error("queue message dead-lettered", extra={"ctx": {"error_type": type(exc).__name__}})
            return "dead_letter"
        log.warning("queue message will retry", extra={"ctx": {"error_type": type(exc).__name__,
                                                                 "delivery": deliveries}})
        time.sleep(min(RETRY_DELAY_SECONDS * deliveries, 10))
        return "retry"


def _recover_pending(client: Any, consumer: str) -> list[tuple[str, dict[str, Any]]]:
    """Claim messages abandoned by dead workers after a bounded idle period."""
    try:
        result = client.xautoclaim(STREAM, GROUP, consumer, min_idle_time=CLAIM_IDLE_MS,
                                   start_id="0-0", count=10)
        # redis-py returns (next_start_id, [(id, fields), ...], deleted_ids)
        return list(result[1]) if result and len(result) >= 2 else []
    except Exception as exc:
        # Older Redis-compatible servers may not implement XAUTOCLAIM. Do not hide the issue.
        if "unknown command" in str(exc).lower() or "unsupported" in str(exc).lower():
            log.error("pending recovery unsupported by Redis server")
            return []
        raise


def relay_tenant_ids(engine: Any) -> list[uuid.UUID]:
    """Tenants to maintain (QA-008): an explicit EXAM_OUTBOX_TENANT_IDS list if configured,
    otherwise discovered through the SECURITY DEFINER ``active_tenant_ids()`` function, which
    returns ids only. All further SQL runs inside each tenant's RLS context."""
    raw = os.environ.get("EXAM_OUTBOX_TENANT_IDS", "")
    if raw.strip():
        try:
            return [uuid.UUID(v.strip()) for v in raw.split(",") if v.strip()]
        except ValueError:
            raise RuntimeError("EXAM_OUTBOX_TENANT_IDS contains an invalid UUID") from None
    from sqlalchemy import text

    with engine.connect() as conn:
        return [uuid.UUID(str(r)) for r in conn.execute(text("SELECT active_tenant_ids()")).scalars()]


def maintenance_cycle(engine: Any, client: Any, settings: Settings) -> dict[str, int]:
    """One relay pass per tenant: publish pending outbox rows, fail stale leases, expire
    papers past retention. Errors in one tenant never stop the others."""
    totals = {"published": 0, "recovered": 0, "expired": 0, "errors": 0}
    try:
        tenants = relay_tenant_ids(engine)
    except Exception as exc:
        log.error("tenant discovery failed", extra={"ctx": {"error_type": type(exc).__name__}})
        totals["errors"] += 1
        return totals
    for tenant_id in tenants:
        try:
            totals["published"] += publish_tenant_outbox(engine, client, tenant_id)
            totals["recovered"] += recover_stale_leases(engine, tenant_id)
            totals["expired"] += expire_due_jobs(engine, settings, tenant_id)
        except Exception as exc:
            totals["errors"] += 1
            log.error("maintenance cycle failed", extra={"ctx": {"error_type": type(exc).__name__}})
    if any(totals[k] for k in ("published", "recovered", "expired")):
        log.info("maintenance cycle", extra={"ctx": dict(totals)})
    return totals


def run() -> None:
    import redis

    settings = Settings()
    engine = make_engine(settings.database_url)
    client = redis.Redis.from_url(settings.redis_url,
                                  decode_responses=True, socket_connect_timeout=5, socket_timeout=30)
    client.ping()
    ensure_consumer_group(client)
    consumer = f"{socket.gethostname()}-{os.getpid()}"
    last_relay = 0.0
    while True:
        if time.monotonic() - last_relay >= OUTBOX_RELAY_INTERVAL_SECONDS:
            maintenance_cycle(engine, client, settings)
            last_relay = time.monotonic()
        # Recover abandoned pending messages before fetching new work.
        for message_id, payload in _recover_pending(client, consumer):
            handle_message(client, engine, settings, message_id, payload)
        entries = client.xreadgroup(GROUP, consumer, {STREAM: ">"}, count=1, block=5000)
        for _stream, messages in entries or []:
            for message_id, payload in messages:
                handle_message(client, engine, settings, message_id, payload)


if __name__ == "__main__":
    from apps.api.app.core.logging import setup_logging

    setup_logging(os.environ.get("LOG_LEVEL", "INFO"))
    run()
