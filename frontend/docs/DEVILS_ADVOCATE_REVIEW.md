# Devil's-Advocate Frontend Review

Review date: 2026-10-27
Scope: current frontend scaffold and user-requested Finance AI design direction.

## Executive verdict

**Not production-ready.** The interface is a more coherent prototype, but the application still has no authentication, no backend API integration, no real document processing, no durable settings, no authorized download flow, and no browser-based verification. The UI must not be deployed as a real exam-paper service or used with confidential papers.

## Changes in this review

- Added a native Node test suite for route presence, private noindex metadata, upload honesty, disabled unconnected controls, and visible content-integrity gates.
- Disabled history search/filter controls until they can query real authorized data; the previous interface could be mistaken for a live filter despite having no records.
- Disabled profile creation and settings toggles until server-backed persistence and authorization exist; removed a blocking `alert()` interaction.
- Added keyboard focus management for the mobile navigation drawer, including Escape handling, Tab wrapping, focus restoration, and body-scroll lock restoration.
- Improved upload-selection handling for rejected file types and duplicate-selection identity; this remains client-side convenience, not security validation.
- Added disabled-control and inline-dismiss styling.
- Updated README route and test documentation.

## Findings that remain release blockers

### P0 — Security / data handling
- No authentication/session implementation or protected route boundary exists. `noindex` is not access control.
- No server-side authorization or centre/tenant isolation exists.
- No upload endpoint, private storage, malware scanning, retention/deletion, audit enforcement, or authorized download exists.
- No CSRF/session-cookie design or end-to-end security testing has been verified.
- The app's headers are useful baseline headers, but a deployment-specific CSP, HSTS (HTTPS only), rate limiting, and security review remain to be designed and tested.

### P0 — Examination integrity
- No formatter engine or real verification report is connected.
- UI statements about a release gate are product requirements, not evidence that the backend enforces it.
- Need deterministic DOCX/OOXML transforms, immutable source hash, source/output semantic and structural comparisons, regression fixtures for images/tables/equations/numbering/headers, and fail-closed behavior.
- No document may be downloadable after a failed, partial, unsupported, or inconclusive verification.

### P1 — Build and maintainability
- Dependency installation timed out in this environment; `node_modules` and a package lock were not produced.
- `tsc --noEmit` was attempted but is blocked by absent `next`, `react`, `lucide-react`, and type packages; resulting JSX/type errors are not interpretable until dependencies are installed. ESLint and `next build` could not run because dependencies are absent. TypeScript transpilation checks syntax only and does not prove type correctness.
- Some legacy files use compressed one-line formatting; run a consistent formatter (Prettier or agreed equivalent) during the dependency-enabled cleanup.
- There is no installed component-testing library or Playwright setup. Native Node tests currently check source contracts only; they do not render React or simulate a browser.
- CSS contains legacy declarations followed by a reference-aligned override section. Consolidate tokens/rules after visual regression tests to avoid specificity surprises.

### P1 — Product / workflow
- The official school template is not yet approved. A4 scanned sample and Legal-size editable DOCX conflict; margins and headers also differ. The format-standard screen is a review aid, not an approved paper master.
- No actual job state machine, retry/cancel flow, pagination, upload limits, duplicate submission/idempotency behavior, expired-download handling, or API error mapping exists.
- No profile approval/version rollback API exists. Controls remain disabled rather than pretending to save.
- No real account, organization, or role is displayed. Demo identity is explicitly labeled and should be replaced by authenticated identity before pilot.
- No support/help route, incident path, privacy notice, retention policy approval, or school sign-off exists.

### P2 — Accessibility / UX validation
- The mobile drawer has focus management in source, but it has not been tested with real browser keyboard navigation or assistive technology.
- Need axe/automated checks, contrast measurement, screen-reader labels, zoom at 200%, reduced motion, forced colors, and keyboard-only end-to-end runs.
- Need screenshot review at 320, 360, 390, 768, 1024, 1280, and 1440 CSS pixels, plus horizontal overflow checks.
- Need clear loading, empty, error, partial, unauthorized, expired, and success states from real API responses.
- Notification icon is intentionally unavailable; consider replacing the disabled-looking icon with a non-interactive status label until implemented.

## Checks run for this revision

- `node scripts/source-audit.mjs`: passed.
- `npm test`: 8/8 source-contract tests passed.
- TypeScript compiler API syntax transpilation: 14/14 TS/TSX files transpiled with no syntax diagnostics.
- `npm install --ignore-scripts --no-audit --no-fund --prefer-offline`: timed out; no dependency installation.
- Full typecheck, lint, Next production build, browser tests, E2E, accessibility automation, security testing, and backend integration: **not run / not verified**.

## Acceptance criteria before a real pilot

1. Install dependencies reproducibly and commit a generated package lock.
2. Pass typecheck, lint, build, unit/component tests, E2E tests, and accessibility checks in CI.
3. Connect only to documented backend endpoints; add typed API client and error/state mapping.
4. Implement authentication, server-side authorization, centre isolation, secure upload/download, retention, deletion, audit, and security tests.
5. Pass DOCX content-preservation regression tests with representative school papers and sign-off from the exam-centre owner.
6. Run a synthetic-data pilot and get school approval before confidential exam papers are uploaded.
