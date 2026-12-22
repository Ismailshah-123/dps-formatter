"""Password login, opaque server-side sessions, and mandatory TOTP MFA for privileged roles.

Endpoints (prefix /api/v1/auth): bootstrap, login, me, mfa/setup, mfa/verify, logout,
activate (one-time invitation/reset token -> set password), password (change own password).
This route module never logs credentials or document content. Tenant identity is resolved from a
slug at login, from a session digest after login, and from an activation-token digest during
activation; all tenant data access uses transaction-local PostgreSQL RLS context.
Abuse controls: per-address and per-account sliding-window limits (core.ratelimit), per-user
lockout after 8 failures, and a dummy Argon2 verification for unknown e-mails so response time
does not reveal which accounts exist.
Tests: tests/unit/test_auth_security.py, tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import re
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from ...auth.dependencies import (
    Principal,
    get_principal,
    require_csrf,
    require_csrf_any,
    require_mfa,
)
from ...auth.security import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    hash_password,
    new_token,
    provisioning_uri,
    token_digest,
    utcnow,
    verify_password,
    verify_totp_counter,
)
from ...core.access_policy import require_school_email, school_email_ok
from ...core.errors import AppError
from ...core.ratelimit import client_address, limiter
from ...db.models import AuthSession, Centre, Membership, Tenant, User
from ...db.session import append_audit, resolve_tenant, tenant_session

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
# Roles that must use an authenticator. B2: a centre manager or an approver can open and
# release every paper of a whole centre, so a password alone is not enough for them either.
_PRIVILEGED = {"org_owner", "org_admin", "centre_manager", "approver"}
# Verified against when the e-mail is unknown, so timing does not reveal account existence.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


def _audit_auth_failure(db, tenant_id, user, action: str, reason: str, locked: bool) -> None:
    """Record a refused sign-in on the tenant's hash chain (finding B1).

    Metadata carries a reason code and whether the account is now locked -- never the
    address that was tried and never anything derived from the password.
    """
    append_audit(db, tenant_id, action, user.id if user is not None else None,
                 "user", str(user.id) if user is not None else None,
                 {"reason": reason, "locked": locked})
LOGIN_LIMIT_PER_ADDRESS = (60, 300)     # per source IP; a school NAT shares one IP
LOGIN_LIMIT_PER_ACCOUNT = (10, 300)
BOOTSTRAP_LIMIT_PER_ADDRESS = (5, 3600)
ACTIVATION_LIMIT_PER_ADDRESS = (30, 900)


class BootstrapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_name: str = Field(min_length=2, max_length=200)
    organization_slug: str = Field(min_length=3, max_length=63, pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
    centre_name: str = Field(min_length=2, max_length=200)
    owner_name: str = Field(min_length=2, max_length=200)
    owner_email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=1024)
    bootstrap_token: str | None = Field(default=None, max_length=256)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_slug: str = Field(min_length=3, max_length=63)
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    totp_code: str | None = Field(default=None, pattern=r"^\d{6}$")


class TotpVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^\d{6}$")


class ActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=40, max_length=128, pattern=r"^[0-9a-f-]{36}\.[A-Za-z0-9_-]{20,90}$")
    password: str = Field(min_length=12, max_length=1024)


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


def _set_session_cookies(response: Response, request: Request, session_token: str, csrf_token: str) -> None:
    settings = request.app.state.settings
    common = {"secure": settings.cookie_secure, "samesite": settings.cookie_samesite,
              "path": "/", "max_age": settings.session_hours * 3600}
    response.set_cookie("exam_session", session_token, httponly=True, **common)
    response.set_cookie("exam_csrf", csrf_token, httponly=False, **common)


def _clear_session_cookies(response: Response, request: Request) -> None:
    settings = request.app.state.settings
    response.delete_cookie("exam_session", path="/", secure=settings.cookie_secure,
                           httponly=True, samesite=settings.cookie_samesite)
    response.delete_cookie("exam_csrf", path="/", secure=settings.cookie_secure,
                           httponly=False, samesite=settings.cookie_samesite)


def _require_bootstrap_allowed(engine: object, configured: str, supplied: str | None) -> None:
    """QA-004: bootstrap is a one-time installation step, not a public sign-up form.

    With EXAM_BOOTSTRAP_TOKEN configured, the caller must present it (constant-time compare).
    Without one (development only; production refuses to start), bootstrap is allowed only
    while no organisation exists yet.
    """
    import hmac

    from sqlalchemy import text

    if configured:
        if not supplied or not hmac.compare_digest(configured.encode(), supplied.encode()):
            raise AppError(403, "BOOTSTRAP_LOCKED",
                           "Organisation setup requires the installation setup token")
        return
    try:
        with engine.connect() as conn:  # type: ignore[attr-defined]
            count = conn.execute(text("SELECT tenant_count()")).scalar_one()
    except Exception:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not available") from None
    if count:
        raise AppError(403, "BOOTSTRAP_LOCKED",
                       "This installation is already set up. Ask your administrator for an invitation")


@router.get("/bootstrap/status")
def bootstrap_status(request: Request) -> dict[str, object]:
    """Tell the sign-in screen whether first-time setup is available (no tenant data)."""
    from sqlalchemy import text

    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        return {"setup_available": False, "token_required": False}
    token_required = bool(request.app.state.settings.bootstrap_token)
    try:
        with engine.connect() as conn:
            count = conn.execute(text("SELECT tenant_count()")).scalar_one()
    except Exception:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not available") from None
    return {"setup_available": token_required or count == 0, "token_required": token_required}


@router.post("/bootstrap", status_code=201)
def bootstrap(body: BootstrapRequest, request: Request) -> dict[str, str]:
    """Create the first tenant and owner. Production should put an abuse-control/rate limit here."""
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not configured")
    limiter.hit(f"bootstrap:{client_address(request)}", *BOOTSTRAP_LIMIT_PER_ADDRESS)
    _require_bootstrap_allowed(engine, request.app.state.settings.bootstrap_token,
                               body.bootstrap_token)
    if not _SLUG.fullmatch(body.organization_slug) or not _EMAIL.fullmatch(body.owner_email):
        raise AppError(422, "INVALID_INPUT", "Organization slug or email is invalid")
    if len(body.owner_email) > 320:
        raise AppError(422, "INVALID_INPUT", "Email is invalid")
    owner_email = body.owner_email.strip().lower()
    require_school_email(request, owner_email)
    try:
        owner_hash = hash_password(body.password)
    except ValueError:
        raise AppError(422, "WEAK_PASSWORD", "Use a password with at least 12 characters") from None
    tenant_id = uuid.uuid4()
    try:
        # Setting the tenant context before insert satisfies the tenants table's RLS policy.
        with tenant_session(engine, tenant_id) as db:
            if db.scalar(select(Tenant.id).where(Tenant.slug == body.organization_slug)):
                raise AppError(409, "SLUG_UNAVAILABLE", "That organization address is unavailable")
            tenant = Tenant(id=tenant_id, name=body.organization_name.strip(), slug=body.organization_slug,
                            ai_mode=request.app.state.settings.ai_default_mode,
                            retention_hours=request.app.state.settings.default_retention_hours)
            db.add(tenant)
            db.flush()
            centre = Centre(tenant_id=tenant_id, name=body.centre_name.strip())
            db.add(centre)
            owner = User(tenant_id=tenant_id, email=owner_email, display_name=body.owner_name.strip(),
                         password_hash=owner_hash, status="active", mfa_enabled=False)
            db.add(owner)
            db.flush()
            db.add(Membership(tenant_id=tenant_id, user_id=owner.id, centre_id=None, role="org_owner"))
            append_audit(db, tenant_id, "organization.bootstrap", owner.id, "tenant", str(tenant_id),
                         {"slug": body.organization_slug})
    except AppError:
        raise
    except Exception:
        # Unique conflicts and DB details must not be exposed to callers.
        raise AppError(409, "BOOTSTRAP_FAILED", "Organization could not be created; check the slug and retry") from None
    return {"status": "created", "organization_slug": body.organization_slug,
            "next_step": "Sign in and complete mandatory MFA enrollment before using the workspace"}


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response) -> dict[str, object]:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not configured")
    email = body.email.strip().lower()
    limiter.hit(f"login-ip:{client_address(request)}", *LOGIN_LIMIT_PER_ADDRESS)
    limiter.hit(f"login-acct:{body.organization_slug}:{email}", *LOGIN_LIMIT_PER_ACCOUNT)
    if not _SLUG.fullmatch(body.organization_slug):
        verify_password(_DUMMY_HASH, body.password)
        raise AppError(401, "INVALID_CREDENTIALS", "Organization, email, or password is incorrect")
    tenant_id = resolve_tenant(engine, body.organization_slug)
    if not tenant_id:
        verify_password(_DUMMY_HASH, body.password)
        raise AppError(401, "INVALID_CREDENTIALS", "Organization, email, or password is incorrect")
    now = utcnow()
    auth_error: tuple[int, str, str] | None = None
    session_token = csrf_token = ""
    roles_out: list[str] = []
    display_name = ""
    mfa_enabled = False
    try:
        with tenant_session(engine, tenant_id) as db:
            user = db.scalar(select(User).where(User.email == email))
            if user is None or not user.password_hash:
                verify_password(_DUMMY_HASH, body.password)
            password_ok = bool(user and user.status == "active" and
                               not (user.locked_until and user.locked_until > now) and
                               verify_password(user.password_hash, body.password))
            if password_ok and not school_email_ok(request, email):
                password_ok = False  # address outside the school's domains: same answer
            if not password_ok:
                locked = False
                if user and user.status == "active":
                    user.failed_logins += 1
                    if user.failed_logins >= 8:
                        user.locked_until = now + timedelta(minutes=15)
                        locked = True
                # B1: a failed sign-in and a lockout are security events and must be on the
                # hash chain. Reason code only -- never the address tried, never the password.
                _audit_auth_failure(db, tenant_id, user, "auth.login_failed", "BAD_CREDENTIALS", locked)
                auth_error = (401, "INVALID_CREDENTIALS", "Organization, email, or password is incorrect")
            else:
                roles = set(db.scalars(select(Membership.role).where(Membership.user_id == user.id)))
                privileged = bool(roles.intersection(_PRIVILEGED))
                mfa_valid = True
                if privileged and user.mfa_enabled:
                    if not body.totp_code or not user.mfa_secret_ciphertext:
                        auth_error = (401, "MFA_CODE_REQUIRED", "Enter the current authenticator code")
                        mfa_valid = False
                    else:
                        try:
                            secret = decrypt_totp_secret(user.mfa_secret_ciphertext, request.app.state.settings.secret_key)
                        except ValueError:
                            raise AppError(503, "MFA_UNAVAILABLE", "MFA verification is unavailable; contact an administrator") from None
                        counter = verify_totp_counter(secret, body.totp_code)
                        if counter is None or (user.last_totp_counter is not None
                                               and counter <= user.last_totp_counter):
                            # B3: not a current code, or one already used. An older code
                            # still inside the window is refused for the same reason.
                            auth_error = (401, "INVALID_MFA_CODE", "Authenticator code is incorrect")
                            mfa_valid = False
                        else:
                            user.last_totp_counter = counter
                if not mfa_valid:
                    user.failed_logins += 1
                    locked = False
                    if user.failed_logins >= 8:
                        user.locked_until = now + timedelta(minutes=15)
                        locked = True
                    _audit_auth_failure(db, tenant_id, user, "auth.mfa_failed",
                                        (auth_error or (0, "MFA_FAILED", ""))[1], locked)
                else:
                    user.failed_logins = 0
                    user.locked_until = None
                    user.last_login_at = now
                    session_token, csrf_token = new_token(), new_token()
                    session = AuthSession(tenant_id=tenant_id, user_id=user.id,
                                          token_hash=token_digest(session_token), csrf_hash=token_digest(csrf_token),
                                          mfa_verified=not privileged or user.mfa_enabled,
                                          user_agent=(request.headers.get("user-agent") or "")[:160] or None,
                                          last_seen_at=now,
                                          expires_at=now + timedelta(hours=request.app.state.settings.session_hours))
                    db.add(session)
                    db.flush()
                    append_audit(db, tenant_id, "auth.login", user.id, "session", str(session.id),
                                 {"mfa_verified": session.mfa_verified})
                    roles_out = sorted(roles)
                    display_name = user.display_name
                    mfa_enabled = user.mfa_enabled
    except AppError:
        raise
    except Exception:
        raise AppError(503, "AUTH_UNAVAILABLE", "Authentication is temporarily unavailable") from None
    if auth_error:
        raise AppError(*auth_error)
    _set_session_cookies(response, request, session_token, csrf_token)
    return {"status": "authenticated", "display_name": display_name, "roles": roles_out,
            "mfa_enabled": mfa_enabled, "mfa_setup_required": bool(set(roles_out).intersection(_PRIVILEGED)) and not mfa_enabled}


@router.get("/me")
def me(request: Request, principal: Principal = Depends(get_principal)) -> dict[str, object]:
    privileged = bool(set(principal.roles).intersection(_PRIVILEGED))
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.get(User, principal.user_id)
        email_notifications = bool(user and user.email_notifications)
        mfa_enabled = bool(user and user.mfa_enabled)
        last_login = user.last_login_at.isoformat() if user and user.last_login_at else None
    return {"email_notifications": email_notifications, "mfa_enabled": mfa_enabled,
            "last_login_at": last_login, "user_id": str(principal.user_id), "tenant_id": str(principal.tenant_id),
            "email": principal.email, "display_name": principal.display_name,
            "roles": sorted(set(principal.roles)), "centre_ids": [str(c) for c in principal.centre_ids],
            "mfa_verified": principal.mfa_verified,
            "mfa_setup_required": privileged and not principal.mfa_verified}


@router.post("/mfa/setup")
def mfa_setup(request: Request, principal: Principal = Depends(require_csrf_any)) -> dict[str, str]:
    if not set(principal.roles).intersection(_PRIVILEGED):
        raise AppError(403, "FORBIDDEN", "MFA enrollment endpoint is for organization owners and administrators")
    engine = request.app.state.engine
    with tenant_session(engine, principal.tenant_id) as db:
        user = db.get(User, principal.user_id)
        if not user or user.mfa_enabled:
            raise AppError(409, "MFA_ALREADY_ENABLED", "MFA is already enabled; use the verification code at sign-in")
        secret = generate_totp_secret()
        user.mfa_secret_ciphertext = encrypt_totp_secret(secret, request.app.state.settings.secret_key)
        append_audit(db, principal.tenant_id, "auth.mfa.enrollment_started", principal.user_id,
                     "user", str(principal.user_id), {})
        email = user.email
    return {"secret": secret, "provisioning_uri": provisioning_uri(secret, email),
            "instructions": "Add this account to an authenticator app, then verify a six-digit code. Keep the secret private."}


@router.post("/mfa/verify")
def mfa_verify(body: TotpVerifyRequest, request: Request, response: Response,
               principal: Principal = Depends(require_csrf_any)) -> dict[str, str]:
    if not set(principal.roles).intersection(_PRIVILEGED):
        raise AppError(403, "FORBIDDEN", "MFA enrollment endpoint is for organization owners and administrators")
    engine = request.app.state.engine
    with tenant_session(engine, principal.tenant_id) as db:
        user = db.get(User, principal.user_id)
        session = db.get(AuthSession, principal.session_id)
        if not user or not session or user.mfa_enabled or not user.mfa_secret_ciphertext:
            raise AppError(409, "MFA_SETUP_REQUIRED", "Start MFA enrollment before verifying")
        try:
            secret = decrypt_totp_secret(user.mfa_secret_ciphertext, request.app.state.settings.secret_key)
        except ValueError:
            raise AppError(503, "MFA_UNAVAILABLE", "MFA verification is unavailable; contact an administrator") from None
        counter = verify_totp_counter(secret, body.code)
        if counter is None or (user.last_totp_counter is not None
                               and counter <= user.last_totp_counter):
            raise AppError(401, "INVALID_MFA_CODE", "Authenticator code is incorrect")
        user.last_totp_counter = counter   # B3: this code is now spent
        user.mfa_enabled = True
        session.mfa_verified = True
        # Rotate both tokens after privilege elevation to prevent session fixation.
        rotated_session_token, rotated_csrf_token = new_token(), new_token()
        session.token_hash = token_digest(rotated_session_token)
        session.csrf_hash = token_digest(rotated_csrf_token)
        append_audit(db, principal.tenant_id, "auth.mfa.enabled", principal.user_id,
                     "user", str(principal.user_id), {})
    _set_session_cookies(response, request, rotated_session_token, rotated_csrf_token)
    return {"status": "mfa_enabled", "message": "MFA is enabled for this account and required at future sign-ins"}


@router.post("/logout")
def logout(request: Request, response: Response,
           principal: Principal = Depends(require_csrf_any)) -> dict[str, str]:
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        session = db.get(AuthSession, principal.session_id)
        if session and not session.revoked_at:
            session.revoked_at = utcnow()
            append_audit(db, principal.tenant_id, "auth.logout", principal.user_id,
                         "session", str(session.id), {})
    _clear_session_cookies(response, request)
    return {"status": "signed_out"}


def _set_new_password(user: User, password: str) -> None:
    try:
        user.password_hash = hash_password(password)
    except ValueError:
        raise AppError(422, "WEAK_PASSWORD", "Use a password with at least 12 characters") from None


@router.post("/activate")
def activate(body: ActivateRequest, request: Request) -> dict[str, str]:
    """Redeem a one-time invitation or password-reset token and set a password.

    The token's non-secret prefix names the tenant; the user is then found by the digest of
    the whole token inside that tenant's RLS context. Tokens are single-use, expire
    (EXAM_ACTIVATION_HOURS), and redeeming one revokes the user's existing sessions.
    """
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not configured")
    limiter.hit(f"activate:{client_address(request)}", *ACTIVATION_LIMIT_PER_ADDRESS)
    digest = token_digest(body.token)
    invalid = AppError(400, "ACTIVATION_INVALID",
                       "This link is invalid or has expired. Ask your administrator for a new one")
    try:
        tenant_id = uuid.UUID(body.token.split(".", 1)[0])
    except ValueError:
        raise invalid from None
    now = utcnow()
    with tenant_session(engine, tenant_id) as db:
        user = db.scalar(select(User).where(User.activation_token_hash == digest).with_for_update())
        if (not user or user.status == "disabled" or not user.activation_expires_at
                or user.activation_expires_at <= now):
            raise invalid
        if not school_email_ok(request, user.email):
            raise AppError(403, "EMAIL_DOMAIN_NOT_ALLOWED",
                           "Only school e-mail addresses can use this service")
        _set_new_password(user, body.password)
        was_invited = user.status == "invited"
        user.status = "active"
        user.activation_token_hash = None
        user.activation_expires_at = None
        user.failed_logins = 0
        user.locked_until = None
        for session in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id,
                                                            AuthSession.revoked_at.is_(None))):
            session.revoked_at = now
        append_audit(db, tenant_id, "user.activated" if was_invited else "user.password_reset_completed",
                     user.id, "user", str(user.id), {})
        tenant = db.get(Tenant, tenant_id)
        slug = tenant.slug if tenant else ""
    return {"status": "activated", "organization_slug": slug,
            "message": "Password set. You can now sign in"}


@router.post("/password")
def change_password(body: PasswordChangeRequest, request: Request, response: Response,
                    principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    """Change own password; revokes every other session of this user."""
    limiter.hit(f"password:{principal.user_id}", 10, 900)
    now = utcnow()
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.get(User, principal.user_id)
        if not user or not verify_password(user.password_hash, body.current_password):
            raise AppError(401, "INVALID_CREDENTIALS", "Current password is incorrect")
        _set_new_password(user, body.new_password)
        for session in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id,
                                                            AuthSession.revoked_at.is_(None),
                                                            AuthSession.id != principal.session_id)):
            session.revoked_at = now
        append_audit(db, principal.tenant_id, "user.password_changed", user.id, "user", str(user.id), {})
    return {"status": "password_changed", "message": "Password changed. Other sessions were signed out"}


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    email_notifications: bool | None = None


@router.patch("/me")
def update_me(body: ProfileUpdate, request: Request,
              principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Update own display name and e-mail notification preference."""
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        user = db.get(User, principal.user_id)
        if not user:
            raise AppError(404, "NOT_FOUND", "User not found")
        changed: dict[str, object] = {}
        if body.display_name is not None and body.display_name.strip():
            user.display_name = body.display_name.strip()
            changed["display_name"] = True
        if body.email_notifications is not None:
            user.email_notifications = body.email_notifications
            changed["email_notifications"] = body.email_notifications
        append_audit(db, principal.tenant_id, "user.profile_updated", user.id, "user", str(user.id), changed)
        return {"display_name": user.display_name, "email_notifications": user.email_notifications}


