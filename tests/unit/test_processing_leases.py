from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from apps.worker_docx import leases


def test_recovery_limit_is_bounded_before_database_access():
    with pytest.raises(ValueError, match="limit must be between 1 and 500"):
        leases.recover_stale_leases(object(), uuid.uuid4(), limit=0)
    with pytest.raises(ValueError, match="limit must be between 1 and 500"):
        leases.recover_stale_leases(object(), uuid.uuid4(), limit=501)


def test_stale_recovery_fails_closed_and_clears_lease(monkeypatch):
    tenant_id, job_id = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    job = SimpleNamespace(
        id=job_id, tenant_id=tenant_id, status="formatting",
        processing_lease_owner="worker-old", processing_lease_expires_at=now - timedelta(minutes=1),
        processing_attempts=1, report_json=None, output_key=None,
        processing_output_key=f"{tenant_id}/job-attempts/{job_id}/attempt-1.enc",
    )
    captured = {}

    class FakeScalars:
        def __iter__(self):
            return iter([job])

    class FakeDB:
        def scalars(self, statement):
            captured["statement"] = statement
            return FakeScalars()

    @contextmanager
    def fake_tenant_session(_engine, requested_tenant):
        assert requested_tenant == tenant_id
        yield FakeDB()

    def fake_transition(_db, _tenant, _job, target, metadata=None):
        assert target == "failed"
        assert metadata == {"reason_code": "STALE_LEASE_EXPIRED"}
        job.status = target
        return job

    audit = []
    monkeypatch.setattr(leases, "tenant_session", fake_tenant_session)
    monkeypatch.setattr(leases, "transition_job", fake_transition)
    monkeypatch.setattr(leases, "append_audit", lambda *args, **kwargs: audit.append((args, kwargs)))
    notices = []
    monkeypatch.setattr(leases, "notify", lambda _db, noted, kind: notices.append((noted.id, kind)))

    assert leases.recover_stale_leases(object(), tenant_id, now=now) == 1
    assert job.status == "failed"
    assert job.report_json == {"status": "failed", "reason_code": "STALE_LEASE_EXPIRED"}
    assert job.processing_lease_owner is None
    assert job.processing_lease_expires_at is None
    assert job.processing_output_key == f"{tenant_id}/job-attempts/{job_id}/attempt-1.enc"
    assert len(audit) == 1
    assert notices == [(job_id, "job.failed")]
    from sqlalchemy.dialects import postgresql

    sql = str(captured["statement"].compile(dialect=postgresql.dialect())).lower()
    assert "jobs.tenant_id" in sql
    assert "skip locked" in sql


def test_recovery_does_not_retry_partial_output_automatically():
    from pathlib import Path

    source = Path("apps/worker_docx/leases.py").read_text(encoding="utf-8")
    assert "not automatically retried" in source
    assert "storage.delete" not in source
