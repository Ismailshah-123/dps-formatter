# Milestone 2 report: production-grade product (2026-12-11)

Goal from the owner: a professional, SaaS-standard product with the full feature set, before the
formatting phase. Formatting rules were **not** changed (only Calibri 12 pt body/table is active);
no exam text is added, removed, rewritten or reordered. All test papers are synthetic.

## What was added
**Frontend (rebuilt on a design system)**: light/dark/system themes; grouped sidebar with
organisation chip and release-queue counter; top bar with command palette (Ctrl/Cmd+K or "/",
searches papers by name and jumps to pages/actions), notification bell, theme and user menus;
skeleton loaders, empty states, toasts, accessible dialogs (focus trap, Esc), breadcrumbs,
responsive tables that become cards on phones, skip link, reduced-motion support.
Pages: dashboard (greeting, KPI cards, 14-day upload chart, status breakdown, recent papers,
release queue), bulk upload (drag and drop, up to 20 files, real progress bars, live status per
file), papers (status tabs, search, centre filter, sortable columns, inline download), paper
detail (progress stepper, status banner, release decision dialog, verification report, file
integrity), release queue, staff directory (search, status tabs, invite/role dialogs, per-person
menu), My account (profile, notification e-mails, password with confirmation, active sessions
with per-device sign-out), organisation settings (general, workflow toggles, centres, security
posture), audit log (category tabs, readable event names, integrity check).

**Backend**
* Release approval (owner setting): verified papers wait until an approver of the same centre or an
  administrator releases them; nobody releases their own upload; decisions are audited; rejected
  papers can be re-decided; download returns 409 RELEASE_PENDING / RELEASE_REJECTED meanwhile.
* In-app notifications (ready, needs review, failed, waiting for release, released, not released).
* E-mail (optional SMTP): invitations/reset links and notification e-mails via a database outbox;
  the network-isolated worker never sends mail; per-user opt-out; never contains exam text.
* Account: PATCH /auth/me, GET/DELETE /auth/sessions (device, sign-in time, last activity).
* Dashboard summary adds 14-day trend and "awaiting your release" count.
* Migration 0010 (release columns, notifications table with FORCE RLS, session device info).
* HTTPS overlay `docker-compose.https.yml` (nginx TLS 1.2/1.3, HSTS, redirect, trusted real IP).

## Test results (exact, final code)
| # | Command | Result |
|---|---|---|
| T1 | `pytest tests -q` (PostgreSQL 16 running) | **259 passed**, 0 failed, 0 skipped, 1 warning (Starlette TestClient deprecation) |
| T2 | `ruff check .` | All checks passed |
| T3 | `npm run typecheck` / `npm test` / `npm run audit:source` / `npm run build` | pass / **12 of 12** / pass / pass (JS 305 KB, 93 KB gzip; CSS 32 KB) |
| T4 | `scripts/e2e_stack.py` on live Docker stack (real ClamAV), plain HTTP | **13 of 13 PASS** (8 users x 3 papers, release flow included); upload-to-ready median 758 ms, p95 923 ms |
| T5 | Same over HTTPS overlay (self-signed cert) | **13 of 13 PASS**; Secure/HttpOnly cookies, HSTS, HTTP->HTTPS 301, TLS 1.1 refused |
| T6 | Headless-Chrome walkthrough (`ui2.mjs`): setup+MFA, release toggle, bulk upload x3, command palette, invite, teacher on phone activates/uploads, owner gets notification and releases via dialog, teacher downloads, account sessions, audit integrity, dark mode | **15 of 15 steps PASS**; owner could not release own paper (correct); teacher does not see staff menu; only console messages are expected 401s from signed-out session probes |
New tests: release workflow + notifications, account/sessions, e-mail outbox with a local SMTP
sink (sent once, opt-out honoured, no document text), mailer unit tests, release access matrix,
three frontend contract tests.

## Remaining issues (honest list)
1. Formatting rules: only font/size; per-paper rules are the next phase.
2. Profile authors can approve their own formatting profile (release has separation of duties, profiles not yet).
3. E-mail sending verified against a local SMTP sink only; a real provider (e.g. Microsoft 365) is untested here.
4. HTTPS verified with a self-signed certificate; a real certificate/Let's Encrypt is untested here.
5. Rate limiter is per API process; worker engine runs in-process (container limits only).
6. No password-reset-by-email self-service (admin issues the link, which can now be e-mailed).
7. ClamAV signature updates not testable in this sandbox; no monitoring/alerting beyond health checks.
8. Command-palette search covers paper names only (not staff or audit).
