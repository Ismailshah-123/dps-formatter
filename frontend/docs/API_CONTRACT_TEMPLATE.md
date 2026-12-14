# API contract worksheet — fill from the real backend

Do not implement guessed endpoints. Fill this worksheet after inspecting the backend OpenAPI document and auth middleware.

## Environment and auth

- API base URL (non-secret): TBD
- Authentication/session mechanism: TBD
- CSRF requirements: TBD
- Tenant/centre identifier source: TBD (must be authorized server-side)
- Error response envelope: TBD

## Upload

- Method/path: TBD
- Request content type: TBD
- Max file size and batch size: TBD
- Accepted extensions and OOXML validation policy: TBD
- Idempotency key behavior: TBD
- Response schema: TBD
- Known errors and retryability: TBD

## Job status

- Method/path: TBD
- Allowed states and transitions: TBD
- Polling interval/backoff or push mechanism: TBD
- Pagination/history behavior: TBD
- Expiry/cancellation behavior: TBD

## Validation report

- Method/path: TBD
- Content-preservation verification fields: TBD
- Warning vs blocking failure semantics: TBD
- How inconclusive validation is represented: TBD (must not be presented as verified)

## Download

- Method/path: TBD
- Authorization checks: TBD
- Expiry behavior: TBD
- Content-Disposition and safe filename behavior: TBD
- Download audit event: TBD

## Profiles, deletion, and audit

- Profile read/update/version endpoints: TBD
- Role permissions: TBD
- Delete job/source/output endpoint and semantics: TBD
- Retention policy and purge verification: TBD
- Audit event fields and access restrictions: TBD

## Frontend integration acceptance

- [ ] Generated or hand-written TypeScript types match the actual schema.
- [ ] API client centralizes auth, timeout/abort, error parsing, and request IDs.
- [ ] UI never treats a local selection as an uploaded job.
- [ ] UI never invents progress or status.
- [ ] Download button only appears when backend reports verified output and authorization is available.
- [ ] API errors do not reveal document content or internal details.
