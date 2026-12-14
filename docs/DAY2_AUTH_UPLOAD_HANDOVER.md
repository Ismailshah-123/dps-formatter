# Authentication and Protected Upload Handover

## Brief Summary
This checkpoint adds the initial identity and protected intake implementation: Argon2id password authentication, opaque server-side sessions, mandatory TOTP MFA enrollment for organisation owners/admins, CSRF validation, tenant/centre API routes, and authenticated DOCX upload with ClamAV TCP scanning and AES-GCM encrypted local development storage.

## Detailed Summary
The API now exposes organization bootstrap, login, current-user details, MFA setup/verification, logout, organization details, centre list/create, and DOCX upload. Session tokens are random and only SHA-256 digests are stored in PostgreSQL. MFA secrets are encrypted using a key derived from `EXAM_SECRET_KEY`. Session and CSRF cookies are rotated after MFA enrollment. Every authenticated database operation sets the tenant context transaction-locally so RLS policies can enforce tenant boundaries.

## Implemented files
- `apps/api/app/auth/security.py`: Argon2id, token digest, TOTP, and encrypted MFA secret primitives.
- `apps/api/app/auth/dependencies.py`: server-side session lookup, role principal, MFA and CSRF dependencies.
- `apps/api/app/api/routes/auth.py`: bootstrap, login, MFA enrollment/verification, logout, `/me`.
- `apps/api/app/api/routes/tenancy.py`: organization details and centre list/create.
- `apps/api/app/api/routes/uploads.py`: ClamAV INSTREAM client, authenticated upload, package validation, encrypted local persistence, job record and metadata-only audit.
- `apps/api/migrations/versions/0002_auth_sessions.py`: auth session table, RLS policy, session-tenant resolver, encrypted MFA field.
- `tests/unit/test_auth_security.py`: password/TOTP/encryption/session digest/ClamAV protocol tests.

## Verified in this environment
- `pytest -q tests/unit`: 90 passed.
- `pytest -q tests/unit tests/security`: 95 passed.
- `python -m compileall -q apps packages tests`: passed.
- Application route-registration check: all seven required route paths were present.
- Full tenancy suite could not run because this environment does not have the `psycopg` driver and no configured PostgreSQL test service was available. PostgreSQL RLS and migration behavior are therefore **not verified**.
- Ruff is not installed in this environment; lint has not been run.

## Local validation steps
1. Copy `.env.example` to `.env`, replace all example passwords and set a unique random `EXAM_SECRET_KEY`.
2. Start the Compose services, including PostgreSQL and ClamAV.
3. From `apps/api`, run `alembic upgrade head` using the migration-owner connection in `EXAM_MIGRATION_DATABASE_URL`.
4. Start the API and create an organisation through `POST /api/v1/auth/bootstrap`.
5. Sign in through `POST /api/v1/auth/login`; read the CSRF token from the `exam_csrf` cookie.
6. Send `X-CSRF-Token` on state-changing cookie-authenticated calls. Owners/admins must call `/api/v1/auth/mfa/setup`, add the secret to an authenticator, and submit a six-digit code to `/api/v1/auth/mfa/verify`.
7. Use `/api/v1/jobs/upload` with a `.docx` multipart field. If ClamAV is down or returns an unknown result, the endpoint must reject the upload.
8. Run unit, security, and PostgreSQL tenancy tests; inspect the encrypted storage file and confirm no plaintext DOCX was persisted.

## Important limitations
- Public bootstrap and login require deployment-level rate limiting and abuse monitoring before public exposure.
- Email verification/invitations, password reset, MFA recovery codes, session management UI, and security alerting remain unimplemented.
- The local AES-GCM storage backend is for development only. Production needs private object storage, per-tenant envelope keys and KMS/Vault integration, key rotation, retention/deletion receipts and tested cleanup.
- Upload creates an `uploaded` job only; queue-driven processing and formatting/verification/download remain future milestones.
- PostgreSQL migrations, RLS, cookie behavior behind HTTPS, and real ClamAV integration need environment-backed integration testing.
- Do not claim production readiness or certification.
