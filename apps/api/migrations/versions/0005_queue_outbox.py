"""Add tenant-scoped transactional queue outbox.

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "queue_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False, server_default="job.process"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("event_type = 'job.process'", name="ck_queue_outbox_event_type"),
    )
    op.create_index("ix_queue_outbox_tenant_id", "queue_outbox", ["tenant_id"])
    op.create_index("ix_queue_outbox_job_id", "queue_outbox", ["job_id"])
    op.execute("ALTER TABLE queue_outbox ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE queue_outbox FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation ON queue_outbox USING (tenant_id = app_current_tenant()) WITH CHECK (tenant_id = app_current_tenant())")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON queue_outbox TO exam_app")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON queue_outbox")
    op.drop_index("ix_queue_outbox_job_id", table_name="queue_outbox")
    op.drop_index("ix_queue_outbox_tenant_id", table_name="queue_outbox")
    op.drop_table("queue_outbox")
