# File Map

## Brief Summary
This map identifies key modules and the main implementation gaps at the current development checkpoint.

## Detailed Summary
Paths are relative to repository root. The former `apps/web` Next.js shell has been replaced by `frontend/` (React + Vite).

| File | Role | Current caveat / likely failure cause |
|---|---|---|
| `packages/docx_engine/src/docx_engine/package.py` | DOCX ZIP validation and deterministic package writer | New hostile package shapes may need tests; validate in supported runtime |
| `packages/docx_engine/src/docx_engine/blocks.py` | Stable block IDs and text extraction | New OOXML constructs may require explicit support or manual-review status |
| `packages/docx_engine/src/docx_engine/profile.py` | Typed profile schema and approved-rule gates | Never activate unconfirmed rules |
| `packages/docx_engine/src/docx_engine/formatter.py` | Deterministic formatting-only edits | Any change must preserve invariant suite and XML schema order |
| `packages/docx_engine/src/docx_engine/verify.py` | Independent content/structure verification | Any mismatch must block output |
| `apps/api/app/main.py` | FastAPI app factory, middleware and route registration | Route-level DB integration tests remain pending |
| `apps/api/app/intake.py` | Safe DOCX intake validation and scanner contract | Real ClamAV adapter exists in uploads route; live scanner integration is not yet verified |
| `apps/api/app/db/models.py` | Tenant-aware SQLAlchemy data model | Every new tenant table must be included in RLS setup and tests |
| `apps/api/app/db/rls.py` | RLS policies and database protections | Must be tested against real PostgreSQL roles |
| `apps/worker_docx/runner.py` | One-shot worker runner | Queue orchestration and production sandbox wiring remain |
| `frontend/src/App.tsx` | React + Vite workspace shell and routes | Uses actual backend API routes; jobs list and unsupported settings remain read-only/manual lookup |
| `tests/unit/test_intake.py` | Synthetic intake-boundary tests | Does not replace scanner integration or security penetration tests |
| `tests/unit/test_engine_formatter.py` | Formatting, role-scope, and no-op regression tests | Run after every formatter/profile change |
| `docs/TEST_PLAN.md` | Local, PostgreSQL, security, and manual test procedures | DB/RLS gates require the configured PostgreSQL environment |
| `docs/MASTER_PROMPT.md` | Controlling enterprise requirements | Must take precedence over inferred features |
| `docs/CONTINUATION_PROMPT.md` | Resume instructions for next build checkpoint | Update after each checkpoint |
| `docs/SAMPLE_PAPER_OBSERVATIONS.md` | Metadata-only draft observations from supplied samples | Not an approved profile; do not enable rules from this alone |
| `docs/PROGRESS.md` | Verified status and next tasks | Update only with tests actually run |


## Identity and protected intake checkpoint additions
- `apps/api/app/auth/security.py` — Argon2id password hashes, opaque token digests, TOTP, and encrypted MFA secrets.
- `apps/api/app/auth/dependencies.py` — server-side session lookup, MFA enforcement, CSRF checks, and principal/role context.
- `apps/api/app/api/routes/auth.py` — organisation bootstrap, password login, MFA setup/verify, `/me`, and logout.
- `apps/api/app/api/routes/tenancy.py` — tenant details and centre list/create with server-side roles.
- `apps/api/app/api/routes/uploads.py` — ClamAV TCP INSTREAM scanning, fail-closed DOCX intake, AES-GCM local dev storage, job creation, and metadata-only audit.
- `apps/api/migrations/versions/0002_auth_sessions.py` — session table, tenant-scoped RLS policy, session resolver, and encrypted MFA-secret column.
- `tests/unit/test_auth_security.py` — Argon2id, RFC 6238 TOTP, secret encryption, token digest, and fake ClamAV protocol tests.
- `docs/API.md` and `docs/DAY2_AUTH_UPLOAD_HANDOVER.md` — endpoint contracts, local validation, test results, and blockers.


## Day 3 / Day 4 additions
- `apps/api/app/api/routes/profiles.py` — profile draft creation/listing and owner/admin approval/activation; DB integration tests pending.
- `apps/api/app/api/routes/batches_jobs.py` — tenant-scoped batch creation and content-free job metadata retrieval.
- `apps/api/app/jobs/state_machine.py` — legal job transitions and fail-closed validation.
- `apps/api/app/jobs/service.py` — tenant-scoped row lock, transition, and metadata-only audit adapter for trusted worker code.
- `tests/unit/test_job_state_machine.py` — state transition tests without DB dependency.
- `reference_papers/user_supplied_samples/` — owner-supplied private DOCX reference files; excluded from Git tracking, never fixtures/CI/AI input.
- `docs/DAY3_DAY4_HANDOVER.md` — implementation and limitations summary.
- `docs/CONTINUATION_PROMPT_DAY5.md` — next Claude Code task.

## Day 5/6 additions
- `apps/ai_gateway/`: advisory-only AI provider, strict role schema, policy/budget/breaker primitives, profile draft validator.
- `tests/unit/test_ai_gateway.py`: synthetic tests for AI gate/fallback.
- `reference_papers/phone_photos/`: private supplied layout photos; do not commit, test with, or send to a provider.
- `docs/PHOTO_FORMAT_REVIEW_DAY6.md`: observations and centre approval checklist.
- `docs/DAY5_DAY6_HANDOVER.md`: checkpoint handover.
- `docs/CONTINUATION_PROMPT_DAY7.md`: next coding prompt.

- `apps/api/app/db/ai_controls.py`: tenant-persisted AI consent and atomic monthly budget service primitives (Day 7).
- `apps/api/migrations/versions/0003_tenant_ai_controls.py`: consent/budget tables and RLS policies (Day 7).
- `docs/DAY7_HANDOVER.md`: Day 7 implementation and verification caveats.
- `docs/CONTINUATION_PROMPT_DAY8.md`: next development task.
