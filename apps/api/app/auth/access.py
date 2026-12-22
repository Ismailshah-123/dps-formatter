"""Central role/permission matrix and job visibility rules.

Purpose: one place that decides what each role may do, so routes cannot drift apart
(QA-012). Every route calls these helpers; the frontend only mirrors them for display.

Roles (see docs/ROLE_PERMISSION_MATRIX.md):
  org_owner, org_admin  -- whole organisation; staff, centres, profiles, audit
  centre_manager        -- jobs of their assigned centres (and their own uploads)
  formatter, teacher    -- upload and see only their own jobs
  approver              -- releases verified papers of their centres when the organisation
                           requires release approval (never their own uploads)
  auditor               -- read-only: all job metadata and the audit log; cannot download
Security: these checks run server-side after PostgreSQL RLS has already confined every
query to the caller's tenant. A user with several roles gets the union of permissions.
Tests: tests/unit/test_access_matrix.py, tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import false, or_

from ..db.models import Job
from .dependencies import Principal

ORG_ADMIN = frozenset({"org_owner", "org_admin"})
ORG_WIDE_READ = ORG_ADMIN | {"auditor"}
UPLOADERS = frozenset({"org_owner", "org_admin", "centre_manager", "formatter", "teacher"})
JOB_VIEWERS = UPLOADERS | {"approver", "auditor"}
DOWNLOADERS = UPLOADERS | {"approver"}
AUDIT_VIEWERS = ORG_WIDE_READ
STAFF_ADMINS = ORG_ADMIN
ASSIGNABLE_BY_ADMIN = frozenset({"org_admin", "centre_manager", "formatter", "approver",
                                 "teacher", "auditor"})
ASSIGNABLE_BY_OWNER = ASSIGNABLE_BY_ADMIN | {"org_owner"}
CENTRE_SCOPED_ROLES = frozenset({"centre_manager", "formatter", "approver", "teacher"})
RELEASERS = ORG_ADMIN | {"approver"}
# Roles that see every job of their assigned centres (not only their own uploads).
CENTRE_WIDE_VIEW = frozenset({"centre_manager", "approver"})


def roles(principal: Principal) -> set[str]:
    return set(principal.roles)


def has_any(principal: Principal, allowed: frozenset[str] | set[str]) -> bool:
    return bool(roles(principal) & set(allowed))


def is_org_admin(principal: Principal) -> bool:
    return has_any(principal, ORG_ADMIN)


def can_use_centre(principal: Principal, centre_id: uuid.UUID | None) -> bool:
    """Org admins may use any centre of their tenant; others only their assigned ones."""
    if centre_id is None:
        return is_org_admin(principal)
    return is_org_admin(principal) or centre_id in principal.centre_ids


def job_centre(job: Any, batch: Any = None) -> uuid.UUID | None:
    """The job's owning centre; legacy rows fall back to their batch's centre."""
    centre = getattr(job, "centre_id", None)
    if centre is None and batch is not None:
        centre = getattr(batch, "centre_id", None)
    return centre


def can_view_job(principal: Principal, job: Any, batch: Any = None) -> bool:
    if not has_any(principal, JOB_VIEWERS):
        return False
    if has_any(principal, ORG_WIDE_READ):
        return True
    if job.created_by == principal.user_id:
        return True
    if has_any(principal, CENTRE_WIDE_VIEW):
        centre = job_centre(job, batch)
        return centre is not None and centre in principal.centre_ids
    return False


def can_release_job(principal: Principal, job: Any, batch: Any = None) -> bool:
    """Release decision: admins org-wide, approvers for their centres; never one's own upload
    (separation of duties)."""
    if job.created_by == principal.user_id:
        return False
    if is_org_admin(principal):
        return True
    if "approver" in principal.roles:
        centre = job_centre(job, batch)
        return centre is not None and centre in principal.centre_ids
    return False


def release_blocks_download(principal: Principal, job: Any, batch: Any = None) -> bool:
    """A paper awaiting release (or rejected) is downloadable only by people who may release it,
    so they can review it. Everyone else waits for the decision."""
    if getattr(job, "release_status", None) not in {"pending", "rejected"}:
        return False
    return not can_release_job(principal, job, batch)


def can_download_job(principal: Principal, job: Any, batch: Any = None) -> bool:
    if not has_any(principal, DOWNLOADERS):
        return False
    if release_blocks_download(principal, job, batch):
        return False
    if is_org_admin(principal) or job.created_by == principal.user_id:
        return True
    if has_any(principal, CENTRE_WIDE_VIEW):
        centre = job_centre(job, batch)
        return centre is not None and centre in principal.centre_ids
    return False


def downloadable_output(principal: Principal, job: Any, batch: Any = None) -> bool:
    """Is there output this person may actually be handed?

    A verified ready paper follows the ordinary path. A paper that was HELD keeps its
    formatted draft (finding A3) instead of it being thrown away: ordinary staff get it
    only once a reviewer has approved the release, and the reviewer who has to decide may
    open it meanwhile to compare it with the original in Word. The paper's status stays
    ``needs_manual_review`` throughout -- a held paper is never silently turned into a
    ready one. A failed verification produces no output at all, so it can never match.
    """
    report = getattr(job, "report_json", None)
    report = report if isinstance(report, dict) else {}
    if job.status == "complete" and report.get("status") == "ready" and job.output_key:
        return True
    if job.status == "needs_manual_review" and job.output_key:
        return (getattr(job, "release_status", None) == "approved"
                or can_release_job(principal, job, batch))
    return False


def can_delete_job(principal: Principal, job: Any) -> bool:
    """Owners/admins, centre managers for their centre, or the uploader."""
    if is_org_admin(principal) or job.created_by == principal.user_id:
        return has_any(principal, UPLOADERS)
    if "centre_manager" in principal.roles:
        return job.centre_id is not None and job.centre_id in principal.centre_ids
    return False


def job_visibility_clause(principal: Principal) -> Any:
    """SQL WHERE clause equivalent to ``can_view_job`` for list/summary queries."""
    if not has_any(principal, JOB_VIEWERS):
        return false()
    if has_any(principal, ORG_WIDE_READ):
        return Job.tenant_id == principal.tenant_id
    clauses = [Job.created_by == principal.user_id]
    if principal.centre_ids and has_any(principal, CENTRE_WIDE_VIEW):
        clauses.append(Job.centre_id.in_(principal.centre_ids))
    return or_(*clauses)


def assignable_roles(principal: Principal) -> frozenset[str]:
    if "org_owner" in principal.roles:
        return ASSIGNABLE_BY_OWNER
    if "org_admin" in principal.roles:
        return ASSIGNABLE_BY_ADMIN
    return frozenset()
