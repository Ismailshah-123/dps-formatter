# Dawood Public School — Reverse-Engineered Examination Paper Format
**Status: evidence-based draft, not an approved production template.**

## Source files
- `Mid Term Class VII Paper 1.docx`
- `Mid Term CLass VII Paper 2.docx`
- `Answer Key P1 VII Ms kanwal.pdf` (five-page scanned PDF)

The PDF appears to be a scanned completed/marked paper. Handwritten working, photocopy/scan borders, skew and the scanner watermark are capture artifacts. Do not reproduce them in generated blank papers.

## Confirmed product requirements
- Font family: Calibri.
- Font size: 12 pt.
- Operation is formatting-only: exam content must not change.

## Visible first-page elements in the scan
1. Small running document identifier near the top.
2. Centered emblem/logo.
3. Centered school name: `Dawood Public School`.
4. Centered examination title: `Mid Term Examination 2025-26`.
5. Subject/paper type: `Math (Objective)`.
6. Class/sections: `Class VII (A,B,C,D,E,F)` (spacing in scan is tight).
7. Candidate fields: Roll No., Name, Invigilator's signature, Examiner's signature.
8. Exam fields: Date, Time, Max Marks, Marks obtained.
9. Horizontal divider separating exam identity details from question body.
10. Questions begin beneath the divider.

The subject, title, class, section, duration and maximum marks are sample-specific. Do not hardcode them for all papers.

## Editable DOCX observations
### Paper 1
- One section.
- Page size encoded: 8.5 × 14 inches (Legal), portrait.
- Margins: 1 inch on all sides.
- Header/footer distance: 0.5 inch.
- Header text includes `Mid Term Exam 2025-2026 Math Paper 1 Class VII Page |`; pagination appears incomplete or ambiguous.
- Many runs are 12 pt, but font is frequently inherited/unspecified.
- Contains inline shapes and embedded media. Preserve diagrams and images.

### Paper 2
- One section.
- Page size encoded: 8.5 × 14 inches (Legal), portrait.
- Margins: 1 inch on all sides.
- Header/footer distance: approximately 0.492 inch.
- Normal style font is Arial; many runs are 12 pt.
- Header reads `Mid Term Exam 2025-2026 Math Paper 1 Class VI Page 1 of 10`, inconsistent with filename/content indicating Class VII / Paper 2. Treat as a likely source-document error, not a formatting rule.
- Contains a shape and tables. Preserve table structure, diagrams and relationships.

## Conflicts / unknowns
- **Page size:** scanned PDF metadata indicates A4 (595 × 842 pt); both editable DOCX files encode Legal (8.5 × 14 in). Obtain school confirmation before selecting the production page size.
- **Font:** Calibri 12 pt is a product requirement, but Paper 2's Normal style is Arial and Paper 1 often inherits font. Apply deterministic formatting only after preserving content and identifying intentional exceptions.
- **Logo:** scan quality is insufficient for a production-quality logo asset. Request official transparent PNG/SVG.
- **Header and pagination:** editable headers disagree or appear incomplete. Confirm the official header text and first/later-page behavior.
- **Margins, title hierarchy and spacing:** the editable papers use 1-inch margins, but confirm against a clean blank print master.
- **Question layout:** approve indentation, paragraph/line spacing, answer lines, marks alignment, and page-break rules.
- **Objects:** define safe handling for equations, diagrams, images, tables, hyperlinks, footnotes/endnotes, numbering and headers/footers.
- **Blank vs marked sample:** handwritten work must not be included in the output blank paper.

## Recommended production architecture
- Versioned formatting profiles, with each rule tagged as confirmed, observed, inferred or pending approval.
- Deterministic OOXML transformations; do not use an LLM to rewrite exam content.
- Immutable original file and source/output hashes.
- Record formatter version and profile version.
- Structural content comparison and visual regression fixtures.
- Preserve content, tables, drawings, equations, numbering and document relationships.
- Fail closed when required preservation checks fail or are inconclusive.

## Approval checklist
- [ ] Official logo received.
- [ ] A4 vs Legal confirmed.
- [ ] Header wording and page numbering approved.
- [ ] First-page and later-page layouts approved.
- [ ] Exact title, subject, class, sections, duration and marks fields confirmed as per-paper data.
- [ ] Margins, title hierarchy, paragraph spacing and answer-line rules approved.
- [ ] Diagrams, tables, equations and embedded-object preservation tested.
- [ ] Clean blank sample compared with physical printed output.
- [ ] Representative source papers pass automated preservation tests.
