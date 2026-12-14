# Reference Design Review

## Reference used
The requested `financial-agent-` frontend was inspected at its public `AppShell.tsx`, `Dashboard.tsx`, `styles.css`, and `package.json` raw GitHub files. This is a visual/interaction reference, not a request to copy financial domain logic.

## Patterns adopted
- Fixed dark navy sidebar with a compact brand lockup and clear active navigation state.
- Sticky, translucent top bar with breadcrumb and an explicit service readiness indicator.
- Systematic design tokens, restrained shadows, moderate corner radii, white cards on a cool gray background, and blue semantic accents.
- KPI cards, attention banner, grouped dashboard panels, empty states, and responsive mobile navigation drawer.
- Honest unavailable/loading states rather than inventing business metrics.

## Product-specific adaptations
- Exam-paper concepts replace finance concepts: upload, paper history, formatting profiles, format standard, and integrity checks.
- The dashboard and history do not show fake paper names or statuses.
- The backend indicator explicitly states that the formatter API is not connected.
- Content preservation remains the main release gate; only Calibri 12 pt is currently marked confirmed.

## QA truth
The design/source changes have been made, but dependency installation and browser-based verification are still required. Do not treat the app as production-ready until `npm run typecheck`, `npm run lint`, `npm run build`, component tests, end-to-end tests, and accessibility checks pass in a dependency-enabled environment.
