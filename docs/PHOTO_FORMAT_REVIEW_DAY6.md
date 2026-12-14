# Day 6 — Photo Evidence and Human Approval Workflow

## Scope
The owner supplied five phone photographs showing examples of exam-paper layouts. They are stored under `reference_papers/phone_photos/` inside the private handover ZIP for local human review. The application does not OCR them, submit them to a model, or treat visual appearance as an approved rule.

## Human-visible layout observations (not rules)
Across the photos, a reviewer can see examples of:
- a school/exam heading near the top of the page;
- class/subject and candidate-information fields;
- questions with numbered or lettered parts and mark indicators;
- multiple-choice options;
- tables and diagram/figure-based questions;
- calculation/statistics questions and page-to-page continuation.

These are broad visual observations only. The images do not establish a single universal page size, margin, font, spacing, alignment, or question-numbering rule. The photos may represent different subjects or formats. No rule is inferred or activated by this inventory.

## Required approval record for each format
An authorized centre administrator must review a clean reference and approve each item separately:
1. Profile name and paper type.
2. Page size and orientation.
3. Margins.
4. Font family and size by scope and role.
5. Heading/title style.
6. Question and sub-question numbering presentation.
7. Mark placement.
8. Table/diagram handling and whether the engine should leave them untouched.
9. Paragraph spacing, line spacing, indents, and page-break behavior.
10. Header/footer content. Adding or rewriting content remains out of scope unless separately designed and explicitly authorized.

For each item record: `rule_id`, scope, proposed value, status (`tbd` or `confirmed`), approver identity, timestamp, and approval evidence reference. Until then the rule stays disabled. The only currently confirmed rule is Calibri 12 for body and table scope.

## Day 6 safety gates
- Never use the photos or real exam content in unit tests, CI, prompts, telemetry, logs, or public demos.
- Never send these photos, source DOCX files, answer keys, or full document XML to an AI provider.
- Use synthetic documents to test the deterministic formatter and verifier.
- If a page has uncertain structure, mark `needs_review`; do not guess.
- Preserve exact wording, order, punctuation, answer choices, equations, tables, and diagram relationships.
- An AI suggestion is not approval. Only the authorized profile workflow may approve and activate a rule.
