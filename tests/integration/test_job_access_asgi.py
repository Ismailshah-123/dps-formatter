"""ASGI authorization and output-integrity tests using synthetic job records only."""
from __future__ import annotations

import hashlib
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from app.auth.dependencies import Principal, get_principal
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def principal(*roles: str, user_id: uuid.UUID | None = None, centres=()):
    csrf = "csrf-access-test"
    return Principal(uuid.uuid4(), user_id or uuid.uuid4(), uuid.uuid4(),
                     "synthetic@example.invalid", "Synthetic", roles, tuple(centres), True,
                     hashlib.sha256(csrf.encode()).hexdigest())


class FakeDB:
    def __init__(self, job, batch=None):
        self.job, self.batch = job, batch
    def scalar(self, _statement):
        return self.job
    def get(self, _model, _key):
        return self.batch


def fake_job(*, created_by, status="complete", report=None, output_key="tenant/output.enc", output_sha256=None):
    return SimpleNamespace(
        id=uuid.uuid4(), batch_id=None, created_by=created_by, status=status,
        label="Synthetic fixture", source_sha256="a" * 64,
        output_sha256=output_sha256, output_key=output_key,
        report_json=report if report is not None else _verifier_report(),
        created_at=datetime.now(UTC), expires_at=None,
    )


def install_fake_db(monkeypatch, job, batch=None):
    @contextmanager
    def fake_session(_engine, _tenant_id):
        yield FakeDB(job, batch)
    import app.api.routes.batches_jobs as routes
    monkeypatch.setattr(routes, "tenant_session", fake_session)


def test_job_status_asgi_allows_owner_and_returns_metadata_only(monkeypatch):
    user = uuid.uuid4()
    job = fake_job(created_by=user)
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == str(job.id)
    assert body["report"]["status"] == "ready"
    assert "output_key" not in body
    assert "document_text" not in body


def test_job_status_hides_another_users_job(monkeypatch):
    job = fake_job(created_by=uuid.uuid4())
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("formatter")
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_download_asgi_checks_sha256_and_returns_private_docx(monkeypatch):
    user = uuid.uuid4()
    payload = b"synthetic-docx-bytes-not-a-real-paper"
    job = fake_job(created_by=user, output_sha256=hashlib.sha256(payload).hexdigest())
    install_fake_db(monkeypatch, job)
    import app.storage.backend as storage_backend
    monkeypatch.setattr(storage_backend, "configured_storage",
                        lambda _settings: SimpleNamespace(get=lambda _tenant, _key: payload))
    import app.api.routes.batches_jobs as routes
    monkeypatch.setattr(routes, "append_audit", lambda *_args, **_kwargs: None)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}/download")
    assert response.status_code == 200
    assert response.content == payload
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_download_rejects_output_hash_mismatch(monkeypatch):
    user = uuid.uuid4()
    job = fake_job(created_by=user, output_sha256="0" * 64)
    install_fake_db(monkeypatch, job)
    import app.storage.backend as storage_backend
    monkeypatch.setattr(storage_backend, "configured_storage",
                        lambda _settings: SimpleNamespace(get=lambda *_args: b"tampered"))
    import app.api.routes.batches_jobs as routes
    monkeypatch.setattr(routes, "append_audit", lambda *_args, **_kwargs: None)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}/download")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "OUTPUT_INTEGRITY_FAILED"


@pytest.mark.parametrize("status,report,output_key", [
    ("failed", {"status": "ready"}, "tenant/output.enc"),
    ("complete", {"status": "manual_review"}, "tenant/output.enc"),
    ("complete", {"status": "ready"}, None),
])
def test_download_rejects_not_ready_output(monkeypatch, status, report, output_key):
    user = uuid.uuid4()
    job = fake_job(created_by=user, status=status, report=report, output_key=output_key,
                   output_sha256="a" * 64)
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}/download")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OUTPUT_NOT_READY"


def _verifier_report():
    return {
        "status": "ready", "label": "Formatted", "checks": [
            {"id": "I1", "title": "Block count", "passed": True, "detail": ""}
        ],
        "findings": [], "rules_applied": {}, "skipped_runs": {},
        "profile": {"name": "Synthetic", "version": 1, "hash": "b" * 64},
        "engine_version": "0.1.0", "source_sha256": "a" * 64,
        "output_sha256": "c" * 64, "block_count": 3, "notes": ["Inspect output"],
    }


