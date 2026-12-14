"""Server-side session and role dependencies for API routes."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy import select, text

from ..core.errors import AppError
from ..db.models import AuthSession, Membership, User
from ..db.session import tenant_session
from .security import token_digest


@dataclass(frozen=True)
class Principal:
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    session_id: uuid.UUID
    email: str
    display_name: str
    roles: tuple[str, ...]
    centre_ids: tuple[uuid.UUID, ...]
    mfa_verified: bool
    csrf_hash: str


def get_principal(request: Request) -> Principal:
    engine = getattr(request.app.state, "engine", None)
    raw_token = request.cookies.get("exam_session")
    if engine is None or not raw_token:
        raise AppError(401, "AUTH_REQUIRED", "Sign in to continue")
    digest = token_digest(raw_token)
    try:
        with engine.connect() as conn:
            tenant_id = conn.execute(
                text("SELECT resolve_session_tenant(:digest)"), {"digest": digest}
            ).scalar_one_or_none()
    except Exception:
        raise AppError(503, "AUTH_UNAVAILABLE", "Authentication is temporarily unavailable") from None
    if not tenant_id:
        raise AppError(401, "AUTH_REQUIRED", "Sign in to continue")
    try:
        with tenant_session(engine, tenant_id) as db:
            session = db.scalar(select(AuthSession).where(AuthSession.token_hash == digest))
            if not session or session.revoked_at is not None or session.expires_at <= datetime.now(UTC):
                raise AppError(401, "AUTH_REQUIRED", "Sign in to continue")
            user = db.scalar(select(User).where(User.id == session.user_id, User.status == "active"))
            if not user:
                raise AppError(401, "AUTH_REQUIRED", "Sign in to continue")
            memberships = list(db.scalars(select(Membership).where(Membership.user_id == user.id)))
            now = datetime.now(UTC)
            # Coarse activity stamp for "Active sessions"; at most one write per 5 minutes.
            if session.last_seen_at is None or (now - session.last_seen_at).total_seconds() > 300:
                session.last_seen_at = now
            return Principal(
                tenant_id=tenant_id, user_id=user.id, session_id=session.id, email=user.email,
                display_name=user.display_name, roles=tuple(m.role for m in memberships),
                centre_ids=tuple(m.centre_id for m in memberships if m.centre_id),
                mfa_verified=session.mfa_verified, csrf_hash=session.csrf_hash,
            )
    except AppError:
        raise
    except Exception:
        raise AppError(503, "AUTH_UNAVAILABLE", "Authentication is temporarily unavailable") from None


def current_principal(principal: Principal = Depends(get_principal)) -> Principal:
    return principal


def require_mfa(principal: Principal = Depends(get_principal)) -> Principal:
    if any(role in {"org_owner", "org_admin"} for role in principal.roles) and not principal.mfa_verified:
        raise AppError(403, "MFA_REQUIRED", "Complete multi-factor authentication before continuing")
    return principal


def require_csrf(request: Request, principal: Principal = Depends(require_mfa)) -> Principal:
    import hashlib
    import hmac

    submitted = request.headers.get("x-csrf-token", "")
    if not submitted or not hmac.compare_digest(hashlib.sha256(submitted.encode()).hexdigest(), principal.csrf_hash):
        raise AppError(403, "CSRF_FAILED", "Request verification failed")
    return principal


def require_roles(*allowed: str):
    def dependency(principal: Principal = Depends(require_mfa)) -> Principal:
        if not set(principal.roles).intersection(allowed):
            raise AppError(403, "FORBIDDEN", "You do not have permission to perform this action")
        return principal
    return dependency


def require_csrf_any(request: Request, principal: Principal = Depends(get_principal)) -> Principal:
    """CSRF validation for endpoints needed to enrol mandatory MFA before privileged access."""
    import hashlib
    import hmac

    submitted = request.headers.get("x-csrf-token", "")
    if not submitted or not hmac.compare_digest(hashlib.sha256(submitted.encode()).hexdigest(), principal.csrf_hash):
        raise AppError(403, "CSRF_FAILED", "Request verification failed")
    return principal
