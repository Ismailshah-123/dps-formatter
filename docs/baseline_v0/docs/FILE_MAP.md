# File Map

This file must be maintained during implementation. For each important file, document its responsibility, main inputs/outputs, dependencies, and likely failure modes.

| File / directory | Responsibility | Likely failure causes to document during implementation |
|---|---|---|
| `backend/app/main.py` | App initialization, middleware, router registration, lifespan | Missing router, invalid config, startup dependency failure |
| `backend/app/core/config.py` | Typed settings and environment validation | Missing/invalid env values, unsafe production defaults |
| `backend/app/core/security.py` | Password hashing, session/auth helpers | Cookie misconfiguration, weak hashing, session rotation bugs |
| `backend/app/api/routes/jobs.py` | Upload/status/download/delete API | Auth/ownership errors, invalid transitions, file cleanup failures |
| `backend/app/services/upload_validation.py` | Validate incoming file and DOCX package | ZIP bomb, malformed archive, MIME/extension mismatch |
| `backend/app/services/docx_inspection.py` | Inspect document structures and unsupported constructs | Unhandled OOXML feature, parser exception |
| `backend/app/services/formatting_service.py` | Apply versioned formatting profile to a copy | Run/style scope incomplete, unexpected DOCX construct |
| `backend/app/services/content_fingerprint.py` | Create text and structural fingerprints | False positives/negatives, reading-order mismatch |
| `backend/app/services/validation_service.py` | Compare source/output and decide ready/manual/failed | Incorrect allowlist of formatting-only differences |
| `backend/app/services/storage_service.py` | Isolated private file storage | Permission issues, path collisions, disk exhaustion |
| `backend/app/services/retention_service.py` | Expiry and deletion | Scheduler not running, deletion error |
| `backend/app/services/audit_service.py` | Metadata-only audit events | Sensitive data accidentally logged |
| `backend/app/formatting/profiles.py` | Versioned school formatting rules | Unconfirmed rule accidentally enabled |
| `frontend/src/app/` | Login/upload/status/result screens | API errors, stale state, unsafe filename display |
| `backend/tests/` | Unit/integration/security fixtures | Missing edge cases, fixture drift |
| `docs/` | Operational and product documentation | Docs diverge from actual code |
