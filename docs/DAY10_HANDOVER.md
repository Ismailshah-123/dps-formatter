# Day 10 handover — CI must not skip database security tests

## Implemented
- Changed the PostgreSQL test fixture so a missing driver, unavailable server, or provisioning failure is a hard failure in CI (`CI=true` or `GITHUB_ACTIONS=true`). Local development can still skip database tests when PostgreSQL is not installed, but the skip reason is explicit.
- This prevents a green CI status from hiding unexecuted RLS, migration, consent, and concurrent budget tests.

## Verification
- Unit/security suite and full suite run locally without PostgreSQL; database tests are expected to skip locally when the driver is absent.
- The CI failure behavior is covered by the fixture's explicit environment branch but cannot be executed against GitHub Actions from this environment.
- Live PostgreSQL migration and RLS verification remain required. No claim of database security passing is made.

## Next tasks
1. Run the full CI workflow in GitHub or another environment with PostgreSQL 16 and the declared dependencies installed.
2. Verify migration revisions 0001–0004 apply to a clean database and all `tests/tenancy` pass.
3. Fix any actual PostgreSQL failures before proceeding to authenticated AI settings endpoints.
