"""End-to-end API tests against real PostgreSQL (RLS, real app role), real storage and the real
worker processing function, using synthetic documents only.

Covers the controlled-deployment acceptance path: bootstrap lock, MFA, staff invitation and
activation, upload -> worker -> independent verification -> authorised download, job history
and dashboard counts, centre and tenant isolation, auditor read-only access, deactivation,
deletion, retention expiry, outbox relay, audit chain verification and sign-in rate limits.
Malware scanning is replaced by a fake *clean* scanner here; the live ClamAV path is exercised
by scripts/e2e_stack.py against the Docker Compose stack.
Skipped (never faked) when PostgreSQL is unreachable; CI fails instead of skipping.
"""
from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.auth.security import totp_code
from app.core.config import Settings
from app.core.ratelimit import limiter
from app.db.session import make_engine
from app.main import create_app
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from tests.fixtures_synthetic.builders import simple_docx

OWNER_URL = os.environ.get("EXAM_TEST_OWNER_URL",
                           "postgresql+psycopg://exam_owner:owner_pw@localhost:5433/exam_test")
APP_URL = os.environ.get("EXAM_TEST_APP_URL",
                         "postgresql+psycopg://exam_app:app_pw@localhost:5433/exam_test")
API_DIR = Path(__file__).resolve().parents[2] / "apps" / "api"
SECRET = "integration-test-secret-key-0123456789abcdef"
PASSWORD = "Synthetic-Passw0rd-For-Tests"
PARAGRAPHS = ["SYNTHETIC CHEMISTRY PAPER", "Q1. What is the symbol for sodium?",
              "(a) Na   (b) So   (c) Sd   (d) N", "Total marks: 10"]


@pytest.fixture(scope="module")
def pg():
    try:
        owner = create_engine(OWNER_URL, future=True)
        with owner.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE"))
            c.execute(text("CREATE SCHEMA public AUTHORIZATION exam_owner"))
            c.execute(text("GRANT USAGE ON SCHEMA public TO exam_app"))
    except Exception as exc:
        msg = f"PostgreSQL integration environment unavailable ({type(exc).__name__})"
        if os.environ.get("CI", "").lower() == "true" or os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(msg, pytrace=False)
        pytest.skip(msg)
    env = {**os.environ, "EXAM_MIGRATION_DATABASE_URL": OWNER_URL, "PYTHONPATH": str(API_DIR)}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=API_DIR, env=env,
                   check=True, capture_output=True)
    engine = make_engine(APP_URL)
    yield engine
    engine.dispose()
    owner.dispose()


@pytest.fixture(scope="module")
def storage_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("private-storage")


def make_settings(storage_dir: Path, **extra) -> Settings:
    return Settings(env="test", secret_key=SECRET, database_url=APP_URL,
                    local_storage_path=str(storage_dir), redis_url="redis://127.0.0.1:1/0",
                    public_app_url="http://web.test", **extra)


class CleanScanner:
    def __init__(self, *_a, **_k): ...

    def scan(self, data: bytes) -> bool:
        return True


@pytest.fixture(scope="module")
def app(pg, storage_dir):
    import app.api.routes.uploads as uploads
    original = uploads.ClamAVScanner
    uploads.ClamAVScanner = CleanScanner  # live ClamAV is covered by the Compose E2E script
    application = create_app(make_settings(storage_dir), engine=pg)
    yield application
    uploads.ClamAVScanner = original


@pytest.fixture(autouse=True)
def _reset_limits():
    limiter.reset()
    yield
    limiter.reset()


def csrf(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("exam_csrf", "")}


def login(client: TestClient, slug: str, email: str, password: str = PASSWORD, totp: str | None = None):
    body = {"organization_slug": slug, "email": email, "password": password}
    if totp:
        body["totp_code"] = totp
    return client.post("/api/v1/auth/login", json=body)


def enrol_mfa(client: TestClient) -> str:
    secret = client.post("/api/v1/auth/mfa/setup", headers=csrf(client)).json()["secret"]
    r = client.post("/api/v1/auth/mfa/verify", json={"code": totp_code(secret)}, headers=csrf(client))
    assert r.status_code == 200, r.text
    return secret


def bootstrap(client: TestClient, slug: str, email: str, token: str | None = None):
    body = {"organization_name": f"Synthetic {slug}", "organization_slug": slug,
            "centre_name": "Main Campus", "owner_name": "Synthetic Owner",
            "owner_email": email, "password": PASSWORD}
    if token:
        body["bootstrap_token"] = token
    return client.post("/api/v1/auth/bootstrap", json=body)


