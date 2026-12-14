# Test Plan

## Brief Summary
The test plan focuses on content invariance, deterministic formatting, package safety, tenant isolation, and fail-closed behavior. Tests use synthetic DOCX fixtures only.

## Detailed Summary

### Local fast suite

Run from the repository root:

```powershell
python -m pytest tests/unit tests/security -q
```

This suite covers profile schema validation, DOCX package validation, deterministic formatting, role-scoped rules, content-preservation verification, intake validation, worker boundaries, and content-free reports.

### Full suite and PostgreSQL

```powershell
python -m pytest -q
```

The tenancy tests require a PostgreSQL server and the `TEST_DATABASE_URL` / `TEST_ADMIN_DATABASE_URL` settings documented in the tenancy test configuration. A failed database setup is an environment blocker, not a passing isolation test. Use the provided Compose configuration and `scripts/pg_test_up.sh` in a suitable Docker environment, then record the exact command and result.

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
