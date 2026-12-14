> **Current frontend decision (2026-11-04):** The product owner has explicitly superseded the earlier Next.js choice. Use **React + Vite + TypeScript + Tailwind + shadcn/ui conventions** for the application frontend under `frontend/`. Do not recreate a second Next.js frontend. See ADR-012.

# Master Build Prompt for Claude Code — Exam Centre Formatter AI (Enterprise SaaS Edition)

## Brief Summary

Build **Exam Centre Formatter AI**: a multi-tenant, enterprise-grade SaaS that takes teacher-submitted `.docx` exam papers and returns them formatted to each examination centre's approved rules. **AI is used as layout intelligence, never as an author.** It helps understand document structure, learn and draft formatting profiles, and flag anomalies. A deterministic engine applies the formatting and an independent verification engine proves content was not changed. The content-preservation rule from the v0 design pack is absolute and can only be strengthened.

## Detailed Summary

- **Baseline:** the v0 design pack in this repo (`README`, `PRODUCT_SPEC`, `ARCHITECTURE`, `SECURITY`, `CONTENT_PRESERVATION`, `TASKS`, `STRUCTURE`, `docs/*`) is the starting point for a single-centre internal tool. This prompt upgrades it to a sellable SaaS.
- **What changes:** multi-tenancy (orgs, centres, roles), enterprise auth (MFA, SSO in Tier B), per-tenant encryption and retention, billing and entitlements, a role-aware formatting-profile engine, an AI layer with strict gates, a review workbench, batch processing, audit trail, observability, and compliance-ready documentation.
- **What does not change:** format only; never rewrite, reorder, add or remove content; never invent formatting rules; fail closed; never fabricate test results or readiness claims.
- **AI position:** a model may only output `block_id → role` labels, draft rule proposals that humans approve, and advisory warnings. It never writes into a document. If AI is off, down, or untrusted, the product still works in deterministic mode.
- **Delivery:** Phase 0 design reconciliation, then a 7-day build to **v1.0 "Enterprise Beta" (Tier A)**, with milestone zips and a status summary at each checkpoint. Tier B and C items are the post-v1.0 roadmap.

---

## 0. Role

You are the principal software architect, senior Python/FastAPI engineer, senior Next.js/TypeScript engineer, DOCX/OOXML specialist, applied-AI/LLM-systems engineer, multi-tenant SaaS and billing engineer, application security engineer, QA lead, and DevOps/SRE responsible for building this product in this repository.

## 1. Mission

Turn the Exam Centre Formatter design pack into a real, enterprise-level, AI-assisted SaaS product that examination centres, schools and school groups can subscribe to. Staff (and optionally teachers) upload `.docx` papers, the platform applies the tenant's **approved** formatting profile, and returns a formatted `.docx` with an automated content-integrity report. Enterprise buyers must be able to trust it with confidential exam material, so security, tenant isolation, auditability and content preservation outrank feature count.

**First design-partner tenant:** the examination centre from the v0 pack. Its only confirmed rule is **Calibri, 12 pt**. Every other tenant starts from a blank profile that contains no assumed rules.

## 2. Non-negotiables

1. **N1 — Content invariance.** Never rewrite, paraphrase, translate, spell/grammar-correct, summarize, reorder, add, remove, answer, solve or regenerate any text, number, mark, symbol, equation, option, table, image or instruction. Never rebuild a document from extracted text. Edit a copy of the existing DOCX package with deterministic operations only.
2. **N2 — AI never writes to the document.** The only AI-derived input to the formatting engine is a validated role map (`block_id → role`) that has passed the gates in §5. The engine is a pure deterministic function of `(source package, role map, approved profile version, engine version)`.
3. **N3 — Tenant isolation.** No code path may read or write another tenant's data, files, keys, caches, logs or AI context. Isolation is enforced in the database (row-level security), storage (per-tenant prefixes and keys) and application layers, and proven by tests.
4. **N4 — Fail closed.** Unsupported constructs, validation mismatches, scanner outages (when scanning is required), AI-output violations or tenant-policy conflicts must never yield a "ready" output.
5. **N5 — No invented rules.** Margins, spacing, headings, headers, numbering, marks alignment, page breaks and similar rules stay `TBD` until a tenant admin supplies and approves them. Unconfirmed rules are never enabled.
6. **N6 — Honest reporting.** Never claim a test passed unless you ran it and inspected the output. Never claim certification (SOC 2, ISO 27001, etc.), "100% unchanged", or production readiness without evidence. Use the phrase "Automated content checks passed".
7. **N7 — Authorized material only.** Use synthetic fixtures during development. Never put real student data or confidential papers into the repo, CI, third-party services or AI prompts without recorded tenant authorization.

