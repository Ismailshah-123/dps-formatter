# Remaining work (from the Phase 1 audit, 2026-12-20)

The order follows the master plan. Finding IDs (A1, B2, ...) are explained in
`CURRENT_PROJECT_AUDIT.md`. A phase is finished only when its "Done when" line has been shown by a
test that was really run.

## Phase 2: backend, database and security

| Task | Finding |
|---|---|
| Give each container only the settings it needs. The API and worker must not get the superuser or owner password | A5 |
| Write failed sign-ins and lockouts to the audit log | B1 |
| Refuse an authenticator code that was already used | B3 |
| Pin Python packages and base images; make the vulnerability check able to fail | B5 |
| Add "discard draft" and "go back to an older version" for formatting profiles | B9 |
| List only papers that can really be released in the release queue | B10 |
| Type-check the API and worker | B12 |
| Plan how to change the encryption secret safely | B4 |

Done when: the running worker and API do not hold the administrator passwords, and each fix has a test.

## Phase 3: formatting accuracy

| Task | Changes the paper? |
|---|---|
| Report repeated and missing question numbers | No, report only |
| Report marks the formatter could not place, marks that do not add up, and figures mentioned but missing | No, report only |
| Report answer lines that were reduced, for example from ten to three | No, report only |
| Hanging indents for 1. / (a) / (i) | Layout only. Built switched off until the owner approves the sizes |
| Marks in tables, on their own line, or followed by a space | Layout only. Switched off until approved |
| MCQ in tables, option indent and spacing | Layout only. Switched off until approved |
| Urdu profile | On hold. No font or size will be chosen without the owner |

Done when: every case in the audit's formatting table is either formatted or reported, with a
regression test, and no text changes.

## Phase 4: independent checking and held papers

| Task | Finding |
|---|---|
| Second checker that shares no code with the formatter: it reads the text of both files by itself and compares everything, including headers and footers | A1 |
| Test that plants a fault in each shared module and proves the second checker catches it | A1 |
| Hold a paper for review when its header or footer holds more than a title and page number, or a picture | A2 |
| Keep the formatted file of a held paper when all checks passed. Only a reviewer can open it, check it in Word and release it. The uploader cannot release their own paper | A3 |
| Show the reasons when a paper fails its checks | A4 |

Four tests for A3 and A4 are already written and wait in `git stash`.

Done when: the planted faults are all caught, and a held paper can go from upload to release.

## Phase 5: frontend
Correct the promises that are too strong. Say clearly why a paper is held. Add screens for new profile
versions, or remove the unused functions. Review the design against the minimal blue-and-white brief.
Replace the scanned emblem when the school sends the official logo.

## Phase 6: tests and reliability
Run the 10-user gate, the live test and the browser test again on the new code. Add tests for long
papers and for many uploads at the same time.

## Phase 7: visual checks
Render made-up papers and compare the pages. Open a set of papers in **Microsoft Word** on a school
computer: LibreOffice does not prove that Word looks the same.

## Phase 8: DPS pilot
Install on the school server with the real e-mail domain, network and certificate. Run the gate there.
Practise a backup and restore. Write a short guide for teachers and approvers. Start with a few papers
that a person checks against the original.

## Phase 9: SaaS plan
Plan only: sign-up, plans and billing, settings per school, cloud storage with managed keys,
monitoring, privacy documents, outside security test. Building this starts after the pilot works.

## Documents
Still to create, or to replace older versions: `API_DOCUMENTATION.md`, `DATABASE_DOCUMENTATION.md`,
`FORMATTER_RULES.md`, `VERIFICATION_DESIGN.md`, `TESTING_GUIDE.md`, `DEPLOYMENT_GUIDE.md`,
`SECURITY_CHECKLIST.md`, `NEXT_PHASE_ROADMAP.md`. `README.md` and `SECURITY.md` are out of date. The
many old day-by-day handover files can be removed only if the owner agrees.

## Needed from the owner

| # | Question | Blocks |
|---|---|---|
| 1 | Do the layout rules approved on 2026-12-11 and 2026-12-14 stay approved, or is only Calibri 12 confirmed? | Which rules the pilot uses |
| 2 | Header text: may the standard header replace instructions or a logo in the paper's own header after a person has checked it, or must they be kept? | Phase 4, final behaviour |
| 3 | Indent sizes for 1. / (a) / (i) | Switching on numbering layout |
| 4 | Urdu font and size | Urdu |
| 5 | MCQ labels: keep a-d as typed, or A-D? This changes exam text, so they stay as typed for now | Nothing |
| 6 | DPS e-mail domain, school network range, certificate, official logo | Pilot |
| 7 | Make the GitHub repository private (it is public) | Recommended before the pilot |
