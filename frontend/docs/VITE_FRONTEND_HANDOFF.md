# Vite frontend handoff — 2026-11-04

## Scope delivered
- Migrated the existing Next.js scaffold to React 18 + Vite + TypeScript + React Router.
- Added a responsive professional operations dashboard and compact left navigation.
- Added sign-in and first-organization bootstrap forms, cookie-session restoration, CSRF header handling, sign-out and mandatory privileged-user MFA enrollment.
- Connected organization and centre snapshots, profile list/create/approve/activate, DOCX upload, safe job-ID lookup, status refresh and verified output download.
- Added a paper-standard evidence page and read-only security/policy settings.
- Added responsive layouts, keyboard focus treatment, status semantics and reduced-motion support.

## Honest limitations
- The backend has no paginated job-list or aggregate dashboard route. The UI does not fabricate history or counts; it retrieves a job by the ID returned at upload.
- Settings are read-only where the backend has no mutation endpoint.
- Upload is wired to the current single-file endpoint and sends files sequentially. A multi-file selection is a convenience loop, not a server batch transaction.
- Frontend build/typecheck has not been run in this execution environment because npm dependency installation timed out. The package scripts are supplied; run `npm install`, `npm run typecheck`, and `npm run build` on a machine with registry access.
- Live browser/API integration still requires the user's Docker/PostgreSQL environment and CORS allow-list to include `http://localhost:5173`.

## Required backend configuration
Set `EXAM_ALLOWED_ORIGINS` to include `http://localhost:5173` in local development. Keep `EXAM_COOKIE_SECURE=false` only for localhost HTTP development; use HTTPS and secure cookies in deployed environments.

## Next acceptance steps
1. Install dependencies and run typecheck/build.
2. Start backend and frontend; confirm `/health/ready` shows API reachable.
3. Bootstrap a test tenant, sign in, complete MFA for the privileged owner.
4. Create a draft profile; approve and activate only after centre confirmation.
5. Upload a synthetic DOCX fixture; capture the returned job ID.
6. Look up the job; download only if backend status is complete and report is ready.
7. Confirm unauthorized/cross-tenant requests are denied by backend tests, not merely hidden in the UI.


## November 4 identity and security UX update
- Dawood Public School emblem retained as a scan-derived asset from the supplied examination sample. It is visibly low-resolution; request the official logo master before print/marketing use.
- Login surface refined with school identity, security assurances, focus states and mobile spacing.
- Expired/invalid authenticated API responses raise a session-expired event; the shell returns to sign-in.
- Sign-out is synchronized across tabs using BroadcastChannel, with no tokens or personal data sent through the channel.
- Navigation and route surfaces are role-aware for organization administrators and centre managers. Backend authorization remains authoritative.
- This does not certify 5–10 concurrent users. A real 10-user backend load and isolation test remains required.
