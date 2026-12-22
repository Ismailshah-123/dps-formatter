"""Read-only audit log API and chain verification (QA-013).

Endpoints (prefix /api/v1/audit; owners, administrators and auditors; MFA required):
  GET /events   newest-first, keyset-paginated (``before_id``), optional action prefix filter
  GET /verify   recompute the tenant's hash chain and report the first broken row, if any
Security: audit rows contain ids, codes and counts only (never document content). Actor
display names are joined in for readability; e-mails are not returned. RLS confines every
query to the caller's tenant.
Tests: tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select

from ...auth.access import AUDIT_VIEWERS, has_any
from ...auth.dependencies import Principal, require_mfa
from ...core.audit_chain import ChainRow, verify_stream
from ...core.errors import AppError
from ...db.models import AuditEvent, User
from ...db.session import tenant_session

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])
_ACTION = re.compile(r"^[a-z_.]{1,60}$")
#: Rows fetched per round trip while streaming the chain (finding B11).
_VERIFY_BATCH = 500


def _require(principal: Principal) -> None:
    if not has_any(principal, AUDIT_VIEWERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot view the audit log")


@router.get("/events")
def list_events(request: Request, principal: Principal = Depends(require_mfa),
                limit: int = Query(default=50, ge=1, le=200),
                before_id: int | None = Query(default=None, ge=1),
                action: str | None = Query(default=None, max_length=60)) -> dict[str, object]:
    _require(principal)
    if action is not None and not _ACTION.fullmatch(action):
        raise AppError(422, "INVALID_FILTER", "Action filter is invalid")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        q = select(AuditEvent, User.display_name).outerjoin(User, User.id == AuditEvent.actor_user_id)
        if before_id is not None:
            q = q.where(AuditEvent.id < before_id)
        if action:
            q = q.where(AuditEvent.action.startswith(action))
        rows = list(db.execute(q.order_by(AuditEvent.id.desc()).limit(limit + 1)))
        more = len(rows) > limit
        items = [{"id": ev.id, "action": ev.action, "actor": name or ("system" if ev.actor_user_id is None else "former user"),
                  "target_type": ev.target_type, "target_id": ev.target_id,
                  "metadata": ev.metadata_json, "created_at": ev.created_at.isoformat()}
                 for ev, name in rows[:limit]]
    return {"items": items, "next_before_id": items[-1]["id"] if more and items else None}


@router.get("/verify")
def verify(request: Request, principal: Principal = Depends(require_mfa)) -> dict[str, object]:
    _require(principal)
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        # B11: this used to load every event into memory and then build a second list of
        # the same size. The chain is now streamed in batches and only one hash is held,
        # so verification costs the same whether a tenant has a hundred events or a
        # million. The count is a separate cheap query, so the answer keeps its shape.
        total = int(db.scalar(select(func.count()).select_from(AuditEvent)) or 0)
        stream = db.scalars(select(AuditEvent).order_by(AuditEvent.id)
                            .execution_options(yield_per=_VERIFY_BATCH))
        bad = verify_stream(
            (e.id, ChainRow(e.prev_hash, e.hash, {
                "tenant": str(e.tenant_id),
                "actor": str(e.actor_user_id) if e.actor_user_id else None,
                "action": e.action, "target_type": e.target_type,
                "target_id": e.target_id, "meta": e.metadata_json}))
            for e in stream)
    return {"intact": bad is None, "event_count": total, "first_broken_event_id": bad}
