"""In-app notifications for the signed-in user.

Endpoints (prefix /api/v1/notifications):
  GET  /            newest first (limit <= 50), plus the unread count for the bell badge
  POST /read        mark given ids, or all, as read
Security: RLS confines rows to the tenant; every query also filters on the caller's user id,
so nobody can read or mark another person's notifications. Titles hold paper labels only.
Tests: tests/integration/test_api_pg.py::test_release_workflow_and_notifications.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from ...auth.dependencies import Principal, require_csrf, require_mfa
from ...db.models import Notification
from ...db.session import tenant_session

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("")
def list_notifications(request: Request, principal: Principal = Depends(require_mfa),
                       limit: int = Query(default=20, ge=1, le=50),
                       unread_only: bool = False) -> dict[str, object]:
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        mine = Notification.user_id == principal.user_id
        q = select(Notification).where(mine)
        if unread_only:
            q = q.where(Notification.read_at.is_(None))
        rows = list(db.scalars(q.order_by(Notification.created_at.desc(), Notification.id).limit(limit)))
        unread = int(db.scalar(select(func.count()).select_from(Notification)
                               .where(mine, Notification.read_at.is_(None))) or 0)
        return {"unread": unread, "items": [
            {"id": str(n.id), "kind": n.kind, "title": n.title,
             "job_id": str(n.job_id) if n.job_id else None,
             "created_at": n.created_at.isoformat(), "read": n.read_at is not None} for n in rows]}


class MarkRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    all: bool = False


@router.post("/read")
def mark_read(body: MarkRead, request: Request,
              principal: Principal = Depends(require_csrf)) -> dict[str, int]:
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        stmt = update(Notification).where(Notification.user_id == principal.user_id,
                                          Notification.read_at.is_(None))
        if not body.all:
            if not body.ids:
                return {"updated": 0}
            stmt = stmt.where(Notification.id.in_(body.ids))
        result = db.execute(stmt.values(read_at=datetime.now(UTC)))
        return {"updated": int(result.rowcount or 0)}
