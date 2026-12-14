# Day 29 — backend integration setup and verification

## What changed

- Replaced the PostgreSQL bootstrap SQL containing fixed example passwords with an init shell script that requires independent owner/app passwords from `.env`.
- Provisioned separate `exam` (application) and `exam_test` (isolated RLS test) databases, both owned by `exam_owner`.
- Added `.env.example` with explicit runtime and migration URLs. The API uses `exam_app`; only the migration service uses `exam_owner`.
- Added a one-shot `migrate` Compose service. API and worker wait for successful migrations; API/worker wait for healthy Redis.
- Exposed PostgreSQL on host port 5433 for local test tooling. The app containers continue to use the internal `postgres:5432` address.

## Windows PowerShell setup

Run from the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env`. Replace every `REPLACE_...` value with a different strong random secret. The same app password must appear in `POSTGRES_APP_PASSWORD`, `EXAM_DATABASE_URL`, and `EXAM_TEST_APP_URL`. The same owner password must appear in `POSTGRES_OWNER_PASSWORD`, `EXAM_MIGRATION_DATABASE_URL`, and `EXAM_TEST_OWNER_URL`. Do not use the sample strings and never commit `.env`.

Start the stack:

```powershell
docker compose config
docker compose up --build -d
docker compose ps
docker compose logs --tail=150 postgres migrate api redis worker-docx clamav
```

Expected migration gate: the `migrate` container exits with code 0. If PostgreSQL volumes already existed before this change, the init script will not rerun automatically. For a disposable local development environment only, reset the Compose database volume and recreate it:

```powershell
docker compose down -v
docker compose up --build -d
```

**Warning:** `down -v` permanently deletes the local Compose PostgreSQL, MinIO and private-paper volumes. Do not run it if they contain anything you need. The command is for a fresh disposable development setup only.

## Run real PostgreSQL security tests from the host

Use Python 3.12 and install the project development dependencies first. Ensure `.env` values are set, then in PowerShell:

```powershell
$env:EXAM_TEST_OWNER_URL = "postgresql+psycopg://exam_owner:<OWNER_PASSWORD>@localhost:5433/exam_test"
$env:EXAM_TEST_APP_URL = "postgresql+psycopg://exam_app:<APP_PASSWORD>@localhost:5433/exam_test"
python -m pytest tests/tenancy -m pg -q
```

Replace placeholders with URL-encoded passwords if they contain URL-reserved characters. These tests intentionally drop and recreate the `public` schema in `exam_test`; never point these variables at the application `exam` database or any database containing real papers.

## Initial service checks

```powershell
Invoke-RestMethod http://localhost:8000/health
# Then inspect the API OpenAPI document in development:
Invoke-WebRequest http://localhost:8000/api/v1/openapi.json
```

The `/health` response is a process health check, not proof that the entire upload-to-worker pipeline works. Continue with the synthetic DOCX acceptance flow in `docs/TEST_PLAN.md` and record each step's result.

## Important limitations

- This execution environment did not have Docker, a local PostgreSQL server, or the psycopg driver, so no live container, migration, RLS, Redis, ClamAV, or upload-to-download integration result is claimed here.
- Compose currently shares the encrypted local development storage volume between API and worker. MinIO is provisioned but is not yet the active storage adapter. Do not treat this as production KMS-backed object storage.
- The worker's outbox relay requires explicit tenant UUIDs in `EXAM_OUTBOX_TENANT_IDS`; an empty value disables periodic outbox reconciliation. The upload route's immediate Redis publish remains a fast path. A durable multi-tenant relay scheduler still needs design and verification.
- ClamAV startup can take time to download signatures. Uploads must fail closed while the scanner is unavailable.
- The Compose demo is for local controlled testing only; it does not establish production readiness or compliance certification.