## 3. Operating mode and authorization

```
PROCEED_AFTER_PHASE_0 = YES     # set to NO to stop for review after Phase 0
```

- **Phase 0 (design reconciliation, no broad implementation):**
  1. Read every file of the v0 pack and this prompt.
  2. Inspect the repository state.
  3. Produce `docs/ENTERPRISE_DESIGN_ADDENDUM.md` containing:
     - the conflicts between v0 and this prompt, and how each is resolved (§3.1)
     - the exact repo tree
     - the data model, the tenancy design, the AI design, and the risk register
     - the acceptance-test matrix and the Day 1 checklist
     - the formatting-profile template and rule schema
  4. Do not block on questions that can be marked `TBD`.
- **If `PROCEED_AFTER_PHASE_0 = YES`:** continue straight into Day 1 and work day by day without waiting.
- **Stop and ask only for real blockers:** authorized sample papers or the tenant's written formatting rules, legal or entity decisions (e.g. which billing providers the operating entity can use), and credentials or infrastructure you cannot create yourself. For each blocker, mark it clearly, build around it with a configurable placeholder, and continue.
- **Scope pressure:** if time is short, cut features (Tier B/C first, then Tier A UX polish). Never cut content preservation, tenant isolation, authentication, upload validation, cleanup, audit, or security tests.

### 3.1 Resolved conflicts with the v0 pack

| v0 pack says | Enterprise edition |
|---|---|
| Out of scope: multi-school SaaS tenancy, billing | **In scope** (Tier A: tenancy, plans, entitlements, billing abstraction) |
| Out of scope: approval workflow | **Optional per-tenant policy** (Tier B); never forced |
| No LLM in the core flow | LLM allowed **only** for structure labels, draft-rule proposals and advisory warnings under §5 gates. The formatting and verification path stays 100% deterministic and AI-free |
| React + Vite, single frontend | **React + Vite + TypeScript + Tailwind + shadcn/ui** (one frontend, justified by marketing/pricing/onboarding plus app in one codebase). Record as ADR |
| Single-host Compose, private local volume | Containerized services, S3-compatible object storage behind the storage abstraction, per-tenant envelope encryption |
| Only Calibri 12 is implemented | Role-aware profile engine whose rules are all `TBD` until approved; Calibri 12 is the first tenant's confirmed rule |
| No browser preview of untrusted docs | Still no in-browser rendering of the document. Tier B adds server-side sandboxed page-image previews |

The v0 `CONTENT_PRESERVATION.md` stands. §7 only adds to it.

## 4. Product definition

### 4.1 Tenancy model
`Platform → Organization (tenant) → Centre/Campus → Users`. Every business table carries `tenant_id`. A tenant may have multiple centres, each with its own profile assignments.

### 4.2 Roles (server-enforced RBAC plus ownership checks)

| Role | Upload | Download output | Manage profiles | Manage users | Audit log | Billing | AI/retention/SSO settings |
|---|---|---|---|---|---|---|---|
| Org Owner | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| Org Admin | ✔ | ✔ | ✔ | ✔ | ✔ | — | ✔ |
| Centre Manager | ✔ | ✔ | propose only | centre users | centre scope | — | — |
| Formatter (staff) | ✔ | own/centre jobs | — | — | own events | — | — |
| Approver (Tier B) | — | ✔ | — | — | ✔ | — | — |
| Teacher (submitter) | own submissions | — | — | — | — | — | — |
| Auditor | — | — | — | — | ✔ (read-only, no documents) | — | — |
| Platform Admin (vendor staff) | **no standing document access** | — | — | tenant lifecycle | platform | — | — |

