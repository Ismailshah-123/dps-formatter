# Next steps after Day 19

1. Implement atomic job leases/heartbeats and stale-lease recovery under tenant RLS; terminal transitions must be idempotent.
2. Add synthetic DOCX integration tests for upload -> queue -> worker -> independent verification -> authorized download, cross-tenant denial, transient retry, corrupt source, invalid pinned profile, manual review, and output cleanup.
3. Apply migrations and run RLS/concurrency tests against real PostgreSQL; exercise Redis and Docker Compose.
4. Configure `EXAM_OUTBOX_TENANT_IDS` through trusted provisioning. Confirm relay recovers events after Redis downtime and duplicate delivery remains safe.
5. Keep Groq AI OFF until centre authorization for provider data flow exists. If enabled later, use classification/rule suggestions only, never DOCX writes.
6. Keep only Calibri 12 body/table confirmed until centre approves equation/image/layout rules.
7. Treat this as a development/demo checkpoint, not production-ready software.
