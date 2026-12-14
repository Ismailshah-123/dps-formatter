# Claude Code Continuation Prompt — Day 5 AI Layer

## Brief Summary
Continue from the Day 3/Day 4 checkpoint in this repository. Implement the Day 5 AI gateway as a strictly advisory, schema-gated subsystem. The AI must never edit, generate, rewrite, or return document content for insertion into a DOCX. Use synthetic fixtures only.

## Detailed Summary
The repository now includes the deterministic DOCX formatting/verification engine, auth/MFA/session foundations, tenant/centre routes, authenticated ClamAV-scanned upload, versioned profile draft/approval/activation endpoints, batch creation, content-free job status retrieval, and a pure job state machine. Unit/security tests last run at this checkpoint: `python -m pytest tests/unit tests/security -q` — 102 passed. PostgreSQL/RLS integration remains unverified. The private `reference_papers/user_supplied_samples/` folder contains the two user-supplied DOCX papers for local reference only; never read their content into tests, logs, prompts, demos, AI calls, or CI. The only confirmed formatting rule is Calibri 12 for body/table scope.

## Required start procedure
1. Read `docs/MASTER_PROMPT.md`, `docs/ENTERPRISE_DESIGN_ADDENDUM.md`, `docs/AI_ARCHITECTURE.md`, `docs/CONTENT_PRESERVATION.md`, `docs/SECURITY.md`, `docs/FORMATTING_PROFILE.md`, `docs/DAY3_DAY4_HANDOVER.md`, `docs/PROGRESS.md`, and this prompt.
2. Inspect the actual repository and `git status`; do not overwrite user changes.
3. Re-run unit/security tests and report exact outputs. Try the full suite; clearly record PostgreSQL/driver blockers instead of claiming RLS passed.
4. Verify the profile and batch routes against PostgreSQL and add integration tests before claiming those flows work end to end.

## Day 5 scope
- Add `apps/ai_gateway/` as the only module allowed to call model endpoints. The DOCX worker must have no model/network capability.
- Implement provider interface with heuristic fallback and configurable OpenAI-compatible endpoint; do not hard-code provider keys or model names.
- Structure classifier output must be exactly schema-validated `{block_id, role, confidence}` objects. Reject extra keys, unknown block IDs, invalid roles, out-of-range confidence, duplicate IDs, and missing required IDs according to tenant policy.
- Cross-check AI role suggestions against deterministic heuristics. Low confidence or disagreement must become `needs_review`/`unclassified`; never guess.
- Implement AI OFF by default, per-tenant consent gates for PRIVATE/MANAGED modes, cost/token budgets, circuit breaker, metadata-only call logs, optional redaction, and prompt-injection tests.
- AI inputs must be minimal block text only when tenant policy and consent allow it. Never send raw DOCX bytes, full package XML, images, or answer keys. Never cache across tenants.
- Implement draft-only profile copilot output using the typed rule schema. It must never auto-approve or auto-activate rules.
- Add synthetic gold/adversarial datasets and evaluation harness. Use a mock provider in CI; live-provider evaluation must be opt-in.
- AI OFF and AI outage must preserve deterministic processing parity. All document integrity checks remain 100% required and independent of model results.

## Day 5 acceptance criteria
- No AI dependency in `packages/docx_engine` or `apps/worker_docx`.
- Strict schema-gate tests reject malformed and prompt-injected model outputs.
- Tenant consent, OFF mode, budget limits, circuit breaker and redaction are tested.
- Canary text from synthetic fixtures never appears in logs, audit events, traces, AI metadata logs, or exceptions.
- All current tests still pass; actual commands/results recorded in `docs/PROGRESS.md`.
- Update README, architecture, API, file map, known limitations, decisions, test plan, and progress.
- Produce a new full-repository ZIP only after integrity check. Exclude `.env`, secrets, caches, virtual environments, `node_modules`, generated outputs, and do not upload the reference papers to AI providers or add them to tests/CI.

## Hard constraints
- Do not weaken content invariants, tenant isolation, auth, scanner fail-closed behavior, or profile approval gates to meet a schedule.
- No invented formatting rules. Do not use the reference papers to enable new rules without written centre approval.
- Do not claim SOC 2/ISO certification, production readiness, or “100% unchanged.” Use “Automated content checks passed” only when verifier checks passed.
- No commit, push, deployment, or remote-repository changes unless explicitly requested.

## Required handover
State files changed, implemented behavior, exact test commands and results, security considerations, limitations/blockers, and next checkpoint. Include the complete repository tree in the ZIP, not only changed files.
