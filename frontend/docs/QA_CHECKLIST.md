# Frontend QA checklist

## Baseline and release
- [ ] Run `npm install` using the supported package manager.
- [ ] Run `npm run lint`, record output.
- [ ] Run `npm run typecheck`, record output.
- [ ] Run `npm run build`, record output.
- [ ] Fix failures without disabling checks.

## Format standard page
- [ ] `/format-standard` loads and sidebar shows active route.
- [ ] Page labels preview as illustrative, not approved.
- [ ] A4 vs Legal conflict is visible.
- [ ] Official logo and header rules are marked pending.
- [ ] Subject, class, exam title, time and marks are not treated as global constants.
- [ ] Route is noindex and still requires server-side auth after integration.

## Core workflow
- [ ] Valid DOCX selection and invalid/corrupt file errors.
- [ ] Backend independently validates file bytes and OOXML.
- [ ] Upload, job status, validation report and download use real API responses.
- [ ] Refresh restores current job state.
- [ ] Duplicate submission and network interruption are handled.
- [ ] Inconclusive content verification is not presented as verified.
- [ ] Source file remains immutable.
- [ ] Cross-user and cross-school access attempts fail.

## Visual and accessibility
- [ ] Test 320, 375, 768, 1024 and 1440 px.
- [ ] No unintended horizontal overflow.
- [ ] Keyboard-only navigation and visible focus.
- [ ] Accessible processing/status announcements.
- [ ] Dialogs and error messages accessible.
- [ ] Contrast and reduced-motion support.
