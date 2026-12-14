"""Operator retry guardrails; all source bytes and job metadata are synthetic."""
from __future__ import annotations

import hashlib
import uuid
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from docx_engine import baseline_calibri_12

from apps.api.app.jobs import recovery as operator_recovery


class FakeStorage:
    def __init__(self, source=b"SYNTHETIC DOCX BYTES", *, delete_error=None):
        self.source = source
        self.delete_error = delete_error
        self.deleted = []

    def get(self, tenant_id, key):
        assert key == "source.enc"
        return self.source

    def delete(self, tenant_id, key):
        self.deleted.append((tenant_id, key))
        if self.delete_error:
            raise self.delete_error


class FakeDB:
    def __init__(self, job):
        self.job = job
        self.added = []

    def scalar(self, _statement):
        return self.job

    def add(self, item):
        self.added.append(item)


def setup_retry(monkeypatch, *, status="failed", attempts=1, source=b"SYNTHETIC DOCX BYTES",
                source_hash=None, reserved_key="tenant/job-attempts/job/attempt-1.enc",
                delete_error=None, profile_hash_ok=True):
    tenant_id, job_id, actor_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    if source_hash is None:
        source_hash = hashlib.sha256(source).hexdigest()
    job = SimpleNamespace(
        id=job_id, tenant_id=tenant_id, status=status, processing_attempts=attempts,
        source_key="source.enc", source_sha256=source_hash,
        profile_version_id=None, processing_output_key=reserved_key,
        output_key="old-output.enc", output_sha256="old-hash", engine_version="old-engine",
        report_json={}, processing_lease_owner="old-worker", processing_lease_expires_at="old-expiry",
    )
    db = FakeDB(job)
    storage = FakeStorage(source, delete_error=delete_error)

    @contextmanager
    def fake_session(_engine, requested_tenant):
        assert requested_tenant == tenant_id
        yield db

    profile = baseline_calibri_12()
    if not profile_hash_ok:
        # Force profile validation to fail before any storage deletion/state mutation.
        monkeypatch.setattr(operator_recovery, "profile_for_job",
                            lambda _db, _job: (_ for _ in ()).throw(ValueError("PROFILE_HASH_MISMATCH")))
    else:
        monkeypatch.setattr(operator_recovery, "profile_for_job", lambda _db, _job: profile)
    monkeypatch.setattr(operator_recovery, "tenant_session", fake_session)
    monkeypatch.setattr(operator_recovery, "configured_storage", lambda _settings: storage)
    audit = []
    monkeypatch.setattr(operator_recovery, "append_audit", lambda *args, **kwargs: audit.append((args, kwargs)))
    return tenant_id, job_id, actor_id, job, db, storage, audit


def test_retry_rejects_non_failed_job(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch, status="complete")
    with pytest.raises(ValueError, match="JOB_NOT_RETRYABLE"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert storage.deleted == []
    assert db.added == []


def test_retry_rejects_missing_source(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch)
    job.source_key = None
    with pytest.raises(ValueError, match="SOURCE_MISSING"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert storage.deleted == []


def test_retry_rejects_source_hash_mismatch(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch, source_hash="0" * 64)
    with pytest.raises(ValueError, match="SOURCE_INTEGRITY_FAILED"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert storage.deleted == []


def test_retry_rejects_profile_hash_mismatch_before_cleanup(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch, profile_hash_ok=False)
    with pytest.raises(ValueError, match="PROFILE_HASH_MISMATCH"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert storage.deleted == []
    assert job.status == "failed"


def test_retry_fails_closed_when_reserved_output_cannot_be_deleted(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(
        monkeypatch, delete_error=OSError("synthetic storage failure"))
    with pytest.raises(OSError, match="synthetic storage failure"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert job.status == "failed"
    assert job.processing_output_key is not None
    assert db.added == []
    assert audit == []


def test_retry_enforces_lifetime_attempt_cap(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch, attempts=3)
    with pytest.raises(ValueError, match="MAX_ATTEMPTS_EXCEEDED"):
        operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert storage.deleted == []


def test_retry_resets_job_and_adds_outbox_and_content_free_audit(monkeypatch):
    tenant, job_id, actor, job, db, storage, audit = setup_retry(monkeypatch)
    result = operator_recovery.operator_retry_failed_job(object(), object(), tenant, job_id, actor)
    assert result == {"job_id": str(job_id), "status": "uploaded", "attempts_used": 1}
    assert job.status == "uploaded"
    assert job.processing_output_key is None
    assert job.output_key is None and job.output_sha256 is None and job.engine_version is None
    assert job.processing_lease_owner is None and job.processing_lease_expires_at is None
    assert job.processing_attempts == 1  # lifetime attempts are preserved
    assert len(db.added) == 1
    from apps.api.app.db.models import QueueOutbox
    assert isinstance(db.added[0], QueueOutbox)
    assert len(audit) == 1
    event_args = audit[0][0]
    assert event_args[2] == "job.operator_retry_requested"
    metadata = event_args[-1]
    assert metadata["attempts_used"] == 1
    assert metadata["orphan_output_removed"] is True
    assert "SYNTHETIC DOCX BYTES" not in repr(metadata)
    assert storage.deleted == [(tenant, "tenant/job-attempts/job/attempt-1.enc")]
