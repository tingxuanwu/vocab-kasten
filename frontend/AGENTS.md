## Architecture
- All backend calls go through `src/services` (`VocabService` interface); UI never calls storage/APIs directly. `services/index.ts` selects the HTTP client (`http.ts`) that talks to the real backend.
- Scheduling rules live in the backend (`backend/app/services/scheduling.py`). `src/services/mock.ts` is an in-memory test double for component tests, not used by the app.
- The app is a client-only SPA (Vite and TanStack Router, no server rendering): `index.html` loads `src/main.tsx`, which renders the router from `src/router.tsx`. `npm run build` writes static files to `frontend/dist/`, which any static file server that falls back to `index.html` can serve. In development, Vite forwards `/api` to the backend on port 8000, because the HTTP client calls the relative `/api`.
- Repeat review sessions load complete entries through the service and snapshot them locally, independent of due dates, so replay remains available without changing queue eligibility.
