# Known Limitations — Day 29 checkpoint

This repository is a development checkpoint, not a production-ready service. Features below may exist at code level but still require deployment-environment verification.

## Backend blockers

- **Queue/worker pipeline exists but is not end-to-end verified.** Upload creates a transactional outbox row, the Redis Streams consumer calls the DOCX processing adapter, and download is fail-closed. Real PostgreSQL/Redis/Docker execution, live worker-crash recovery, and complete upload-to-authorized-download tests remain unverified.
- **Production private object storage is not implemented.** Day 18 aligns API and worker on a shared named volume using the encrypted local development adapter, fixing the prior path mismatch for Compose demos. This is not a KMS-backed object store. Production still needs private object storage, per-tenant envelope encryption/KMS, safe key rotation, lifecycle controls, and authorization tests.
- **PostgreSQL integration is not verified in this environment.** The non-PostgreSQL suite reports 195 passed at the Day 29 checkpoint. PostgreSQL-marked tests were not run in this execution environment because Docker, a PostgreSQL server, and the `psycopg` driver are unavailable here. Alembic migrations have not been applied to a live database in this environment. Run migrations, RLS, audit-chain, and concurrency tests against PostgreSQL before release.
- **The download endpoint is intentionally fail-closed.** It only serves jobs with `status=complete`, `report_json.status=ready`, an output key, and a matching SHA-256 digest. No real worker currently produces that final state end to end.
- Public tenant bootstrap/login still need production edge rate limiting and abuse monitoring. Invitations, email verification, password reset, MFA recovery codes, and session-management UI are not complete.
- Retention/deletion lifecycle and deletion receipts are not complete. Production observability, backup/restore drills, incident runbooks, dependency/image scans, and external penetration testing remain.
- Docker Compose, ClamAV, Redis, MinIO, container isolation, and deployment settings have not been exercised in a real Docker environment in this execution environment. Day 29 adds a migration gate and configurable database bootstrap, but this is configuration hardening, not live integration evidence. The outbox relay is tenant-scoped and requires `EXAM_OUTBOX_TENANT_IDS`; stale job leases now fail closed and an explicit operator retry path exists, but live worker-crash recovery remains unverified.
- Frontend is a shell, not a complete authenticated review workbench.
- AI gateway remains optional and OFF by default; it is not permitted to modify DOCX bytes and is not wired into the worker. Live provider behavior and retention terms have not been verified.
- Billing and usage entitlements are not complete.

## Document safety and formatting rules

- The deterministic DOCX engine and independent verifier must own all document modifications. Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- Only **Calibri 12 for body and table scope** is confirmed. Visual details in supplied sample papers and phone photos remain observations only until explicitly approved by the examination centre.
- User-supplied sample papers and phone photos are private local reference material, excluded from tests/CI/provider prompts. The answer-key PDF is not included.
- Never claim “100% unchanged” or production readiness. Use “Automated content checks passed” only when the independent verifier reports ready, and still visually inspect output in Word before printing.


## Math and image layout
The engine verifies equation markup, image binaries, drawing structure, and relationships are preserved, but does not promise pixel-perfect equation or floating-picture layout. New centre-approved specifications are required before applying formatting to equations, images, headers/footers, text boxes, or RTL runs. Visual acceptance in Word is required for those scopes.