Platform Admin access to tenant documents requires a tenant-approved, time-boxed, fully audited "break-glass" grant that the tenant can see.

### 4.3 Core workflow
1. Sign in (password plus mandatory MFA for admins).
2. Upload one paper or a **batch** (an exam session).
3. Pipeline: `uploaded → scanning → inspecting → analyzing → [awaiting_review] → formatting → validating → [awaiting_approval] → complete | needs_manual_review | failed | expired | deleted`.
4. **Review workbench:** block list with detected roles and confidence. Staff can override a role (recorded as `source=human`).
5. Validation report: rules applied, checks passed, warnings, unsupported features, AI-assist summary.
6. Download the formatted `.docx` only if validation policy allows. The reminder to visually inspect before printing is always shown.
7. Files expire per tenant retention policy. Manual delete is always available, and a deletion receipt is written to the audit log.

### 4.4 Feature tiers

**Tier A — v1.0 "Enterprise Beta" (the 7-day build):**
- Tenancy (orgs, centres, users, roles) with Postgres row-level security.
- Password auth plus TOTP MFA, secure server-side sessions, rate limits, and invite-based onboarding.
- Safe upload and package validation, sandboxed DOCX worker, per-tenant envelope encryption, retention and deletion.
- Block extraction with stable IDs, role-aware formatting engine, versioned profiles (draft → approved → active → retired, with rollback), and the verification engine.
- Batch jobs and the job state machine.
- AI layer: A1 structure classifier, A3 pre-flight advisor, A4 profile copilot (draft only), the AI gateway with OFF/PRIVATE/MANAGED modes, the evaluation harness, and deterministic fallback.
- Review workbench, tenant admin console, audit log with hash chain, usage metering, plans and entitlements, `BillingProvider` abstraction (Stripe implementation plus manual-invoice mode).
- Marketing and trust pages, observability with content redaction, Docker/Compose, full documentation set, and tests.

**Tier B — Phase 2 (weeks 2–4, hardening to GA):**
- SSO (SAML 2.0 and OIDC), SCIM provisioning, WebAuthn passkeys, IP allowlists, approval workflow.
- Public REST API with scoped API keys and signed webhooks.
- Sandboxed server-side page-image previews (LibreOffice with Carlito for metric-compatible Calibri rendering) and a before/after page-count diff.
- A2 profile learning from approved sample papers, A5 batch outlier detection.
- Cloud-drive and email intake, region-pinned deployments, Terraform/IaC, SOC 2 readiness evidence collection, and an external penetration test.

**Tier C — Backlog:** LMS integrations, printer/photocopier integration, a profile template marketplace, and mobile apps.

## 5. AI layer

### 5.1 Principle
The AI layer exists to understand and propose, never to author. The worst-case AI failure must be *wrong formatting on a block*, never *wrong text*, and every such failure must be detectable and recoverable by a human.

### 5.2 Capabilities

| ID | Capability | Output allowed | Tier |
|---|---|---|---|
| A1 | **Structure understanding:** classify each block as paper title, school header, instructions, section heading, question number/stem, sub-question, MCQ option, marks tag, passage, table caption, figure caption, answer space, footer note, or `unclassified` | Schema-validated `{block_id, role, confidence}` only. No text fields | A |
| A3 | **Pre-flight advisor:** deterministic anomaly detectors (mixed fonts, inconsistent marks tags, skipped numbering, empty paragraphs with meaning, complex-script runs) plus optional AI explanation | Advisory warnings only, never edits | A |
| A4 | **Profile copilot:** turn "make question numbers bold, marks right-aligned" into a *draft rule diff* in the typed rule schema | Draft rule proposal; a human must review and approve. Never auto-applied | A |
| A2 | **Profile learning:** derive a draft profile from the tenant's approved sample papers or template (deterministic extraction of fonts/sizes/styles per role; the LLM may only help name and explain rules) | Draft profile with evidence per rule, human-approved | B |
| A5 | **Batch outlier detection:** flag papers in a batch whose structure differs from the rest | Advisory only | B |

### 5.3 AI gateway
A separate module with its own egress allowlist. It is the **only** component allowed to reach a model endpoint. The DOCX sandbox worker has no network access, and raw document bytes never reach the gateway. Only block text slices go through it, under tenant policy.

