# Architecture — Exam Centre Formatter AI

## Brief Summary
Exam Centre Formatter AI is designed as a multi-tenant SaaS with a React + Vite web client, a FastAPI modular-monolith API, PostgreSQL row-level security, private encrypted object storage, a queue, a network-isolated DOCX worker, a malware scanner, and an optional AI gateway. The DOCX engine is a pure deterministic library: it has no database, network, or AI dependency.

The architecture deliberately separates **document content**, **tenant control-plane metadata**, and **AI assistance**. A document can be returned as ready only after deterministic verification succeeds. This repository is still a development checkpoint; several production components described below are planned rather than implemented.

## Detailed Summary
- Browser actions go through authenticated, server-authorized API endpoints; tenant IDs supplied by the browser are never trusted.
- All tenant-owned database tables must carry `tenant_id` and be protected by PostgreSQL RLS. The application DB role must not own tables, be a superuser, or have `BYPASSRLS`.
- Uploaded bytes are validated as a DOCX package and scanned before being queued. Scanner outages fail closed whenever scanning is required.
- The DOCX worker runs without network access and edits a copy of the existing OOXML package using deterministic, allowlisted formatting operations.
- The verifier compares content, order, structure, relationships, and package parts. Any mismatch or unsupported construct blocks ready output.
- The AI gateway is optional and isolated. It may classify block IDs into fixed roles, propose draft profile rules, or provide advisory warnings. It never returns replacement text or writes to a document.
- Every new tenant defaults to AI OFF. Private or managed AI requires recorded tenant consent, strict schema gates, budgets, and an evaluation gate.

## 1. Logical components

| Component | Responsibility | Network / data boundary | Current state |
|---|---|---|---|
| `frontend` | Login, upload, job lookup, profile lifecycle, paper standard and workspace settings | Browser; cookie session + CSRF; no direct DB/object-store access | React + Vite connected to existing API routes; aggregate job list/settings mutations still missing |
| `apps/api` | Auth, tenant context, RBAC, jobs, profiles, billing, audit, settings and signed download authorization | Only trusted service allowed to orchestrate tenant metadata | FastAPI shell; intake service added, protected upload route not wired |
| PostgreSQL | Tenant metadata, memberships, profiles, jobs, usage and audit events | RLS on every tenant table; least-privileged app role | Schema/RLS foundation present; test requires configured PostgreSQL |
| Redis / queue | Job dispatch, retry and state coordination | Private network; no document text in queue payloads | Planned / not wired end to end |
| Object storage | Source/output ciphertext, tenant-scoped object keys | Private bucket, per-tenant prefix, envelope encryption | Adapter not complete |
| Scanner | Malware scan before processing | Scanner integration called before queueing | Intake interface only; real ClamAV adapter pending |
| `apps/worker_docx` | Execute a single bounded document job | No public ingress; no internet; resource limits; short-lived temp storage | One-shot runner exists; queue/storage wiring pending |
| `packages/docx_engine` | Validate OOXML, extract blocks, format, verify | Pure library; no network, DB, or AI imports | Core implementation exists; continue fixture coverage |
| `apps/ai_gateway` | Optional role classifier, pre-flight advisor and profile copilot | Only component allowed to reach approved model endpoints; no raw DOCX bytes | Not implemented |
| Observability | Metrics, traces and structured logs | Content-free telemetry only | Partial logging foundation |

## 2. Deployment / trust zones

```text
Untrusted browser
      │ HTTPS
      ▼
React + Vite web ─────────┐
                           ▼
                     FastAPI API ───── PostgreSQL (RLS, tenant context)
                       │   │
                       │   ├────────── private encrypted object storage
                       │   ├────────── scanner (required before queueing)
                       │   └────────── queue ───────┐
                       │                            ▼
                       │                    isolated DOCX worker
                       │                    (no network, no secrets)
                       │                            │
                       │                    docx_engine + verifier
                       │                            │
                       └──── consent-gated AI gateway ◀── role labels only
                             (approved egress only)
```

The diagram describes the target architecture, not a claim that every connector is implemented. The worker must not receive database credentials, model credentials, or arbitrary network access. The AI gateway must not receive the original DOCX package bytes.

## 3. End-to-end job lifecycle

