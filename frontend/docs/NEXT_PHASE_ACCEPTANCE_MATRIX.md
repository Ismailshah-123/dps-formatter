# Next phase acceptance matrix

| Area | Required evidence | Fail-closed behavior |
|---|---|---|
| Authentication | Real session flow and unauthorized tests | Private routes/data unavailable |
| Centre isolation | Backend authorization test for another centre's job ID | Return safe denial; reveal no metadata |
| Upload | Actual schema, size/extension/OOXML validation, synthetic upload test | No job created on rejected upload |
| Processing | Documented state machine and real response | Never invent progress or completion |
| Integrity report | Schema-backed verification result and reason codes | Missing/failed/inconclusive report blocks download |
| Download | Server authorization, expiry, safe filename, audit event | No public/static permanent URL |
| Delete/retention | Verified deletion semantics and purge policy | UI must not promise deletion without receipt |
| Profiles | Approved/versioned school formatting profile | Unapproved or ambiguous rules are not silently applied |
| Privacy | No paper content in logs/analytics/URLs | Redact and suppress sensitive payloads |
| Accessibility | Keyboard, focus, screen reader status, contrast, reduced motion | Critical blockers fixed before release |
| Build quality | Dependency install, typecheck, lint, production build, CI tests | No production release on blocked checks |
| School approval | Signed-off print master and sample output | No production use before approval |

## Status as of this package

All rows are **not yet evidenced**. This matrix is a release control, not a claim that any integration or gate has passed.