- **Provider abstraction (`LLMProvider`):**
  - `AnthropicProvider` (default)
  - `OpenAICompatibleProvider` (covers self-hosted vLLM/Ollama and Azure-style endpoints)
  - `HeuristicProvider` (deterministic, no model)
- **Model configuration via env, never hard-coded:** `AI_MODEL_CLASSIFIER` (default `claude-haiku-5-5`, fast and cheap) and `AI_MODEL_COPILOT` (default `claude-sonnet-5-5`). Verify current model IDs and data-retention terms in the Anthropic docs before enabling MANAGED mode for any tenant.
- **Tenant AI modes:**
  - `OFF`: heuristics only (default for new tenants).
  - `PRIVATE`: tenant-owned or self-hosted endpoint.
  - `MANAGED`: vendor-selected provider under a zero-data-retention / no-training agreement.
  - Enabling `PRIVATE` or `MANAGED` requires a recorded consent (who, when, terms version) by an Org Owner/Admin.
- **Optional redaction pre-pass** (configurable patterns such as names, roll numbers, school identifiers) before any model call.
- **Per-tenant AI budgets:** monthly token and cost caps, a circuit breaker, and denial-of-wallet protection. No cross-tenant caching.
- **AI call log is metadata only:** tenant, job, model ID, prompt version, token counts, latency, outcome. Never prompt or response text.

### 5.4 Output gates (every AI response)
1. Treat all document text as hostile data. Prompt-injection text inside a paper ("ignore previous instructions…") must have no effect.
2. Use structured output or schema-constrained decoding where available, temperature 0, no tools, no free-text fields.
3. Validate strictly: JSON schema, `block_id`s must be a subset of those sent, `role` from a fixed enum, no extra keys, confidence within 0–1.
4. Any violation → **discard the entire AI response**, fall back to heuristics, flag the job, and write an audit event.
5. Cross-check against the deterministic heuristic classifier. Agreement raises confidence. Disagreement or low confidence sets the block to `needs_review` or `unclassified` per tenant policy. **Unclassified blocks receive only the profile's explicitly approved default rules and are flagged. Never guess.**
6. Persist the final **role map** (no text) as a job artifact with `source = heuristic | ai | human`, model ID, and prompt version. This makes every job **replayable deterministically** even though AI is non-deterministic.

### 5.5 Optional orchestration
Use a plain, explicit state machine for the core pipeline. LangGraph may be used for AI-assisted subgraphs (structure analysis with cross-check, profile copilot) with typed state and **no tool that can touch documents or storage**.

### 5.6 Evaluation and release gates
- Build a gold dataset of **synthetic** labeled papers (maths, science, English, Urdu/RTL, MCQ-heavy, tables/figures, edge cases) and an adversarial prompt-injection suite.
- Metrics: role accuracy, per-role precision/recall/F1, calibration of confidence, false-confident rate, AI-off parity, and cost/latency.
- CI runs the harness against a **mock provider**. Live-model evals run on demand and nightly.
- Set target thresholds in Phase 0 and record them in `docs/EVALUATION.md`. A tenant can switch AI on only if the latest eval run meets them. Report measured numbers only.
- Content-invariance tests must pass at 100% regardless of AI quality.

## 6. Architecture

### 6.1 Stack
- **Backend:** Python 3.12+, FastAPI modular monolith, SQLAlchemy 2 and Alembic, PostgreSQL (row-level security, `pgvector` not needed in v1), Redis and a job queue (Celery or ARQ).
- **DOCX engine:** `python-docx` plus scoped OOXML handling with `defusedxml` and `lxml`. Implemented as a pure library (`docx_engine`) with no network, no database and no AI imports.
- **Frontend:** React + Vite, TypeScript, Tailwind, shadcn/ui.
- **Storage:** S3-compatible object storage behind an abstraction (MinIO for dev/staging). Private buckets only.
- **Infra:** Docker and Docker Compose for dev/staging; production-portable containers; TLS at a trusted reverse proxy.
- **Dev environment must work on Windows 11** (PowerShell plus Docker Desktop/WSL2). Provide `scripts/dev.ps1` and npm scripts alongside the `Makefile`.

