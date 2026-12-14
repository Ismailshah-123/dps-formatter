"""Add processing leases and bounded attempts for crash recovery.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("processing_lease_owner", sa.String(length=80), nullable=True))
    op.add_column("jobs", sa.Column("processing_lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("jobs", sa.Column("processing_attempts", sa.Integer(), server_default="0", nullable=False))
    op.create_check_constraint(
        "ck_jobs_processing_attempts_nonnegative", "jobs", "processing_attempts >= 0"
    )
    op.create_index(
        "ix_jobs_expired_processing_leases",
        "jobs",
        ["tenant_id", "status", "processing_lease_expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_expired_processing_leases", table_name="jobs")
    op.drop_constraint("ck_jobs_processing_attempts_nonnegative", "jobs", type_="check")
    op.drop_column("jobs", "processing_attempts")
    op.drop_column("jobs", "processing_lease_expires_at")
    op.drop_column("jobs", "processing_lease_owner")
