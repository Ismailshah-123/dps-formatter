# Production readiness gates

This document defines release gates; it is not evidence that the gates have passed.

## Gate 0 — Confirm the school standard

- [ ] Obtain the approved clean blank printed master and official logo asset.
- [ ] Confirm paper size, orientation, margins, header/footer, pagination, title hierarchy, question/option spacing, marks alignment, tables, diagrams, equations, answer lines, and page-break rules with the exam-centre owner.
- [ ] Resolve A4 scan vs Legal DOCX source discrepancy.
- [ ] Resolve conflicting class/paper metadata in source headers.
- [ ] Version and approve a formatting profile. Do not hardcode sample-specific values.

## Gate 1 — Define backend contract before frontend integration

- [ ] Inspect actual backend OpenAPI/schema and auth/session design.
- [ ] Document request/response types, error envelope, limits, status transitions, retry rules, idempotency, and pagination.
- [ ] Agree on upload, job status, validation report, authorized download, history, profile, deletion, and audit capabilities only where they actually exist.
- [ ] Define maximum file size, batch count, supported OOXML variants, retention duration, and permitted download window.
- [ ] Do not invent endpoint paths or pretend local-only UI actions succeeded.

## Gate 2 — Security and privacy

- [ ] Authentication and server-side authorization on every private page and API operation.
- [ ] Enforce tenant/centre isolation on the server; test cross-tenant access denial.
- [ ] Use private object storage and short-lived authorized download links or an authenticated download proxy.
- [ ] Validate actual bytes and OOXML package structure; enforce file, decompression, encryption, macro, malware, and zip-bomb policies.
- [ ] Apply rate limits, CSRF protection where applicable, safe cookie settings, security headers, and secret management.
- [ ] Do not store auth tokens in localStorage or log paper contents.
- [ ] Implement retention/deletion and verify backups and derived artifacts follow the policy.

## Gate 3 — Content-preservation engine

- [ ] Keep original upload immutable and retain a cryptographic source hash.
- [ ] Apply deterministic OOXML transformations only; never ask an LLM to rewrite or regenerate questions.
- [ ] Preserve text, order, punctuation, numbering, marks, tables, drawings, images, equations, relationships, headers/footers, and section structure unless an approved rule explicitly changes a presentation property.
- [ ] Compare source/output semantic content and document structure; fail closed on unsupported or ambiguous elements.
- [ ] Record engine version, profile version, source/output hashes, verification result, and reasons for any blocked output.
- [ ] Never label a document verified when checks are incomplete or inconclusive.

## Gate 4 — Frontend quality

- [ ] All loading, empty, success, partial, failed, expired, unauthorized, and retry states reflect real API responses.
- [ ] No fake stats, fake progress, demo identity, or nonfunctional controls remain in production.
- [ ] Responsive review at small mobile, tablet, laptop, and wide desktop widths.
- [ ] Keyboard-only navigation, visible focus, accessible labels, correct heading hierarchy, status announcements, contrast, and reduced-motion support.
- [ ] Protect private routes; set private pages to noindex without treating noindex as security.
- [ ] Public SEO/GEO/AEO content must be separate from confidential workspace routes.

## Gate 5 — Automated tests

- [ ] Unit tests for file selection, validation display, status mapping, error mapping, and API client behavior.
- [ ] Component tests for upload, remove, retry, empty state, job status, validation report, and download states.
- [ ] Contract tests against the actual backend schema.
- [ ] E2E tests for successful job, rejected file, oversized file, duplicate submission, interrupted network, session expiry, refresh during processing, failed validation, and authorized download.
- [ ] Security tests for unauthorized routes, cross-tenant IDs, expired download links, malicious OOXML, and rate limits.
- [ ] Regression fixtures covering tables, diagrams, equations, page breaks, numbering, headers/footers, and mixed formatting.
- [ ] No release until lint, typecheck, build, and required tests pass in CI.

## Gate 6 — Release and operations

- [ ] Configure environment variables using deployment secret storage; never commit secrets.
- [ ] Add privacy-safe monitoring, error tracking, health checks, backup/restore test, incident response, and rollback plan.
- [ ] Publish data handling, retention, acceptable-use, and support information approved by the school.
- [ ] Pilot with synthetic/sample papers and exam-centre sign-off before real confidential papers.
