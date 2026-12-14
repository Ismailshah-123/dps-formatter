"""Row-level security, grants and integrity triggers (applied by migration 0001).

Purpose: make tenant isolation a DATABASE guarantee, not just application logic.
  * every tenant table: ENABLE + FORCE row level security with one policy that requires
    ``tenant_id = app_current_tenant()`` for both reads (USING) and writes (WITH CHECK)
  * ``app_current_tenant()`` returns NULL when no context is set => zero rows (fail closed)
  * the application role is NOT the table owner, NOT superuser, has NO BYPASSRLS
  * audit_events: append-only (UPDATE/DELETE rejected by trigger, no grants)
  * profile_versions: rules cannot change once a version leaves 'draft'
  * ``resolve_tenant_by_slug`` is the ONLY pre-login cross-tenant lookup (returns id only)
Honest limit: RLS stops application-logic mistakes (missing WHERE clause, forged IDs). A full
SQL-injection could still call set_config -- parameterised queries and review remain mandatory.
"""
from __future__ import annotations

from .models import APPEND_ONLY_TABLES, TENANT_TABLES


def rls_statements(app_role: str = "exam_app", tenant_tables: list[str] | None = None,
                   append_only_tables: list[str] | None = None) -> list[str]:
    """Return the DDL that applies RLS, grants and integrity triggers.

    Migrations MUST pass the frozen table list that existed at that revision; the
    defaults (the live model lists) are for tests and tooling only. Reading the live
    list from a historical migration made 0001 reference tables created later (QA-001).
    """
    tenant_tables = list(TENANT_TABLES if tenant_tables is None else tenant_tables)
    append_only_tables = list(
        APPEND_ONLY_TABLES if append_only_tables is None else append_only_tables)
    s: list[str] = [
        """
        CREATE FUNCTION app_current_tenant() RETURNS uuid
        LANGUAGE sql STABLE AS
        $$ SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid $$
        """,
        """
        CREATE FUNCTION resolve_tenant_by_slug(p_slug text) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
        $$ SELECT id FROM tenants WHERE slug = p_slug AND status = 'active' $$
        """,
        "REVOKE ALL ON FUNCTION resolve_tenant_by_slug(text) FROM PUBLIC",
        f"GRANT EXECUTE ON FUNCTION resolve_tenant_by_slug(text) TO {app_role}",
        f"GRANT EXECUTE ON FUNCTION app_current_tenant() TO {app_role}",
        # tenants: the app role may only see/modify the row for its own tenant.
        # ENABLE but deliberately NOT FORCE: the SECURITY DEFINER slug lookup runs as the
        # table owner, which must be able to read tenants before any tenant context exists.
        # The owner role is used only for migrations and that one function, never at runtime.
        "ALTER TABLE tenants ENABLE ROW LEVEL SECURITY",
        """CREATE POLICY tenant_isolation ON tenants
           USING (id = app_current_tenant()) WITH CHECK (id = app_current_tenant())""",
        f"GRANT SELECT, INSERT, UPDATE ON tenants TO {app_role}",
    ]
    for t in tenant_tables:
        s += [
            f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY",
            f"""CREATE POLICY tenant_isolation ON {t}
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant())""",
        ]
        if t in append_only_tables:
            s.append(f"GRANT SELECT, INSERT ON {t} TO {app_role}")
        else:
            s.append(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO {app_role}")
    s.append(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {app_role}")
    # append-only audit trail
    s += [
        """
        CREATE FUNCTION forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN RAISE EXCEPTION 'table % is append-only', TG_TABLE_NAME; END $$
        """,
    ]
    for t in append_only_tables:
        s.append(f"""CREATE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE ON {t}
                     FOR EACH ROW EXECUTE FUNCTION forbid_mutation()""")
    # approved profile versions are immutable (rules + hash)
    s += [
        """
        CREATE FUNCTION profile_version_guard() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN
          IF OLD.status <> 'draft' AND
             (NEW.rules_json IS DISTINCT FROM OLD.rules_json
              OR NEW.content_hash IS DISTINCT FROM OLD.content_hash
              OR NEW.version IS DISTINCT FROM OLD.version) THEN
            RAISE EXCEPTION 'profile version % is immutable once it leaves draft', OLD.id;
          END IF;
          RETURN NEW;
        END $$
        """,
        """CREATE TRIGGER profile_versions_immutable BEFORE UPDATE ON profile_versions
           FOR EACH ROW EXECUTE FUNCTION profile_version_guard()""",
    ]
    return s


def drop_statements(append_only_tables: list[str] | None = None) -> list[str]:
    """Reverse of ``rls_statements`` (used by downgrade)."""
    append_only_tables = list(
        APPEND_ONLY_TABLES if append_only_tables is None else append_only_tables)
    s = ["DROP TRIGGER IF EXISTS profile_versions_immutable ON profile_versions",
         "DROP FUNCTION IF EXISTS profile_version_guard()"]
    for t in append_only_tables:
        s.append(f"DROP TRIGGER IF EXISTS {t}_append_only ON {t}")
    s += ["DROP FUNCTION IF EXISTS forbid_mutation()",
          "DROP FUNCTION IF EXISTS resolve_tenant_by_slug(text)"]
    return s
