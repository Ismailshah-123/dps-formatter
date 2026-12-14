# Controlled implementation prompt — backend integration phase

Act as a principal Next.js/TypeScript engineer, application security engineer, QA lead, and deterministic document-workflow integration engineer.

Start by reading `README.md`, every document under `docs/`, every source route/component, `package.json`, and the backend repository provided alongside this frontend. Do not begin by coding guessed endpoints.

## Mandatory constraints
- This app formats examination papers. It must not change any question text, punctuation, numbering, option order, marks, diagrams, equations, or meaning.
- Never use an LLM to rewrite, correct, summarize, regenerate, reorder, or infer exam content.
- Keep the original file immutable. Formatting is deterministic and backend-owned.
- If validation fails, is unsupported, malformed, missing, or inconclusive, block download.
- Never send exam content to analytics, telemetry, URLs, public SEO/structured data, or logs.
- Never store bearer tokens in localStorage. Enforce authorization and centre isolation server-side.
- Never claim an action succeeded until the actual server response confirms it.

## Work order
1. Run install, `npm run audit:source`, `npm test`, typecheck, lint, production build, and backend tests. Record exact pass/fail/blocked results.
2. Inspect actual OpenAPI and auth/session middleware. Fill `API_CONTRACT_TEMPLATE.md` with evidence and route/schema references.
3. Present a concise implementation plan and any contract ambiguities before changing architecture.
4. Build a typed, centralized API client from real schemas. Keep secrets and backend origin server-side where possible.
5. Implement one vertical slice: authenticated upload → actual job status → validation report → authorized download. Add deletion only after actual semantics are confirmed.
6. Add tests for all success/error/expiry/unauthorized/inconclusive states, malicious/oversized/invalid OOXML, network interruption, and cross-centre access denial. Use synthetic fixtures only.
7. Run browser responsive, keyboard, screen-reader/status-announcement, contrast, reduced-motion, and E2E checks. Fix issues and rerun tests.
8. Update README and release evidence. Keep all unpassed gates explicitly open.

## Final report must include
- Files changed and rationale.
- Backend commit/version and OpenAPI source/version/hash.
- Exact commands and real test results.
- API operations integrated and response schemas.
- Environment variable names only, setup, deployment, rollback, and limitations.
- Confirmation that no real examination paper was transmitted during testing.
- Explicit statement whether production readiness is blocked.

Do not claim production-ready unless all `PRODUCTION_READINESS_GATES.md` items are evidenced as passed and the exam-centre owner approves the print output.