1. **Authenticate and authorize:** user signs in; server checks active membership, role, centre scope and tenant status.
2. **Upload intake:** API enforces request size and safe filename rules, validates DOCX package structure, rejects macro/encrypted/unsupported packages, and invokes the required malware scanner. A scanner error is a failure, not a clean result.
3. **Persist safely:** API creates a tenant-owned job record and stores the source encrypted under a tenant-scoped key. The original upload hash is recorded. Cleanup runs if any later step fails.
4. **Queue:** enqueue only opaque job and tenant identifiers plus idempotency metadata. Do not put document text or bytes in queue messages.
5. **Inspect in worker:** worker retrieves authorized ciphertext through the storage adapter, decrypts into bounded temporary storage, validates again, extracts stable block IDs and hashes, and inventories unsupported constructs.
6. **Classify roles:** deterministic heuristics run first. If policy permits, AI receives only the minimum required block text slices and returns a strict `{block_id, role, confidence}` schema. The response is validated, cross-checked, and discarded wholesale on any schema or policy violation. AI is not allowed to edit content.
7. **Human review (when required):** low-confidence or unsupported blocks enter `needs_manual_review`; staff can override a role. Overrides are audited and become explicit replay inputs.
8. **Format:** apply only approved rules from an immutable profile version. Unconfirmed profile rules remain `TBD` and are not executable.
9. **Verify:** re-open the output package and run content invariants I1–I7 plus applicable security/structure checks. If any check fails, discard the output and mark the job failed or manual review.
10. **Return output:** expose a short-lived, authorized download only when tenant policy permits. Display “Formatted — automated content checks passed” and always remind the operator to visually inspect before printing.
11. **Retention / deletion:** expire files under tenant policy, support manual deletion, destroy per-tenant data keys where configured, and record a content-free deletion receipt.

## 4. Deterministic engine contract

The formatting engine is a pure function of:

`(source package, validated role map, approved profile version, engine version)`

It must not call external services or infer new rules. It edits a copy of the original package and changes only explicitly allowlisted formatting elements. The verifier independently checks:

- Block count and reading order.
- Exact raw concatenated run text per block.
- Structural inventory: tables, cells, drawings, relationships, hyperlinks, fields, equations, breaks, comments and bookmarks where inspectable.
- Canonical XML equality after stripping only allowlisted formatting properties.
- Byte-identical untouched package parts.
- Source immutability and source hash.
- Deterministic output for identical inputs in the supported runtime.

Unsupported constructs such as macros, tracked changes, comments carrying content, text boxes, embedded OLE, password protection, or unknown XML parts must be rejected or sent to manual review according to the controlling specification. Never silently strip them.

## 5. Multi-tenancy and authorization

- Tenant hierarchy: `Platform → Organization → Centre/Campus → Users`.
- Every tenant-owned row has `tenant_id`; PostgreSQL RLS is a second enforcement layer, not a substitute for endpoint authorization.
- Set tenant context transaction-locally; never allow connection-pool state to leak between tenants.
- App DB role must be a non-owner, non-superuser role without `BYPASSRLS`.
- Object keys, encryption keys, caches, queue metadata, rate limits, AI budgets and retention policy are tenant-scoped.
- Every object reference must be checked against tenant ownership and role permissions. Altered IDs and forged tenant headers must fail.
- Platform support staff have no standing document access. Any break-glass access requires tenant approval, a time limit, and an immutable audit record.

## 6. AI security boundary

Allowed outputs:
- Fixed role labels for existing `block_id` values.
- Draft typed rule proposals awaiting human approval.
- Advisory warnings that do not alter documents.

Prohibited:
- Replacement or regenerated paper text.
- Tool calls that access documents, storage, database, queue, or arbitrary URLs.
- Raw DOCX bytes or unrelated tenant data.
- Cross-tenant caching or unconsented managed-model processing.

Every AI response must use a strict schema, fixed role enum, no extra keys, confidence bounds, and block IDs drawn only from the submitted set. Any violation discards the entire response, falls back to deterministic heuristics, and records a content-free audit event. AI OFF must leave the product's core formatting path usable.

## 7. Current implementation boundary

Implemented in the supplied Day 1 archive: DOCX package validation/writer, block extraction, profile schema, formatting and verification pipeline, tenancy schema/RLS foundation, API middleware/health shell, worker runner, frontend shell, and documentation foundation. This continuation adds `apps/api/app/intake.py` and synthetic tests for its safe-intake boundary.

Not yet complete: production identity/MFA/sessions, authenticated upload endpoint, real ClamAV integration, encrypted object storage, queue-backed jobs, full review workbench, AI gateway, billing, production observability, deployment rehearsal, and full PostgreSQL test execution in the current environment. See `docs/KNOWN_LIMITATIONS.md` and `docs/PROGRESS.md`.
