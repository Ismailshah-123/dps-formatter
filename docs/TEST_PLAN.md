# Test Plan

## Brief Summary
The test plan focuses on content invariance, deterministic formatting, package safety, tenant isolation, and fail-closed behavior. Tests use synthetic DOCX fixtures only.

## Detailed Summary

### Automated tests

Everything at once (about 25 seconds: independent parts run at the same time, nothing is left out):

```
python scripts/run_tests.py --frontend --require-pg
```

It needs the throw-away PostgreSQL test server on port 5433 (`docker start exam-test-pg`; roles and
database as in `.github/workflows/ci.yml`). Without `--require-pg` the PostgreSQL tests are
reported as skipped when the server is not running. Three tests need Linux or LibreOffice and are
skipped on Windows; run them in containers with `sh scripts/render_check.sh test`.

A single part, for example the engine: `python -m pytest tests/unit -k engine -q`.

### Live stack

| Command | What it proves |
|---|---|
| `python scripts/e2e_stack.py --token ... --email-domain dps.edu.pk` | Upload to download on the running stack, release approval, layout profile |
| `node scripts/browser_e2e.mjs ...` | The same through the pages staff use, in a real browser |
| `python scripts/release_gate.py --email-domain dps.edu.pk` | Ten users, restarts, crashes and outages (`10_USER_RELEASE_GATE.md`) |

### Required security/release gates

- All content-invariance checks I1–I7 must pass for every output considered ready.
- The pipeline must return no output bytes when verification fails.
- Unconfirmed rules must never be enabled or applied.
- Unknown profile fields and unsupported profile properties must fail validation.
- Malware scanning must fail closed when required but unavailable.
- Cross-tenant reads/writes must be denied by PostgreSQL RLS and application ownership checks.
- Canary text must not appear in logs, reports, traces, metrics, audit events, or AI call metadata.
- Test inputs must be synthetic; real exam papers and answer keys must not be committed or sent to model providers.

### Manual acceptance

Before any real printing, open synthetic outputs in Microsoft Word and LibreOffice and inspect pagination, equations, tables, headers/footers, symbols, and Urdu/Arabic/RTL text. Visual layout can vary by software, installed fonts, and printer.

### Honest reporting

Report the exact commands and results. Distinguish passed, failed, skipped, and environment-blocked tests. Never claim production readiness or certification from this suite alone.
