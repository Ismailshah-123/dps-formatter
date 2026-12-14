"""Tenant-scoped database sessions.

Purpose: the ONLY way application code obtains a DB session. ``tenant_session`` opens a
transaction and sets ``app.tenant_id`` with ``set_config(..., is_local=true)`` so the
setting dies with the transaction (no leakage across pooled connections).
Security: the tenant id is validated as a UUID before use and passed as a bound parameter.
``append_audit`` extends the per-tenant hash chain under an advisory lock so concurrent
writers cannot fork the chain.
Used by: every route/service (Day 2+), tenancy tests.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..core.audit_chain import GENESIS, compute_hash
from .models import AuditEvent


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, future=True)


def _as_uuid(value: uuid.UUID | str) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


@contextmanager
def tenant_session(engine: Engine, tenant_id: uuid.UUID | str) -> Iterator[Session]:
    """Yield a Session whose queries are confined to ``tenant_id`` by RLS."""
    tid = _as_uuid(tenant_id)
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with factory() as session, session.begin():
        session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tid)})
        yield session


def resolve_tenant(engine: Engine, slug: str) -> uuid.UUID | None:
    """Pre-login lookup of a tenant id by slug via the SECURITY DEFINER function."""
    with engine.connect() as conn:
        row = conn.execute(text("SELECT resolve_tenant_by_slug(:s)"), {"s": slug}).scalar()
    return row


def append_audit(session: Session, tenant_id: uuid.UUID, action: str,
                 actor_user_id: uuid.UUID | None = None, target_type: str | None = None,
                 target_id: str | None = None, metadata: dict[str, Any] | None = None) -> AuditEvent:
    """Append one event to the tenant's hash chain (metadata only -- never content)."""
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"audit:{tenant_id}"})
    prev = session.execute(
        select(AuditEvent.hash).where(AuditEvent.tenant_id == tenant_id)
        .order_by(AuditEvent.id.desc()).limit(1)).scalar() or GENESIS
    meta = metadata or {}
    event = {"tenant": str(tenant_id), "actor": str(actor_user_id) if actor_user_id else None,
             "action": action, "target_type": target_type, "target_id": target_id, "meta": meta}
    row = AuditEvent(tenant_id=tenant_id, actor_user_id=actor_user_id, action=action,
                     target_type=target_type, target_id=target_id, metadata_json=meta,
                     prev_hash=prev, hash=compute_hash(prev, event))
    session.add(row)
    session.flush()
    return row