@router.get("/sessions")
def list_sessions(request: Request, principal: Principal = Depends(require_mfa)) -> list[dict[str, object]]:
    """The caller's active sessions (device hint, sign-in time, last activity)."""
    now = utcnow()
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        rows = db.scalars(select(AuthSession).where(
            AuthSession.user_id == principal.user_id, AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now).order_by(AuthSession.created_at.desc()))
        return [{"id": str(r.id), "user_agent": r.user_agent or "Unknown device",
                 "created_at": r.created_at.isoformat(),
                 "last_seen_at": r.last_seen_at.isoformat() if r.last_seen_at else None,
                 "expires_at": r.expires_at.isoformat(), "current": r.id == principal.session_id}
                for r in rows]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: uuid.UUID, request: Request,
                   principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    """Sign out one of the caller's other sessions (use /logout for the current one)."""
    if session_id == principal.session_id:
        raise AppError(409, "CURRENT_SESSION", "Use sign out to end the current session")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        row = db.scalar(select(AuthSession).where(AuthSession.id == session_id,
                                                  AuthSession.user_id == principal.user_id))
        if not row or row.revoked_at is not None:
            raise AppError(404, "NOT_FOUND", "Session not found")
        row.revoked_at = utcnow()
        append_audit(db, principal.tenant_id, "auth.session_revoked", principal.user_id,
                     "session", str(row.id), {})
    return {"status": "revoked"}
