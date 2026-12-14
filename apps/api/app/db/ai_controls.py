"""Tenant-persisted AI consent and atomic budget primitives.

Call only inside ``tenant_session``. These functions deliberately do not call a model
provider and never accept document content. HTTP authorization/CSRF belongs to the route.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import AIUsageBudget, Tenant, TenantAIConsent
from .session import append_audit

PRIVILEGED_ROLES = {"org_owner", "org_admin"}


def _utc_month_start(now: datetime) -> datetime:
    """Normalize an aware timestamp to the first instant of its UTC month."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    normalized = now.astimezone(UTC)
    return datetime(normalized.year, normalized.month, 1, tzinfo=UTC)


class AIPolicyDenied(RuntimeError):
    """The tenant's persisted policy does not permit an AI call."""


class AIBudgetExceeded(RuntimeError):
    """The tenant's persisted monthly budget cannot reserve the requested tokens."""


def record_ai_consent(
    session: Session,
    *,
    tenant_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_roles: tuple[str, ...],
    mode: str,
    granted: bool,
    terms_version: str,
) -> TenantAIConsent:
    """Append a consent/revocation event and update tenant mode atomically."""
    if not set(actor_roles).intersection(PRIVILEGED_ROLES):
        raise AIPolicyDenied("only an organisation owner/admin can change AI consent")
    if mode not in {"private", "managed"} or not terms_version.strip() or len(terms_version) > 40:
        raise ValueError("a supported mode and explicit terms version are required")
    tenant = session.scalar(select(Tenant).where(Tenant.id == tenant_id).with_for_update())
    if tenant is None:
        raise AIPolicyDenied("tenant not found in current tenant scope")
    event = TenantAIConsent(
        tenant_id=tenant_id, mode=mode, granted=granted,
        terms_version=terms_version.strip(), actor_user_id=actor_user_id,
    )
    session.add(event)
    tenant.ai_mode = mode if granted else "off"
    append_audit(
        session, tenant_id, "tenant.ai_consent_granted" if granted else "tenant.ai_consent_revoked",
        actor_user_id, "tenant_ai_consent", str(event.id),
        {"mode": mode, "terms_version": terms_version.strip()},
    )
    session.flush()
    return event


def latest_ai_consent(session: Session, tenant_id: uuid.UUID) -> TenantAIConsent | None:
    """Return latest decision; caller must have installed tenant RLS context."""
    return session.scalar(
        select(TenantAIConsent).where(TenantAIConsent.tenant_id == tenant_id)
        .order_by(TenantAIConsent.event_no.desc()).limit(1)
    )


def reserve_monthly_tokens(
    session: Session,
    *,
    tenant_id: uuid.UUID,
    amount: int,
    monthly_limit: int,
    now: datetime | None = None,
) -> int:
    """Atomically reserve estimated tokens; returns new monthly reserved total.

    PostgreSQL ON CONFLICT makes concurrent reservations safe across API workers. The
    reservation is conservative: callers reserve before provider invocation, not after.
    """
    if amount <= 0 or monthly_limit < 0:
        raise ValueError("amount must be positive and monthly_limit non-negative")
    now = now or datetime.now(UTC)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(UTC)
    period = _utc_month_start(now)
    statement = insert(AIUsageBudget).values(
        tenant_id=tenant_id, period_start=period, token_limit=monthly_limit,
        tokens_reserved=amount, updated_at=now,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[AIUsageBudget.tenant_id, AIUsageBudget.period_start],
        set_={
            "tokens_reserved": AIUsageBudget.tokens_reserved + amount,
            "updated_at": now,
        },
        where=(AIUsageBudget.token_limit == monthly_limit)
        & (AIUsageBudget.tokens_reserved + amount <= AIUsageBudget.token_limit),
    ).returning(AIUsageBudget.tokens_reserved)
    reserved = session.execute(statement).scalar_one_or_none()
    if reserved is None:
        raise AIBudgetExceeded("tenant monthly AI budget exceeded or configured limit changed")
    append_audit(session, tenant_id, "tenant.ai_budget_reserved", metadata={
        "period_start": period.date().isoformat(), "tokens": amount, "reserved_total": reserved,
    })
    return int(reserved)


def assert_ai_call_permitted(session: Session, tenant_id: uuid.UUID) -> TenantAIConsent:
    """Fail closed unless current tenant mode and latest recorded consent agree."""
    tenant = session.scalar(select(Tenant).where(Tenant.id == tenant_id))
    consent = latest_ai_consent(session, tenant_id)
    if (tenant is None or tenant.ai_mode not in {"private", "managed"}
            or consent is None or not consent.granted or consent.mode != tenant.ai_mode
            or not consent.terms_version or consent.actor_user_id is None):
        raise AIPolicyDenied("AI is off until an authorised tenant consent is recorded")
    return consent
