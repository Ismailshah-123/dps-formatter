"""Tenant isolation proofs against a real PostgreSQL (row-level security)."""
import threading
import uuid

import pytest
from app.core.audit_chain import ChainRow, verify_chain
from app.db.models import (
    AuditEvent,
    Centre,
    Job,
    Profile,
    ProfileVersion,
    Tenant,
    User,
)
from app.db.session import append_audit, resolve_tenant, tenant_session
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from tests.tenancy.conftest import new_tenant

pytestmark = pytest.mark.pg


def _job(tid: uuid.UUID, label="paper") -> Job:
    return Job(tenant_id=tid, label=label, status="uploaded")


def test_each_tenant_sees_only_its_own_rows(app_engine):
    a, b = new_tenant(app_engine), new_tenant(app_engine)
    for tid in (a, b):
        with tenant_session(app_engine, tid) as s:
            s.add(_job(tid))
            s.add(Profile(tenant_id=tid, name=f"p-{tid.hex[:6]}"))
            append_audit(s, tid, "test.event")
    with tenant_session(app_engine, a) as s:
        for model in (User, Centre, Job, Profile, AuditEvent):
            rows = s.execute(select(model)).scalars().all()
            assert rows and all(r.tenant_id == a for r in rows), model.__name__
        assert [t.id for t in s.execute(select(Tenant)).scalars()] == [a]


def test_no_tenant_context_means_zero_rows_and_no_writes(app_engine):
    new_tenant(app_engine)
    with app_engine.connect() as c:
        for table in ("tenants", "users", "jobs", "audit_events"):
            assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0
    with pytest.raises(DBAPIError), app_engine.begin() as c:
        c.execute(text("INSERT INTO centres (id, tenant_id, name) VALUES (gen_random_uuid(), "
                       "gen_random_uuid(), 'x')"))


def test_cannot_insert_a_row_for_another_tenant(app_engine):
    a, b = new_tenant(app_engine), new_tenant(app_engine)
    with pytest.raises(DBAPIError), tenant_session(app_engine, a) as s:
        s.add(Job(tenant_id=b, label="forged"))
        s.flush()


def test_cannot_move_an_existing_row_to_another_tenant(app_engine):
    a, b = new_tenant(app_engine), new_tenant(app_engine)
    with tenant_session(app_engine, a) as s:
        job = _job(a)
        s.add(job)
        s.flush()
        jid = job.id
    with pytest.raises(DBAPIError), tenant_session(app_engine, a) as s:
        s.execute(update(Job).where(Job.id == jid).values(tenant_id=b))


def test_cross_tenant_reads_updates_deletes_touch_nothing(app_engine):
    a, b = new_tenant(app_engine), new_tenant(app_engine)
    with tenant_session(app_engine, a) as s:
        job = _job(a, "secret-a")
        s.add(job)
        s.flush()
        jid = job.id
    with tenant_session(app_engine, b) as s:
        assert s.get(Job, jid) is None
        assert s.execute(update(Job).where(Job.id == jid).values(label="pwned")).rowcount == 0
        assert s.execute(text("DELETE FROM jobs WHERE id = :i"), {"i": jid}).rowcount == 0
    with tenant_session(app_engine, a) as s:
        assert s.get(Job, jid).label == "secret-a"


