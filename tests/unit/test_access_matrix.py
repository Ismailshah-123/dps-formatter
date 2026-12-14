"""Role/permission matrix (auth.access): union of roles, centre scope, auditor read-only."""
import hashlib
import uuid
from types import SimpleNamespace

from app.auth import access
from app.auth.dependencies import Principal

NORTH, SOUTH = uuid.uuid4(), uuid.uuid4()


def p(*roles, centres=(), user=None):
    return Principal(uuid.uuid4(), user or uuid.uuid4(), uuid.uuid4(), "x@example.invalid", "X",
                     roles, tuple(centres), True, hashlib.sha256(b"c").hexdigest())


def job(created_by=None, centre=None):
    return SimpleNamespace(created_by=created_by or uuid.uuid4(), centre_id=centre)


def test_teacher_sees_only_own_jobs():
    me = uuid.uuid4()
    t = p("teacher", centres=[NORTH], user=me)
    assert access.can_view_job(t, job(me, NORTH))
    assert not access.can_view_job(t, job(centre=NORTH))


def test_centre_manager_scoped_to_centre():
    m = p("centre_manager", centres=[NORTH])
    assert access.can_view_job(m, job(centre=NORTH)) and access.can_download_job(m, job(centre=NORTH))
    assert not access.can_view_job(m, job(centre=SOUTH))
    assert not access.can_view_job(m, job(centre=None))


def test_multi_role_admin_teacher_is_not_restricted():
    assert access.can_view_job(p("org_admin", "teacher", centres=[NORTH]), job(centre=SOUTH))


def test_auditor_reads_but_cannot_download_upload_or_delete():
    a = p("auditor")
    j = job(centre=NORTH)
    assert access.can_view_job(a, j)
    assert not access.can_download_job(a, j)
    assert not access.can_delete_job(a, j)
    assert not access.has_any(a, access.UPLOADERS)


def test_legacy_job_falls_back_to_batch_centre():
    m = p("centre_manager", centres=[NORTH])
    legacy = SimpleNamespace(created_by=uuid.uuid4())
    assert access.can_view_job(m, legacy, SimpleNamespace(centre_id=NORTH))


def test_only_owner_can_assign_owner():
    assert "org_owner" in access.assignable_roles(p("org_owner"))
    assert "org_owner" not in access.assignable_roles(p("org_admin"))
    assert access.assignable_roles(p("teacher")) == frozenset()


def rjob(created_by=None, centre=None, release=None):
    return SimpleNamespace(created_by=created_by or uuid.uuid4(), centre_id=centre, release_status=release)


def test_release_separation_of_duties_and_centre_scope():
    me = uuid.uuid4()
    approver = p("approver", centres=[NORTH], user=me)
    assert access.can_release_job(approver, rjob(centre=NORTH))
    assert not access.can_release_job(approver, rjob(centre=SOUTH))
    assert not access.can_release_job(approver, rjob(created_by=me, centre=NORTH)), "never own upload"
    owner = p("org_owner", user=me)
    assert access.can_release_job(owner, rjob(centre=SOUTH))
    assert not access.can_release_job(owner, rjob(created_by=me, centre=SOUTH)), "owners too"
    assert not access.can_release_job(p("centre_manager", centres=[NORTH]), rjob(centre=NORTH))
    assert not access.can_release_job(p("auditor"), rjob(centre=NORTH))


def test_pending_release_blocks_download_except_for_releasers():
    me = uuid.uuid4()
    teacher = p("teacher", centres=[NORTH], user=me)
    for state in ("pending", "rejected"):
        assert not access.can_download_job(teacher, rjob(created_by=me, centre=NORTH, release=state))
        assert access.can_download_job(p("approver", centres=[NORTH]), rjob(centre=NORTH, release=state))
        assert not access.can_download_job(p("centre_manager", centres=[NORTH]), rjob(centre=NORTH, release=state))
    for state in (None, "approved"):
        assert access.can_download_job(teacher, rjob(created_by=me, centre=NORTH, release=state))


def test_approver_sees_centre_jobs_only():
    a = p("approver", centres=[NORTH])
    assert access.can_view_job(a, job(centre=NORTH))
    assert not access.can_view_job(a, job(centre=SOUTH))
