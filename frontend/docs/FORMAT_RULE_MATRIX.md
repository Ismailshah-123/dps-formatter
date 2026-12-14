# Formatting rule matrix

| Rule | Status | Evidence / next action |
|---|---|---|
| Calibri | Confirmed product requirement | Apply deterministically to eligible text |
| 12 pt | Confirmed product requirement | Apply to eligible text; define exceptions for equations/objects if needed |
| Preserve exam content | Critical requirement | Automated structural/content comparison; never use LLM rewriting |
| Centered school emblem | Observed | Obtain official high-resolution asset and approved size |
| Dawood Public School | Observed | Confirm exact logo/header lockup in clean master |
| Mid Term Examination 2025-26 | Sample-specific | Make exam title/session configurable |
| Math (Objective) | Sample-specific | Do not assume for other subjects or paper types |
| Class VII sections A–F | Sample-specific | Do not hardcode globally |
| Candidate fields | Observed | Confirm exact labels and field arrangement |
| Date, time, maximum marks | Observed | Values must be paper-specific |
| Horizontal divider | Observed | Confirm line thickness and spacing |
| A4 | Conflicting evidence | Scanned PDF is A4; request school confirmation |
| Legal page size | Conflicting evidence | Both editable DOCX files encode Legal; request confirmation |
| 1-inch margins | Observed in DOCX | Confirm against approved print master |
| Running header/page numbering | Inconsistent | Define first-page and continuation-page rules |
| Answer lines/marks placement | Needs approval | Define without changing exam content |
| Tables/diagrams/equations | Must preserve | OOXML-safe processing and regression tests |
| Handwriting/scan artifacts | Not part of blank template | Never reproduce in output |
