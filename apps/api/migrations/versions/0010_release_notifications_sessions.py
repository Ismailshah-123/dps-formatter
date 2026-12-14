"""Release approval, in-app notifications, session device details and user preferences.

Revision ID: 0010
Revises: 0009

Adds:
  * tenants.require_release_approval -- when true, a verified paper must be released by an
    approver/administrator (not the uploader) before staff can download it.
  * jobs.release_status / released_by / released_at / release_note -- release decision.
    release_note is a short administrative note typed by staff, never exam text.
  * notifications -- per-user in-app notices (job ready / needs review / failed, release
    decisions). Holds the job label and a fixed message only. FORCE RLS like every tenant table.
    email_pending/email_attempts/emailed_at form a small outbox: the network-isolated worker
    only records notices; the API process (which may reach SMTP) sends the e-mails.
  * auth_sessions.user_agent / last_seen_at -- shown on "My account > Active sessions".
  * users.email_notifications -- opt-out for notification e-mails (only sent when SMTP is set).
Tests: tests/integration/test_api_pg.py (release workflow, notifications, sessions).
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("require_release_approval", sa.Boolean(), nullable=False,
                                       server_default=sa.false()))
    op.add_column("jobs", sa.Column("release_status", sa.String(length=12), nullable=True))
    op.add_column("jobs", sa.Column("released_by", postgresql.UUID(as_uuid=True),
                                    sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.add_column("jobs", sa.Column("released_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("jobs", sa.Column("release_note", sa.String(length=300), nullable=True))
    op.create_check_constraint("ck_jobs_release_status", "jobs",
                               "release_status IS NULL OR release_status in ('pending','approved','rejected')")
    op.create_index("ix_jobs_tenant_release", "jobs", ["tenant_id", "release_status"])
    op.add_column("auth_sessions", sa.Column("user_agent", sa.String(length=160), nullable=True))
    op.add_column("auth_sessions", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("email_notifications", sa.Boolean(), nullable=False,
                                     server_default=sa.true()))

    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("email_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("emailed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_notifications_tenant_id", "notifications", ["tenant_id"])
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])
    op.create_index("ix_notifications_email_pending", "notifications", ["tenant_id"],
                    postgresql_where=sa.text("email_pending"))
    op.execute("ALTER TABLE notifications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE notifications FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation ON notifications USING (tenant_id = app_current_tenant()) "
               "WITH CHECK (tenant_id = app_current_tenant())")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON notifications TO exam_app")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON notifications")
    op.drop_table("notifications")
    op.drop_column("users", "email_notifications")
    op.drop_column("auth_sessions", "last_seen_at")
    op.drop_column("auth_sessions", "user_agent")
    op.drop_index("ix_jobs_tenant_release", table_name="jobs")
    op.drop_constraint("ck_jobs_release_status", "jobs", type_="check")
    for col in ("release_note", "released_at", "released_by", "release_status"):
        op.drop_column("jobs", col)
    op.drop_column("tenants", "require_release_approval")
