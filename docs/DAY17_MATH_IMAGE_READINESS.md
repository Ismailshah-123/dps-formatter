# Day 17 — Math and image preservation readiness

## Purpose
Prepare the deterministic DOCX engine for the centre's additional formatting specifications expected next. Those specifications may include mathematical equations, embedded pictures, diagrams, and mixed text/image question layouts. No unprovided formatting rule is inferred from existing sample documents.

## Current safe behaviour
- The formatter only writes properties explicitly allowed by an approved profile.
- Equations (Office Math / OMML) are inventoried and are not a confirmed formatting target.
- Embedded media parts are expected to remain byte-identical. Drawing counts and relationship digests are checked by the independent verifier.
- A verifier failure or review finding prevents a ready downloadable output.
- The only confirmed default rule remains Calibri 12 for body text and tables.

## Added regression checks
Synthetic-only regression tests compare the source and output equation digest, media-part bytes, drawing/structure counts, and relationship digest. These checks are not based on confidential exam paper content.

## When new paper-format specifications arrive
1. Record each requested rule separately: target scope, font/size/alignment/spacing, image width or placement, equation alignment, page-break rules, and exceptions.
2. Mark each rule `confirmed`, `needs clarification`, or `not approved`.
3. Do not apply a new rule to equations, pictures, headers, footers, text boxes, or RTL runs unless the centre explicitly approves that scope.
4. Add synthetic fixtures for each approved rule and negative tests for content alteration.
5. Run Word/LibreOffice visual inspection on synthetic documents before enabling any new rule.

## Limitations
Passing automated checks does not guarantee pixel-perfect rendering in Microsoft Word. Floating image anchoring, fonts unavailable on the host, equation layout, page repagination, and printer differences require visual acceptance testing against centre-approved examples.
