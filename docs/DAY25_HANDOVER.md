# Day 25 handover — ASGI retry security boundary

## Implemented

- Added ASGI-level tests against the assembled FastAPI application for the failed-job retry route.
- Tests use the real `require_mfa` and `require_csrf` dependency functions. Only the lower-level `get_principal` identity source is overridden to supply synthetic principals; the successful test supplies a valid CSRF token whose SHA-256 matches the principal's stored hash.
- Covered successful owner/admin retry dispatch, missing session, admin without verified MFA, missing CSRF header, invalid CSRF token, and non-admin role rejection.
- Verified that rejected requests do not invoke the retry service.
- No real database, storage, or exam documents are used by these tests.

## Verification

- `python -m compileall -q apps packages tests`: run at checkpoint creation.
- `pytest -q -m 'not pg'`: run at checkpoint creation; exact result recorded in release summary.
- Offline Alembic SQL through migration 0008: attempted at checkpoint creation; result recorded in release summary.
- Live PostgreSQL/RLS, Redis, Docker, upload-to-download, and true concurrent retry tests remain unverified.

## Remaining risks

- `get_principal` requires a live PostgreSQL database and session-resolution function; tests here override that boundary and do not prove database-backed cookie session lookup.
- Job status/download tenant and ownership checks still require ASGI tests with a real isolated PostgreSQL test database or carefully controlled fake DB adapter.
- No frontend authentication or document workflow should be considered integrated.
- No production-readiness, certification, or absolute content-invariance claim is made.
