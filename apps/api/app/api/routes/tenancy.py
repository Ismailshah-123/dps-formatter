"""Organisation and centre administration with server-enforced RBAC and tenant-scoped sessions.

Endpoints (prefix /api/v1): GET/PATCH /organization, GET/POST /centres, PATCH /centres/{id}.
Only organisation owners may change organisation settings (name, retention window); owners
and administrators manage centres. Every mutation is audited. Tests: tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from ...auth.dependencies import Principal, require_csrf, require_mfa
from ...core.access_policy import normalise_domains
from ...core.errors import AppError
from ...core.mailer import mail_enabled
from ...db.models import Centre, Tenant
from ...db.session import append_audit, tenant_session

router = APIRouter(prefix="/api/v1", tags=["tenancy"])


class CentreCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=200)


class OrganizationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=200)
    retention_hours: int | None = Field(default=None, ge=1, le=720)
    require_release_approval: bool | None = None


@router.get("/organization")
def organization(request: Request, principal: Principal = Depends(require_mfa)) -> dict[str, object]:
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        tenant = db.get(Tenant, principal.tenant_id)
        if not tenant:
            raise AppError(404, "NOT_FOUND", "Organization not found")
        return {"id": str(tenant.id), "name": tenant.name, "slug": tenant.slug,
                "status": tenant.status, "ai_mode": tenant.ai_mode,
                "retention_hours": tenant.retention_hours,
                "require_release_approval": tenant.require_release_approval,
                "email_enabled": mail_enabled(request.app.state.settings),
                "email_domains": normalise_domains(request.app.state.settings.allowed_email_domains)}


@router.get("/centres")
def list_centres(request: Request, principal: Principal = Depends(require_mfa)) -> list[dict[str, str]]:
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        query = select(Centre).order_by(Centre.name)
        if not set(principal.roles).intersection({"org_owner", "org_admin"}):
            if not principal.centre_ids:
                return []
            query = query.where(Centre.id.in_(principal.centre_ids))
        centres = list(db.scalars(query))
        return [{"id": str(c.id), "name": c.name} for c in centres]


@router.post("/centres", status_code=201)
def create_centre(body: CentreCreate, request: Request,
                  principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if not set(principal.roles).intersection({"org_owner", "org_admin"}):
        raise AppError(403, "FORBIDDEN", "Only organization owners and administrators can create centres")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        if db.scalar(select(Centre.id).where(Centre.name == body.name.strip())):
            raise AppError(409, "NAME_IN_USE", "A centre with this name already exists")
        centre = Centre(tenant_id=principal.tenant_id, name=body.name.strip())
        db.add(centre)
        db.flush()
        append_audit(db, principal.tenant_id, "centre.created", principal.user_id,
                     "centre", str(centre.id), {})
        return {"id": str(centre.id), "name": centre.name}


@router.patch("/organization")
def update_organization(body: OrganizationUpdate, request: Request,
                        principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Owner-only: rename the organisation or change how long papers are kept."""
    if "org_owner" not in principal.roles:
        raise AppError(403, "FORBIDDEN", "Only an organisation owner can change these settings")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        tenant = db.get(Tenant, principal.tenant_id)
        if not tenant:
            raise AppError(404, "NOT_FOUND", "Organization not found")
        changed = {}
        if body.name is not None:
            tenant.name = body.name.strip()
            changed["name"] = True
        if body.retention_hours is not None:
            tenant.retention_hours = body.retention_hours
            changed["retention_hours"] = body.retention_hours
        if body.require_release_approval is not None:
            tenant.require_release_approval = body.require_release_approval
            changed["require_release_approval"] = body.require_release_approval
        append_audit(db, principal.tenant_id, "organization.updated", principal.user_id,
                     "tenant", str(tenant.id), changed)
        return {"id": str(tenant.id), "name": tenant.name, "slug": tenant.slug,
                "status": tenant.status, "ai_mode": tenant.ai_mode,
                "retention_hours": tenant.retention_hours,
                "require_release_approval": tenant.require_release_approval,
                "email_enabled": mail_enabled(request.app.state.settings),
                "email_domains": normalise_domains(request.app.state.settings.allowed_email_domains)}


@router.patch("/centres/{centre_id}")
def rename_centre(centre_id: uuid.UUID, body: CentreCreate, request: Request,
                  principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if not set(principal.roles).intersection({"org_owner", "org_admin"}):
        raise AppError(403, "FORBIDDEN", "Only organization owners and administrators can rename centres")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        centre = db.get(Centre, centre_id)
        if not centre:
            raise AppError(404, "NOT_FOUND", "Centre not found")
        if db.scalar(select(Centre.id).where(Centre.name == body.name.strip(), Centre.id != centre_id)):
            raise AppError(409, "NAME_IN_USE", "Another centre already has this name")
        centre.name = body.name.strip()
        append_audit(db, principal.tenant_id, "centre.renamed", principal.user_id, "centre", str(centre.id), {})
        return {"id": str(centre.id), "name": centre.name}
