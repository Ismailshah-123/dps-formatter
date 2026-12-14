"""Database-backed AI policy and budget tests. Requires the real PostgreSQL fixture."""
from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

import pytest
from app.db.ai_controls import (
    AIBudgetExceeded,
    AIPolicyDenied,
    assert_ai_call_permitted,
    latest_ai_consent,
    record_ai_consent,
    reserve_monthly_tokens,
)
from app.db.models import AIUsageBudget, User
from app.db.session import tenant_session
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from tests.tenancy.conftest import new_tenant

pytestmark = pytest.mark.pg


def _owner_and_user(engine, suffix: str = "policy"):
    tid = new_tenant(engine, f"{suffix}-{uuid.uuid4().hex[:10]}")
    with tenant_session(engine, tid) as s:
        user = s.scalar(select(User).where(User.tenant_id == tid))
        assert user is not None
        user.status = "active"
        uid = user.id
    return tid, uid


def test_consent_grant_then_revoke_fails_closed(app_engine):
    tid, uid = _owner_and_user(app_engine, "consent")
    with tenant_session(app_engine, tid) as s:
        record_ai_consent(s, tenant_id=tid, actor_user_id=uid, actor_roles=("org_owner",),
                          mode="private", granted=True, terms_version="v1")
    with tenant_session(app_engine, tid) as s:
        assert assert_ai_call_permitted(s, tid).granted is True
        record_ai_consent(s, tenant_id=tid, actor_user_id=uid, actor_roles=("org_admin",),
                          mode="private", granted=False, terms_version="v1")
    with tenant_session(app_engine, tid) as s:
        assert latest_ai_consent(s, tid).granted is False
        with pytest.raises(AIPolicyDenied):
            assert_ai_call_permitted(s, tid)


def test_consent_latest_order_is_monotonic_not_uuid_order(app_engine):
    tid, uid = _owner_and_user(app_engine, "ordering")
    with tenant_session(app_engine, tid) as s:
        first = record_ai_consent(s, tenant_id=tid, actor_user_id=uid, actor_roles=("org_owner",),
                                  mode="private", granted=True, terms_version="v1")
        second = record_ai_consent(s, tenant_id=tid, actor_user_id=uid, actor_roles=("org_owner",),
                                   mode="private", granted=False, terms_version="v1")
        assert second.event_no > first.event_no
        assert latest_ai_consent(s, tid).id == second.id


def test_budget_limit_and_changed_limit_fail_closed(app_engine):
    tid = new_tenant(app_engine, f"budget-{uuid.uuid4().hex[:10]}")
    now = datetime(2026, 10, 25, tzinfo=UTC)
    with tenant_session(app_engine, tid) as s:
        assert reserve_monthly_tokens(s, tenant_id=tid, amount=60, monthly_limit=100, now=now) == 60
    with pytest.raises(AIBudgetExceeded), tenant_session(app_engine, tid) as s:
        reserve_monthly_tokens(s, tenant_id=tid, amount=41, monthly_limit=100, now=now)
    with pytest.raises(AIBudgetExceeded), tenant_session(app_engine, tid) as s:
        reserve_monthly_tokens(s, tenant_id=tid, amount=1, monthly_limit=200, now=now)
    with tenant_session(app_engine, tid) as s:
        row = s.get(AIUsageBudget, (tid, now.replace(day=1)))
        assert row.tokens_reserved == 60


def test_budget_reservations_are_tenant_isolated(app_engine):
    a, b = new_tenant(app_engine), new_tenant(app_engine)
    now = datetime(2026, 10, 25, tzinfo=UTC)
    with tenant_session(app_engine, a) as s:
        reserve_monthly_tokens(s, tenant_id=a, amount=25, monthly_limit=100, now=now)
    with tenant_session(app_engine, b) as s:
        assert reserve_monthly_tokens(s, tenant_id=b, amount=25, monthly_limit=100, now=now) == 25
        assert s.scalar(select(AIUsageBudget.tokens_reserved)) == 25
    with tenant_session(app_engine, a) as s:
        assert s.scalar(select(AIUsageBudget.tokens_reserved)) == 25


def test_concurrent_budget_reservations_never_exceed_limit(app_engine):
    tid = new_tenant(app_engine, f"concurrent-{uuid.uuid4().hex[:10]}")
    now = datetime(2026, 10, 25, tzinfo=UTC)
    successes: list[int] = []
    denied = 0
    errors: list[Exception] = []
    lock = threading.Lock()

    def reserve():
        nonlocal denied
        try:
            with tenant_session(app_engine, tid) as s:
                total = reserve_monthly_tokens(s, tenant_id=tid, amount=10, monthly_limit=50, now=now)
            with lock:
                successes.append(total)
        except AIBudgetExceeded:
            with lock:
                denied += 1
        except Exception as exc:  # surfaced after all threads finish
            errors.append(exc)

    threads = [threading.Thread(target=reserve) for _ in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors
    assert len(successes) == 5
    assert denied == 7
    with tenant_session(app_engine, tid) as s:
        row = s.scalar(select(AIUsageBudget).where(AIUsageBudget.tenant_id == tid))
        assert row is not None and row.tokens_reserved == 50


def test_app_role_cannot_mutate_append_only_consent(app_engine):
    tid, uid = _owner_and_user(app_engine, "appendonly")
    with tenant_session(app_engine, tid) as s:
        event = record_ai_consent(s, tenant_id=tid, actor_user_id=uid, actor_roles=("org_owner",),
                                  mode="private", granted=True, terms_version="v1")
        event_id = event.id
    with pytest.raises(DBAPIError), tenant_session(app_engine, tid) as s:
        s.execute(text("UPDATE tenant_ai_consents SET granted = false WHERE id = :id"), {"id": event_id})
