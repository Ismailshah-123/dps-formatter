"""Add tenant-scoped outbox retry scheduling and content-free failure code.

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("queue_outbox", sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("queue_outbox", sa.Column("last_error_code", sa.String(length=64), nullable=True))
    op.create_index("ix_queue_outbox_pending_due", "queue_outbox", ["tenant_id", "published_at", "next_attempt_at", "created_at"])
    op.create_check_constraint(
        "ck_queue_outbox_attempts_nonnegative", "queue_outbox", "attempts >= 0"
    )


def downgrade() -> None:
    op.drop_constraint("ck_queue_outbox_attempts_nonnegative", "queue_outbox", type_="check")
    op.drop_index("ix_queue_outbox_pending_due", table_name="queue_outbox")
    op.drop_column("queue_outbox", "last_error_code")
    op.drop_column("queue_outbox", "next_attempt_at")
