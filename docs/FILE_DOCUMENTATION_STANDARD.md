# Source File Documentation Standard

This standard applies to every maintained source, configuration, migration, test, script and infrastructure file in this repository. It does **not** mean adding noisy comments to every line. Documentation must explain purpose, ownership, contracts, security assumptions and how the file is tested.

## 1. Required file-level documentation

### Python modules
Every non-trivial `.py` module must begin with a concise module docstring covering:
- what the module owns;
- what it deliberately does not own;
- important inputs/outputs or public interfaces;
- security/tenant/content-preservation assumptions;
- related tests when useful.

Public classes and functions need docstrings describing behavior, parameters, return values, exceptions/failure modes and side effects. Add comments for non-obvious security or concurrency decisions, not for obvious syntax.

### TypeScript / TSX
Every non-trivial `.ts` / `.tsx` module must have a top-level documentation comment describing its role, exported components/functions, API dependencies, state ownership and permission assumptions. Components with non-obvious props/state or side effects need concise JSDoc. Do not comment every JSX element.

### SQL / Alembic migrations
Each migration must explain the schema change, why it is needed, tenant/RLS implications, data migration behavior, expected lock/downtime risks, downgrade limitations and verification tests. Never edit a migration already applied to an environment; create a new revision.

### Tests
Each test module must state the behavior/security boundary under test and whether it requires PostgreSQL, Redis, Docker, ClamAV, LibreOffice or another external dependency. Test names should describe behavior, not implementation trivia. Use synthetic content only.

### Docker, Compose, CI, shell and PowerShell
Document purpose, required variables/secrets, exposed ports, volumes, privileges, health checks, startup ordering, failure behavior and safe local cleanup. Explain any privileged or network-enabled setting.

### JSON/YAML/TOML configuration
Add a nearby README/schema document explaining each field, allowed values, defaults, security implications and whether a value is active, pending approval or development-only. Do not add comments if the file format does not support them.

## 2. Required API endpoint documentation

For every endpoint document:
- method and path;
- purpose;
- authentication requirement;
- required role/permission;
- tenant and centre scope;
- request schema and validation;
- response schema;
- status/error codes;
- CSRF/idempotency/rate-limit behavior;
- audit event behavior;
- privacy classification of returned fields;
- tests covering allowed and denied access.

OpenAPI descriptions should reflect the same contract. Do not document proposed endpoints as implemented.

## 3. Required service/function documentation

For a service method, state:
- business invariant it protects;
- transaction boundary;
- tenant scope source;
- idempotency/concurrency behavior;
- side effects (database, storage, queue, email, external provider);
- failure/retry semantics;
- tests.

## 4. Required frontend component documentation

For a page/component, state:
- user goal and route;
- roles allowed to see/use it;
- API contracts consumed;
- loading/empty/error/permission-denied states;
- whether actions are real or intentionally disabled;
- accessibility considerations.

## 5. Required codebase documentation index

Maintain `docs/FILE_CATALOG.md`. For each maintained file, include path, one-sentence responsibility, major interfaces/dependencies, security or tenant boundary, and test references. Update it whenever files are added, removed or responsibilities materially change.

## 6. Documentation quality rules

- Documentation must be accurate and generated from actual code behavior, not aspirational requirements.
- Keep “implemented”, “tested”, “blocked”, “planned” and “not applicable” distinct.
- Do not repeat stale test counts. Link to a dated test report.
- Explain surprising decisions and trade-offs.
- Avoid TODO comments without an owner, reason and linked issue/task.
- Never put passwords, tokens, private keys, real student information or exam content in documentation.
