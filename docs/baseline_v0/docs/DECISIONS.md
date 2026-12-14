# Architecture Decisions

## ADR-001: Deterministic formatting, not generative rewriting
**Decision:** Use programmatic DOCX transformations. Do not use an LLM to regenerate paper content.
**Reason:** The product requirement is formatting only; content integrity is critical.
**Consequence:** More explicit rules and tests are required; unsupported features must be surfaced.

## ADR-002: DOCX-only MVP
**Decision:** Accept `.docx` only in the first version.
**Reason:** It is the expected source and output format; PDF/OCR adds risk and scope.
**Consequence:** Reject `.doc`, `.docm`, PDF, and other file types with clear instructions.

## ADR-003: Private storage
**Decision:** Store files outside public web root behind an abstraction.
**Reason:** Exam material is confidential.
**Consequence:** Download must use authenticated, authorized API endpoints.

## ADR-004: Fail closed on preservation uncertainty
**Decision:** Unsupported structures or validation mismatches cannot be marked ready.
**Reason:** Accidental changes to an exam paper are unacceptable.
**Consequence:** Some documents may need manual formatting until support is verified.
