"""Server-side sessions and encrypted TOTP secret storage.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfa_secret_ciphertext", sa.Text(), nullable=True))
    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("csrf_hash", sa.String(length=64), nullable=False),
        sa.Column("mfa_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])
    op.create_index("ix_auth_sessions_tenant_id", "auth_sessions", ["tenant_id"])
    op.execute("ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY")
    # Not FORCE: the table owner must be able to run the narrow SECURITY DEFINER resolver below.
    op.execute("""CREATE POLICY tenant_isolation ON auth_sessions
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant())""")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON auth_sessions TO exam_app")
    op.execute("""CREATE FUNCTION resolve_session_tenant(p_token_hash text) RETURNS uuid
                 LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
                 AS $$ SELECT tenant_id FROM auth_sessions
                       WHERE token_hash = p_token_hash AND revoked_at IS NULL
                         AND expires_at > now() LIMIT 1 $$""")
    op.execute("REVOKE ALL ON FUNCTION resolve_session_tenant(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION resolve_session_tenant(text) TO exam_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS resolve_session_tenant(text)")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON auth_sessions")
    op.drop_index("ix_auth_sessions_tenant_id", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_expires_at", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_column("users", "mfa_secret_ciphertext")
