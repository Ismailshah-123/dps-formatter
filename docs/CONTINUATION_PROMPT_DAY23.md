# Exam Centre Formatter AI — Day 23 continuation prompt

Start from this Day 22 checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY22_HANDOVER.md`, `docs/API.md`, and `docs/KNOWN_LIMITATIONS.md` before editing.

## Priority
1. Add integration-style tests for `process_job` using a synthetic DOCX, fake storage, and controlled database/session doubles where practical. Cover verified-ready output promotion, manual-review path (no output written), processing exception with successful cleanup, cleanup failure retaining the reserved key, and wrong-owner/expired lease behavior. Do not claim a real PostgreSQL integration test.
2. Improve retry error mapping for `PROFILE_HASH_MISMATCH` and `APPROVED_PROFILE_UNAVAILABLE` without exposing internals or document content. Consider moving retry orchestration out of `apps/worker_docx` into a shared service module to remove API-to-worker coupling, but preserve transaction semantics and test it.
3. Inspect the readiness ZIP (`Exam-Centre-Formatter-Frontend-Backend-Integration-Readiness.zip`) as advisory only. Actual FastAPI routes and schemas are authoritative. Build a frontend only after implementing login, readable CSRF cookie handling, MFA enrollment/verification for privileged users, upload, job status, and authorized download together. Use the existing cookie session model; never put session tokens in localStorage and never accept browser-supplied tenant IDs.
4. Do not add a lease heartbeat unless renewal is atomic, conditional on the current lease owner/status, and tested under concurrency. Otherwise keep the limitation documented.
5. Regenerate offline Alembic SQL through the current head. Run `python -m compileall -q apps packages tests` and `pytest -q -m 'not pg'`; use live PostgreSQL/Redis/Docker tests only if infrastructure is actually available.
6. Keep Groq off by default and classification/rule-suggestion only. No confidential paper content to hosted inference without explicit centre authorization.

## Non-negotiable safety contract
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- Only deterministic formatting and the independent verifier may modify DOCX.
- Only Calibri 12 for body/table scope is confirmed. Other rules remain unapproved until a centre approves them.
- Synthetic documents only in tests/CI; never include private reference papers in test fixtures or AI prompts.
- No production-readiness/certification claims without live evidence. Do not commit, push, or deploy without explicit user request.