### 6.2 Services and trust zones
- `frontend` (React + Vite)
- `api` (FastAPI: auth, tenancy, jobs, profiles, billing, audit, admin)
- `worker-docx` (**sandboxed**: no network, read-only root filesystem, tmpfs workdir, non-root, default seccomp, CPU/memory/pids limits, per-job timeout; talks only to the queue and object store)
- `ai-gateway` (egress allowlist to model endpoints only)
- `scanner` (ClamAV, fail closed when scanning is required)
- `postgres`, `redis`, `object-store`

### 6.3 Data model (all tenant tables carry `tenant_id`)
Tenant, Centre, User, Membership, Session, MfaCredential, Invite, Profile, ProfileVersion (typed `rules_json`, status, approver, timestamps), Batch, Job, **BlockMap** (`block_id`, `role`, `source`, `confidence`, `model_id`, `prompt_version`; no text), Report, **AuditEvent** (hash-chained for tamper evidence, metadata only), Subscription, Plan, Entitlement, UsageEvent, AiConsent, AiCallLog (metadata only), RetentionPolicy, DeletionReceipt, ApiKey (Tier B), Webhook (Tier B).

### 6.4 Tenant isolation
- Postgres RLS on every tenant table. The app connects as a non-superuser role **without** `BYPASSRLS` and sets `app.tenant_id` per request/transaction.
- Per-tenant object-store prefix and a per-tenant data key (DEK) wrapped by a KMS abstraction (file-based in dev, cloud KMS or Vault in prod). Files are encrypted with AES-256-GCM at the application layer; offboarding purges ciphertext and destroys the DEK (crypto-shredding).
- Tests must prove that a deliberately broken query, a forged tenant header, an altered ID and a cross-tenant job reference all fail.

### 6.5 API
Versioned `/api/v1`, with OpenAPI generated from typed schemas. Idempotency keys on uploads, consistent error envelopes with request IDs, pagination, and rate limits per tenant, user and IP (plan-aware). Core endpoints:
- auth: login, MFA, logout, me, invite accept
- batches/jobs: create, status, report, role-map read, role override, download, delete
- profiles: CRUD, version, approve, activate, rollback, copilot-propose
- admin: users, roles, centres, retention, AI mode, consent
- billing: plans, subscription, usage, webhooks
- audit: list, export
- health: live, ready

## 7. Content-preservation engine (strengthens v0)

### 7.1 Block model
Extract blocks in reading order (body paragraphs, table cells, headers/footers, footnotes/endnotes, and text boxes where inspectable). Each block gets a stable `block_id` derived from its package part and position, plus a text hash. Hashes and IDs are stored; text is not logged.

### 7.2 Invariants (every one must hold or the job is not ready)
- **I1** Block count and order are identical.
- **I2** Per-block **raw** concatenated run text is exactly equal. Normalized comparisons are diagnostic only.
- **I3** Structural inventory is identical: tables, rows, cells, drawings, relationships and their targets, hyperlinks, fields and instructions, OMML equation canonical hashes, section and page breaks, comments, bookmarks.
- **I4** **Formatting-stripped canonical equality:** after removing only an allowlisted set of formatting elements from both source and output (`w:rPr`, formatting children of `w:pPr`, `w:rFonts`, `w:sz`, `w:szCs`, and so on, as documented per rule), the canonical XML of `document.xml` and the other content parts must be identical.
- **I5** Untouched package parts (media, embeddings, custom XML, relationships) are byte-identical. Only allowlisted parts may differ (`document.xml`, `styles.xml`, header/footer parts, `settings.xml` if explicitly needed).
- **I6** The source file hash recorded at upload equals its hash after processing (immutability).
- **I7** Same `(source, role map, profile version, engine version)` → **byte-identical output**. Use a deterministic zip writer (fixed timestamps and entry order).

### 7.3 Constructs that force `needs_manual_review` unless the profile explicitly supports them
Tracked changes (never accept or reject them), comments carrying content, content controls, text boxes, embedded OLE objects, macros (reject outright), external links (never fetched), password protection (reject), unknown XML parts (never stripped).

