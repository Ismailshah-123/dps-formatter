"""Tests for the trusted worker's profile pinning and content-free result contract."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from docx_engine import baseline_calibri_12

from apps.worker_docx.process_job import _profile_for_job


def test_job_without_profile_uses_only_confirmed_baseline_rule():
    profile = _profile_for_job(None, SimpleNamespace(profile_version_id=None))
    enabled = profile.enabled_rules()
    assert len(enabled) == 1
    assert enabled[0].id == "FONT.CALIBRI-12.BODY"
    assert enabled[0].scope.parts == ["body", "tables"]


def test_job_with_missing_active_profile_fails_closed():
    class EmptyDB:
        def scalar(self, _query):
            return None

    job = SimpleNamespace(profile_version_id=uuid.uuid4(), tenant_id=uuid.uuid4())
    with pytest.raises(ValueError, match="APPROVED_PROFILE_UNAVAILABLE"):
        _profile_for_job(EmptyDB(), job)


def test_baseline_profile_hash_is_stable():
    first = baseline_calibri_12()
    second = baseline_calibri_12()
    assert first.content_hash() == second.content_hash()
