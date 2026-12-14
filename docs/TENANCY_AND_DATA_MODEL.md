# Tenancy and Data Model

## Brief Summary
Every business table carries `tenant_id` and is protected by PostgreSQL row-level security. The runtime database role is not the table owner, not a superuser and has no `BYPASSRLS`. With no tenant context set, queries return zero rows (fail closed).

## Detailed Summary
`tenant_session()` opens a transaction and sets `app.tenant_id` with `set_config(..., is_local=true)`, so the setting dies with the transaction and cannot leak through the connection pool. Policies use both `USING` and `WITH CHECK`, so reading, inserting, updating and moving rows across tenants are all blocked. Audit events are append-only and hash-chained. Approved profile versions are immutable.

## Tables
`tenants`, `centres`, `users`, `memberships` (role per user, optionally per centre), `profiles`, `profile_versions`, `batches`, `jobs`, `audit_events`. No column stores document text; `jobs.report_json` is content-free by contract. Coming: sessions, MFA, invites, block maps, subscriptions, usage, AI consent, retention, deletion receipts.

## Roles (database)
| Role | Purpose | Notes |
|---|---|---|
| `exam_owner` | Owns schema, runs migrations | Not used by the running app |
| `exam_app` | Runtime | NOSUPERUSER, NOBYPASSRLS, no DDL, no UPDATE/DELETE on `audit_events` |

## Sign-in design
Users sign in with an organisation slug first. `resolve_tenant_by_slug()` (SECURITY DEFINER, returns only the id of an active tenant) is the single pre-login cross-tenant lookup; then the session is tenant-scoped and the user is looked up inside it.

## Integrity guards (tested)
Append-only audit table (trigger, even against the owner) · hash chain with `verify_chain` · profile versions immutable after leaving draft · CHECK constraints (slug format, AI mode, retention range, lower-case emails, status enums).

## Honest limit
RLS protects against application-logic mistakes (missing WHERE, forged IDs, mixed-up tenants). A full SQL-injection could call `set_config`, so parameterised queries and code review remain mandatory.
