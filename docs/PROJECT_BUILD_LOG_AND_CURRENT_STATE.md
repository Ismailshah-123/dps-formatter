# Exam Centre Formatter AI — Project Build Log and Current State

**Documentation baseline:** 14 November 2026  
**Source baseline inspected:** `ExamFormatterAI-Dawood-Phase2-Continuation-2026-11-07.zip`  
**Purpose:** Give a new developer or Claude Code a truthful, traceable account of what this repository is, how it evolved, what is present, and what has not yet been proven.

> This is a source-level handover, not a production certification. A feature existing in code does not mean its complete deployment workflow has been tested.

## 1. Product purpose

Exam Centre Formatter AI is intended to be a secure, multi-tenant application for examination centres. Authorised staff upload Microsoft Word `.docx` examination papers. The platform inspects the document, applies only the centre's approved formatting profile through deterministic code, independently verifies preservation constraints, and permits download only when the verification and workflow gates allow it.

The initial design partner is Dawood Public School. The application is being built before the detailed formatter rules are finalised. The school will provide papers and explicit formatting instructions one by one later. Until then, the formatter must remain conservative and must not infer rules from visual examples.

## 2. Non-negotiable product invariants

1. **Content preservation:** never add, remove, rewrite, paraphrase, translate, reorder, solve, answer, autocorrect, or regenerate any examination content.
2. **AI is advisory only:** AI may classify document blocks, draft proposed rules, or raise warnings. AI must never author or mutate DOCX content or formatting instructions that have not been approved.
3. **Deterministic formatting:** the formatting engine must apply a versioned, approved rule profile deterministically.
4. **Independent verification:** verification must be separate from the formatter and must block output if required invariants fail.
5. **Tenant isolation:** a user must never access another organisation's centres, users, jobs, documents, reports, storage objects, audit records, or AI context.
6. **Fail closed:** scanner failures, unknown document structures, unsupported constructs, permission failures, invalid profiles, or verifier mismatches must not result in a downloadable ready file.
7. **No invented formatting:** only Calibri 12 pt for body and table text is confirmed for the current design partner. Every other layout decision remains pending approval.
8. **Confidentiality:** use synthetic documents in development and CI. Do not send confidential papers to a hosted model unless a centre has explicitly enabled and authorised that data flow.
9. **Honest evidence:** report passed, failed, skipped, blocked, and not-run tests separately. Do not claim production readiness, certification, or “100% unchanged”.
10. **Human visual review:** automated checks do not replace opening representative output in Microsoft Word and checking pagination and visual layout before printing.

## 3. Architecture present in this checkpoint

```text
React + Vite + TypeScript frontend
              |
              v
       FastAPI application
       |       |        |
       |       |        +--> Optional AI gateway (OFF by default; advisory only)
       |       |
       |       +--> PostgreSQL / SQLAlchemy / Alembic / tenant RLS
       |
       +--> encrypted storage abstraction (local development adapter today)
              |
              +--> transactional outbox / Redis Streams
                                  |
                                  v
                         isolated DOCX worker
                                  |
                                  v
                       deterministic docx_engine
                                  |
                                  v
                    independent verification/report
```

The DOCX engine is a separate package under `packages/docx_engine`. Keep it independent of FastAPI, database, Redis, network services, and AI-provider clients.

## 4. Build history — milestones recorded in the repository

The day numbers below follow the repository's own handover documents. They are milestones, not a claim that every item has been independently re-tested on 14 November.

