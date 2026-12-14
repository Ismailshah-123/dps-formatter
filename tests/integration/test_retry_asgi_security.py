"""ASGI-level retry security tests with real auth dependencies and synthetic identities."""
from __future__ import annotations

import hashlib
import uuid

import pytest
from app.auth.dependencies import Principal, get_principal
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def make_principal(*roles: str, mfa: bool = True, csrf_token: str = "csrf-test-token") -> Principal:
    return Principal(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), "synthetic@example.invalid",
                     "Synthetic User", roles, (), mfa,
                     hashlib.sha256(csrf_token.encode()).hexdigest())


def test_retry_asgi_runs_real_mfa_and_csrf_dependencies(monkeypatch):
    import app.jobs.recovery as recovery

    called = []
    expected = {"job_id": str(uuid.uuid4()), "status": "uploaded"}
    monkeypatch.setattr(recovery, "operator_retry_failed_job",
                        lambda *_: (called.append("retry") or expected))
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: make_principal("org_admin")
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{uuid.uuid4()}/retry",
                               headers={"X-CSRF-Token": "csrf-test-token"})
    assert response.status_code == 202
    assert response.json() == expected
    assert called == ["retry"]


def test_retry_asgi_rejects_missing_session():
    app = create_app(Settings(env="test"))
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{uuid.uuid4()}/retry",
                               headers={"X-CSRF-Token": "csrf-test-token"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_retry_asgi_rejects_admin_without_verified_mfa():
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: make_principal("org_admin", mfa=False)
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{uuid.uuid4()}/retry",
                               headers={"X-CSRF-Token": "csrf-test-token"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "MFA_REQUIRED"


@pytest.mark.parametrize("header", [None, "wrong-token"])
def test_retry_asgi_rejects_missing_or_invalid_csrf(header):
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: make_principal("org_admin")
    headers = {"X-CSRF-Token": header} if header else {}
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{uuid.uuid4()}/retry", headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_FAILED"


def test_retry_asgi_rejects_non_admin_even_with_valid_mfa_and_csrf(monkeypatch):
    import app.jobs.recovery as recovery

    monkeypatch.setattr(recovery, "operator_retry_failed_job",
                        lambda *_: pytest.fail("retry service must not run for staff"))
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: make_principal("formatter")
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{uuid.uuid4()}/retry",
                               headers={"X-CSRF-Token": "csrf-test-token"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
