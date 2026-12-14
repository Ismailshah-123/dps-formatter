"""Add a monotonic insertion sequence for deterministic latest-consent ordering.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tenant_ai_consents", sa.Column("event_no", sa.BigInteger(), autoincrement=True, nullable=True))
    op.execute("CREATE SEQUENCE tenant_ai_consents_event_no_seq OWNED BY tenant_ai_consents.event_no")
    op.execute("ALTER TABLE tenant_ai_consents ALTER COLUMN event_no SET DEFAULT nextval('tenant_ai_consents_event_no_seq')")
    op.execute("UPDATE tenant_ai_consents SET event_no = nextval('tenant_ai_consents_event_no_seq') WHERE event_no IS NULL")
    op.alter_column("tenant_ai_consents", "event_no", nullable=False)
    op.create_unique_constraint("uq_tenant_ai_consents_event_no", "tenant_ai_consents", ["event_no"])
    # Migration 0001 grants existing sequences only; this sequence is new and must be
    # explicitly usable by the least-privilege application role for INSERT defaults.
    op.execute("GRANT USAGE, SELECT ON SEQUENCE tenant_ai_consents_event_no_seq TO exam_app")


def downgrade() -> None:
    op.drop_constraint("uq_tenant_ai_consents_event_no", "tenant_ai_consents", type_="unique")
    op.drop_column("tenant_ai_consents", "event_no")
    op.execute("DROP SEQUENCE IF EXISTS tenant_ai_consents_event_no_seq")
