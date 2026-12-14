# Exam Centre Formatter AI — Integrated Development Bundle

This folder contains:

- Backend: the Day 30 hardening checkpoint at the repository root.
- Frontend: the supplied Next.js workspace in `frontend/`.
- Integration status and release gates: `docs/FINAL_INTEGRATION_STATUS_2026-11-03.md`.

This is a development/integration bundle, not a production release. The frontend is currently a scaffold and its upload action is intentionally disabled; it does not transmit selected file bytes. Read the status document before attempting deployment.

## Backend

Follow `README.md`, configure `.env` from `.env.example`, and run `./scripts/verify_local_stack.ps1` in PowerShell on Windows with Docker Desktop running.

## Frontend

In a separate terminal:

```powershell
cd frontend
npm install
npm run check
```

The frontend checks require installed dependencies. The frontend does not yet have an authenticated connection to a complete formatting/verification/download workflow.

## Safety

AI stays off by default and never writes exam content. Only approved rules may be applied; currently Calibri 12 pt is the only confirmed rule. Use synthetic documents for tests.