def test_job_status_projects_only_content_free_report_fields(monkeypatch):
    user = uuid.uuid4()
    report = _verifier_report()
    report["checks"][0]["detail"] = "CONFIDENTIAL QUESTION TEXT"  # must never be serialized
    job = fake_job(created_by=user, report=report)
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 200
    body = response.json()
    # Titles come from the server-side catalogue, never from the stored report.
    assert body["report"] == {"status": "ready",
                               "checks": [{"id": "I1", "passed": True,
                                           "title": "Block count and order identical"}],
                               "check_count": 1, "passed_check_count": 1, "findings": [], "layout_changes": {},
                               "block_count": 3, "engine_version": "0.1.0"}
    assert "CONFIDENTIAL QUESTION TEXT" not in response.text
    assert "Synthetic" not in str(body["report"])


def test_job_status_findings_use_server_catalogue_not_stored_message(monkeypatch):
    user = uuid.uuid4()
    report = _verifier_report()
    report["findings"] = [{"code": "TRACKED_CHANGES", "severity": "review",
                           "message": "CONFIDENTIAL QUESTION TEXT", "count": 2}]
    job = fake_job(created_by=user, report=report)
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 200
    finding = response.json()["report"]["findings"][0]
    assert finding["code"] == "TRACKED_CHANGES" and finding["count"] == 2
    assert "CONFIDENTIAL" not in response.text


@pytest.mark.parametrize("mutate", [
    lambda r: r.update({"findings": [{"code": "x; drop", "severity": "review", "message": "", "count": 1}]}),
    lambda r: r.update({"unexpected": "secret"}),
    lambda r: r["checks"][0].update({"model_output": "secret"}),
    lambda r: r.update({"notes": ["student name: Alice"] , "unknown_nested": {"x": "y"}}),
    lambda r: r.update({"layout_changes": {"Question text here": 1}}),
    lambda r: r.update({"layout_changes": {"header.added": "secret"}}),
])
def test_job_status_fails_closed_on_unknown_report_fields(monkeypatch, mutate):
    user = uuid.uuid4()
    report = _verifier_report()
    mutate(report)
    job = fake_job(created_by=user, report=report)
    install_fake_db(monkeypatch, job)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "REPORT_UNAVAILABLE"
    assert "secret" not in response.text


def test_centre_manager_cannot_access_job_without_batch(monkeypatch):
    job = fake_job(created_by=uuid.uuid4())
    install_fake_db(monkeypatch, job, batch=None)
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("centre_manager", centres=(uuid.uuid4(),))
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 404


def test_centre_manager_cannot_access_job_from_another_centre(monkeypatch):
    job = fake_job(created_by=uuid.uuid4())
    other_centre = uuid.uuid4()
    install_fake_db(monkeypatch, job, batch=SimpleNamespace(centre_id=other_centre))
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("centre_manager", centres=(uuid.uuid4(),))
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}")
    assert response.status_code == 404


def test_download_missing_object_returns_safe_not_found(monkeypatch):
    user = uuid.uuid4()
    payload = b"synthetic-docx-bytes-not-a-real-paper"
    job = fake_job(created_by=user, report={"status": "ready", "checks": [], "check_count": 0,
                   "passed_check_count": 0, "block_count": 0, "engine_version": "0.1.0"},
                   output_sha256=hashlib.sha256(payload).hexdigest())
    install_fake_db(monkeypatch, job)
    import app.storage.backend as storage_backend
    monkeypatch.setattr(storage_backend, "configured_storage", lambda _settings: SimpleNamespace(
        get=lambda *_args: (_ for _ in ()).throw(FileNotFoundError("/private/path/tenant/output.enc"))))
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}/download")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "OUTPUT_NOT_FOUND"
    assert "/private/path" not in response.text
    assert "tenant/output.enc" not in response.text


def test_download_storage_error_does_not_leak_exception(monkeypatch):
    user = uuid.uuid4()
    job = fake_job(created_by=user, report={"status": "ready", "checks": [], "check_count": 0,
                   "passed_check_count": 0, "block_count": 0, "engine_version": "0.1.0"},
                   output_sha256="a" * 64)
    install_fake_db(monkeypatch, job)
    import app.storage.backend as storage_backend
    monkeypatch.setattr(storage_backend, "configured_storage", lambda _settings: SimpleNamespace(
        get=lambda *_args: (_ for _ in ()).throw(OSError("secret path /srv/private/token=abc"))))
    app = create_app(Settings(env="test"))
    app.dependency_overrides[get_principal] = lambda: principal("teacher", user_id=user)
    with TestClient(app) as client:
        response = client.get(f"/api/v1/jobs/{job.id}/download")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "OUTPUT_UNAVAILABLE"
    assert "/srv/private" not in response.text
    assert "token=abc" not in response.text
