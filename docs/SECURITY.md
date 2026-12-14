# Security

## Brief Summary
Controls that exist today are listed with the tests that prove them; controls still to build are listed separately. No certification is claimed.

## Detailed Summary
Defence in depth: validate untrusted bytes before parsing, parse XML with entities and network disabled, process in a sandbox, isolate tenants in the database, keep content out of logs, fail closed, and make audit tamper-evident. The v0 `SECURITY.md` (docs/baseline_v0) remains the checklist; every item is carried forward.

## Built and tested
| Control | Test evidence |
|---|---|
| ZIP/DOCX validation: size, entry count, ratio bomb, traversal, duplicates, encryption, OLE, macro, ActiveX, template, content type | `tests/unit/test_engine_package.py` (23) |
| XXE / entity expansion blocked (DOCTYPE/ENTITY rejected, no network) | same file |
| Tenant isolation incl. forged inserts, row moves, no-context, role privileges | `tests/tenancy/test_rls.py` (13, real Postgres) |
| Append-only audit + hash chain + concurrency-safe chaining | same file |
| Sandbox runner rejects hostile input, no output on rejection | `tests/security/test_worker_runner.py` (5) |
| Safe error envelope, request-ID sanitising, security headers, body limit, prod config guard | `tests/unit/test_api_basics.py` (8) |
| Content never in reports or `repr`; log redaction | verify + api tests |
| Fail closed: failed verification returns no output | `test_failed_verification_returns_no_output` |

## Identity and upload checkpoint status
- Implemented in code: Argon2id password hashes, opaque server-side sessions (token digests only in DB), TOTP enrollment/verification for organisation owners/admins, encrypted MFA secrets, session rotation after MFA enrollment, CSRF checks, role-aware tenant/centre routes, authenticated DOCX upload, ClamAV TCP INSTREAM adapter, and AES-GCM local development storage.
- Unit/security tests executed in this environment: `pytest -q tests/unit tests/security` — **95 passed**. This includes security primitive tests and a local fake-server ClamAV protocol test.
- `python -m compileall -q apps packages tests` passed and API route-registration checks passed.
- PostgreSQL RLS/migration integration tests were not run: this runtime lacks `psycopg` and a configured PostgreSQL service. Existing RLS tests are not evidence of a pass in this checkpoint.

## Not built / not verified yet
Public bootstrap and login rate limiting, invitation/email verification, password reset, MFA recovery codes, session-management UI, production private object storage with per-tenant KMS envelope keys, retention/deletion receipts, queue integration, full live ClamAV integration, AI gateway gates, SSO, dependency/image scanning in CI (CI file written, not run here), and external penetration testing. The local encrypted storage adapter is development-only. Do not expose the public bootstrap route until rate limiting and abuse monitoring are in place.

## AI-specific threats (designed, Day 5)
Prompt injection through paper text · output schema abuse · data exfiltration via model endpoints · denial-of-wallet · provider retention mismatch · consent drift. Controls: schema-only output, discard on violation, tenant-level mode and consent, budgets, metadata-only AI logs.
