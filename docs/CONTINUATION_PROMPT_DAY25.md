# Exam Centre Formatter AI — Day 25 continuation

Start from Day 24. Read `docs/MASTER_PROMPT.md`, `docs/CONTENT_PRESERVATION.md`, `docs/DAY24_HANDOVER.md`, `docs/API.md`, and `docs/KNOWN_LIMITATIONS.md` before editing.

## Priority
1. Build ASGI-level tests for retry authorization and dependencies: authenticated owner/admin with MFA and valid CSRF succeeds; missing session, unverified admin MFA, missing/invalid CSRF, and non-admin role fail with stable content-free errors. Test that dependencies are actually invoked, not merely direct handler calls.
2. Add ASGI tests for job status and download tenant/ownership checks and output hash validation. Use synthetic data and fake storage; never use private reference papers.
3. Review all API job response fields and report payloads for text leakage; preserve verifier metadata-only reporting.
4. Inspect state-machine and retry concurrency behavior. Add PostgreSQL tests only if a real isolated test database and psycopg are available; fake locks are not proof of database concurrency correctness.
5. Inspect actual login, MFA, CSRF, upload, and download API schemas before any frontend integration. Do not invent routes or store session tokens in localStorage.
6. Check dependencies/infrastructure, regenerate offline Alembic SQL through head, run `python -m compileall -q apps packages tests` and `pytest -q -m 'not pg'`.

## Non-negotiables
- Never rewrite, reorder, add, remove, answer, paraphrase, or regenerate exam content.
- AI never writes to DOCX; deterministic formatter and independent verifier only.
- Only Calibri 12 for body/table scope is confirmed. Do not invent other formatting rules.
- Synthetic documents only in tests/CI. Private reference papers stay local and out of AI prompts.
- Groq remains off by default; never send confidential paper content to hosted inference without explicit centre authorization.
- Do not claim production readiness, certification, or 100% unchanged. Do not commit, push, or deploy without explicit user request.
