"""A draft profile can be discarded (audit finding B9).

Revision ID: 0013
Revises: 0012

Adds "discarded" to the profile-version statuses. Before this the software told an
administrator to "approve or discard the existing draft first", but nothing could discard
one: a draft nobody wanted blocked the profile for ever, and the only way past it was to
approve rules the school had not agreed.

The approver constraint is widened to match: a discarded draft was never approved, so it
has no approved_by, exactly like a draft or one in review.
Tests: tests/unit/test_profile_lifecycle.py.
"""
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_STATUSES = "'draft','in_review','approved','active','retired','discarded'"
_OLD_STATUSES = "'draft','in_review','approved','active','retired'"


def upgrade() -> None:
    op.drop_constraint("ck_profile_versions_status", "profile_versions", type_="check")
    op.create_check_constraint("ck_profile_versions_status", "profile_versions",
                               f"status in ({_STATUSES})")
    op.drop_constraint("ck_profile_versions_approver", "profile_versions", type_="check")
    op.create_check_constraint(
        "ck_profile_versions_approver", "profile_versions",
        "status in ('draft','in_review','discarded') or approved_by is not null")


def downgrade() -> None:
    # Any discarded draft must go back to being a plain draft first, or the old
    # constraint would refuse to be created.
    op.execute("UPDATE profile_versions SET status = 'draft' WHERE status = 'discarded'")
    op.drop_constraint("ck_profile_versions_approver", "profile_versions", type_="check")
    op.create_check_constraint(
        "ck_profile_versions_approver", "profile_versions",
        "status = 'draft' or approved_by is not null or status = 'in_review'")
    op.drop_constraint("ck_profile_versions_status", "profile_versions", type_="check")
    op.create_check_constraint("ck_profile_versions_status", "profile_versions",
                               f"status in ({_OLD_STATUSES})")
