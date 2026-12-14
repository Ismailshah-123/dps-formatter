# Claude Code Continuation Prompt — Day 7

Continue from `ExamFormatterAI-day5-day6.zip`. First read `docs/MASTER_PROMPT.md`, `docs/ENTERPRISE_DESIGN_ADDENDUM.md`, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/AI_ARCHITECTURE.md`, `docs/DAY5_DAY6_HANDOVER.md`, `docs/PHOTO_FORMAT_REVIEW_DAY6.md`, `docs/PROGRESS.md`, and this prompt. Inspect actual code and git status before editing.

## Current contract
- AI is optional and advisory. It can classify known blocks and draft profile suggestions only.
- It must never produce replacement document text, rewrite questions, or write to DOCX.
- Tenant AI mode defaults to OFF. PRIVATE/MANAGED calls require recorded consent, terms version, actor, and available budget.
- Strict schema violations, provider failure, low confidence, heuristic disagreement, or open circuit breaker must fail closed to heuristic suggestions and/or `needs_review`.
- Never send phone photos, real DOCX papers, answer keys, full XML, or confidential paper text to model providers.
- Only confirmed rule: Calibri 12 for body and table scope. Do not infer rules from the five photos.

## Day 7 priorities
1. Review the new gateway code for schema, security, exception, and budget correctness. Fix issues rather than weakening gates.
2. Add tenant-persisted consent and atomic usage budgets with PostgreSQL migrations, RLS-aware service methods, and audit metadata. Process-local helpers are only development primitives.
3. Add synthetic-only end-to-end tests for AI-off, provider outage, invalid model output, human profile approval, and content invariance.
4. Add authenticated API endpoints only if they can enforce owner/admin permissions, CSRF, tenant RLS, rate limits, and consent persistence.
5. Keep the DOCX worker isolated from model clients and network access.
6. Run unit/security tests, then PostgreSQL integration tests in a correctly configured Python 3.12/PostgreSQL environment. Record exact results and blockers.
7. Update docs and create a full repository ZIP only after testing and ZIP integrity verification.

Do not commit, push, deploy, claim production readiness/certification, or state "100% unchanged." Do not add user papers or photos to Git, CI, tests, logs, prompts, or AI provider calls. No new formatting rule is approved without written centre approval.