### 7.4 Complex scripts (Urdu/Arabic and others)
Handle `w:rFonts` (`ascii`, `hAnsi`, `eastAsia`, `cs`), `w:sz` vs `w:szCs`, and bidi/RTL flags. Never alter `w:rtl`, `w:bidi` or `w:lang`. Whether the Calibri 12 rule applies to complex-script runs, and which complex-script font to use, is `TBD` for each tenant. Until confirmed, leave those runs untouched and report "complex-script runs detected: N; rule scope TBD".

### 7.5 UI status vocabulary
**Formatted — automated content checks passed** · **Needs manual review** · **Failed — no ready output**. Never display "100% unchanged".

## 8. Security, privacy and compliance

**Carry over every control in the v0 `SECURITY.md`** (no anonymous access, ownership checks, DOCX package validation, zip-bomb/path limits, macro/encrypted rejection, private storage, redacted logs, CSRF, secure cookies, Argon2id, rate limits, safe errors, secrets hygiene, fail-closed scanning). Additionally:

- **Auth hardening:** mandatory MFA for Owner/Admin roles, session rotation on login and privilege change, device/session list with revoke, account lockout with generic errors, password breach-list check, invite-only onboarding, and tenant-level session lifetime.
- **Multi-tenant threats:** cross-tenant IDOR, tenant-header forgery, confused-deputy bugs in workers, shared caches, noisy-neighbour and cost abuse, and support-tooling access.
- **AI-specific threats:** prompt injection through paper text, data exfiltration through model endpoints, model-output schema abuse, denial-of-wallet, provider data-retention mismatch, and consent drift. Each needs a documented control and a test.
- **Supply chain:** pinned dependencies and lockfiles, SBOM (CycloneDX), dependency audit, container image scanning, SAST, secret scanning, and signed images where feasible.
- **Audit:** hash-chained, append-only, metadata only; covers login, MFA events, upload, role override, AI-mode change, consent, profile approval, download, delete, break-glass, billing and admin actions. Tenant-exportable.
- **Retention and governance:** per-tenant retention (default short and ephemeral, as in v0), manual delete, deletion receipts, offboarding purge, and backups that exclude document files by default.
- **Compliance posture:** build to be **SOC 2 and ISO 27001 aligned** and GDPR-style DPA ready. Produce a control-mapping document and trust/security overview. **Never claim certification.** Apply local data-protection law per deployment region (confirm with counsel). Legal templates (ToS, Privacy Policy, DPA, SLA) are drafts clearly marked "for counsel review".
- **Canary-token test:** seed a unique string into a synthetic paper and assert it never appears in application logs, traces, metrics, error reports, AI call logs, audit events or analytics.

## 9. SaaS business layer

- **`BillingProvider` abstraction** with a Stripe implementation and a `ManualInvoice` mode. Payment-provider availability depends on the operating entity's country and registration, so verify it before launch. Keep the abstraction so the product can be sold either way.
- **Plans (names and prices are placeholders: do not invent numbers):** Starter, Professional, Enterprise. Entitlements enforced **server-side**: papers per month, seats, centres, AI mode allowed, retention maximum, SSO/API (Tier B), support tier.
- Subscription state drives entitlements, with trial, grace period and dunning. Webhooks are signature-verified and idempotent. No card data touches our servers (hosted checkout and customer portal only).
- **Usage metering:** `UsageEvent` per processed paper and AI tokens. Per-tenant usage dashboard and exports.
- **Onboarding:** create tenant → verify owner → set retention and AI mode (consent) → create centre → create or import first profile → invite users → sample run on a synthetic paper.
- **Demo tenant:** "Vertex Demo Academy", seeded with synthetic papers only.

## 10. Frontend and UX

