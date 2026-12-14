"""Per-paper header title typed by staff at upload.

Revision ID: 0011
Revises: 0010

Adds jobs.header_title (<= 120 chars). The confirmed header rule prints it before
"Page N of M" (for example "Mid-Year Examination 2026-27 Geography Class V"). It is typed
by staff, never extracted from the paper, and is validated at upload (no control
characters, no braces). NULL means "no header change": the worker then leaves the paper's
header as it is and raises a HEADER_TITLE_MISSING review finding.
Tests: tests/integration/test_api_pg.py (upload with header title).
"""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("header_title", sa.String(120), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "header_title")
