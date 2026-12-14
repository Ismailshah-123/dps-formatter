# API Reference — Initial Identity and Intake Routes

## Brief Summary
This document lists the current API routes for tenant bootstrap, cookie-based authentication, mandatory TOTP MFA for privileged roles, centre management, and DOCX intake. OpenAPI is available only in non-production mode at `/api/v1/openapi.json`.

## Detailed Summary
State-changing cookie-authenticated calls require the `X-CSRF-Token` header with the value of the readable `exam_csrf` cookie. The session cookie (`exam_session`) is HttpOnly. In production, configure HTTPS and `EXAM_COOKIE_SECURE=true`. Never supply a tenant ID from the browser; the API derives tenant scope from the server-side session and applies transaction-local PostgreSQL RLS context.

| Method | Path | Authentication / permission | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/bootstrap` | Public; deployment-level rate limiting required | Create organisation, first centre, and owner |
| POST | `/api/v1/auth/login` | Public; rate limiting required | Password login; privileged users with MFA must submit a current TOTP code |
| GET | `/api/v1/auth/me` | Session | Return current identity and MFA setup status |
| POST | `/api/v1/auth/mfa/setup` | Session + CSRF; owner/admin only | Begin TOTP enrollment; returns the secret once in the response |
| POST | `/api/v1/auth/mfa/verify` | Session + CSRF; owner/admin only | Verify code, enable MFA, rotate session and CSRF tokens |
| POST | `/api/v1/auth/logout` | Session + CSRF | Revoke server-side session and clear cookies |
| GET | `/api/v1/organization` | Session + completed MFA for owner/admin | Return current tenant settings |
| GET | `/api/v1/centres` | Session + completed MFA for owner/admin | List centres in the user's authorized scope |
| POST | `/api/v1/centres` | Session + CSRF; owner/admin only | Create a centre |
| POST | `/api/v1/jobs/upload` | Session + CSRF; owner/admin/centre manager/formatter/teacher | Validate, scan, encrypt, and register a DOCX upload |

## Upload contract
Use `multipart/form-data` with a `file` field. The route enforces filename and byte-size limits, DOCX package validation, and a ClamAV clean verdict. Scanner outage or unknown response rejects the upload. The API persists ciphertext in the local development storage path and stores only metadata, SHA-256, and the object key in the job record. It returns `status=uploaded`; this does not mean formatting or automated content checks have completed.

## Current limitations
Public bootstrap/login rate limiting, invitations, email verification, password reset, MFA recovery codes, session-management UI, production object storage/KMS, retention/deletion receipts, and queue-driven processing are not yet implemented. The PostgreSQL migration and RLS behavior must be verified in an environment with PostgreSQL and the `psycopg` driver before relying on this API.


## Day 3 / Day 4 profile, batch, and job routes

| Method | Path | Authentication / permission | Purpose |
|---|---|---|---|
| POST | `/api/v1/profiles` | Session + CSRF; owner/admin/centre manager | Create a draft profile version after strict schema validation |
| GET | `/api/v1/profiles` | Session + completed MFA for owner/admin | List tenant-scoped profiles and versions |
| GET | `/api/v1/profiles/active` | Session (MFA for owner/admin); any role that can upload | ACTIVE versions for the upload form: `id`, `name`, `version`, `header` (true when it prints the standard header). No rule details. 403 for approver/auditor |
| POST | `/api/v1/profiles/{version_id}/approve` | Session + CSRF; owner/admin | Revalidate stored schema/hash and approve a draft |
| POST | `/api/v1/profiles/{version_id}/activate` | Session + CSRF; owner/admin | Activate an approved version and retire the previous active version |
| POST | `/api/v1/batches` | Session + CSRF; owner/admin/centre manager/formatter | Create a tenant-scoped batch, optionally tied to an authorized centre |
| GET | `/api/v1/jobs/{job_id}` | Session + completed MFA for owner/admin; formatter/teacher limited to own job | Return content-free job metadata and report |

Profile and batch/job endpoints have been implemented at code level, but route-level PostgreSQL integration tests are still required. The job state machine in `apps/api/app/jobs/state_machine.py` is intended for trusted worker transitions; there is no public endpoint allowing clients to set arbitrary job statuses.


## AI gateway (internal foundation; not an HTTP endpoint)
The Day 5/6 AI gateway currently exposes Python-level classification/profile-draft primitives only. It is not connected to public routes or the worker pipeline. Tenant consent and usage accounting are process-local/not yet persisted; do not enable a live provider for real exam content. The gateway only accepts minimal block text and opaque block IDs, never raw DOCX bytes or package XML.
