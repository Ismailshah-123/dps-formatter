"""Staff lifecycle, job centre scope and narrow cross-tenant operational functions.

Revision ID: 0009
Revises: 0008

Adds:
  * users.activation_token_hash / activation_expires_at / last_login_at -- one-time
    invitation and password-reset tokens (SHA-256 digest only; the raw token is shown once
    to the administrator who created it).
  * jobs.centre_id -- every new job belongs to a centre so centre managers can be scoped.
  * tenant_count() -- lets bootstrap refuse to create a second organisation without the
    operator bootstrap token. Returns a number only.
  * active_tenant_ids() -- lets the trusted worker discover tenants for outbox relay,
    stale-lease recovery and retention without a static env list. Returns ids only.
  Activation tokens carry their tenant id as a non-secret prefix ("<tenant-uuid>.<random>"),
  so no pre-login cross-tenant user lookup is needed (users has FORCE RLS, which also binds a
  SECURITY DEFINER function owned by the table owner).
All functions are SECURITY DEFINER with a fixed search_path, revoked from PUBLIC and granted
only to exam_app. None returns names, e-mails or document data.
Tests: tests/integration/test_api_pg.py, tests/tenancy/test_rls.py.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("activation_token_hash", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("activation_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_users_activation_token_hash", "users", ["activation_token_hash"], unique=True)

    op.add_column("jobs", sa.Column("centre_id", postgresql.UUID(as_uuid=True),
                                    sa.ForeignKey("centres.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_jobs_centre_id", "jobs", ["centre_id"])
    op.create_index("ix_jobs_tenant_created", "jobs", ["tenant_id", "created_at"])
    op.create_index("ix_jobs_tenant_expiry", "jobs", ["tenant_id", "status", "expires_at"])
    op.create_index("ix_audit_events_tenant_id_desc", "audit_events", ["tenant_id", "id"])

    op.execute("""CREATE FUNCTION tenant_count() RETURNS bigint
                  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
                  AS $$ SELECT count(*) FROM tenants $$""")
    op.execute("""CREATE FUNCTION active_tenant_ids() RETURNS SETOF uuid
                  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
                  AS $$ SELECT id FROM tenants WHERE status = 'active' ORDER BY created_at $$""")
    for fn in ("tenant_count()", "active_tenant_ids()"):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO exam_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS active_tenant_ids()")
    op.execute("DROP FUNCTION IF EXISTS tenant_count()")
    op.drop_index("ix_audit_events_tenant_id_desc", table_name="audit_events")
    op.drop_index("ix_jobs_tenant_expiry", table_name="jobs")
    op.drop_index("ix_jobs_tenant_created", table_name="jobs")
    op.drop_index("ix_jobs_centre_id", table_name="jobs")
    op.drop_column("jobs", "centre_id")
    op.drop_index("ix_users_activation_token_hash", table_name="users")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "activation_expires_at")
    op.drop_column("users", "activation_token_hash")
