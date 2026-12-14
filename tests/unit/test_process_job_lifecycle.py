"""Integration-style worker lifecycle tests with synthetic DOCX and isolated adapters.

These tests exercise process_job's orchestration without claiming PostgreSQL/Redis integration.
No real examination content or external services are used.
"""
from __future__ import annotations

import hashlib
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from docx_engine import STATUS_READY, STATUS_REVIEW, process_docx

import apps.worker_docx.process_job as worker
from tests.fixtures_synthetic.builders import simple_docx


class FakeStorage:
    def __init__(self, source: bytes, *, fail_delete: bool = False):
        self.source = source
        self.fail_delete = fail_delete
        self.puts: list[tuple[uuid.UUID, str, bytes]] = []
        self.deletes: list[tuple[uuid.UUID, str]] = []

    def get(self, tenant_id, key):
        assert key == "source-key"
        return self.source

    def put_at_key(self, tenant_id, key, data):
        self.puts.append((tenant_id, key, data))
        return key

    def delete(self, tenant_id, key):
        self.deletes.append((tenant_id, key))
        if self.fail_delete:
            raise OSError("simulated storage cleanup failure")


class FakeDB:
    def __init__(self, job):
        self.job = job

    def scalar(self, _query):
        # Test job uses the baseline profile (profile_version_id=None), so all scalar
        # lookups in process_job/transition_job are expected to resolve this one row.
        return self.job

    def get(self, _model, _key):
        # Tenant lookup for the release-approval setting: no tenant row -> no approval step.
        return None


def _fixture(monkeypatch, *, status="uploaded", fail_delete=False):
    tenant_id, job_id = uuid.uuid4(), uuid.uuid4()
    source = simple_docx(["Synthetic question", "A) Alpha", "B) Beta"])
    job = SimpleNamespace(
        id=job_id, tenant_id=tenant_id, status=status, processing_attempts=0,
        processing_lease_owner=None, processing_lease_expires_at=None,
        processing_output_key=None, source_key="source-key",
        source_sha256=hashlib.sha256(source).hexdigest(), profile_version_id=None,
        report_json=None, engine_version=None, output_key=None, output_sha256=None,
    )
    db = FakeDB(job)
    storage = FakeStorage(source, fail_delete=fail_delete)
    settings = SimpleNamespace(local_storage_path="unused", secret_key="test-only", public_app_url="")

    @contextmanager
    def fake_tenant_session(_engine, requested_tenant):
        assert requested_tenant == tenant_id
        yield db

    def fake_transition(_db, _tenant_id, _job_id, target, actor_user_id=None, metadata=None):
        assert _tenant_id == tenant_id and _job_id == job_id
        job.status = target
        return job

    monkeypatch.setattr(worker, "configured_storage", lambda _settings: storage)
    monkeypatch.setattr(worker, "tenant_session", fake_tenant_session)
    monkeypatch.setattr(worker, "transition_job", fake_transition)
    monkeypatch.setattr(worker, "append_audit", lambda *args, **kwargs: None)
    # Notifications are covered by the PostgreSQL integration tests; here they are recorded only.
    sent_notifications: list[str] = []
    monkeypatch.setattr(worker, "notify", lambda _db, _job, kind, *a, **k: sent_notifications.append(kind) or [])
    return tenant_id, job_id, source, job, storage, settings


def test_process_job_promotes_verified_output_and_clears_reservation(monkeypatch):
    tenant_id, job_id, source, job, storage, settings = _fixture(monkeypatch)
    result = worker.process_job(object(), settings, tenant_id, job_id)

    expected = process_docx(source, worker.baseline_calibri_12())
    assert expected.report.status == STATUS_READY and expected.output
    assert result == {"job_id": str(job_id), "status": "complete", "report_status": "ready"}
    assert job.status == "complete"
    assert job.output_key == f"{tenant_id}/job-attempts/{job_id}/attempt-1.enc"
    assert job.processing_output_key is None
    assert job.output_sha256 == hashlib.sha256(expected.output).hexdigest()
    assert len(storage.puts) == 1
    assert storage.puts[0][1:] == (job.output_key, expected.output)
    assert storage.deletes == []


