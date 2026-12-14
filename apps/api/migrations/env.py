"""Alembic environment. Migrations run as the OWNER role (never the app role).

The URL comes from EXAM_MIGRATION_DATABASE_URL so the runtime app role can stay
least-privilege (no DDL, no BYPASSRLS, not the table owner).
"""
import os

from alembic import context
from app.db.models import Base
from sqlalchemy import create_engine

config = context.config
target_metadata = Base.metadata
URL = os.environ.get(
    "EXAM_MIGRATION_DATABASE_URL",
    "postgresql+psycopg://exam_owner:owner_pw@localhost:5433/exam_test",
)


def run_migrations_offline() -> None:
    context.configure(url=URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(URL, future=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
