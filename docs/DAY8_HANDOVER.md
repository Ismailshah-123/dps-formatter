# Day 8 handover — PostgreSQL AI controls

## Implemented
- Added migration `0004_consent_ordering`, assigning each append-only AI consent event a monotonic database sequence (`event_no`). Latest consent now orders by that sequence rather than timestamp/UUID, avoiding ambiguous ordering when multiple decisions share a timestamp. Granted the runtime role explicit usage on the newly created sequence; the earlier broad sequence grant does not automatically cover future sequences.
- Added PostgreSQL integration tests for grant/revoke fail-closed behavior, deterministic consent ordering, budget exhaustion, changed configured limits, tenant isolation, concurrent reservations, and append-only consent enforcement.
- Made the PostgreSQL test fixture report missing driver/server setup as a skip rather than a fixture error. A skipped database test is **not** a passing database verification.

## Verification in this environment
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 125 passed.
- `python -m pytest tests/tenancy -q`: 19 skipped at fixture setup because this runtime does not have the `psycopg` driver; PostgreSQL migration/RLS/concurrency behavior remains unverified here.
- `alembic upgrade head --sql`: generated PostgreSQL migration SQL successfully, including revision 0004. This is an offline SQL-generation check only, not proof the migration executes successfully against PostgreSQL.
- Docker/PostgreSQL service could not be started from this environment. Run `scripts/pg_test_up.sh`, install project dependencies, and rerun `python -m pytest tests/tenancy -q` on a machine with Docker Desktop or a reachable test PostgreSQL instance.

## Security notes
- No AI provider calls or HTTP AI settings endpoints were added. The consent and budget operations remain service primitives until authentication, MFA, CSRF, tenant RLS, and rate limiting can be verified together.
- AI remains off by default. Consent and usage audit metadata must remain free of document text, filenames, question content, answer keys, and OOXML.
- Formatting policy is unchanged: Calibri 12 for body/table scope is the only confirmed rule. All other observed layout details require explicit centre approval.
