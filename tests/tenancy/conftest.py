"""PostgreSQL fixtures for tenant-isolation tests.

Needs a reachable Postgres with roles exam_owner (owns schema) and exam_app (runtime role,
no BYPASSRLS). Locally: ``scripts/pg_test_up.sh``. In CI: the postgres service container.
Tests are SKIPPED (and reported as skipped) when Postgres is unreachable -- never faked.
"""
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from app.db.models import Centre, Tenant, User
from app.db.session import make_engine, tenant_session
from sqlalchemy import create_engine, text

OWNER_URL = os.environ.get("EXAM_TEST_OWNER_URL",
                           "postgresql+psycopg://exam_owner:owner_pw@localhost:5433/exam_test")
APP_URL = os.environ.get("EXAM_TEST_APP_URL",
                         "postgresql+psycopg://exam_app:app_pw@localhost:5433/exam_test")
API_DIR = Path(__file__).resolve().parents[2] / "apps" / "api"


@pytest.fixture(scope="session")
def migrated_db():
    try:
        owner = create_engine(OWNER_URL, future=True)
        with owner.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE"))
            c.execute(text("CREATE SCHEMA public AUTHORIZATION exam_owner"))
            c.execute(text("GRANT USAGE ON SCHEMA public TO exam_app"))
    except Exception as exc:
        message = (f"PostgreSQL integration environment unavailable "
                   f"({type(exc).__name__}): {exc}")
        # Local development can run unit tests without PostgreSQL, but CI must never
        # report green while silently skipping the database security suite.
        if os.environ.get("CI", "").lower() == "true" or os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail(message, pytrace=False)
        pytest.skip(message + "; tenancy tests skipped outside CI")
    env = {**os.environ, "EXAM_MIGRATION_DATABASE_URL": OWNER_URL, "PYTHONPATH": str(API_DIR)}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=API_DIR, env=env,
                   check=True, capture_output=True)
    yield owner
    owner.dispose()


@pytest.fixture(scope="session")
def app_engine(migrated_db):
    engine = make_engine(APP_URL)
    yield engine
    engine.dispose()


@pytest.fixture()
def owner_engine(migrated_db):
    return migrated_db


def new_tenant(engine, slug: str | None = None) -> uuid.UUID:
    """Create a tenant the way the app does: set context to the new id, then insert."""
    tid = uuid.uuid4()
    slug = slug or f"t-{tid.hex[:12]}"
    with tenant_session(engine, tid) as s:
        s.add(Tenant(id=tid, name=slug, slug=slug))
        s.flush()
        s.add(Centre(tenant_id=tid, name="Main"))
        s.add(User(tenant_id=tid, email=f"admin@{slug}.example", display_name="Admin"))
    return tid
