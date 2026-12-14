# Frontend handoff for Claude Code

## Start by inspecting the repository
Read README, package scripts, app routes, components, API schemas/OpenAPI, auth/session model, formatter engine and existing tests. Run lint/typecheck/build and record actual baseline results before edits. Do not overwrite working backend components or invent API routes.

## New screen
A private `/format-standard` route and sidebar item document the uploaded sample. The preview is explicitly illustrative, not an approved print template. Read:
- `REVERSE_ENGINEERED_DAWOOD_FORMAT.md`
- `FORMAT_RULE_MATRIX.md`

## Sample findings
- Scan shows centered emblem, Dawood Public School, exam title, subject/type, class/sections, candidate/exam fields and divider.
- Scan metadata indicates A4; both editable DOCX files encode Legal page size.
- Paper 2 Normal style is Arial; many runs are 12 pt. Product requirement says Calibri 12 pt.
- At least one DOCX header has likely wrong class/paper details. Do not reproduce source errors blindly.
- Scanned PDF is completed/marked and contains handwriting and capture artifacts. Do not reproduce these in blank output.
- Request clean official logo and blank printed master.

## Product invariant
Formatting may change only according to approved rules. Exam content must remain unchanged. Never use an LLM to rewrite, correct, summarize or regenerate exam questions.

## UI/UX
Keep professional enterprise styling: navy, restrained blue, white, ash, readable typography, responsive layouts, clear focus, keyboard support and reduced-motion behavior. The reference page must work on desktop/tablet/mobile. Do not present mock statistics as real production data.

## API integration
Inspect actual API contract before implementing. Candidate capabilities include authenticated upload, job status, validation report, authorized download, history, profile versions, deletion, audit and retention; these are capabilities, not assumed endpoint names. Use centralized typed API clients, consistent error handling, real backend states, and no fake progress.

## Security
- Protect private routes and every backend operation with server-side auth and authorization.
- Enforce user/tenant/centre isolation server-side.
- Do not store tokens in localStorage.
- Keep secrets server-only.
- Avoid logging paper contents, tokens, cookies, or unnecessary sensitive filenames.
- Do not render extracted paper text as unsafe HTML.
- Backend must validate file bytes/OOXML, size, encryption/macro policy, malware and zip-bomb risks.
- Secure downloads, retention, deletion, audit and rate limits.
- noindex is not access control.

## Content preservation
Use deterministic OOXML transformations. Keep source immutable. Preserve text, order, marks, tables, drawings, equations, numbering, headers/footers, relationships and other required structures unless explicitly approved. Record source/output hashes and formatter/profile versions. Inconclusive checks must never appear as verified success. Do not hardcode subject, class, session, duration or maximum marks.

## QA gates
Run actual lint, typecheck and build commands; add unit/component tests, API contract tests, E2E tests, responsive checks, accessibility tests, authorization tests, upload safety and download authorization tests. Verify job state after refresh, duplicate submission, network failures, expiry and inconclusive validation. Do not claim tests passed without running them.

## SEO/GEO/AEO
Keep private dashboard noindex. SEO and answer-engine optimization belong on a public marketing surface with truthful metadata, accessible semantic content, public-only sitemap/robots and structured data matching visible content. Never expose exam papers, staff, private job IDs or internal APIs.

## Final report
List files changed, implemented features, actual endpoints integrated, test commands and real results, known issues, backend dependencies, environment variables and exact run instructions. Label unverified requirements.
