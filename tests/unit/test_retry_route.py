"""Public retry route contract tests; direct invocation does not simulate FastAPI dependencies."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from apps.api.app.api.routes import batches_jobs
from apps.api.app.core.errors import AppError
from apps.api.app.jobs import recovery


@pytest.mark.parametrize("internal_code", [
    "PROFILE_HASH_MISMATCH", "APPROVED_PROFILE_UNAVAILABLE", "PROFILE_INVALID",
])
def test_retry_route_normalizes_profile_failures(monkeypatch, internal_code):
    def fail(*_args, **_kwargs):
        raise ValueError(internal_code)
    monkeypatch.setattr(recovery, "operator_retry_failed_job", fail)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(engine=object(), settings=object())))
    principal = SimpleNamespace(roles=["org_admin"], tenant_id="tenant", user_id="user")

    with pytest.raises(AppError) as caught:
        batches_jobs.retry_failed_job("00000000-0000-0000-0000-000000000001", request, principal)

    assert caught.value.status == 422
    assert caught.value.code == "PROFILE_INVALID"
    assert "HASH_MISMATCH" not in caught.value.message
    assert "APPROVED_PROFILE_UNAVAILABLE" not in caught.value.message


def test_retry_route_rejects_non_admin_before_service_call(monkeypatch):
    called = []
    monkeypatch.setattr(recovery, "operator_retry_failed_job", lambda *args: called.append(args))
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(engine=object(), settings=object())))
    principal = SimpleNamespace(roles=["formatter"], tenant_id="tenant", user_id="user")

    with pytest.raises(AppError) as caught:
        batches_jobs.retry_failed_job("00000000-0000-0000-0000-000000000001", request, principal)

    assert caught.value.status == 403
    assert called == []