def test_app_role_has_no_superuser_or_bypass_and_cannot_disable_rls(app_engine):
    with app_engine.connect() as c:
        sup, byp = c.execute(text(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")).one()
        assert (sup, byp) == (False, False)
    for stmt in ("ALTER TABLE users DISABLE ROW LEVEL SECURITY",
                 "ALTER TABLE users NO FORCE ROW LEVEL SECURITY",
                 "SET ROLE exam_owner",
                 "DROP POLICY tenant_isolation ON users",
                 "TRUNCATE users"):
        with pytest.raises(DBAPIError), app_engine.begin() as c:
            c.execute(text(stmt))


def test_tenant_setting_is_transaction_local_and_does_not_leak_through_the_pool(app_engine):
    a = new_tenant(app_engine)
    with tenant_session(app_engine, a):
        pass
    with app_engine.connect() as c:
        assert (c.execute(text("SELECT current_setting('app.tenant_id', true)")).scalar() or "") == ""


def test_resolve_tenant_by_slug_returns_only_an_id(app_engine):
    tid = new_tenant(app_engine, "slug-lookup-demo")
    assert resolve_tenant(app_engine, "slug-lookup-demo") == tid
    assert resolve_tenant(app_engine, "does-not-exist") is None
    with app_engine.connect() as c:  # the function does not open up the tenants table
        assert c.execute(text("SELECT count(*) FROM tenants")).scalar() == 0


def test_database_constraints_reject_bad_values(app_engine):
    tid = uuid.uuid4()
    for bad in (dict(slug="Bad Slug!"), dict(slug="ok-slug", ai_mode="yolo"),
                dict(slug="ok-slug2", retention_hours=0)):
        with pytest.raises(DBAPIError), tenant_session(app_engine, tid) as s:
            s.add(Tenant(id=tid, name="x", **{"ai_mode": "off", "retention_hours": 24, **bad}))
            s.flush()


def test_audit_table_is_append_only_for_app_and_even_for_owner(app_engine, owner_engine):
    a = new_tenant(app_engine)
    with tenant_session(app_engine, a) as s:
        append_audit(s, a, "login.success")
    for stmt in ("UPDATE audit_events SET action='tampered'", "DELETE FROM audit_events"):
        with pytest.raises(DBAPIError):  # app role: no UPDATE/DELETE grant
            with tenant_session(app_engine, a) as s:
                s.execute(text(stmt))
        with pytest.raises(DBAPIError):  # owner: blocked by the append-only trigger
            with owner_engine.begin() as c:
                c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(a)})
                c.execute(text(stmt))


def test_audit_chain_links_and_detects_tampering(app_engine):
    a = new_tenant(app_engine)
    with tenant_session(app_engine, a) as s:
        for i in range(4):
            append_audit(s, a, f"step.{i}", metadata={"i": i})
    with tenant_session(app_engine, a) as s:
        rows = s.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars().all()
        chain = [ChainRow(r.prev_hash, r.hash, {
            "tenant": str(r.tenant_id), "actor": None, "action": r.action,
            "target_type": None, "target_id": None, "meta": r.metadata_json}) for r in rows]
    assert verify_chain(chain) is None
    forged = list(chain)
    forged[2] = ChainRow(forged[2].prev_hash, forged[2].hash, {**forged[2].event, "action": "evil"})
    assert verify_chain(forged) == 2
    assert verify_chain(chain[:1] + chain[2:]) == 1  # deleting a row breaks the chain


def test_concurrent_audit_writers_cannot_fork_the_chain(app_engine):
    a = new_tenant(app_engine)
    errors: list[Exception] = []

    def worker(n: int) -> None:
        try:
            for i in range(5):
                with tenant_session(app_engine, a) as s:
                    append_audit(s, a, f"w{n}.{i}")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    with tenant_session(app_engine, a) as s:
        rows = s.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars().all()
    assert len(rows) == 20
    prevs = [r.prev_hash for r in rows]
    assert len(set(prevs)) == 20  # no two events share a parent => no fork
    assert all(rows[i].prev_hash == rows[i - 1].hash for i in range(1, 20))


def test_profile_version_rules_are_immutable_after_draft(app_engine):
    a = new_tenant(app_engine)
    with tenant_session(app_engine, a) as s:
        user = s.execute(select(User)).scalars().first()
        prof = Profile(tenant_id=a, name="Format 1")
        s.add(prof)
        s.flush()
        pv = ProfileVersion(tenant_id=a, profile_id=prof.id, version=1, status="draft",
                            rules_json={"v": 1}, content_hash="a" * 64)
        s.add(pv)
        s.flush()
        pv.rules_json = {"v": 2}  # allowed while draft
        s.flush()
        pv.status, pv.approved_by = "approved", user.id
        s.flush()
        pvid = pv.id
    with pytest.raises(DBAPIError), tenant_session(app_engine, a) as s:
        s.execute(update(ProfileVersion).where(ProfileVersion.id == pvid)
                  .values(rules_json={"v": 3}))
    with tenant_session(app_engine, a) as s:  # status transitions remain possible
        s.execute(update(ProfileVersion).where(ProfileVersion.id == pvid).values(status="active"))
