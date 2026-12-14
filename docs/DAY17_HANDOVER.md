# Day 17 handover — math and image preservation readiness

## Changes
- Added two synthetic-only DOCX regression tests confirming equation canonical digest, image media bytes, drawing/structure counts, and relationships remain unchanged after formatting.
- Updated pinned profile loading to allow a job's immutable profile version to remain usable if its status later changes from active to retired. Tenant match and content-hash validation remain required.
- Added `docs/DAY17_MATH_IMAGE_READINESS.md` describing how to intake tomorrow's centre specifications without guessing formatting rules.

## Verification
- `python -m compileall -q apps packages tests`: passed.
- `python -m pytest tests/unit tests/security -q`: 142 passed.
- `python -m pytest -q`: 142 passed, 19 errors during PostgreSQL fixture setup because `psycopg` is missing from this runtime. No PostgreSQL integration test is considered passed.
- ZIP integrity must be checked after packaging.

## Limits
- These tests establish preservation for synthetic fixture constructs; they do not establish pixel-perfect rendering in Word.
- No new equation/image formatting rule has been approved. Existing confirmed baseline remains Calibri 12 for body text and tables.
- The upload API still has no explicit user-facing profile selection parameter; job profile pinning must be completed and tested before claiming profile selection is production-ready.
