"""Persist tenant AI consent history and atomic monthly usage budgets.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_ai_consents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("terms_version", sa.String(40), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("mode in ('private','managed')", name="ck_ai_consent_mode"),
    )
    op.create_index("ix_tenant_ai_consents_tenant_id", "tenant_ai_consents", ["tenant_id"])
    op.execute("ALTER TABLE tenant_ai_consents ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_ai_consents FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY tenant_isolation ON tenant_ai_consents
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant())""")
    op.execute("GRANT SELECT, INSERT ON tenant_ai_consents TO exam_app")
    op.execute("""CREATE TRIGGER tenant_ai_consents_append_only BEFORE UPDATE OR DELETE
                  ON tenant_ai_consents FOR EACH ROW EXECUTE FUNCTION forbid_mutation()""")

    op.create_table(
        "ai_usage_budgets",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("period_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("token_limit", sa.BigInteger(), nullable=False),
        sa.Column("tokens_reserved", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("token_limit >= 0", name="ck_ai_budget_limit_nonnegative"),
        sa.CheckConstraint("tokens_reserved >= 0", name="ck_ai_budget_reserved_nonnegative"),
        sa.CheckConstraint("tokens_reserved <= token_limit", name="ck_ai_budget_within_limit"),
    )
    op.create_index("ix_ai_usage_budgets_tenant_id", "ai_usage_budgets", ["tenant_id"])
    op.execute("ALTER TABLE ai_usage_budgets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE ai_usage_budgets FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY tenant_isolation ON ai_usage_budgets
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant())""")
    op.execute("GRANT SELECT, INSERT, UPDATE ON ai_usage_budgets TO exam_app")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS tenant_ai_consents_append_only ON tenant_ai_consents")
    op.drop_table("ai_usage_budgets")
    op.drop_table("tenant_ai_consents")
