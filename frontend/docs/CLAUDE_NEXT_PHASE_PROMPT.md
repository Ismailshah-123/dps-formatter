# Master continuation prompt — next implementation phase

You are continuing the Exam Centre Formatter repository. Work as a principal frontend engineer, application security engineer, QA lead, and document-workflow integration engineer. The current frontend is a review scaffold, not a production app. Read `README.md`, all files in `docs/`, `package.json`, every route/component, and the backend repository/API schema before changing code.

## Non-negotiable product invariant

The product formats examination papers; it must not alter exam content. Never use an LLM to rewrite, correct, summarize, regenerate, reorder, or infer exam questions. The original file must remain immutable. Use deterministic OOXML transformations in the backend. If content-preservation verification fails or is inconclusive, block the final download and explain the validation status without exposing the paper content.

## First: establish a truthful baseline

1. Inspect the actual repository and backend; do not infer that previous notes are complete.
2. Run dependency installation, lint, typecheck, build, and all existing tests. Capture exact outputs and distinguish blocked checks from failures.
3. Inspect actual OpenAPI/auth/formatter schemas. Fill `API_CONTRACT_TEMPLATE.md`; never invent endpoints.
4. Confirm the approved print master, official logo, paper size, margins, typography, pagination, and all formatting rules with the school. Current findings are observations only, not final standards. In particular, editable DOCX samples specify Legal while the scanned sample appears A4, and a source header appears inconsistent with its filename.

## Implement in safe increments

1. Create a typed API client based on the actual backend contract with centralized auth/session behavior, timeout/abort, error normalization, and request correlation.
2. Replace demo/local-only interactions with real API states. Until an endpoint exists, clearly label the capability as unavailable; never fake a successful upload, progress, validation, or download.
3. Implement real loading, empty, error, retry, expired-session, rejected-file, processing, validation-blocked, verified-ready, and download-expired states.
4. Protect private routes and operations using the actual authentication model and server-side authorization. No token in localStorage. Ensure tenant/centre isolation is enforced server-side.
5. Preserve privacy: do not send paper content to analytics, logs, client error telemetry, public metadata, SEO, or structured data. Do not render extracted text as unsafe HTML.
6. Remove all demo data, placeholder controls, and demo identity from production views; provide a safe development-only mock mode only if explicitly configured and impossible to confuse with production.
7. Add automated tests for pure logic, components, actual API contract, E2E user flows, accessibility, and authorization boundaries. Use synthetic fixtures only.
8. Verify responsive layouts, keyboard operation, visible focus, status announcements, contrast, and reduced motion.
9. Keep private workspace routes noindex; public SEO/GEO/AEO belongs on a separate public marketing surface and must not expose private data.

## Required release evidence

- Files changed and rationale.
- Exact commands run and actual pass/fail/blocked outcomes.
- Lint, typecheck, production build, unit/component tests, API contract tests, E2E tests, accessibility checks, and security test outcomes.
- Actual endpoints integrated and schema source/version.
- Environment variables (names only; never values/secrets), setup instructions, migration/deployment notes, rollback plan, and known limitations.
- Explicit confirmation that no real exam paper was transmitted during testing.
- Never claim production-ready unless all required gates in `PRODUCTION_READINESS_GATES.md` have evidence of passing and the exam-centre owner has approved the print output.

Do not rewrite unrelated files or change the existing backend architecture without evidence and a clear migration plan. Keep changes small, testable, and reversible.