def test_manual_review_never_writes_output_and_clears_reservation(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)

    class Report:
        status = STATUS_REVIEW
        engine_version = "test"
        def to_dict(self):
            return {"status": STATUS_REVIEW, "checks": []}

    monkeypatch.setattr(worker, "process_docx", lambda *_args, **_kw: SimpleNamespace(report=Report(), output=None))
    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["status"] == "needs_manual_review"
    assert job.status == "needs_manual_review"
    assert storage.puts == []
    assert job.output_key is None
    assert job.processing_output_key is None


def test_processing_exception_deletes_reserved_key_and_clears_pointer(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)
    monkeypatch.setattr(worker, "process_docx", lambda *_args, **_kw: (_ for _ in ()).throw(RuntimeError("synthetic failure")))

    result = worker.process_job(object(), settings, tenant_id, job_id)

    reserved = f"{tenant_id}/job-attempts/{job_id}/attempt-1.enc"
    assert result["status"] == "failed"
    assert result["reason_code"] == "PROCESSING_FAILED"
    assert storage.deletes == [(tenant_id, reserved)]
    assert job.processing_output_key is None
    assert job.processing_lease_owner is None


def test_cleanup_failure_retains_exact_reserved_key_for_reconciliation(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch, fail_delete=True)
    monkeypatch.setattr(worker, "process_docx", lambda *_args, **_kw: (_ for _ in ()).throw(RuntimeError("synthetic failure")))

    result = worker.process_job(object(), settings, tenant_id, job_id)

    reserved = f"{tenant_id}/job-attempts/{job_id}/attempt-1.enc"
    assert result["status"] == "failed"
    assert storage.deletes == [(tenant_id, reserved)]
    assert job.processing_output_key == reserved


def test_source_hash_mismatch_fails_closed_without_processing(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)
    job.source_sha256 = "0" * 64
    called = []
    monkeypatch.setattr(worker, "process_docx", lambda *_args, **_kw: called.append(True))

    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["reason_code"] == "SOURCE_INTEGRITY_FAILED"
    assert called == []
    assert storage.puts == []
    assert job.status == "failed"


def test_replaced_lease_owner_prevents_stale_worker_from_writing(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)

    def replace_lease(_source, _profile, **_kw):
        job.processing_lease_owner = "another-worker"
        return process_docx(_source, _profile)

    monkeypatch.setattr(worker, "process_docx", replace_lease)
    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["skipped"] is True
    assert storage.puts == []
    assert job.processing_lease_owner == "another-worker"


def test_expired_lease_fails_closed_without_output(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)
    real_now = datetime.now(UTC)
    monkeypatch.setattr(worker, "datetime", SimpleNamespace(
        now=lambda tz=None: real_now if tz else real_now.replace(tzinfo=None)
    ))

    def expire_before_persist(_source, _profile, **_kw):
        job.processing_lease_expires_at = real_now - timedelta(seconds=1)
        return process_docx(_source, worker.baseline_calibri_12())

    monkeypatch.setattr(worker, "process_docx", expire_before_persist)
    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["status"] == "failed"
    assert result["reason_code"] == "PROCESSING_FAILED"
    assert storage.puts == []
    assert job.status == "failed"


def test_missing_source_fails_before_reserving_output_key(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)
    job.source_key = None

    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["reason_code"] == "SOURCE_MISSING"
    assert job.status == "failed"
    assert job.processing_output_key is None
    assert storage.puts == []
    assert storage.deletes == []


def test_invalid_profile_fails_before_reserving_output_key(monkeypatch):
    tenant_id, job_id, _source, job, storage, settings = _fixture(monkeypatch)
    job.profile_version_id = uuid.uuid4()
    monkeypatch.setattr(worker, "_profile_for_job", lambda *_args, **_kw: (_ for _ in ()).throw(ValueError("PROFILE_HASH_MISMATCH")))

    result = worker.process_job(object(), settings, tenant_id, job_id)

    assert result["reason_code"] == "PROFILE_INVALID"
    assert job.status == "failed"
    assert job.processing_output_key is None
    assert storage.puts == []
    assert storage.deletes == []
