"""Reserve deterministic per-attempt output keys before storage writes.

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("jobs", sa.Column("processing_output_key", sa.Text(), nullable=True))

def downgrade() -> None:
    op.drop_column("jobs", "processing_output_key")
