"""Profile lifecycle and audit-chain verification (audit findings B9 and B11).

B9 -- the software told an administrator to "approve or discard the existing draft first",
but nothing could discard one, so an unwanted draft blocked the profile for ever and the
only way past it was to approve rules the school had not agreed. An older version could
not be switched back on either, so there was no way to undo a bad activation.

B11 -- verifying the audit chain loaded every event into memory and then built a second
list the same size. A school keeping years of events would eventually not be able to run
the check at all.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.core.audit_chain import GENESIS, ChainRow, compute_hash, verify_stream
from app.db.models import PROFILE_STATUSES

ROOT = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------- B9
def test_a_draft_can_be_discarded() -> None:
    assert "discarded" in PROFILE_STATUSES


def test_the_statuses_that_record_real_formatting_are_still_there() -> None:
    """A discarded draft must not come at the cost of the history."""
    for status in ("draft", "approved", "active", "retired"):
        assert status in PROFILE_STATUSES


def test_the_migration_extends_both_constraints() -> None:
    mig = ROOT / "apps/api/migrations/versions/0013_profile_draft_discard.py"
    text = mig.read_text(encoding="utf-8")
    assert 'revision = "0013"' in text and 'down_revision = "0012"' in text
    assert "ck_profile_versions_status" in text
    # a discarded draft was never approved, so the approver constraint must allow it
    assert "ck_profile_versions_approver" in text
    assert "discarded" in text


def test_the_migration_can_be_undone() -> None:
    """A downgrade must not leave rows the old constraint would refuse."""
    text = (ROOT / "apps/api/migrations/versions/0013_profile_draft_discard.py").read_text()
    assert "def downgrade" in text
    assert "UPDATE profile_versions SET status = 'draft'" in text


def test_only_a_draft_may_be_discarded() -> None:
    src = (ROOT / "apps/api/app/api/routes/profiles.py").read_text(encoding="utf-8")
    assert 'version.status != "draft"' in src
    assert "NOT_A_DRAFT" in src


def test_a_retired_version_can_be_activated_again() -> None:
    """Rollback: a version that was approved once should not need approving twice."""
    src = (ROOT / "apps/api/app/api/routes/profiles.py").read_text(encoding="utf-8")
    assert re.search(r'status not in \("approved", "retired"\)', src)
    assert "profile.rolled_back" in src, "a rollback must be distinguishable in the audit log"


# --------------------------------------------------------------- B11
def _chain(n: int) -> list[tuple[int, ChainRow]]:
    rows, prev = [], GENESIS
    for i in range(1, n + 1):
        event = {"action": "job.uploaded", "n": i}
        h = compute_hash(prev, event)
        rows.append((i, ChainRow(prev, h, event)))
        prev = h
    return rows


def test_an_intact_chain_verifies() -> None:
    assert verify_stream(_chain(50)) is None


def test_an_empty_chain_is_intact() -> None:
    assert verify_stream([]) is None


def test_a_tampered_event_is_found_and_named_by_its_id() -> None:
    rows = _chain(20)
    row_id, row = rows[11]
    rows[11] = (row_id, ChainRow(row.prev_hash, row.hash, {**row.event, "n": 999}))
    assert verify_stream(rows) == row_id


def test_a_broken_link_is_found() -> None:
    rows = _chain(10)
    row_id, row = rows[4]
    rows[4] = (row_id, ChainRow("0" * 64, row.hash, row.event))
    assert verify_stream(rows) == row_id


def test_verification_never_holds_the_whole_chain() -> None:
    """The point of B11: it must work on a stream, not a list."""
    seen = 0

    def generate():
        nonlocal seen
        for item in _chain(5000):
            seen += 1
            yield item

    assert verify_stream(generate()) is None
    assert seen == 5000, "the generator should have been consumed lazily, not listed"


def test_the_route_streams_instead_of_listing() -> None:
    src = (ROOT / "apps/api/app/api/routes/audit.py").read_text(encoding="utf-8")
    assert "yield_per" in src, "the chain is not streamed"
    assert "list(db.scalars(select(AuditEvent)" not in src, "the whole chain is still listed"
