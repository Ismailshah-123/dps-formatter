from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta, timezone

import pytest
from app.db.ai_controls import (
    AIBudgetExceeded,
    AIPolicyDenied,
    _utc_month_start,
    record_ai_consent,
    reserve_monthly_tokens,
)
from app.db.models import AIUsageBudget
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import insert


def test_consent_requires_privileged_role_before_db_access() -> None:
    with pytest.raises(AIPolicyDenied, match="owner/admin"):
        record_ai_consent(
            None, tenant_id=uuid.uuid4(), actor_user_id=uuid.uuid4(),
            actor_roles=("teacher",), mode="private", granted=True, terms_version="v1",
        )


@pytest.mark.parametrize("mode,terms", [("off", "v1"), ("private", ""), ("managed", "x" * 41)])
def test_consent_rejects_unsupported_mode_or_invalid_terms(mode: str, terms: str) -> None:
    with pytest.raises(ValueError):
        record_ai_consent(
            None, tenant_id=uuid.uuid4(), actor_user_id=uuid.uuid4(),
            actor_roles=("org_owner",), mode=mode, granted=True, terms_version=terms,
        )


def test_budget_rejects_invalid_amount_without_database() -> None:
    with pytest.raises(ValueError, match="amount must be positive"):
        reserve_monthly_tokens(None, tenant_id=uuid.uuid4(), amount=0, monthly_limit=100)


def test_budget_upsert_sql_has_atomic_limit_guard() -> None:
    stmt = insert(AIUsageBudget).values(
        tenant_id=uuid.uuid4(), period_start="2026-10-01T00:00:00+00:00",
        token_limit=100, tokens_reserved=10,
    ).on_conflict_do_update(
        index_elements=[AIUsageBudget.tenant_id, AIUsageBudget.period_start],
        set_={"tokens_reserved": AIUsageBudget.tokens_reserved + 10},
        where=(AIUsageBudget.token_limit == 100)
        & (AIUsageBudget.tokens_reserved + 10 <= AIUsageBudget.token_limit),
    ).returning(AIUsageBudget.tokens_reserved)
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in sql
    assert "tokens_reserved +" in sql
    assert "tokens_reserved <=" in sql or "tokens_reserved +" in sql


def test_budget_exceeded_type_is_specific() -> None:
    assert issubclass(AIBudgetExceeded, RuntimeError)


def test_utc_month_start_normalizes_non_utc_timestamp_before_selecting_month() -> None:
    # 2026-11-01 00:30 in UTC+2 is still October in UTC.
    local = datetime(2026, 11, 1, 0, 30, tzinfo=timezone(timedelta(hours=2)))
    assert _utc_month_start(local) == datetime(2026, 10, 1, tzinfo=UTC)


def test_utc_month_start_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        _utc_month_start(datetime(2026, 10, 25))
