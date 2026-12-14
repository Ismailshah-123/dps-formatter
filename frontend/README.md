# Exam Centre Formatter — React + Vite workspace

A responsive React/TypeScript frontend for the Exam Centre Formatter API. The interface uses a shadcn-inspired visual system (neutral surfaces, compact controls, semantic status pills, accessible focus states) with Tailwind CSS utilities available for extension. UI primitives are deliberately kept local so the frontend does not depend on a remote component registry at build time.

## Requirements

- Node.js 20.19+ or 22.12+
- npm 10+
- FastAPI backend running separately (default `http://localhost:8000`)

## Run locally

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:5173`.

Set `VITE_API_BASE_URL` in `.env.local` to the backend origin. `VITE_*` values are public browser configuration only; never place credentials, API keys, database URLs or signing secrets in them.

## Build

```powershell
npm run typecheck
npm run build
npm run preview
```

## Connected API contract

The frontend calls the existing backend routes only:

- `GET /health/ready`
- `POST /api/v1/auth/bootstrap`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/mfa/setup`
- `POST /api/v1/auth/mfa/verify`
- `POST /api/v1/auth/logout`
- `GET /api/v1/organization`
- `GET /api/v1/centres`
- `GET|POST /api/v1/profiles`
- `POST /api/v1/profiles/{version_id}/approve`
- `POST /api/v1/profiles/{version_id}/activate`
- `POST /api/v1/jobs/upload`
- `GET /api/v1/jobs/{job_id}`
- `GET /api/v1/jobs/{job_id}/download`

All requests use cookie credentials. Mutating requests attach the readable `exam_csrf` cookie as `X-CSRF-Token`. The browser never receives or stores the HttpOnly session token.

## Known backend contract gaps (intentionally not faked)

1. No paginated `GET /api/v1/jobs` endpoint exists yet. Paper history therefore uses a job-ID lookup from the upload receipt; it does not show invented records or metrics.
2. No API exists for queue metrics, notification preferences, member management, or editing retention/AI-consent settings. Those controls are shown as read-only facts rather than pretend toggles.
3. The current backend's `GET /api/v1/auth/me` is used to restore an existing cookie session. Authentication failures lead to the sign-in screen.
4. Bootstrap abuse controls/rate limiting and a production-grade initial-owner onboarding flow remain backend release gates.

## Product safety rules represented in the UI

- Confirmed formatting rule: Calibri 12 pt only.
- All other centre formatting rules remain TBD until explicitly approved.
- AI defaults to off and must never write exam document content.
- Original source files are not edited in place.
- Download is enabled only when the backend returns a completed job with a `ready` report and output hash; the backend independently checks the output hash again.
- A successful check summary is not described as a guarantee of perfect preservation.

## shadcn/ui note

This implementation follows shadcn/ui visual conventions but does not claim that generated shadcn components were installed. Local semantic primitives are used for a reproducible build. To adopt the official shadcn CLI later, initialize it against this Vite/Tailwind project and migrate components incrementally.

The project includes `components.json` with the shadcn/ui **New York** style and Vite alias configuration. Current UI components use a small local semantic styling layer with shadcn-inspired spacing, borders, controls and cards; the official shadcn component generator has not yet been run, so this package does not misrepresent generated Radix-based components as installed.


## Dawood Public School branding and access UX

The interface retains the Dawood Public School emblem cropped from the supplied examination scan (`public/dawood-emblem-scan.png`). This is a low-resolution scan-derived asset, not a clean official master logo. Replace it with the school's official transparent PNG/SVG when supplied; keep the same filename or update the `BrandEmblem` component. The frontend does not invent a replacement crest.

Navigation is role-aware for organization administrators and centre managers. The backend remains the authorization authority; hiding a link is not a security boundary. The API client reacts to expired/invalid sessions, and sign-out is synchronized across same-origin tabs without broadcasting credentials or tokens.

## Concurrency and production security status

The interface is designed to support multiple independent authenticated browser sessions, but 5–10 concurrent-user reliability is not certified by a frontend build or source tests. Before production, run the backend/PostgreSQL integration suite and a controlled 10-user test using separate test accounts and synthetic documents. Verify tenant isolation, queue retries, duplicate submission behavior, rate limits, session revocation, backup/restore, retention deletion, and storage encryption.