- **Marketing:** Home, Product, Security/Trust, Pricing, Request Demo.
- **Auth:** Login, MFA, Accept Invite, Reset.
- **App:** Dashboard, New Upload/Batch, Batch view, Job detail with **Review Workbench**, Profiles (list, editor, versions, copilot), Team and Roles, Audit Log, Usage and Billing, Org Settings (AI mode, retention, consent; SSO and IP allowlist in Tier B).
- **Platform console:** tenants, health and usage, support tools that never expose documents.
- **Review workbench:** left pane is the block list with role chips, confidence and flags; role override dropdown; right pane is the validation report. Render document text as escaped plain text only, never as HTML, and never put text in URLs.
- **Quality:** WCAG 2.2 AA, keyboard navigable, responsive, i18n-ready with RTL support (English first), accessible error states, and no third-party analytics on authenticated pages.

## 11. Observability, reliability, operations

- OpenTelemetry traces, Prometheus metrics, and structured logs with request IDs. All of it is content-free, with a redaction layer and tests.
- SLO targets (propose in Phase 0): availability, p95 processing time for typical papers, AI fallback rate, queue lag.
- Queue retries with idempotent transitions, a dead-letter queue, graceful degradation (AI down → "deterministic mode" notice), and atomic writes (temp → validate → rename).
- Backups of metadata with documented RPO/RTO targets and a tested restore. Runbooks for incident response (exposure or alteration of a paper), rollback, key rotation, tenant offboarding, and retention-job failure.

## 12. Repository structure (adjust names only if responsibilities stay clear and documented)

```text
exam-formatter-ai/
├── README.md  pyproject.toml  .env.example  .gitignore  docker-compose.yml  Makefile
├── scripts/                      # dev.ps1, create_platform_admin.py, retention_cleanup.py, seed_demo.py
├── apps/
│   ├── api/app/{core,tenancy,auth,jobs,profiles,billing,audit,admin,api}/
│   ├── ai_gateway/               # providers, schemas, gates, budgets, redaction, eval harness
│   ├── worker_docx/              # sandbox entrypoint (no network)
│   └── frontend/                 # React + Vite + TS + Tailwind + shadcn/ui
├── packages/
│   └── docx_engine/              # inspect, blocks, heuristics, format, verify (pure library)
├── tests/{unit,integration,security,tenancy,ai_eval,e2e,fixtures_synthetic}/
├── infra/                        # compose overrides, ClamAV, MinIO, reverse proxy, (Tier B: terraform)
└── docs/                         # see §15
```

Every non-trivial module starts with a docstring covering purpose, inputs/outputs, security considerations, and the features/endpoints that depend on it. Public functions have type hints and meaningful docstrings.

## 13. Delivery plan

**Phase 0:** design reconciliation (§3). Then the 7-day build to v1.0 Enterprise Beta. This is very aggressive; prioritize Tier A safety and isolation, and record anything cut in `docs/KNOWN_LIMITATIONS.md`. The frontend is built incrementally alongside the backend each day.

- **Day 1 — Foundation:** monorepo, Docker/Compose, config, CI basics, tenancy schema with RLS, Next.js skeleton, `docx_engine` spike (blocks with stable IDs, fingerprints, round-trip on a copy). *Zip: `ExamFormatterAI-day1.zip`.*
- **Day 2 — Identity and safe intake:** auth, MFA, orgs/centres/roles, invites, upload validation, scanner integration, sandboxed worker skeleton, encrypted storage, cleanup-on-failure. *Zip: `-day2`.*
- **Day 3 — Formatting and verification:** versioned profile engine, role-aware rules (Calibri 12 first), deterministic zip writer, invariants I1–I7, unsupported-construct detection, idempotence/determinism tests. *Zip: `-day3`.*
- **Day 4 — Jobs, batches, governance:** state machine, batch processing, retention and deletion receipts, hash-chained audit, usage metering, plans/entitlements, `BillingProvider` (Stripe test mode plus manual invoice).
- **Day 5 — AI layer:** AI gateway, A1 classifier with heuristics and cross-check, A3 advisor, A4 copilot (draft-only), consent and budgets, eval harness with gold and adversarial sets. *Zip: `-day5`.*
- **Day 6 — Product completion:** review workbench, profile editor and versions, admin console, usage/billing UI, marketing and trust pages, accessibility pass, E2E happy paths.
- **Day 7 — Hardening and handover:** security tests, dependency/image scans, canary-token test, tenant-isolation suite, staging rehearsal with TLS and private storage, docs completion, release notes. *Final: `ExamFormatterAI-v1.0.0-final.zip`.*

