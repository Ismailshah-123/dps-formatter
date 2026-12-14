"""Shared immutable profile validation used by API recovery and DOCX workers."""
from __future__ import annotations

from typing import Any

from docx_engine import Profile, baseline_calibri_12
from sqlalchemy import select

from ..db.models import Job, ProfileVersion

MAX_PROCESSING_ATTEMPTS = 3


def profile_for_job(db: Any, job: Job) -> Profile:
    """Resolve the job's pinned approved profile and verify its immutable content hash."""
    if job.profile_version_id is None:
        return baseline_calibri_12()
    version = db.scalar(select(ProfileVersion).where(
        ProfileVersion.id == job.profile_version_id,
        ProfileVersion.tenant_id == job.tenant_id,
        ProfileVersion.status.in_(("approved", "active", "retired")),
    ))
    if version is None:
        raise ValueError("APPROVED_PROFILE_UNAVAILABLE")
    profile = Profile.model_validate(version.rules_json)
    if profile.content_hash() != version.content_hash:
        raise ValueError("PROFILE_HASH_MISMATCH")
    return profile
