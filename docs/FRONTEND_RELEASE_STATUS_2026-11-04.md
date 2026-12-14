# Frontend release status — 2026-11-04

## Implemented in source
- React 18 + Vite + TypeScript + React Router application, responsive operations UI and shadcn/ui New York configuration.
- Login, first organization bootstrap, cookie-session restoration, CSRF header, sign-out and administrator TOTP enrollment.
- Organization/centre snapshot, profile list/create/approve/activate.
- DOCX upload against the actual `POST /api/v1/jobs/upload` endpoint.
- Job-ID lookup and status refresh using the existing `GET /api/v1/jobs/{job_id}` route.
- Download control only enabled when status is `complete`, report is `ready`, and output hash is present; backend independently checks the output hash.
- Paper-standard evidence view, read-only settings, responsive layout and privacy/noindex metadata.
- Compose and CI now point to the Vite frontend; old `apps/web` Next.js service removed.

## Checks actually run here
- `node scripts/source-audit.mjs`: passed.
- `node --test tests/*.test.mjs`: 8 passed.
- TypeScript transpile-only syntax check on `App.tsx`, `main.tsx`, and `api.ts`: passed.
- Python compilation: passed.
- Backend non-PostgreSQL suite: 195 passed, 19 deselected.
- Docker Compose YAML parse: passed.

## Not verified here
- `npm install` timed out and offline cache did not contain the required React/Vite packages. Therefore full `tsc --noEmit`, `vite build`, and browser rendering were not run.
- Docker CLI is unavailable in this execution environment; frontend image build and live Compose startup were not run.
- Live browser-to-API authentication, upload, job processing and download need local Docker/PostgreSQL/ClamAV verification.

## Known API limitations surfaced honestly
- No paginated jobs list or aggregate metrics endpoint. The UI uses job ID lookup and does not invent dashboard activity.
- No settings mutation endpoints, member management endpoints, or notification preferences. These are not presented as functional toggles.
- Multi-file selection is a sequence of individual uploads, not an atomic server batch.
- Public bootstrap requires deployment-level abuse protection/rate limiting before public exposure.

## Required local validation
1. `cd frontend; npm install; npm run check`.
2. Ensure `.env` includes `EXAM_ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:5173"]` for local development.
3. Run `docker compose up --build -d`; open `http://localhost:3000`.
4. Bootstrap a test tenant, sign in, enroll TOTP MFA, upload a synthetic DOCX, retrieve its job ID and verify the status/download gate.
5. Do not upload confidential papers until production KMS/object storage, retention/deletion, backups, monitoring, rate limiting and security review are complete.
