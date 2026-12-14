"""Pure tests for legal job transitions; no PostgreSQL or confidential papers required."""
import itertools

import pytest
from app.jobs.state_machine import TERMINAL_STATES, InvalidJobTransition, validate_transition


def test_happy_path_transitions_through_validation_to_complete():
    states = ["uploaded", "scanning", "inspecting", "analyzing", "formatting", "validating", "complete"]
    for current, target in itertools.pairwise(states):
        assert validate_transition(current, target) == target


def test_failed_job_can_only_be_cleaned_up_or_expired():
    assert validate_transition("failed", "deleted") == "deleted"
    assert validate_transition("failed", "expired") == "expired"
    with pytest.raises(InvalidJobTransition):
        validate_transition("failed", "formatting")


def test_deleted_is_terminal():
    assert "deleted" in TERMINAL_STATES
    with pytest.raises(InvalidJobTransition):
        validate_transition("deleted", "uploaded")


@pytest.mark.parametrize("current,target", [("uploaded", "complete"), ("complete", "scanning"),
                                              ("validating", "formatting"), ("bogus", "failed")])
def test_invalid_transitions_fail_closed(current, target):
    with pytest.raises(InvalidJobTransition):
        validate_transition(current, target)
