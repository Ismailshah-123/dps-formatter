# Architecture

## 1. Design principles
- Deterministic formatting, not content generation.
- Fail closed if the document contains unsupported features or validation finds a mismatch.
- Separate upload validation, document inspection, formatting, verification, storage, and API concerns.
- Keep the app small for a one-week MVP; do not introduce microservices without a demonstrated need.
- No external LLM calls in the core pipeline.

## 2. Proposed stack
- Frontend: React + TypeScript + Vite (or Next.js only if the implementer has a clear deployment reason; do not build two frontends).
- API: Python 3.12+ and FastAPI.
- DOCX processing: `python-docx`, supplemented with direct OOXML inspection only where necessary.
- Persistence: PostgreSQL for users, job metadata, audit events, and formatting-profile versions. SQLite may be used for local tests only.
- File storage: private local volume for single-server MVP, behind a storage abstraction. Never serve files from a public static directory.
- Authentication: secure server-managed session in HttpOnly, Secure, SameSite cookie; Argon2id password hashing; CSRF protection for cookie-authenticated state-changing requests. Alternatively use a well-maintained identity provider only after explicit configuration.
- Deployment: Docker Compose for controlled single-host deployment; TLS termination at a trusted reverse proxy.
- Testing: pytest, HTTPX/TestClient, frontend unit tests, Playwright end-to-end tests where feasible.
- Optional malware scanner: ClamAV or managed scanning service. If scanning is unavailable, fail closed for production uploads rather than silently skipping it.

## 3. Request/data flow
1. Browser sends authenticated multipart upload.
2. API validates session, CSRF token, size, extension, MIME hint, ZIP signature, archive paths, entry count, decompressed size, and required DOCX package parts.
3. File is stored under a generated random job identifier in a non-public isolated directory with restrictive permissions.
4. Malware scan runs under time/resource limits.
5. DOCX inspection detects supported/unsupported constructs and records a structural inventory.
6. Versioned formatting profile applies deterministic rules to a working copy.
7. Verification compares normalized text, paragraph/table order, selected OOXML parts and structural inventory. Formatting-related XML differences are expected; content-related differences are not.
8. If validation passes, store result and report; otherwise mark failed/needs manual handling and do not label output ready.
9. Authorized user downloads the output through an authenticated endpoint.
10. Cleanup deletes temporary source/output according to retention policy and records deletion metadata.

## 4. Data model
- User: id, username/email, password_hash, role, active, created_at, last_login_at.
- FormattingProfile: id, name, version, rules_json, active, created_by, created_at.
- Job: id (unguessable UUID/ULID), owner_user_id, status, source_name_sanitized, source_path_internal, output_path_internal, profile_version, content_check_status, warnings_json, created_at, expires_at, completed_at.
- AuditEvent: id, actor_user_id, job_id nullable, event_type, timestamp, outcome, safe_metadata_json, request_id.
Do not store document text, question text, passwords, session tokens, or file contents in database logs.

## 5. API contract
- `POST /api/auth/login` — authenticate; rate-limited.
- `POST /api/auth/logout` — revoke session.
- `GET /api/auth/me` — current user and role.
- `POST /api/jobs` — upload and create formatting job.
- `GET /api/jobs/{job_id}` — job status/report, owner/admin only.
- `GET /api/jobs/{job_id}/download` — validated `.docx`, owner/admin only, attachment disposition.
- `DELETE /api/jobs/{job_id}` — request deletion, owner/admin only.
- `GET /api/health/live` — process liveness; no secrets.
- `GET /api/health/ready` — dependency readiness without exposing internals.

## 6. Formatting profile
The profile is versioned and explicit. Initial confirmed rule: set eligible text to Calibri 12 pt. Do not invent margins, headings, line spacing, title styling, page numbering, or marks alignment before the user supplies the official process. Profile options must define scope (body, tables, headers, footers, footnotes if supported), exceptions, and handling of styles/direct formatting.

## 7. Frontend pages
- Login: username/email + password, generic failure message, rate-limit feedback.
- Upload: drag/drop or file picker, explicit `.docx` only, privacy notice, selected profile.
- Processing: job state and safe progress information; no paper content in browser logs.
- Result: content-preservation status, formatting rules applied, warnings, download button only if validation policy allows it.
- Admin: minimal user management and profile configuration, protected by role. Avoid exposing source/output documents to admins without an operational need.

## 8. Reliability
- Enforce worker timeout, max memory/CPU where possible, and bounded document sizes.
- Atomic writes: write to temporary path, validate, then rename to final result.
- Use per-job directories and cleanup in `finally` blocks.
- Idempotent job state transitions; duplicate requests must not overwrite other jobs.
- Back up database metadata only as needed. Exam files should not enter backups by default unless the school explicitly requires it and the retention policy is approved.
