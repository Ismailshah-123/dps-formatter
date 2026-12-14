# Day 30 handover

Day 30 is a deployment-container hardening checkpoint, not a completed live integration run.

## What changed

- API image installs explicit runtime dependencies instead of `pip install .` from the monorepo root.
- Worker image explicitly installs `pydantic-settings` and the other shared runtime dependencies, preventing the worker's settings import from failing at startup.
- API and worker share a dedicated group for the named private-storage volume; both run non-root with group-writable setgid storage permissions.
- API has a readiness healthcheck; web waits for API health.
- Added `scripts/verify_local_stack.ps1` to start Compose and run real PostgreSQL RLS tests against the isolated `exam_test` database.

## Tests run here

- `python -m compileall -q apps packages tests`: passed.
- `pytest -q -p no:cacheprovider -m 'not pg'`: 195 passed, 19 deselected.
- `docker-compose.yml` parsed successfully with PyYAML.
- Ruff was unavailable in this environment.
- Docker CLI was unavailable; image builds and live service integration are unverified.

## Immediate next step

On the Windows machine with Docker Desktop, configure `.env` and run `./scripts/verify_local_stack.ps1` from the repository root. Capture service logs if it fails. Never point the test URLs at the live `exam` database: the PostgreSQL test fixture recreates the `public` schema in `exam_test`.

## Non-negotiable product safety

- AI stays OFF by default and never writes DOCX.
- Only approved rules may be applied; the only confirmed rule remains Calibri 12 for approved body/table scope.
- Use synthetic DOCX files for integration tests; do not send confidential papers to hosted AI services.
- No claim of production readiness, certification, or unchanged content until the independent verifier and release gates are evidenced.
