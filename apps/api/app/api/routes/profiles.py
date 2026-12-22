"""Tenant-scoped, versioned formatting profiles with explicit approval and activation.

Endpoints (prefix /api/v1/profiles): POST "" (new profile, draft v1; optional built-in
``template``), GET "/templates", GET "" (list with versions), POST /{profile_id}/versions (new draft version), POST /{version_id}/approve,
POST /{version_id}/activate. Approved versions are immutable (DB trigger).

Purpose: store schema-validated rule snapshots and require an organization administrator to
approve and activate them. No inferred sample-paper rules are auto-enabled.
Security: RLS context is set by tenant_session; profile IDs are resolved within that tenant.
"""
from __future__ import annotations

import uuid
from typing import Literal

from docx_engine import Profile as EngineProfile
from docx_engine import baseline_calibri_12, template_list, template_profile
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from ...auth.dependencies import Principal, require_csrf, require_mfa
from ...core.errors import AppError
from ...db.models import Centre, Profile, ProfileVersion
from ...db.session import append_audit, tenant_session

router = APIRouter(prefix="/api/v1/profiles", tags=["profiles"])
ADMIN_ROLES = {"org_owner", "org_admin"}


class ProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    centre_id: uuid.UUID | None = None
    rules: list[dict] | None = None
    layout: dict | None = None
    # Start from a built-in template the owner supplied (docx_engine.templates).
    template: Literal["dps_senior_v1", "dps_junior_v1", "dps_large_print_v1",
                      "dps_shared_layout_v1"] | None = None


def _profile_payload(row: Profile, versions: list[ProfileVersion]) -> dict[str, object]:
    return {"id": str(row.id), "name": row.name, "centre_id": str(row.centre_id) if row.centre_id else None,
            "versions": [{"id": str(v.id), "version": v.version, "status": v.status,
                          "content_hash": v.content_hash, "rules": v.rules_json.get("rules", []),
                          "layout": v.rules_json.get("layout")}
                         for v in versions]}


