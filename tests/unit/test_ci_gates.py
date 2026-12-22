"""CI gates must be able to fail (audit finding B5).

The dependency-vulnerability step used to end in ``|| true``, so a known advisory in a
dependency could never break the build: the check existed but could not do anything. A
gate that cannot fail is worse than no gate, because it reads as assurance.
"""
from __future__ import annotations

from pathlib import Path

CI = Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml"


def test_the_workflow_exists() -> None:
    assert CI.is_file(), "CI workflow is missing"


def test_no_step_swallows_its_own_failure() -> None:
    lines = [ln for ln in CI.read_text(encoding="utf-8").splitlines()
              if not ln.strip().startswith("#")]        # prose about the rule is not a step
    offenders = [ln.strip() for ln in lines
                 if "|| true" in ln or "continue-on-error: true" in ln]
    assert not offenders, f"these CI steps cannot fail: {offenders}"


def test_the_dependency_audit_still_runs() -> None:
    assert "pip-audit" in CI.read_text(encoding="utf-8")


def test_accepted_vulnerabilities_are_listed_explicitly() -> None:
    """Silencing a finding must be a deliberate, reviewable entry, not a shell trick."""
    allow = CI.parent.parent.parent / ".pip-audit-ignore"
    assert allow.is_file(), "the accepted-vulnerability list is missing"
    entries = [ln for ln in allow.read_text(encoding="utf-8").splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    assert not entries, f"unreviewed vulnerability exemptions: {entries}"
