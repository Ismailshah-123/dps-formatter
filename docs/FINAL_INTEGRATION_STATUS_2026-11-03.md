# Exam Centre Formatter AI — Integration Status (2026-11-03)

## Honest status

This package combines the Day 30 backend checkpoint with the supplied Next.js frontend scaffold. It is an integration handover and testable development bundle, **not a production-ready release**.

## Evidence verified in this packaging environment

- Backend Python compilation: `python -m compileall -q apps packages tests` — passed.
- Backend non-PostgreSQL suite: `pytest -q -p no:cacheprovider -m 'not pg'` — **195 passed, 19 deselected**.
- Frontend source-contract suite: `npm test` — **13 passed**.
- Backend Day 30 ZIP integrity: passed before consolidation.
- Frontend integration-readiness ZIP integrity: passed before consolidation.

## Not verified

- Docker image builds or live Docker Compose startup.
- PostgreSQL migrations, RLS integration tests, Redis, MinIO, ClamAV, and worker runtime in a live stack.
- Frontend dependency installation, TypeScript typecheck, ESLint, Next.js production build, browser rendering, accessibility, or E2E.
- Actual browser-to-backend authentication and upload.
- Queue-driven DOCX formatting, independent verification, authorized download, deletion/retention, and full end-to-end workflow.

The current frontend upload panel explicitly does not transmit file bytes. Do not describe it as a connected upload workflow. Backend API documentation currently lists DOCX intake, profiles, batches, and job metadata, but does not establish a completed processing-to-verified-download route.

## Critical product invariants

1. Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate examination content.
2. AI is OFF by default and must never write to DOCX. Do not send confidential papers to hosted AI without explicit centre authorization.
3. Only centre-approved formatting rules may be applied. The only confirmed rule currently recorded is Calibri 12 pt for the approved body/table scope; all other rules remain TBD pending centre approval.
4. Formatting must be deterministic. Independent verification must fail closed; missing, failed, malformed, or inconclusive verification blocks download.
5. Use synthetic DOCX fixtures only. Do not put real exam papers, student names, candidate identifiers, or answers in tests, CI, logs, or prompts.
6. Do not claim production readiness, certification, or “100% unchanged.”

## Windows next steps

1. Extract this complete bundle to a normal working folder.
2. Read `.env.example`; create `.env` and replace every placeholder with distinct strong secrets. Never commit or send `.env`.
3. Confirm Docker Desktop is running.
4. From the repository root run `.scripts\verify_local_stack.ps1` (PowerShell command: `./scripts/verify_local_stack.ps1`).
5. Save the full output. Redact all passwords, tokens, private keys, and connection credentials before sharing logs.
6. Do not point `EXAM_TEST_OWNER_URL` or `EXAM_TEST_APP_URL` at the real `exam` database. The PG test fixture recreates the `public` schema in `exam_test`.
7. For the frontend, open `frontend/` in a separate terminal and run `npm install`, then `npm run check`. These checks require package installation and a working npm registry/cache.

## Release gates still open

- Live Compose + PostgreSQL/RLS verification.
- Frontend typecheck, lint, production build, browser/accessibility checks.
- Authenticated vertical slice: login → upload → job state → deterministic format → independent verifier → authorized download.
- Malware scanner outage/clean verdict tests and private storage permission tests.
- Tenant isolation and cross-centre denial tests against real PostgreSQL.
- Retention/deletion semantics and audit evidence.
- Security review, backup/restore, monitoring, production KMS/object storage, rate limiting, and school approval of the print master.

A gate may be marked complete only after the command or manual test has actually passed and its output/evidence is recorded.
