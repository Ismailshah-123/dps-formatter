"""Draft-only profile copilot validation. Never approves or activates a profile."""
from __future__ import annotations

from typing import Any

from docx_engine.profile import Profile


def validate_profile_draft(raw: Any) -> dict[str, Any]:
    """Validate model-suggested profile against the engine's strict schema.

    All rules are forcibly disabled/TBD: AI can propose, but only an authorized human
    can confirm, approve and activate a rule through the separate profile workflow.
    """
    profile = Profile.model_validate(raw)
    draft = profile.model_dump(mode="json")
    for rule in draft["rules"]:
        rule["status"] = "tbd"
        rule["enabled"] = False
    # Validate the forced-safe version again before returning it.
    return Profile.model_validate(draft).model_dump(mode="json")
