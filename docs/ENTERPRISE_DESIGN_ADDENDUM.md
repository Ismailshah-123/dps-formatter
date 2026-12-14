# Enterprise Design Addendum (Phase 0)

## Brief Summary
Reconciles the v0 design pack (`docs/baseline_v0/`) with the enterprise SaaS master prompt (`docs/MASTER_PROMPT.md`). v0 stays the baseline for content preservation; this addendum records what changed, the repo layout, the risk register, the acceptance-test matrix and the targets we will measure against.

## Detailed Summary
- **Kept from v0, unchanged:** format-only rule, no invented rules, fail-closed, no content in logs, deterministic engine, "automated content checks passed" wording.
- **Changed for SaaS:** multi-tenancy with database-enforced isolation, role-aware profile engine (many profiles per tenant, one per paper format), AI as non-authoring assistant, React + Vite frontend, containerised trust zones, audit chain, billing abstraction.
- **First tenant:** the design-partner exam centre. Confirmed rule so far: Calibri 12 pt (body and tables). Everything else is `tbd` until confirmed from sample papers (see `SAMPLE_INTAKE.md`).
- **Day 1 result:** engine (inspect/format/verify), profile schema, tenancy schema + RLS with real-Postgres isolation tests, API shell, worker runner, Compose/CI, web shell. See `PROGRESS.md`.

## 1. Conflicts resolved
| v0 said | Now | Why |
|---|---|---|
| Single centre, no tenancy | Tenants → centres → users, RLS on every tenant table | Needed to sell to more than one organisation safely |
| No LLM in core flow | AI only labels blocks / drafts rules / warns; never writes (docs/AI_ARCHITECTURE.md) | "Real AI" without risking content |
| React + Vite | React + Vite + TypeScript + Tailwind + shadcn/ui design config | Lean authenticated app workspace; supersedes ADR-005 for current delivery (ADR-012) |
| One profile | Many profiles per tenant, versioned, immutable once approved | Centre has 5–6 paper formats |
| Local volume only | Storage abstraction (S3-compatible), per-tenant keys (Day 2) | Enterprise data handling |
| Calibri 12 only | Role-aware rules; unconfirmed rules cannot be enabled (enforced in schema) | Scale to real formats without guessing |

## 2. Risk register (top items)
| # | Risk | Likelihood | Impact | Mitigation | Status |
|---|---|---|---|---|---|
| R1 | Formatting changes content | Low | Critical | Edit runs in place; I1–I7/S1/C1 verifier; fail closed | Built, tested incl. tamper tests |
| R2 | Cross-tenant data exposure | Low | Critical | RLS (FORCE) + non-owner app role + tests | Built, tested on Postgres 16 |
| R3 | Rules guessed wrong for a format | **High until samples arrive** | High | `tbd` status; survey tool; human approval | Waiting on samples |
| R4 | Hostile upload (zip bomb, XXE, macro) | Medium | High | Package validation before parse; sandbox runner | Built, tested; scanner (ClamAV) Day 2 |
| R5 | AI mislabels a block → wrong formatting | Medium | Medium | Gates, heuristic cross-check, human override | Designed (Day 5) |
| R6 | Prompt injection via paper text | Medium | Medium | Schema-only AI output, discard on violation | Designed (Day 5) |
| R7 | Content leaks into logs/analytics | Medium | High | Redaction filter, `repr` hiding, canary tests | Partly built; full canary test Day 7 |
| R8 | Print differs from screen (fonts/pagination) | High | Medium | Compare against printed samples; Carlito/Calibri note | Open: needs your printed samples |
| R9 | Billing provider unavailable for entity | Medium | Medium | `BillingProvider` interface + manual invoice | Day 4 |
| R10 | Scope too large for the schedule | High | Medium | Tier A/B split; cut features not safety | Active |

## 3. Acceptance-test matrix (v1.0 target)
| Area | Evidence required |
|---|---|
| Content preservation | I1–I7, S1, C1 pass on full synthetic fixture suite; tamper tests fail as expected |
| Tenancy | Cross-tenant read/write/update/delete/move all blocked; no-context = zero rows |
| Upload safety | Not-zip, traversal, bomb, encrypted, macro, template, XXE all rejected pre-parse |
| Determinism | Same input → identical bytes (same environment) |
| AI (Day 5) | Gate rejection tests, injection suite, AI-off parity, eval thresholds recorded |
| Print fidelity | Operator opens output in Word and compares with printed sample for each format |

## 4. Targets proposed (to be measured, not assumed)
- AI role classifier: macro-F1 and false-confident rate thresholds set after the gold set exists (proposal: macro-F1 ≥ 0.95, false-confident ≤ 1% on the synthetic gold set). **Not measured yet.**
- Processing time for a typical paper: p95 under 10 s (to be measured on real samples).
- Metadata RPO ≤ 15 min, RTO ≤ 4 h (deployment decision, Day 7).

## 5. Day 1 checklist
Monorepo ✔ · config/logging/errors ✔ · tenancy schema + RLS ✔ · engine spike → full engine ✔ · React + Vite shell ✔ · Compose + CI files ✔ (Compose untested: no Docker here) · docs ✔
