# Test Plan

## Unit tests
- Formatting profile schema validation and versioning.
- Calibri 12 applied to approved scopes only.
- Text extraction and order preservation.
- Structural inventory for paragraphs, tables, sections, drawings, hyperlinks, fields, equations where detectable.
- Unsupported feature detection.
- Upload extension/signature/package validation.
- Filename sanitization and generated storage paths.
- Retention cleanup and failure cleanup.
- Job state transition validation.

## Integration tests
- Authenticated upload -> inspect -> format -> verify -> download.
- Invalid upload rejected before parsing.
- Failed validation blocks ready download.
- Source file remains unchanged.
- Per-user job ownership enforced.
- Concurrent jobs use isolated storage.
- Database outage and storage failure produce safe errors and cleanup.
- Retention deletes expired files.

## Security tests
- Anonymous access.
- IDOR/cross-user access.
- CSRF, rate limiting, session cookie flags.
- Malformed ZIP, path traversal, zip bomb limits, oversized files.
- XSS-safe filenames and errors.
- Secret/log redaction.
- No public file access.
- No production debug trace.

## DOCX fixtures (synthetic or authorized and sanitized)
- Plain paragraphs.
- Tables with text.
- Images and captions.
- Headers and footers.
- Page and section breaks.
- Hyperlinks and fields.
- Equations/OMML if supported.
- Urdu/Arabic and other relevant Unicode scripts.
- Mixed direct formatting and styles.
- Empty paragraphs and intentionally meaningful whitespace.
- Corrupt and unusually large packages.

## Manual acceptance
Open source and output in Microsoft Word and LibreOffice. Confirm page count/layout and visual appearance for representative samples. A DOCX can be structurally valid but paginate differently due to fonts or software version; document this risk.