def invite_and_activate(admin: TestClient, app, slug: str, email: str, assignments) -> TestClient:
    r = admin.post("/api/v1/users", json={"email": email, "display_name": "Synthetic Staff",
                                          "assignments": assignments}, headers=csrf(admin))
    assert r.status_code == 201, r.text
    token = r.json()["activation_url"].split("#token=", 1)[1]
    staff = TestClient(app)
    assert login(staff, slug, email).status_code == 401  # invited users cannot sign in yet
    a = staff.post("/api/v1/auth/activate", json={"token": token, "password": PASSWORD})
    assert a.status_code == 200 and a.json()["organization_slug"] == slug
    assert staff.post("/api/v1/auth/activate", json={"token": token, "password": PASSWORD}).status_code == 400
    assert login(staff, slug, email).status_code == 200
    return staff


def upload(client: TestClient, name: str = "Chemistry (Paper 1).docx", centre_id: str | None = None,
           data: bytes | None = None):
    files = {"file": (name, data or simple_docx(PARAGRAPHS),
                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    form = {"centre_id": centre_id} if centre_id else {}
    return client.post("/api/v1/jobs/upload", files=files, data=form, headers=csrf(client))


def run_worker(pg_engine, storage_dir: Path, tenant_id: str, job_id: str) -> dict:
    from apps.api.app.core.config import Settings as WorkerSettings
    from apps.worker_docx.process_job import process_job

    settings = WorkerSettings(env="test", secret_key=SECRET, database_url=APP_URL,
                              local_storage_path=str(storage_dir))
    return process_job(pg_engine, settings, uuid.UUID(tenant_id), uuid.UUID(job_id))


@pytest.fixture(scope="module")
def world(app, pg, storage_dir):
    """Organisation A with owner (MFA), two centres, a teacher, a centre manager and an
    auditor; organisation B with its own owner."""
    owner = TestClient(app)
    status = owner.get("/api/v1/auth/bootstrap/status").json()
    assert status == {"setup_available": True, "token_required": False}
    assert bootstrap(owner, "school-a", "owner@a.example").status_code == 201
    assert bootstrap(TestClient(app), "school-x", "x@x.example").json()["error"]["code"] == "BOOTSTRAP_LOCKED"
    r = login(owner, "school-a", "owner@a.example")
    assert r.status_code == 200 and r.json()["mfa_setup_required"] is True
    assert owner.get("/api/v1/organization").json()["error"]["code"] == "MFA_REQUIRED"
    secret = enrol_mfa(owner)
    me = owner.get("/api/v1/auth/me").json()
    north = owner.post("/api/v1/centres", json={"name": "North"}, headers=csrf(owner)).json()["id"]
    south = owner.post("/api/v1/centres", json={"name": "South"}, headers=csrf(owner)).json()["id"]
    teacher = invite_and_activate(owner, app, "school-a", "teacher@a.example",
                                  [{"role": "teacher", "centre_id": north}])
    manager_s = invite_and_activate(owner, app, "school-a", "manager.south@a.example",
                                    [{"role": "centre_manager", "centre_id": south}])
    manager_n = invite_and_activate(owner, app, "school-a", "manager.north@a.example",
                                    [{"role": "centre_manager", "centre_id": north}])
    auditor = invite_and_activate(owner, app, "school-a", "auditor@a.example", [{"role": "auditor"}])
    # Organisation B via an operator-token bootstrap on a second app instance.
    app_b = create_app(make_settings(storage_dir, bootstrap_token="t" * 32), engine=pg)
    owner_b = TestClient(app_b)
    assert bootstrap(owner_b, "school-b", "owner@b.example").status_code == 403
    assert bootstrap(owner_b, "school-b", "owner@b.example", token="t" * 32).status_code == 201
    login(owner_b, "school-b", "owner@b.example")
    enrol_mfa(owner_b)
    return {"owner": owner, "secret": secret, "tenant": me["tenant_id"], "north": north,
            "south": south, "teacher": teacher, "manager_s": manager_s, "manager_n": manager_n,
            "auditor": auditor, "owner_b": owner_b}


def test_full_upload_process_verify_download(world, pg, storage_dir):
    teacher = world["teacher"]
    r = upload(teacher)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["centre_id"] == world["north"] and job["queue_status"] == "pending_dispatch"
    detail = teacher.get(f"/api/v1/jobs/{job['job_id']}").json()
    assert detail["status"] == "uploaded" and detail["downloadable"] is False
    assert detail["centre_name"] == "North" and detail["uploaded_by"] == "Synthetic Staff"
    assert teacher.get(f"/api/v1/jobs/{job['job_id']}/download").status_code == 409

    result = run_worker(pg, storage_dir, world["tenant"], job["job_id"])
    assert result["status"] == "complete", result
    detail = teacher.get(f"/api/v1/jobs/{job['job_id']}").json()
    assert detail["status"] == "complete" and detail["downloadable"] is True
    report = detail["report"]
    assert report["status"] == "ready" and report["check_count"] == report["passed_check_count"] >= 9

    dl = teacher.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert dl.status_code == 200
    assert hashlib.sha256(dl.content).hexdigest() == detail["output_sha256"]
    assert "Chemistry (Paper 1) (formatted).docx" in dl.headers["content-disposition"]
    doc = Document(io.BytesIO(dl.content))
    assert [p.text for p in doc.paragraphs] == PARAGRAPHS  # exam content unchanged
    for p in doc.paragraphs:
        for run in p.runs:
            assert run.font.name == "Calibri" and run.font.size.pt == 12

    # Worker redelivery is idempotent: the completed job is skipped, output unchanged.
    again = run_worker(pg, storage_dir, world["tenant"], job["job_id"])
    assert again.get("skipped") is True
    assert teacher.get(f"/api/v1/jobs/{job['job_id']}/download").content == dl.content


def test_job_history_summary_and_visibility(world, pg, storage_dir):
    owner, teacher = world["owner"], world["teacher"]
    r = upload(teacher, name="History check.docx")
    job_id = r.json()["job_id"]
    run_worker(pg, storage_dir, world["tenant"], job_id)
    listing = teacher.get("/api/v1/jobs?page_size=5&q=History").json()
    assert listing["total"] == 1 and listing["items"][0]["job_id"] == job_id
    assert listing["items"][0]["centre_name"] == "North"
    assert owner.get("/api/v1/jobs").json()["total"] >= 2
    summary = owner.get("/api/v1/jobs/summary?days=7").json()
    assert summary["ready"] >= 2 and summary["scope"] == "organisation"
    assert teacher.get("/api/v1/jobs/summary").json()["scope"] == "own"
    assert teacher.get("/api/v1/jobs?sort=password").status_code == 422  # allow-listed sort only
    # Centre isolation: the South manager sees nothing from North; the North manager does.
    assert world["manager_s"].get("/api/v1/jobs").json()["total"] == 0
    assert world["manager_s"].get(f"/api/v1/jobs/{job_id}").status_code == 404
    assert world["manager_s"].get(f"/api/v1/jobs/{job_id}/download").status_code == 404
    assert world["manager_n"].get(f"/api/v1/jobs/{job_id}").status_code == 200
    assert world["manager_n"].get(f"/api/v1/jobs/{job_id}/download").status_code == 200
    # Auditor: read-only.
    assert world["auditor"].get(f"/api/v1/jobs/{job_id}").status_code == 200
    assert world["auditor"].get(f"/api/v1/jobs/{job_id}/download").status_code == 403
    assert upload(world["auditor"]).status_code == 403
    # Tenant isolation: organisation B cannot see or download A's job.
    assert world["owner_b"].get(f"/api/v1/jobs/{job_id}").status_code == 404
    assert world["owner_b"].get(f"/api/v1/jobs/{job_id}/download").status_code == 404
    assert world["owner_b"].get("/api/v1/jobs").json()["total"] == 0
    assert world["owner_b"].get("/api/v1/users").json()[0]["email"] == "owner@b.example"


def test_upload_centre_rules(world):
    teacher = world["teacher"]
    assert upload(teacher, centre_id=world["south"]).status_code == 404
    assert upload(teacher, centre_id=str(uuid.uuid4())).status_code == 404
    owner = world["owner"]  # owner has no centre and the org has three: must choose
    assert upload(owner).json()["error"]["code"] == "CENTRE_REQUIRED"
    assert upload(owner, centre_id=world["south"]).status_code == 201
    assert upload(teacher, name="../escape.docx").status_code == 400
    assert upload(teacher, data=b"not a docx").status_code == 400


def test_staff_admin_guards(world, app):
    owner = world["owner"]
    users = owner.get("/api/v1/users").json()
    me = next(u for u in users if u["email"] == "owner@a.example")
    r = owner.patch(f"/api/v1/users/{me['id']}", json={"status": "disabled"}, headers=csrf(owner))
    assert r.json()["error"]["code"] == "SELF_CHANGE_FORBIDDEN"
    r = owner.post("/api/v1/users", json={"email": "bad@a.example", "display_name": "Bad",
                                          "assignments": [{"role": "teacher"}]}, headers=csrf(owner))
    assert r.json()["error"]["code"] == "CENTRE_REQUIRED"
    r = owner.post("/api/v1/users", json={"email": "teacher@a.example", "display_name": "Dup",
                                          "assignments": [{"role": "auditor"}]}, headers=csrf(owner))
    assert r.status_code == 409
    # Non-admins cannot manage staff or read the audit log.
    assert world["teacher"].get("/api/v1/users").status_code == 403
    assert world["teacher"].get("/api/v1/audit/events").status_code == 403
    # CSRF is enforced on mutations.
    assert owner.post("/api/v1/centres", json={"name": "No CSRF"}).status_code == 403


def test_deactivation_revokes_access_and_reset_link(world, app):
    owner = world["owner"]
    staff = invite_and_activate(owner, app, "school-a", "leaver@a.example",
                                [{"role": "formatter", "centre_id": world["north"]}])
    assert staff.get("/api/v1/auth/me").status_code == 200
    uid = next(u["id"] for u in owner.get("/api/v1/users").json() if u["email"] == "leaver@a.example")
    r = owner.patch(f"/api/v1/users/{uid}", json={"status": "disabled"}, headers=csrf(owner))
    assert r.status_code == 200 and r.json()["status"] == "disabled"
    assert staff.get("/api/v1/auth/me").status_code == 401
    assert login(TestClient(app), "school-a", "leaver@a.example").status_code == 401
    assert owner.post(f"/api/v1/users/{uid}/access-link", headers=csrf(owner)).status_code == 409
    owner.patch(f"/api/v1/users/{uid}", json={"status": "active"}, headers=csrf(owner))
    link = owner.post(f"/api/v1/users/{uid}/access-link", headers=csrf(owner)).json()["activation_url"]
    fresh = TestClient(app)
    r = fresh.post("/api/v1/auth/activate", json={"token": link.split("#token=")[1],
                                                  "password": "A-New-Synthetic-Passw0rd"})
    assert r.status_code == 200
    assert login(fresh, "school-a", "leaver@a.example", "A-New-Synthetic-Passw0rd").status_code == 200


def test_delete_and_retention_remove_stored_papers(world, pg, storage_dir):
    from apps.api.app.core.config import Settings as WorkerSettings
    from apps.api.app.db.models import Job
    from apps.api.app.db.session import tenant_session
    from apps.api.app.jobs.retention import expire_due_jobs

    teacher = world["teacher"]
    job_id = upload(teacher, name="Delete me.docx").json()["job_id"]
    run_worker(pg, storage_dir, world["tenant"], job_id)
    tenant_dir = storage_dir / world["tenant"]
    before = set(tenant_dir.rglob("*.enc"))
    r = teacher.delete(f"/api/v1/jobs/{job_id}", headers=csrf(teacher))
    assert r.status_code == 200
    assert len(before - set(tenant_dir.rglob("*.enc"))) == 2  # original + output removed
    assert teacher.get(f"/api/v1/jobs/{job_id}").status_code == 404
    assert teacher.get(f"/api/v1/jobs/{job_id}/download").status_code == 404

    expiring = upload(teacher, name="Expire me.docx").json()["job_id"]
    with tenant_session(pg, world["tenant"]) as db:
        db.get(Job, uuid.UUID(expiring)).expires_at = datetime.now(UTC) - timedelta(minutes=1)
    settings = WorkerSettings(env="test", secret_key=SECRET, local_storage_path=str(storage_dir))
    assert expire_due_jobs(pg, settings, uuid.UUID(world["tenant"])) == 1
    assert teacher.get(f"/api/v1/jobs/{expiring}").json()["status"] == "expired"
    with tenant_session(pg, world["tenant"]) as db:
        job = db.get(Job, uuid.UUID(expiring))
        assert job.source_key is None and job.deleted_at is not None


def test_outbox_relay_publishes_pending_jobs(world, pg):
    from apps.api.app.core.config import Settings as WorkerSettings
    from apps.worker_docx.consumer import maintenance_cycle, relay_tenant_ids

    class FakeRedis:
        def __init__(self):
            self.sent = []

        def xadd(self, stream, fields):
            self.sent.append(fields)

    job_id = upload(world["teacher"], name="Relay.docx").json()["job_id"]
    assert uuid.UUID(world["tenant"]) in relay_tenant_ids(pg)
    fake = FakeRedis()
    totals = maintenance_cycle(pg, fake, WorkerSettings(env="test", secret_key=SECRET,
                                                        local_storage_path="/nonexistent"))
    assert {"tenant_id": world["tenant"], "job_id": job_id} in fake.sent
    assert totals["errors"] == 0
    fake2 = FakeRedis()
    maintenance_cycle(pg, fake2, WorkerSettings(env="test", secret_key=SECRET))
    assert not any(m["job_id"] == job_id for m in fake2.sent)  # published exactly once


def test_audit_log_and_chain(world):
    auditor = world["auditor"]
    page = auditor.get("/api/v1/audit/events?limit=5").json()
    assert len(page["items"]) == 5 and page["next_before_id"]
    older = auditor.get(f"/api/v1/audit/events?limit=5&before_id={page['next_before_id']}").json()
    assert older["items"][0]["id"] < page["items"][-1]["id"] + 1
    uploads = auditor.get("/api/v1/audit/events?action=job.uploaded").json()["items"]
    assert uploads and all(i["action"] == "job.uploaded" for i in uploads)
    assert "SYNTHETIC CHEMISTRY" not in str(uploads)
    assert auditor.get("/api/v1/audit/verify").json()["intact"] is True


def test_login_rate_limit_and_lockout(world, app):
    client = TestClient(app)
    codes = [login(client, "school-a", "teacher@a.example", "wrong-password").status_code
             for _ in range(11)]
    assert codes[:8] == [401] * 8 and 429 in codes
    limiter.reset()
    # The 8 failures locked the account for 15 minutes even with the right password.
    assert login(client, "school-a", "teacher@a.example").status_code == 401


def test_owner_settings_and_last_owner(world):
    owner = world["owner"]
    r = owner.patch("/api/v1/organization", json={"retention_hours": 48}, headers=csrf(owner))
    assert r.status_code == 200 and r.json()["retention_hours"] == 48
    assert world["auditor"].patch("/api/v1/organization", json={"retention_hours": 1},
                                  headers=csrf(world["auditor"])).status_code == 403
    r = owner.post("/api/v1/auth/password", json={"current_password": "nope",
                                                  "new_password": "Another-Passw0rd-123"},
                   headers=csrf(owner))
    assert r.status_code == 401


def test_release_workflow_and_notifications(world, app, pg, storage_dir):
    """Release approval on: teacher cannot download until an approver of the same centre (or an
    admin) releases it; nobody releases their own paper; notifications reach the right people."""
    owner, teacher = world["owner"], world["teacher"]
    r = owner.patch("/api/v1/organization", json={"require_release_approval": True}, headers=csrf(owner))
    assert r.status_code == 200 and r.json()["require_release_approval"] is True
    assert r.json()["email_enabled"] is False
    approver = invite_and_activate(owner, app, "school-a", "approver.north@a.example",
                                   [{"role": "approver", "centre_id": world["north"]}])
    approver_s = invite_and_activate(owner, app, "school-a", "approver.south@a.example",
                                     [{"role": "approver", "centre_id": world["south"]}])
    try:
        job_id = upload(teacher, "Release Test.docx").json()["job_id"]
        assert run_worker(pg, storage_dir, world["tenant"], job_id)["status"] == "complete"
        d = teacher.get(f"/api/v1/jobs/{job_id}").json()
        assert d["release_status"] == "pending" and d["verified"] is True and d["downloadable"] is False
        assert teacher.get(f"/api/v1/jobs/{job_id}/download").json()["error"]["code"] == "RELEASE_PENDING"
        # The uploader cannot release; an approver of another centre cannot even see it.
        assert teacher.post(f"/api/v1/jobs/{job_id}/release", json={"decision": "approve"},
                            headers=csrf(teacher)).status_code in (403, 404)
        assert approver_s.post(f"/api/v1/jobs/{job_id}/release", json={"decision": "approve"},
                               headers=csrf(approver_s)).status_code == 404
        # Release queue + notifications for the approver of the paper's centre.
        queue = approver.get("/api/v1/jobs?release=mine").json()
        assert [j["job_id"] for j in queue["items"]] == [job_id] and queue["items"][0]["can_release"]
        assert approver.get("/api/v1/jobs/summary").json()["pending_release"] == 1
        notes = approver.get("/api/v1/notifications").json()
        assert notes["unread"] == 1 and notes["items"][0]["kind"] == "release.pending"
        assert "Release Test" in notes["items"][0]["title"]
        assert approver_s.get("/api/v1/notifications").json()["unread"] == 0
        # Approver may review (download) before deciding, then rejects with a note.
        assert approver.get(f"/api/v1/jobs/{job_id}/download").status_code == 200
        bad = approver.post(f"/api/v1/jobs/{job_id}/release", json={"decision": "maybe"}, headers=csrf(approver))
        assert bad.status_code == 422
        rj = approver.post(f"/api/v1/jobs/{job_id}/release",
                           json={"decision": "reject", "note": "Wrong session code"}, headers=csrf(approver))
        assert rj.status_code == 200 and rj.json()["release_status"] == "rejected"
        assert teacher.get(f"/api/v1/jobs/{job_id}/download").json()["error"]["code"] == "RELEASE_REJECTED"
        # Owner overrides the rejection; teacher can now download and was notified each time.
        ok = owner.post(f"/api/v1/jobs/{job_id}/release", json={"decision": "approve"}, headers=csrf(owner))
        assert ok.status_code == 200 and ok.json()["release_status"] == "approved"
        assert teacher.get(f"/api/v1/jobs/{job_id}/download").status_code == 200
        assert owner.post(f"/api/v1/jobs/{job_id}/release", json={"decision": "approve"},
                          headers=csrf(owner)).json()["error"]["code"] == "NOT_AWAITING_RELEASE"
        kinds = [n["kind"] for n in teacher.get("/api/v1/notifications?limit=10").json()["items"]]
        assert kinds[:3] == ["release.approved", "release.rejected", "job.ready_pending_release"]
        # Mark read: only own notifications are affected.
        assert teacher.post("/api/v1/notifications/read", json={"all": True}, headers=csrf(teacher)).json()["updated"] >= 3
        assert teacher.get("/api/v1/notifications").json()["unread"] == 0
        assert approver.get("/api/v1/notifications").json()["unread"] == 1
        actions = [e["action"] for e in owner.get("/api/v1/audit/events?action=job.release").json()["items"]]
        assert "job.release_rejected" in actions and "job.release_approved" in actions
    finally:
        owner.patch("/api/v1/organization", json={"require_release_approval": False}, headers=csrf(owner))
    # With approval off, new papers are released immediately (no release status).
    job2 = upload(teacher, "No Release Needed.docx").json()["job_id"]
    run_worker(pg, storage_dir, world["tenant"], job2)
    d2 = teacher.get(f"/api/v1/jobs/{job2}").json()
    assert d2["release_status"] is None and d2["downloadable"] is True


def test_account_profile_and_sessions(world, app):
    # A fresh account: earlier tests deliberately lock the shared teacher account.
    teacher = invite_and_activate(world["owner"], app, "school-a", "sessions@a.example",
                                  [{"role": "teacher", "centre_id": world["north"]}])
    me = teacher.get("/api/v1/auth/me").json()
    assert me["email_notifications"] is True and me["last_login_at"]
    r = teacher.patch("/api/v1/auth/me", json={"display_name": "Synthetic Teacher",
                                               "email_notifications": False}, headers=csrf(teacher))
    assert r.status_code == 200 and r.json() == {"display_name": "Synthetic Teacher", "email_notifications": False}
    assert teacher.patch("/api/v1/auth/me", json={"email": "x@y.z"}, headers=csrf(teacher)).status_code == 422
    second = TestClient(app, headers={"User-Agent": "SyntheticBrowser/1.0"})
    assert login(second, "school-a", "sessions@a.example").status_code == 200
    sessions = teacher.get("/api/v1/auth/sessions").json()
    assert sum(1 for s in sessions if s["current"]) == 1
    other = next(s for s in sessions if s["user_agent"] == "SyntheticBrowser/1.0")
    current = next(s for s in sessions if s["current"])
    assert teacher.delete(f"/api/v1/auth/sessions/{current['id']}", headers=csrf(teacher)).status_code == 409
    assert teacher.delete(f"/api/v1/auth/sessions/{other['id']}", headers=csrf(teacher)).status_code == 200
    assert second.get("/api/v1/auth/me").status_code == 401
    # Another user's session id is indistinguishable from a missing one.
    assert world["auditor"].delete(f"/api/v1/auth/sessions/{current['id']}",
                                   headers=csrf(world["auditor"])).status_code == 404
    teacher.patch("/api/v1/auth/me", json={"email_notifications": True}, headers=csrf(teacher))


def _smtp_sink():
    """Minimal local SMTP server accepting any number of messages (127.0.0.1 only)."""
    import socket
    import threading

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    srv.settimeout(10)
    messages: list[str] = []

    def handle(conn) -> None:
        f = conn.makefile("rb")
        conn.sendall(b"220 sink\r\n")
        data, in_data = [], False
        while line := f.readline():
            if in_data:
                if line == b".\r\n":
                    messages.append(b"".join(data).decode())
                    data, in_data = [], False
                    conn.sendall(b"250 ok\r\n")
                else:
                    data.append(line)
                continue
            cmd = line[:4].upper()
            if cmd == b"DATA":
                in_data = True
                conn.sendall(b"354 go\r\n")
            elif cmd == b"QUIT":
                conn.sendall(b"221 bye\r\n")
                break
            else:
                conn.sendall(b"250 ok\r\n")
        conn.close()

    def serve() -> None:
        try:
            while True:
                conn, _ = srv.accept()
                handle(conn)
        except OSError:
            return

    threading.Thread(target=serve, daemon=True).start()
    return srv, messages


def test_notification_email_outbox(world, app, pg, storage_dir):
    """Worker only queues e-mails; the API dispatcher sends them once, honours the opt-out, and
    never includes document text."""
    from app.notifications import dispatch_pending_emails

    owner = world["owner"]
    teacher = invite_and_activate(owner, app, "school-a", "mail.teacher@a.example",
                                  [{"role": "teacher", "centre_id": world["north"]}])
    quiet = invite_and_activate(owner, app, "school-a", "quiet.teacher@a.example",
                                [{"role": "teacher", "centre_id": world["north"]}])
    quiet.patch("/api/v1/auth/me", json={"email_notifications": False}, headers=csrf(quiet))
    j1 = upload(teacher, "Mail Test Paper.docx").json()["job_id"]
    j2 = upload(quiet, "Quiet Paper.docx").json()["job_id"]
    run_worker(pg, storage_dir, world["tenant"], j1)
    run_worker(pg, storage_dir, world["tenant"], j2)
    off = make_settings(storage_dir)
    assert dispatch_pending_emails(pg, off, [uuid.UUID(world["tenant"])]) == 0  # SMTP not configured
    srv, messages = _smtp_sink()
    try:
        on = make_settings(storage_dir, smtp_host="127.0.0.1", smtp_port=srv.getsockname()[1],
                           smtp_from="noreply@a.example", smtp_security="none")
        sent = dispatch_pending_emails(pg, on, [uuid.UUID(world["tenant"])])
        assert sent >= 1
        assert dispatch_pending_emails(pg, on, [uuid.UUID(world["tenant"])]) == 0  # sent once only
    finally:
        srv.close()
    mine = [m for m in messages if "To: mail.teacher@a.example" in m]
    assert len(mine) == 1 and "Mail Test Paper" in mine[0] and f"http://web.test/jobs/{j1}" in mine[0]
    assert not any("quiet.teacher@a.example" in m for m in messages)
    for m in messages:
        for p in PARAGRAPHS:
            assert p not in m  # never document text


def test_layout_profile_from_template_end_to_end(world, pg, storage_dir):
    """Owner creates a profile from the built-in shared-layout template, approves and
    activates it; a teacher uploads with a header title; the worker applies page setup,
    the single header and cleanup; the verifier's L checks pass; text is unchanged."""
    owner, teacher = world["owner"], world["teacher"]
    templates = owner.get("/api/v1/profiles/templates").json()
    assert "dps_shared_layout_v1" in [t["id"] for t in templates]
    assert teacher.get("/api/v1/profiles/templates").status_code == 403
    created = owner.post("/api/v1/profiles", json={"name": "DPS shared layout",
                                                   "template": "dps_shared_layout_v1"},
                         headers=csrf(owner))
    assert created.status_code == 201, created.text
    version = created.json()["versions"][0]
    assert version["layout"]["header"]["page_start"] == 2 and version["status"] == "draft"
    # teachers choose the profile at upload: drafts are not offered to them
    assert version["id"] not in [a["id"] for a in teacher.get("/api/v1/profiles/active").json()]
    assert owner.post(f"/api/v1/profiles/{version['id']}/approve", headers=csrf(owner)).status_code == 200
    assert owner.post(f"/api/v1/profiles/{version['id']}/activate", headers=csrf(owner)).status_code == 200
    active = teacher.get("/api/v1/profiles/active")
    assert active.status_code == 200
    mine = [a for a in active.json() if a["id"] == version["id"]]
    assert mine == [{"id": version["id"], "name": "DPS shared layout", "version": 1, "header": True}]
    assert teacher.get("/api/v1/profiles").status_code == 403  # rule details stay with admins
    assert world["auditor"].get("/api/v1/profiles/active").status_code == 403  # cannot upload

    def up(title):
        files = {"file": ("Synthetic Geography.docx", simple_docx(PARAGRAPHS),
                          "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
        return teacher.post("/api/v1/jobs/upload", files=files, headers=csrf(teacher),
                            data={"profile_version_id": version["id"], "header_title": title})

    assert up("Bad {title}").json()["error"]["code"] == "HEADER_TITLE_INVALID"
    assert up("x" * 121).json()["error"]["code"] == "HEADER_TITLE_TOO_LONG"
    r = up("  Mid-Year   Synthetic Geography Class V 2026-27 ")
    assert r.status_code == 201, r.text
    job_id = r.json()["job_id"]
    result = run_worker(pg, storage_dir, world["tenant"], job_id)
    assert result["status"] == "complete", result
    detail = teacher.get(f"/api/v1/jobs/{job_id}").json()
    assert detail["header_title"] == "Mid-Year Synthetic Geography Class V 2026-27"
    report = detail["report"]
    ids = {c["id"]: c["passed"] for c in report["checks"]}
    assert all(ids[k] for k in ("I1", "I2", "I3", "I4", "I5", "I7", "S1", "C1", "L1", "L2", "L3", "L4", "L7"))
    assert report["layout_changes"]["header.added"] == 1
    dl = teacher.get(f"/api/v1/jobs/{job_id}/download")
    assert dl.status_code == 200
    doc = Document(io.BytesIO(dl.content))
    assert [p.text for p in doc.paragraphs] == PARAGRAPHS  # exam content unchanged
    sec = doc.sections[0]
    assert (sec.page_width.twips, sec.page_height.twips) == (12240, 20160)
    assert (sec.left_margin.twips, sec.right_margin.twips) == (1134, 1134)
    assert sec.header.paragraphs[0].text.startswith("Mid-Year Synthetic Geography Class V 2026-27 Page ")
    assert not sec.different_first_page_header_footer


def test_school_email_domain_gate(world, app):
    """With EXAM_ALLOWED_EMAIL_DOMAINS set, personal addresses cannot be invited and
    addresses outside the school's domains cannot sign in (same answer as a bad password)."""
    owner = world["owner"]
    original = app.state.settings
    app.state.settings = original.model_copy(update={"allowed_email_domains": ["a.example"]})
    try:
        assert owner.get("/api/v1/organization").json()["email_domains"] == ["a.example"]
        for bad in ("someone@gmail.com", "x@evil-a.example", "x@a.example.com"):
            r = owner.post("/api/v1/users", json={"email": bad, "display_name": "Synthetic Staff",
                                                  "assignments": [{"role": "auditor"}]}, headers=csrf(owner))
            assert r.status_code == 422 and r.json()["error"]["code"] == "EMAIL_DOMAIN_NOT_ALLOWED", (bad, r.text)
        r = owner.post("/api/v1/users", json={"email": "staff@sub.a.example", "display_name": "Synthetic Staff",
                                              "assignments": [{"role": "auditor"}]}, headers=csrf(owner))
        assert r.status_code == 201, r.text
        app.state.settings = original.model_copy(update={"allowed_email_domains": ["b.example"]})
        r = login(TestClient(app), "school-a", "auditor@a.example")
        assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_CREDENTIALS"
    finally:
        app.state.settings = original
    assert login(TestClient(app), "school-a", "auditor@a.example").status_code == 200


def _db(pg, tenant: str):
    from apps.api.app.db.session import tenant_session

    return tenant_session(pg, uuid.UUID(tenant))


def test_stranded_paper_is_requeued_then_failed_with_a_notice(world, pg):
    """Redis lost the message after it was published: the paper must not wait for ever."""
    from apps.worker_docx.queueing import (
        MAX_OUTBOX_ATTEMPTS,
        publish_tenant_outbox,
        requeue_stranded,
    )

    class FakeRedis:
        sent = 0

        def xadd(self, _stream, _fields):
            self.sent += 1

    teacher, tenant = world["teacher"], uuid.UUID(world["tenant"])
    job_id = upload(teacher, name="Stranded.docx").json()["job_id"]
    fake = FakeRedis()
    publish_tenant_outbox(pg, fake, tenant)
    assert requeue_stranded(pg, tenant) == 0  # published just now: still on its way
    soon = datetime.now(UTC) + timedelta(minutes=11)
    assert requeue_stranded(pg, tenant, now=soon) >= 1
    before = fake.sent
    assert publish_tenant_outbox(pg, fake, tenant) == fake.sent - before >= 1
    with _db(pg, world["tenant"]) as db:
        db.execute(text("UPDATE queue_outbox SET attempts = :n WHERE job_id = :j"),
                   {"n": MAX_OUTBOX_ATTEMPTS, "j": job_id})
    requeue_stranded(pg, tenant, now=soon + timedelta(minutes=11))
    job = teacher.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "failed" and job["report"]["reason_code"] == "QUEUE_DELIVERY_FAILED"
    notes = teacher.get("/api/v1/notifications").json()["items"]
    assert [n["kind"] for n in notes if n["job_id"] == job_id] == ["job.failed"]
    # An administrator can still retry it: the newest outbox row counts, not the used-up one.
    assert world["owner"].post(f"/api/v1/jobs/{job_id}/retry", headers=csrf(world["owner"])).status_code == 202
    requeue_stranded(pg, tenant, now=soon + timedelta(minutes=11))
    assert teacher.get(f"/api/v1/jobs/{job_id}").json()["status"] == "uploaded"


def test_paper_from_a_crashed_worker_fails_with_a_notice(world, pg):
    from apps.worker_docx.leases import recover_stale_leases

    teacher = world["teacher"]
    job_id = upload(teacher, name="Crashed worker.docx").json()["job_id"]
    with _db(pg, world["tenant"]) as db:
        db.execute(text("UPDATE jobs SET status = 'formatting', processing_lease_owner = 'gone', "
                        "processing_lease_expires_at = now() - interval '1 second' WHERE id = :j"),
                   {"j": job_id})
    assert recover_stale_leases(pg, uuid.UUID(world["tenant"])) == 1
    job = teacher.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "failed" and job["report"]["reason_code"] == "STALE_LEASE_EXPIRED"
    notes = teacher.get("/api/v1/notifications").json()["items"]
    assert [n["kind"] for n in notes if n["job_id"] == job_id] == ["job.failed"]


def test_readiness_reports_database_queue_and_worker(world):
    ready = world["teacher"].get("/health/ready")
    assert ready.status_code == 200  # uploads are still accepted and wait in the outbox
    assert ready.json()["status"] == "degraded" and ready.json()["database"] == "up"
    assert ready.json()["queue"] == ready.json()["worker"] == "down"  # no Redis in this test