| Milestone | Work recorded in the project | Evidence / handover |
|---|---|---|
| Initial design and Day 1 | Product scope, DOCX safety boundaries, architecture and baseline project structure | `docs/baseline_v0/`, `docs/MASTER_PROMPT.md`, `docs/ARCHITECTURE.md` |
| Day 2 | Password authentication foundation, tenant bootstrap, protected upload boundary and security handover | `docs/DAY2_AUTH_UPLOAD_HANDOVER.md` |
| Days 3–4 | Versioned profiles, profile approval/activation concepts, batches/jobs, job state machine, deterministic formatting and verification foundations | `docs/DAY3_DAY4_HANDOVER.md` |
| Days 5–6 | Optional AI gateway, schema validation, conservative fallback, draft-only profile support, image/math preservation review | `docs/DAY5_DAY6_HANDOVER.md`, `docs/AI_ARCHITECTURE.md` |
| Day 7 | Tenant-persisted AI consent history and monthly token budget foundation | `docs/DAY7_HANDOVER.md` |
| Days 8–10 | PostgreSQL AI controls, budget-period correctness, database test gates and CI safeguards | `docs/DAY8_HANDOVER.md` through `docs/DAY10_HANDOVER.md` |
| Day 11 | Encrypted local development storage and protected download boundary | `docs/DAY11_HANDOVER.md` |
| Day 12 | Trusted job-processing adapter and state transition boundary | `docs/DAY12_HANDOVER.md` |
| Day 13 | Queue dispatch and outbox foundation | `docs/DAY13_HANDOVER.md` |
| Days 14–16 | Queue reliability and processing lifecycle hardening | `docs/DAY14_DAY16_HANDOVER.md` |
| Day 17 | Math/image preservation readiness and explicit visual limitations | `docs/DAY17_HANDOVER.md`, `docs/DAY17_MATH_IMAGE_READINESS.md` |
| Day 18 | API/worker shared storage path alignment for local Compose | `docs/DAY18_HANDOVER.md` |
| Day 19 | Supervised outbox retry scheduling | `docs/DAY19_HANDOVER.md` |
| Day 20 | Processing leases and stale-worker fencing | `docs/DAY20_HANDOVER.md` |
| Day 21 | Orphan output reconciliation and audited retry work | `docs/DAY21_HANDOVER.md` |
| Day 22 | Operator retry guardrails | `docs/DAY22_HANDOVER.md` |
| Day 23 | Worker lifecycle debugging and tests | `docs/DAY23_HANDOVER.md` |
| Day 24 | Retry service decoupling and contract audit | `docs/DAY24_HANDOVER.md` |
| Day 25 | ASGI retry security boundary | `docs/DAY25_HANDOVER.md` |
| Day 26 | Job access and download boundary | `docs/DAY26_HANDOVER.md` |
| Day 27 | Report privacy and centre scope | `docs/DAY27_HANDOVER.md` |
| Day 28 | Backend audit and deadline reality check | `docs/DAY28_BACKEND_AUDIT.md` |
| Day 29 | Compose/PostgreSQL roles, migration configuration and local integration setup | `docs/DAY29_BACKEND_INTEGRATION.md`, `docs/DAY29_HANDOVER.md` |
| Day 30 | API/worker Dockerfile hardening, shared-volume permissions, API readiness and local stack verification script | `docs/DAY30_BACKEND_INTEGRATION.md`, `docs/DAY30_HANDOVER.md` |
| Frontend checkpoint | React/Vite application shell, login/bootstrap/MFA flow, role-aware navigation, API client and initial workflow screens | `frontend/docs/FRONTEND_HANDOFF_FOR_CLAUDE.md`, `frontend/docs/FRONTEND_RELEASE_STATUS_2026-11-04.md` |
| Phase 2 reference-profile checkpoint | Separate Dawood Chemistry MCQ, structured-paper and pending Urdu reference records; tests ensure observations do not become active rules | `docs/DAWOOD_REFERENCE_LAYOUT_PROFILE_PHASE1.md`, `profiles/dawood_public_school/reference_layout_spec.json` |

## 5. Current implementation inventory

### 5.1 Backend API (`apps/api/app`)

- `api/routes/auth.py`: bootstrap, login, MFA, current-session/user and logout routes (confirm exact route behavior in source before changing).
- `api/routes/tenancy.py`: organisation and centre operations.
- `api/routes/uploads.py`: authenticated DOCX intake/upload boundary.
- `api/routes/batches_jobs.py`: batch/job lookup, retry and gated download operations.
- `api/routes/profiles.py`: profile lifecycle endpoints.
- `api/routes/health.py`: health/readiness-related routes.
- `auth/`: authentication dependencies and password/session/MFA/CSRF security primitives.
- `core/`: configuration, error handling, logging and audit-chain primitives.
- `db/`: SQLAlchemy models, session setup, RLS context and AI-control persistence.
- `jobs/`: state machine, transition service, recovery and profile validation.
- `storage/`: storage interface and encrypted local-development implementation.
- `migrations/versions/`: eight migration revisions are present in this archive; inspect revision graph and apply on a disposable database before altering.

**Known missing API capability:** staff invitation/account lifecycle and a paginated job-list/dashboard aggregation API are not present in the current documented checkpoint. Confirm against route registration before implementing to avoid duplicates.

### 5.2 Worker (`apps/worker_docx`)

Contains queue consumer, queueing/outbox support, lease handling, operator recovery, job processing and runner/sandbox boundary. The code has substantial unit-level coverage, but the complete live upload → queue → worker → deterministic formatting → independent verification → authorised download flow has not been proven in a real Docker/PostgreSQL/Redis/ClamAV environment.

### 5.3 Deterministic DOCX engine (`packages/docx_engine`)

