# Product Specification

## 1. Product
Working name: **Exam Centre Formatter**.

A private web application for authorized examination-centre staff. Staff upload a teacher-provided Word document, choose the approved school/paper profile if multiple profiles exist, run formatting, inspect a validation report, and download the formatted Word document for printing and distribution.

## 2. Problem
Exam-centre staff spend time manually formatting teacher-submitted papers. Manual editing is repetitive and risks accidentally changing paper content.

## 3. Primary user and workflow
Primary user: authorized examination-centre staff.

1. Sign in.
2. Upload a `.docx` file.
3. The system checks file type, size, document structure, and malware-scanning status.
4. Staff select a formatting profile (MVP may have one profile).
5. The formatter applies approved style rules deterministically.
6. The system compares source and output content using structural/text fingerprints.
7. Staff see a validation report. Any detected content difference or unsupported feature blocks the file from being marked as ready.
8. Staff download the formatted `.docx`.
9. Staff print/photocopy and deliver it through the centre's existing process.
10. Source and output files are deleted according to the configured retention policy.

No approval workflow is required in the initial version. The app does not replace the centre's responsibility to visually inspect the output before printing.

## 4. Functional requirements
- FR-01: Authenticate users; no anonymous uploads.
- FR-02: Support `.docx` only in MVP. Reject `.doc`, `.pdf`, `.docm`, `.rtf`, archives, and renamed non-DOCX files.
- FR-03: Enforce configurable upload-size and processing-time limits.
- FR-04: Apply Calibri 12 pt to eligible text runs/styles as configured.
- FR-05: Apply only explicitly approved formatting rules. Unknown rules must not be guessed.
- FR-06: Preserve all content and ordering. Do not use generative AI to rewrite or regenerate the paper.
- FR-07: Preserve paragraphs, tables, images, equations, headers/footers, page breaks, hyperlinks, fields, and section settings where supported. If a feature cannot be safely preserved, stop and report it instead of silently dropping it.
- FR-08: Validate source/output content and structure; block download as “ready” when checks fail.
- FR-09: Provide a clear result report: completed rules, skipped/unsupported elements, warnings, content-preservation check, and output filename.
- FR-10: Return a `.docx` file, not PDF, as the canonical output.
- FR-11: Provide job states: uploaded, scanning, processing, validating, complete, failed, expired.
- FR-12: Record security-relevant audit events without storing paper text in logs.
- FR-13: Delete temporary files on success/failure/expiry and support configurable retention.
- FR-14: Handle concurrent jobs safely with per-job isolated directories and generated filenames.
- FR-15: Include a health endpoint and operational logs that exclude document content and credentials.

## 5. Non-functional requirements
- Security-first defaults; least privilege.
- Responsive, accessible interface suitable for non-technical staff.
- Deterministic processing and repeatable output for the same input/profile/version.
- Clear errors and recovery instructions.
- Automated tests and documented deployment/backup/restore procedures.
- No external AI API is required for the formatting MVP.
- Target: ordinary paper completes within 30 seconds for typical documents, subject to sample testing and environment.

## 6. Out of scope for MVP
- Generating or improving questions.
- Grammar/spelling correction, translation, answer generation, or marks changes.
- PDF/OCR input.
- Question bank, exam scheduling, invigilator allocation, student records.
- Email/WhatsApp delivery.
- Automatic printing or photocopier integration.
- Multi-school billing/SaaS tenancy.
- Approval/sign-off workflow.
- Using an LLM to interpret or rewrite paper content.

## 7. Acceptance criteria
- A valid authorized `.docx` can be uploaded and formatted.
- Output is a valid `.docx` that opens in Microsoft Word and LibreOffice.
- Eligible text is Calibri 12 pt according to the approved profile.
- No intentional content transformation occurs.
- Content/structure verification passes on the supported fixture suite.
- Unsupported or changed content is surfaced and does not receive a “ready” status.
- Invalid/malicious files are rejected.
- Unauthenticated users cannot upload or download files.
- Users cannot access another user's/job's files by changing IDs.
- Sensitive document content is absent from logs.
- Retention/deletion behavior is tested.
- Unit, integration, security, and end-to-end tests pass.