@router.post("", status_code=201)
def create_profile(body: ProfileCreate, request: Request,
                   principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    if not set(principal.roles).intersection(ADMIN_ROLES | {"centre_manager"}):
        raise AppError(403, "FORBIDDEN", "Your role cannot create formatting profiles")
    if ("centre_manager" in principal.roles and not set(principal.roles).intersection(ADMIN_ROLES)
            and (body.centre_id is None or body.centre_id not in principal.centre_ids)):
        raise AppError(404, "NOT_FOUND", "Centre not found")
    base = (template_profile(body.template) if body.template
            else baseline_calibri_12()).model_dump(mode="json")
    if body.rules is not None:
        base["rules"] = body.rules
    if body.layout is not None:
        base["layout"] = body.layout
    base["name"] = body.name
    base["version"] = 1
    try:
        validated = EngineProfile.model_validate(base)
    except ValueError:
        raise AppError(422, "INVALID_PROFILE", "Formatting profile rules failed validation") from None
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        if body.centre_id and not db.scalar(select(Centre.id).where(Centre.id == body.centre_id)):
            raise AppError(404, "NOT_FOUND", "Centre not found")
        row = Profile(tenant_id=principal.tenant_id, centre_id=body.centre_id, name=body.name.strip())
        db.add(row)
        db.flush()
        version = ProfileVersion(tenant_id=principal.tenant_id, profile_id=row.id, version=1,
                                 status="draft", rules_json=validated.model_dump(mode="json"),
                                 content_hash=validated.content_hash(), created_by=principal.user_id)
        db.add(version)
        db.flush()
        append_audit(db, principal.tenant_id, "profile.draft_created", principal.user_id,
                     "profile_version", str(version.id), {"version": 1, "content_hash": version.content_hash})
        return _profile_payload(row, [version])


@router.get("/templates")
def list_templates(principal: Principal = Depends(require_mfa)) -> list[dict[str, str]]:
    """Built-in starting points (owner-supplied rules). Creating from one makes a DRAFT."""
    if not set(principal.roles).intersection(ADMIN_ROLES | {"centre_manager"}):
        raise AppError(403, "FORBIDDEN", "Your role cannot view formatting profiles")
    return template_list()


@router.get("")
def list_profiles(request: Request, principal: Principal = Depends(require_mfa)) -> list[dict[str, object]]:
    if not set(principal.roles).intersection(ADMIN_ROLES | {"centre_manager"}):
        raise AppError(403, "FORBIDDEN", "Your role cannot view formatting profiles")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        profiles = list(db.scalars(select(Profile).order_by(Profile.name)))
        result = []
        for row in profiles:
            versions = list(db.scalars(select(ProfileVersion).where(ProfileVersion.profile_id == row.id)
                                       .order_by(ProfileVersion.version.desc())))
            result.append(_profile_payload(row, versions))
        return result


UPLOAD_ROLES = ADMIN_ROLES | {"centre_manager", "formatter", "teacher"}


@router.get("/active")
def list_active_profiles(request: Request,
                         principal: Principal = Depends(require_mfa)) -> list[dict[str, object]]:
    """GET /api/v1/profiles/active: the ACTIVE versions staff may choose at upload.

    Auth: signed in (MFA for owners/admins); roles that can upload. Tenant-scoped by RLS.
    Returns only id, name, version and whether the version prints the standard header (so the
    upload form knows to ask for a header title); rule details stay with administrators.
    Without this, teachers could only upload against the font-only baseline.
    """
    if not set(principal.roles).intersection(UPLOAD_ROLES):
        raise AppError(403, "FORBIDDEN", "Your role cannot upload papers")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        rows = db.execute(select(ProfileVersion, Profile.name)
                          .join(Profile, Profile.id == ProfileVersion.profile_id)
                          .where(ProfileVersion.status == "active")
                          .order_by(Profile.name, ProfileVersion.version.desc())).all()
        out: list[dict[str, object]] = []
        for version, name in rows:
            layout = (version.rules_json or {}).get("layout") or {}
            header = layout.get("header") or {}
            out.append({"id": str(version.id), "name": name, "version": version.version,
                        "header": bool(header.get("enabled"))})
        return out


@router.post("/{version_id}/approve")
def approve_profile(version_id: uuid.UUID, request: Request,
                    principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if not set(principal.roles).intersection(ADMIN_ROLES):
        raise AppError(403, "FORBIDDEN", "Only organization owners and administrators can approve profiles")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        version = db.scalar(select(ProfileVersion).where(ProfileVersion.id == version_id))
        if not version or version.status != "draft":
            raise AppError(404, "NOT_FOUND", "Draft profile version not found")
        try:
            validated = EngineProfile.model_validate(version.rules_json)
        except ValueError:
            raise AppError(422, "INVALID_PROFILE", "Stored profile failed validation") from None
        if validated.content_hash() != version.content_hash:
            raise AppError(409, "PROFILE_HASH_MISMATCH", "Profile integrity check failed")
        # B8: separation of duties. A formatting profile decides how every paper in the
        # school is laid out, so the person who wrote it may not also approve it -- the
        # same rule the release workflow already applies to papers.
        if version.created_by == principal.user_id:
            raise AppError(403, "SELF_APPROVAL_FORBIDDEN",
                           "A profile must be approved by someone other than the person "
                           "who wrote it")
        version.status = "approved"
        version.approved_by = principal.user_id
        from sqlalchemy import func
        version.approved_at = func.now()
        append_audit(db, principal.tenant_id, "profile.approved", principal.user_id,
                     "profile_version", str(version.id), {"version": version.version})
        return {"version_id": str(version.id), "status": version.status}


@router.post("/{version_id}/discard")
def discard_draft(version_id: uuid.UUID, request: Request,
                  principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    """Throw away a draft nobody wants (finding B9).

    Only a draft can be discarded: an approved, active or retired version is part of the
    record of how real papers were formatted and must stay. Discarding is recorded, and
    the version number is not reused, so the history stays readable.
    """
    if not set(principal.roles).intersection(ADMIN_ROLES):
        raise AppError(403, "FORBIDDEN",
                       "Only organization owners and administrators can discard a draft")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        version = db.scalar(select(ProfileVersion).where(ProfileVersion.id == version_id))
        if not version:
            raise AppError(404, "NOT_FOUND", "Profile version not found")
        if version.status != "draft":
            raise AppError(409, "NOT_A_DRAFT",
                           "Only a draft can be discarded; approved and active versions are "
                           "part of the record of how papers were formatted")
        version.status = "discarded"
        append_audit(db, principal.tenant_id, "profile.draft_discarded", principal.user_id,
                     "profile_version", str(version.id), {"version": version.version})
        return {"version_id": str(version.id), "status": version.status}


@router.post("/{version_id}/activate")
def activate_profile(version_id: uuid.UUID, request: Request,
                     principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if not set(principal.roles).intersection(ADMIN_ROLES):
        raise AppError(403, "FORBIDDEN", "Only organization owners and administrators can activate profiles")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        version = db.scalar(select(ProfileVersion).where(ProfileVersion.id == version_id))
        # B9: "retired" is how a rollback happens. A retired version was approved once and
        # may have formatted real papers, so switching back to it is a legitimate and
        # sometimes urgent action -- not a reason to make someone re-approve it.
        if not version or version.status not in ("approved", "retired"):
            raise AppError(409, "PROFILE_NOT_APPROVED",
                           "Only an approved or previously retired version can be activated")
        rollback = version.status == "retired"
        siblings = list(db.scalars(select(ProfileVersion).where(ProfileVersion.profile_id == version.profile_id)))
        for old in siblings:
            if old.status == "active":
                old.status = "retired"
        version.status = "active"
        append_audit(db, principal.tenant_id,
                     "profile.rolled_back" if rollback else "profile.activated",
                     principal.user_id, "profile_version", str(version.id),
                     {"version": version.version, "rollback": rollback})
        return {"version_id": str(version.id), "status": version.status}


class VersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules: list[dict]
    layout: dict | None = None


@router.post("/{profile_id}/versions", status_code=201)
def create_version(profile_id: uuid.UUID, body: VersionCreate, request: Request,
                   principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Add a new DRAFT version to an existing profile (QA-015). Older versions are untouched;
    jobs stay pinned to the version they were processed with."""
    if not set(principal.roles).intersection(ADMIN_ROLES):
        raise AppError(403, "FORBIDDEN", "Only organization owners and administrators can add profile versions")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        row = db.get(Profile, profile_id)
        if not row:
            raise AppError(404, "NOT_FOUND", "Profile not found")
        versions = list(db.scalars(select(ProfileVersion).where(ProfileVersion.profile_id == row.id)
                                   .order_by(ProfileVersion.version.desc())))
        if any(v.status == "draft" for v in versions):
            raise AppError(409, "DRAFT_EXISTS", "Approve or discard the existing draft first")
        next_version = (versions[0].version if versions else 0) + 1
        try:
            validated = EngineProfile.model_validate({"schema_version": 1, "name": row.name,
                                                      "version": next_version, "rules": body.rules,
                                                      "layout": body.layout})
        except ValueError:
            raise AppError(422, "INVALID_PROFILE", "Formatting profile rules failed validation") from None
        version = ProfileVersion(tenant_id=principal.tenant_id, profile_id=row.id, version=next_version,
                                 status="draft", rules_json=validated.model_dump(mode="json"),
                                 content_hash=validated.content_hash(), created_by=principal.user_id)
        db.add(version)
        db.flush()
        append_audit(db, principal.tenant_id, "profile.draft_created", principal.user_id,
                     "profile_version", str(version.id),
                     {"version": next_version, "content_hash": version.content_hash})
        return _profile_payload(row, [version, *versions])
