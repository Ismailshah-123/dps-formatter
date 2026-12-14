# Frontend Security and Concurrent-Use Status — 2026-11-04

## Implemented in this checkpoint
- Dawood Public School emblem retained from the supplied scanned examination paper. The crop is low-resolution and should be replaced with the official transparent logo master when available.
- React/Vite application with responsive workspace layout and the existing sign-in/bootstrap/MFA flow.
- Browser requests use `credentials: include`; state-changing requests send the CSRF cookie value in `X-CSRF-Token`.
- Backend sessions are opaque server-side tokens; passwords are Argon2id-hashed; MFA secrets are encrypted; privileged organization roles are required to complete TOTP enrollment.
- Frontend reacts to invalid/expired authenticated API responses and returns the user to sign-in. Sign-out is synchronized across tabs with `BroadcastChannel`; no credentials or session tokens are broadcast.
- Role-aware navigation and restricted-page UX are implemented. The backend remains the authority for authorization.
- Existing API route code contains tenant-scoped access and RLS session context; organization/centre and profile mutation routes have role checks.

## Not yet certified / release blockers
- npm install timed out in this environment. The React/Vite production build and full TypeScript typecheck were therefore not verified here.
- No live browser QA or Docker/Compose deployment was run in this environment.
- PostgreSQL-backed RLS tests (19 marked tests) were not run.
- No measured 5–10 concurrent-user test has been executed.
- There is no user invitation/account-management screen/API workflow in this checkpoint. Staff accounts must not be assumed provisionable through the UI.
- Public organization bootstrap and login abuse/rate limiting require deployment/backend hardening before public exposure.
- Production storage/KMS, retention deletion, backup/restore, monitoring, queue recovery under fault and security review remain release gates.

## Required 10-user test
See [`10_USER_RELEASE_GATE.md`](10_USER_RELEASE_GATE.md). Use separate test accounts, at least two test tenants, and synthetic DOCX files only. Verify concurrent sign-in, upload, polling, processing, session expiry, role boundaries and cross-tenant isolation. Record p50/p95 latency, errors, queue wait, worker throughput and DB pool saturation.

## Security language
This checkpoint improves the authentication experience and preserves existing backend controls. It is not a certification, penetration test, production-readiness approval, or guarantee of zero bugs.
