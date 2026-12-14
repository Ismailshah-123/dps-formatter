"""Explicit, fail-closed job state machine for the Day 4 processing pipeline.

Purpose: reject illegal or backward job transitions before persistence. Inputs are current and
requested states; output is a validated target state or a typed ValueError. No document content
is accepted or returned. Used by job APIs, queue workers, and unit tests.
"""
from __future__ import annotations

from typing import Final

TERMINAL_STATES: Final[frozenset[str]] = frozenset({"complete", "needs_manual_review", "failed", "expired", "deleted"})
ALLOWED_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "uploaded": frozenset({"scanning", "failed", "deleted", "expired"}),
    "scanning": frozenset({"inspecting", "failed", "deleted", "expired"}),
    "inspecting": frozenset({"analyzing", "failed", "needs_manual_review", "deleted", "expired"}),
    "analyzing": frozenset({"awaiting_review", "formatting", "failed", "needs_manual_review", "deleted", "expired"}),
    "awaiting_review": frozenset({"formatting", "failed", "needs_manual_review", "deleted", "expired"}),
    "formatting": frozenset({"validating", "failed", "needs_manual_review", "deleted", "expired"}),
    "validating": frozenset({"awaiting_approval", "complete", "needs_manual_review", "failed", "deleted", "expired"}),
    "awaiting_approval": frozenset({"complete", "needs_manual_review", "failed", "deleted", "expired"}),
    "complete": frozenset({"expired", "deleted"}),
    "needs_manual_review": frozenset({"deleted", "expired"}),
    "failed": frozenset({"deleted", "expired"}),
    "expired": frozenset({"deleted"}),
    "deleted": frozenset(),
}


class InvalidJobTransition(ValueError):
    """Raised when a requested job transition violates the documented state machine."""


def validate_transition(current: str, target: str) -> str:
    """Return target when allowed; reject unknown states and illegal transitions."""
    if current not in ALLOWED_TRANSITIONS:
        raise InvalidJobTransition("Unknown current job state")
    if target not in ALLOWED_TRANSITIONS:
        raise InvalidJobTransition("Unknown target job state")
    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidJobTransition(f"Transition {current} -> {target} is not allowed")
    return target
