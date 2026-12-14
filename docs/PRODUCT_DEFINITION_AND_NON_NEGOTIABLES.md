# Product Definition — Exam Centre Formatter AI

**Product owner context:** Dawood Public School is the initial design partner. The product is intended to support a school/exam-centre workflow, not to generate or answer examinations.

## What we are building

A secure web application for authorised school/exam-centre staff to sign in, work within their assigned centre, upload Microsoft Word examination papers (`.docx`), track processing jobs, inspect an independent verification report, and download a processed document only when every safety and verification gate passes. Administrators need controlled staff/centre management and auditable actions. The application must be usable by a small school team (initial target: 5–10 concurrent staff users), with a clean, restrained, institutional blue-and-white interface.

## Core user journey

1. A staff member signs in securely.
2. The server resolves their organisation/centre membership and permissions.
3. The staff member uploads a supported DOCX; the original is stored immutably and associated with the correct tenant.
4. The service validates the file, scans it for malware, records the job, and queues processing reliably.
5. A worker processes the document using deterministic, versioned, centre-approved rules. AI is optional and advisory only; it must not write or alter the document.
6. An independent verifier checks the output against preservation and workflow invariants.
7. The user sees truthful job status and verification findings.
8. Download is enabled only when processing completed, verification passed, the user remains authorised, and the output hash/object identity matches the recorded result.
9. Administrative actions, approvals, downloads, failures and security-relevant events are auditable.

## Non-negotiable safety rules

- Never add, remove, rewrite, paraphrase, translate, answer, solve, autocorrect, regenerate or reorder examination content.
- Preserve uploaded originals. Never overwrite the source file.
- The formatter must be deterministic and must apply only an explicitly approved, versioned rule profile.
- The verifier must be independent from the formatter and must fail closed on mismatch or uncertainty.
- AI is OFF by default. It may classify blocks or suggest warnings/rules for human review only; it may never author document content or directly control transformations.
- Confidential exam content must not be sent to any hosted AI service unless the centre has explicitly authorised that data flow after reviewing the privacy implications.
- Use synthetic papers only in tests, CI, screenshots, logs, demos and public artifacts. Never include confidential reference papers in the source ZIP.
- The only currently confirmed formatting rule is Calibri 12 pt for the approved body/table scope. All other formatting decisions are pending. Do not infer rules from sample appearance.
- If a DOCX construct cannot be safely preserved or verified, stop and report it; do not produce a downloadable “ready” file.
- Do not claim “100% unchanged”, certification, or production readiness without defined and evidenced release gates.

## Formatting is intentionally a later phase

The owner will provide reference examination papers and exact instructions one at a time after the application workflow is complete. Until then, keep the formatter conservative and all unapproved rules inactive. Build a safe rule approval/versioning mechanism now, but do not invent school formatting policy.

## Product quality expectations

- Professional, minimal, responsive, accessible frontend; consistent typography, spacing, restrained colors, clear hierarchy, useful empty/loading/error states, and no fake metrics or dead buttons.
- Real API integration for every visible action; frontend visibility is never an authorization boundary.
- Strong authentication/session security, role-based access, tenant isolation, secure upload/download, malware scanning, rate limits, audit logs and secrets management.
- Reliable background processing, retry/idempotency, stale-job recovery, observability, backups and tested restore procedures.
- Maintainable code with clear file-level documentation, typed contracts, migrations, automated tests and reproducible deployment.
