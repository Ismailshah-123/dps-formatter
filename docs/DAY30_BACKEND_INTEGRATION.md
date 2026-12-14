# Day 30 — Container build and local-stack hardening

## Changes in this checkpoint

- Replaced `pip install .` in the API image. This repository is an application monorepo with explicit `PYTHONPATH`; installing the repository as a flat setuptools package is unnecessary and can fail package discovery.
- Made API and worker runtime dependencies explicit. The worker now includes `pydantic-settings`, which is required by `apps.api.app.core.config.Settings` at import time.
- Created a shared `privatepapers` group (GID 10001) in both images. Both the API (UID 10001) and worker (UID 10002) use that group. The private-storage mount point is group-writable with setgid permissions (`2770`), avoiding a named-volume ownership failure when upload and worker processes run as different non-root users.
- Added API readiness healthcheck and made the web container wait for a healthy API.
- Added `scripts/verify_local_stack.ps1` to validate Compose, start the stack, wait for database readiness, run the real PostgreSQL tenant/RLS tests against the isolated `exam_test` database, and print diagnostic logs.

## Verification performed in this environment

- `python -m compileall -q apps packages tests`: passed.
- `pytest -q -p no:cacheprovider -m 'not pg'`: 195 passed, 19 deselected.
- Docker CLI is not installed in this execution environment. No image build, Compose startup, live PostgreSQL migration, Redis/worker run, ClamAV scan, or upload-to-download E2E result is claimed here.

## Run on Windows with Docker Desktop

1. Copy `.env.example` to `.env`; replace all `REPLACE_...` values with strong distinct secrets. Ensure the same owner password is used in `POSTGRES_OWNER_PASSWORD`, `EXAM_MIGRATION_DATABASE_URL`, and `EXAM_TEST_OWNER_URL`; similarly align the app password in `POSTGRES_APP_PASSWORD`, `EXAM_DATABASE_URL`, and `EXAM_TEST_APP_URL`.
2. Run PowerShell from the repository root: `./scripts/verify_local_stack.ps1`.
3. The PostgreSQL tests recreate the `public` schema in **exam_test only**. Do not point `EXAM_TEST_OWNER_URL` at the application `exam` database or any database containing real data.
4. If startup fails, capture `docker compose ps` and `docker compose logs --tail=200 postgres migrate api redis worker-docx clamav`.

## Still not proven / production blockers

- Live Docker image builds and service startup on the user's machine.
- Live Alembic migration success and RLS tests against PostgreSQL.
- Real Redis outbox relay, worker crash/restart recovery, ClamAV clean/infected/unavailable/timeout behavior.
- Synthetic DOCX HTTP upload → malware scan → queue → deterministic formatting → independent verification → authorized download.
- Production object storage/KMS, retention/deletion lifecycle, rate limiting, operational monitoring, backup/restore, and complete frontend review workbench.

The only confirmed formatting rule remains Calibri 12 for the approved body/table scope. AI remains OFF by default and must not write to DOCX. Use synthetic documents for all integration testing.