Contains package validation, XML utilities, block inventory, profile validation, formatting, pipeline, survey/inspection and independent verification. This package is the only place permitted to modify document formatting. Do not move document mutation into API routes, React, or AI gateway.

### 5.4 AI gateway (`apps/ai_gateway`)

Contains policy, schemas, classification/copilot entry points and validation. AI must remain disabled by default. Do not assume the gateway is fully integrated into the worker pipeline or that provider behavior, retention, consent and budget enforcement have been live-verified.

### 5.5 Frontend (`frontend`)

React 18, Vite, TypeScript, React Router, Tailwind and Lucide. `src/App.tsx` is the current main application surface; `src/lib/api.ts` is the API client; `src/styles.css` contains global styling. There are route/QA/handoff documents and a small Node-based frontend contract test.

The existing frontend is a starting workspace, not a finished enterprise product. Current known gaps include staff management, real paginated job history/metrics, and missing backend mutation contracts for some settings. Do not render fake metrics or interactive-looking controls that do nothing.

### 5.6 Database and infrastructure

- PostgreSQL schema and migrations are under `apps/api/migrations`.
- PostgreSQL role initialisation is under `infra/postgres`.
- `docker-compose.yml` describes local services.
- `.env.example` documents required environment settings; never commit a real `.env`.
- API and worker Dockerfiles exist.
- `scripts/verify_local_stack.ps1` is the Windows-oriented local verification helper.

## 6. Verified status in the 7 November handover

The archive's `docs/PHASE2_CONTINUATION_STATUS.md` records:

- **195 tests passed** in the reported full pytest attempt.
- **19 PostgreSQL-dependent tests could not initialize** because the environment lacked the `psycopg` driver. These are not passing tests.
- Live Docker Compose, PostgreSQL RLS, Redis worker, ClamAV, and end-to-end upload-to-authorised-download tests remained unverified.
- ZIP structure/integrity was checked in the checkpoint workflow.

The current archive does not provide evidence that a complete frontend npm install, full TypeScript check, production Vite build, real browser QA, or 5–10-user concurrency test passed. Re-run all checks in the target environment and record exact outputs. Never carry forward an old test count as if it were freshly executed.

## 7. Confirmed formatting policy at this checkpoint

- Confirmed: **Calibri, 12 pt, body and table text scope**.
- Pending: page size, margins, line spacing, paragraph spacing, headings, question numbering, MCQ option orientation/spacing, marks alignment, headers/footers, page numbering, tables, images, equations, Urdu/Arabic/RTL typography, page breaks and special cases.
- `profiles/dawood_public_school/reference_layout_spec.json` is an observation/reference record, not an active formatting profile.
- The MCQ, structured Chemistry, and Urdu reference categories are separate. Urdu formatting remains pending until an appropriate approved Urdu reference is supplied.

## 8. Current release blockers

1. Staff invitations, account activation/deactivation, role assignment and session revocation workflow.
2. Complete RBAC matrix enforced by backend and database ownership checks.
3. Paginated, filtered job history and accurate dashboard summary endpoints.
4. Complete end-to-end worker workflow on live local infrastructure.
5. Production private object storage with per-tenant envelope encryption/KMS and key rotation.
6. Password reset, email verification, MFA recovery, session management and abuse/rate limiting.
7. Retention, deletion lifecycle and auditable deletion receipts.
8. Monitoring, structured operational metrics, alerting, backup/restore and incident runbooks.
9. Frontend complete workflow, responsive/accessibility QA and full build verification.
10. 5–10 concurrent-user test with measured results and two-tenant isolation.
11. Dependency/container scanning, threat review and independent security review.
12. Operational deployment configuration, secrets, TLS, migrations, rollback and recovery.

## 9. How to continue safely

1. Start with `CLAUDE_START_HERE.md` at the repository root.
2. Read `docs/PROFESSIONAL_COMPLETION_BLUEPRINT.md` and `docs/CLAUDE_CONTINUATION_MASTER_PROMPT.md` fully.
3. Inspect the current source and migration state before writing code. Do not trust this document over the source if they disagree; record and resolve the discrepancy.
4. Make one vertical slice at a time: API contract, migration if needed, service logic, authorization, tests, frontend integration, documentation.
5. Run targeted tests after each slice and the full relevant suite at the end.
6. Keep real exam papers out of tests, logs, screenshots, prompts and archives.
7. Update this build log with actual files changed, commands run, results and unresolved risks at every milestone.
8. Produce a new ZIP only after verifying it contains the intended project and no secrets, private papers, caches, build debris or virtual environments.
