# Decisions (ADR log)

## Brief Summary
Short records of non-obvious choices, so they can be challenged and changed deliberately.

## Detailed Summary
Each entry: decision, reason, consequence.

- **ADR-001 Direct OOXML edits, not `python-docx` save.** Re-serialising everything risks incidental changes. Editing only content parts keeps all other parts byte-identical (check I5).
- **ADR-002 Explicit run/paragraph-mark properties, not style edits.** Targeted and reversible; avoids altering equations/RTL runs that inherit from styles. Consequence: more XML touched in content parts, but nothing outside them.
- **ADR-003 Baseline scope = body + tables only.** Only "Calibri 12" is confirmed; headers/footers/footnotes/text boxes are `tbd` and reported as warnings. Consequence: headings also become 12 pt under the baseline until role rules are confirmed.
- **ADR-004 `FORCE` RLS on all tenant tables except `tenants`.** The SECURITY DEFINER slug lookup runs as owner and must read `tenants` pre-login. The owner role is never used at runtime. Found by a failing test.
- **ADR-005 Next.js instead of React + Vite.** One codebase for marketing, pricing, onboarding and app.
- **ADR-006 AI off by default per tenant.** Consent recorded before any model sees tenant text.
- **ADR-007 Deterministic zip writing.** Fixed timestamps/attributes/entry order. Byte-identical output is guaranteed within one environment; zlib builds may differ across machines.
- **ADR-008 Complex-script runs untouched until confirmed.** Calibri cannot render Urdu/Arabic; blanket changes could harm print output.
- **ADR-009 Tenants sign in via organisation slug.** Avoids cross-tenant email lookups under RLS.
- **ADR-010 Billing behind an interface with manual-invoice mode.** Payment-provider availability depends on the operating entity's country.

- **ADR-011 Role maps select approved formatting rules only.** A role map cannot carry document text and the formatter remains deterministic; role-specific behavior is covered by synthetic regression tests. Consequence: AI role classification must still be schema-gated before the map can be trusted in a job.

- **ADR-012 React + Vite replaces Next.js for the authenticated workspace.** The product owner explicitly selected a React + Vite frontend for the current delivery. The existing Next.js shell was removed from the active build to avoid maintaining two frontends. The app now uses React Router, Vite, TypeScript, Tailwind and shadcn/ui New York configuration. This supersedes ADR-005 for the application workspace; marketing/SEO pages can be reconsidered separately if required.
