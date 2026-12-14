"""Staff administration: invite, list, change roles, disable/enable, reset access (QA-007).

Endpoints (prefix /api/v1/users, organisation owners/administrators only, MFA + CSRF):
  GET    /                       list staff with roles, status and last sign-in
  POST   /                       invite a staff member; returns a one-time activation link
  PATCH  /{user_id}              change name, status (active/disabled) or role assignments
  POST   /{user_id}/access-link  issue a new one-time link (resend invite / password reset)
  POST   /{user_id}/revoke-sessions   sign the user out everywhere
  POST   /{user_id}/reset-mfa    owner only: clear a lost authenticator (forces re-enrolment)
Invariants:
  * no e-mail is sent: the administrator hands the link to the person (no SMTP configured);
    only the token's SHA-256 digest is stored and the link is shown exactly once
  * administrators cannot change their own roles or status, and the last active owner
    cannot be disabled or demoted
  * org_admin can assign every role except org_owner; only an owner can create owners
  * centre-scoped roles must name a centre of this tenant
Every change is written to the hash-chained audit log (ids and role names only).
Tests: tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...auth.access import CENTRE_SCOPED_ROLES, STAFF_ADMINS, assignable_roles, has_any
from ...auth.dependencies import Principal, require_csrf, require_mfa
from ...auth.security import new_token, token_digest, utcnow
from ...core.access_policy import require_school_email
from ...core.errors import AppError
from ...db.models import ROLES, AuthSession, Centre, Membership, User
from ...db.session import append_audit, tenant_session

router = APIRouter(prefix="/api/v1/users", tags=["staff"])
_EMAIL = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
RoleName = Literal["org_owner", "org_admin", "centre_manager", "formatter", "approver",
                   "teacher", "auditor"]
assert set(RoleName.__args__) == set(ROLES)  # type: ignore[attr-defined]


class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: RoleName
    centre_id: uuid.UUID | None = None


class InviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=320, pattern=_EMAIL)
    display_name: str = Field(min_length=2, max_length=200)
    assignments: list[Assignment] = Field(min_length=1, max_length=10)


class UpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=2, max_length=200)
    status: Literal["active", "disabled"] | None = None
    assignments: list[Assignment] | None = Field(default=None, min_length=1, max_length=10)


def _require_staff_admin(principal: Principal) -> None:
    if not has_any(principal, STAFF_ADMINS):
        raise AppError(403, "FORBIDDEN", "Only organisation owners and administrators manage staff")


def _validate_assignments(db: Session, principal: Principal, assignments: list[Assignment]) -> None:
    allowed = assignable_roles(principal)
    seen: set[tuple[str, uuid.UUID | None]] = set()
    for a in assignments:
        if a.role not in allowed:
            raise AppError(403, "ROLE_NOT_ASSIGNABLE", f"You cannot assign the {a.role} role")
        if a.role in CENTRE_SCOPED_ROLES and a.centre_id is None:
            raise AppError(422, "CENTRE_REQUIRED", f"The {a.role} role must be linked to a centre")
        if a.role not in CENTRE_SCOPED_ROLES and a.centre_id is not None:
            raise AppError(422, "CENTRE_NOT_ALLOWED", f"The {a.role} role applies to the whole organisation")
        if a.centre_id is not None and not db.scalar(select(Centre.id).where(Centre.id == a.centre_id)):
            raise AppError(404, "NOT_FOUND", "Centre not found")
        key = (a.role, a.centre_id)
        if key in seen:
            raise AppError(422, "DUPLICATE_ASSIGNMENT", "The same role and centre were listed twice")
        seen.add(key)


def _active_owner_count(db: Session, exclude: uuid.UUID | None = None) -> int:
    q = (select(func.count(func.distinct(Membership.user_id)))
         .join(User, User.id == Membership.user_id)
         .where(Membership.role == "org_owner", User.status == "active"))
    if exclude is not None:
        q = q.where(Membership.user_id != exclude)
    return int(db.scalar(q) or 0)


def _issue_link(request: Request, user: User) -> str:
    # "<tenant-uuid>.<256-bit random>": the prefix routes the request to the right tenant's
    # RLS context during activation; only the random part is secret.
    token = f"{user.tenant_id}.{new_token()}"
    user.activation_token_hash = token_digest(token)
    user.activation_expires_at = utcnow() + timedelta(hours=request.app.state.settings.activation_hours)
    base = request.app.state.settings.public_app_url.rstrip("/")
    return f"{base}/activate#token={token}"


def _mail_link(request: Request, to: str, name: str, link: str, invited: bool) -> bool:
    """E-mail the one-time link when SMTP is configured; returns whether it was accepted."""
    from ...core.mailer import send_mail

    settings = request.app.state.settings
    hours = settings.activation_hours
    if invited:
        subject = "You have been invited to Exam Centre Formatter"
        intro = "An administrator created an account for you."
    else:
        subject = "Reset your Exam Centre Formatter access"
        intro = "An administrator issued a new sign-in link for you."
    body = (f"Hello {name},\n\n{intro} Open this link to set your password "
            f"(valid for {hours} hours, single use):\n\n{link}\n\n"
            "If you did not expect this message, ignore it and tell your administrator.\n")
    return send_mail(settings, to, subject, body)


def _user_payload(user: User, memberships: list[Membership]) -> dict[str, object]:
    return {
        "id": str(user.id), "email": user.email, "display_name": user.display_name,
        "status": user.status, "mfa_enabled": user.mfa_enabled,
        "assignments": [{"role": m.role, "centre_id": str(m.centre_id) if m.centre_id else None}
                        for m in memberships],
        "activation_pending": user.activation_token_hash is not None,
        "activation_expires_at": user.activation_expires_at.isoformat() if user.activation_expires_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.get("")
def list_users(request: Request, principal: Principal = Depends(require_mfa)) -> list[dict[str, object]]:
    _require_staff_admin(principal)
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        users = list(db.scalars(select(User).order_by(User.display_name)))
        memberships = list(db.scalars(select(Membership)))
        by_user: dict[uuid.UUID, list[Membership]] = {}
        for m in memberships:
            by_user.setdefault(m.user_id, []).append(m)
        return [_user_payload(u, by_user.get(u.id, [])) for u in users]


@router.post("", status_code=201)
def invite_user(body: InviteRequest, request: Request,
                principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    _require_staff_admin(principal)
    email = body.email.strip().lower()
    require_school_email(request, email)
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        _validate_assignments(db, principal, body.assignments)
        if db.scalar(select(User.id).where(User.email == email)):
            raise AppError(409, "EMAIL_IN_USE", "A staff member with this e-mail already exists")
        user = User(tenant_id=principal.tenant_id, email=email, display_name=body.display_name.strip(),
                    password_hash=None, status="invited", mfa_enabled=False)
        db.add(user)
        db.flush()
        rows = [Membership(tenant_id=principal.tenant_id, user_id=user.id, role=a.role,
                           centre_id=a.centre_id) for a in body.assignments]
        db.add_all(rows)
        link = _issue_link(request, user)
        db.flush()
        append_audit(db, principal.tenant_id, "user.invited", principal.user_id, "user", str(user.id),
                     {"roles": sorted({a.role for a in body.assignments})})
        payload = _user_payload(user, rows)
        to, name = user.email, user.display_name
    payload["activation_url"] = link
    payload["email_sent"] = _mail_link(request, to, name, link, invited=True)
    return payload


@router.patch("/{user_id}")
def update_user(user_id: uuid.UUID, body: UpdateRequest, request: Request,
                principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    _require_staff_admin(principal)
    if user_id == principal.user_id and (body.status is not None or body.assignments is not None):
        raise AppError(409, "SELF_CHANGE_FORBIDDEN",
                       "Ask another administrator to change your own role or status")
    now = utcnow()
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.scalar(select(User).where(User.id == user_id).with_for_update())
        if not user:
            raise AppError(404, "NOT_FOUND", "Staff member not found")
        memberships = list(db.scalars(select(Membership).where(Membership.user_id == user.id)))
        current_roles = {m.role for m in memberships}
        if "org_owner" in current_roles and "org_owner" not in principal.roles:
            raise AppError(403, "FORBIDDEN", "Only an owner can change another owner")
        changes: list[str] = []
        if body.display_name is not None:
            user.display_name = body.display_name.strip()
            changes.append("display_name")
        losing_owner = "org_owner" in current_roles and (
            body.status == "disabled"
            or (body.assignments is not None and all(a.role != "org_owner" for a in body.assignments)))
        if losing_owner and _active_owner_count(db, exclude=user.id) == 0:
            raise AppError(409, "LAST_OWNER", "The organisation must keep at least one active owner")
        if body.assignments is not None:
            _validate_assignments(db, principal, body.assignments)
            for m in memberships:
                db.delete(m)
            db.flush()
            memberships = [Membership(tenant_id=principal.tenant_id, user_id=user.id, role=a.role,
                                      centre_id=a.centre_id) for a in body.assignments]
            db.add_all(memberships)
            changes.append("assignments")
        if body.status is not None and body.status != user.status:
            if user.status == "invited" and body.status == "active":
                raise AppError(409, "ACTIVATION_REQUIRED",
                               "Invited staff become active by opening their activation link")
            user.status = body.status
            changes.append("status")
            if body.status == "disabled":
                user.activation_token_hash = None
                user.activation_expires_at = None
                for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id,
                                                              AuthSession.revoked_at.is_(None))):
                    s.revoked_at = now
        if body.assignments is not None:
            # Role changes take effect immediately: existing sessions must re-authenticate.
            for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id,
                                                          AuthSession.revoked_at.is_(None))):
                s.revoked_at = now
        db.flush()
        append_audit(db, principal.tenant_id, "user.updated", principal.user_id, "user", str(user.id),
                     {"fields": changes, "status": user.status,
                      "roles": sorted({m.role for m in memberships})})
        return _user_payload(user, memberships)


@router.post("/{user_id}/access-link")
def issue_access_link(user_id: uuid.UUID, request: Request,
                      principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Resend an invitation or start a password reset; the old link stops working."""
    _require_staff_admin(principal)
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.scalar(select(User).where(User.id == user_id).with_for_update())
        if not user:
            raise AppError(404, "NOT_FOUND", "Staff member not found")
        if user.status == "disabled":
            raise AppError(409, "USER_DISABLED", "Re-enable this staff member first")
        roles = set(db.scalars(select(Membership.role).where(Membership.user_id == user.id)))
        if "org_owner" in roles and "org_owner" not in principal.roles:
            raise AppError(403, "FORBIDDEN", "Only an owner can reset another owner's access")
        link = _issue_link(request, user)
        append_audit(db, principal.tenant_id, "user.access_link_issued", principal.user_id,
                     "user", str(user.id), {"purpose": "invitation" if user.status == "invited" else "reset"})
        expires = user.activation_expires_at.isoformat() if user.activation_expires_at else None
        to, name, invited = user.email, user.display_name, user.status == "invited"
    return {"activation_url": link, "expires_at": expires,
            "email_sent": _mail_link(request, to, name, link, invited=invited)}


