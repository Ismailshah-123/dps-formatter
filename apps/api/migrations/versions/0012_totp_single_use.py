"""One authenticator code, one use (audit finding B3).

Revision ID: 0012
Revises: 0011

Adds users.last_totp_counter: the highest 30-second TOTP counter already accepted for that
user. Before B3 a code stayed valid for the whole acceptance window -- up to about 90
seconds -- so anyone who saw it could use it again within that window. The sign-in and MFA
enrolment routes now refuse a counter that is not strictly greater than this one, which
also refuses an older code that happens to still be inside the window.

NULL means no code has been accepted yet, so existing accounts keep working.
Tests: tests/unit/test_auth_security.py (replay refused, next code accepted).
"""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("last_totp_counter", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "last_totp_counter")