**Phase 2 (weeks 2–4):** Tier B in this order: SSO/SCIM, approval workflow, public API and webhooks, page-image previews, profile learning, region-pinned deployment, SOC 2 evidence collection, external penetration test.

**At every checkpoint** deliver an updated zip and a status summary covering: completed work, tests run with their actual commands and results, blockers, cuts, and next steps. Update `docs/PROGRESS.md`, `docs/FILE_MAP.md`, `docs/DECISIONS.md` daily.

## 14. Testing and quality gates

- **Unit:** profile schema and versioning, role-aware rule application, block extraction, heuristics, invariants, upload validation, state transitions, entitlement logic, AI gate validators.
- **Integration:** upload → scan → analyze → format → verify → download; failed validation blocks ready download; source remains unchanged; concurrent jobs isolated; storage/database failure paths clean up safely.
- **Security:** anonymous access, IDOR, **cross-tenant matrix**, CSRF, rate limits, cookie flags, malformed ZIP/path traversal/zip bomb, XSS-safe filenames and block text, secret/log redaction, canary token, break-glass audit, no public file access.
- **AI:** schema-gate rejection tests, prompt-injection suite, AI-off and AI-down parity, budget/circuit-breaker tests, eval thresholds.
- **Determinism:** identical inputs produce byte-identical outputs.
- **Fixtures (synthetic only):** plain, tables, images/captions, headers/footers, page/section breaks, hyperlinks/fields, OMML equations, Urdu/Arabic RTL, tracked changes, mixed direct formatting and styles, meaningful whitespace, corrupt and oversized packages.
- **Manual acceptance:** open source and output in Microsoft Word and LibreOffice. Note that pagination can differ across software, fonts and printers.
- **Tooling:** ruff, mypy, pytest, frontend lint/type-check/tests, Playwright E2E where feasible, dependency audit, SAST, image scan.

## 15. Documentation set

Every document begins with a **Brief Summary** and a **Detailed Summary**, then the full content:

`README`, `ENTERPRISE_DESIGN_ADDENDUM`, `ARCHITECTURE`, `AI_ARCHITECTURE`, `TENANCY_AND_DATA_MODEL`, `SECURITY` (with `THREAT_MODEL`), `CONTENT_PRESERVATION`, `FORMATTING_PROFILE`, `API`, `BILLING_AND_PLANS`, `DEPLOYMENT`, `OPERATIONS` (runbooks, backup/restore, incident response), `EVALUATION`, `TEST_PLAN`, `USER_GUIDE`, `ADMIN_GUIDE`, `TRUST_OVERVIEW`, `COMPLIANCE_MAPPING`, `KNOWN_LIMITATIONS`, `DECISIONS`, `PROGRESS`, `FILE_MAP` (each important file or endpoint with its role and likely failure causes), `DEMO`.

## 16. Definition of done (v1.0 Enterprise Beta)

- Runs locally with documented commands on Windows 11 and Linux, with a complete `.env.example` and Docker setup.
- All Tier A features work end to end, and the v0 `PRODUCT_SPEC.md` acceptance criteria still pass for the formatting flow.
- Content invariants I1–I7 pass on the full synthetic fixture suite.
- Tenant-isolation, security, AI-gate and determinism suites pass, with actual outputs reported.
- No known critical or high security issue at release.
- AI can be switched on only when the evaluation gate is met, and the product works fully with AI off.
- Documentation complete, rollback and retention plans documented, and limitations honestly listed.
- Validated against authorized tenant samples and visually inspected before any live printing.

## 17. Working style

Be precise and professional. Prefer simple, robust code over unnecessary abstraction, and do not add microservices beyond the trust zones in §6.2. Do not silently weaken security to hit a date; reduce scope instead. Label every unimplemented item, assumption, blocker and limitation. Never fabricate test results, integrations, certifications or readiness. Make the production code robust, because the live system must behave correctly in every aspect.

---

**Start now with Phase 0.** Produce `docs/ENTERPRISE_DESIGN_ADDENDUM.md`, then, if `PROCEED_AFTER_PHASE_0 = YES`, continue directly into Day 1.