@router.post("/{user_id}/revoke-sessions")
def revoke_sessions(user_id: uuid.UUID, request: Request,
                    principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    _require_staff_admin(principal)
    now = utcnow()
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        if not db.scalar(select(User.id).where(User.id == user_id)):
            raise AppError(404, "NOT_FOUND", "Staff member not found")
        count = 0
        for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user_id,
                                                      AuthSession.revoked_at.is_(None))):
            s.revoked_at = now
            count += 1
        append_audit(db, principal.tenant_id, "user.sessions_revoked", principal.user_id,
                     "user", str(user_id), {"count": count})
    return {"revoked_sessions": count}


@router.post("/{user_id}/reset-mfa")
def reset_mfa(user_id: uuid.UUID, request: Request,
              principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if "org_owner" not in principal.roles:
        raise AppError(403, "FORBIDDEN", "Only an organisation owner can reset MFA")
    if user_id == principal.user_id:
        raise AppError(409, "SELF_CHANGE_FORBIDDEN", "Ask another owner to reset your MFA")
    now = utcnow()
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.scalar(select(User).where(User.id == user_id).with_for_update())
        if not user:
            raise AppError(404, "NOT_FOUND", "Staff member not found")
        user.mfa_enabled = False
        user.mfa_secret_ciphertext = None
        for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user_id,
                                                      AuthSession.revoked_at.is_(None))):
            s.revoked_at = now
        append_audit(db, principal.tenant_id, "user.mfa_reset", principal.user_id, "user", str(user_id), {})
    return {"status": "mfa_reset", "message": "The user must enrol a new authenticator at next sign-in"}
