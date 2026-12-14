# Exam Paper Formatter — Product Design Pack

**Purpose:** Design and build a secure internal tool that takes a teacher's `.docx` exam paper, applies the examination centre's approved formatting rules, and returns a formatted `.docx` ready for staff review/printing.

**Non-negotiable rule:** Formatting only. Do not rewrite, correct, paraphrase, translate, reorder, add, remove, solve, or otherwise change the paper's content. Preserve text, symbols, question order, marks, tables, images, equations, and other embedded content. The first MVP must use deterministic document-processing rules, not an LLM to regenerate paper content.

**Initial known rule:** Calibri, 12 pt. All other formatting rules are pending the user's on-site workflow notes and real sample documents.

## Status
This package is the design/specification baseline, not a completed or production-certified application. The school-specific rules must be confirmed from authorized samples before implementation is considered complete.

## Read in this order
1. `PRODUCT_SPEC.md`
2. `STRUCTURE.md`
3. `ARCHITECTURE.md`
4. `SECURITY.md`
5. `CONTENT_PRESERVATION.md`
6. `TASKS.md`
7. `CLAUDE_IMPLEMENTATION_PROMPT.md`

## Intended one-week delivery
A focused MVP: authenticated staff login, upload `.docx`, deterministic formatting profile, before/after validation, download formatted `.docx`, audit events, safe file lifecycle, and tests. Do not promise production readiness until acceptance tests pass in the actual deployment environment.

## Privacy / authorization
Use only papers and templates that the school has authorized for this project. Do not place real student data or confidential exam material in public repositories, third-party AI services, or test fixtures. Use synthetic sample papers during development.
