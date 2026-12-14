# Exam Centre Formatter AI — Day 24 continuation prompt

Start from this Day 23 checkpoint. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY23_HANDOVER.md`, `docs/API.md`, `docs/KNOWN_LIMITATIONS.md`, and inspect the actual route schemas before making changes.

## Priority
1. Add targeted route tests for retry error mapping and authorization (owner/admin + MFA + CSRF; deny other roles). Confirm errors are stable and content-free.
2. Decouple API retry orchestration from `apps/worker_docx`. Prefer a shared application service for profile validation and attempt-limit constants, avoiding circular imports and preserving transaction/RLS semantics.
3. Inspect and test state-machine transitions around retry, stale lease recovery, worker completion, and concurrent lease replacement. Do not pretend fake DB tests prove PostgreSQL locking.
4. Audit all job response/report fields for accidental document text leakage; use synthetic fixtures only.
5. Only after auth/CSRF/MFA contracts are understood, implement the smallest useful frontend flow end-to-end: login, MFA enrollment/verification for privileged users, upload, status polling, and authorized download. Do not put session tokens in localStorage and never trust browser-supplied tenant IDs.
6. Check whether test/deployment dependencies can be installed or infrastructure is available before attempting PostgreSQL/Redis/Docker tests. If not available, document exact gaps.
7. Regenerate offline Alembic SQL through head. Run `python -m compileall -q apps packages tests` and `pytest -q -m 'not pg'`.

## Non-negotiable safety contract
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- Only deterministic formatting and the independent verifier may modify DOCX.
- Only Calibri 12 for body/table scope is confirmed; do not invent other formatting rules.
- Use synthetic DOCX in tests/CI. Never include private reference papers in tests or AI prompts.
- Groq stays off by default and classification/rule-suggestion only; no confidential paper content to hosted inference without explicit centre authorization.
- Do not claim production readiness or 100% content preservation. Do not commit, push, or deploy without explicit user request.
