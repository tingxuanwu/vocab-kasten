# VocabKasten frontend

React and TypeScript single-page app built with TanStack Router and Query, Vite and Tailwind CSS. It renders only in the browser. It talks to the backend through the HTTP client behind the `VocabService` interface. For what the project is and how to set up everything, see the [root README](../README.md).

From the repository root, `make install` and `make run` do the common steps. Inside `frontend/`, with npm as the only package manager:

```sh
npm ci          # install dependencies
npm run dev     # dev server on http://localhost:8080, proxies /api to port 8000
npm test        # Vitest
npm run lint    # ESLint
npm run build   # static production build in dist/
npm run preview # serves dist/ on http://localhost:4173, also proxies /api to port 8000
```

The backend must be running on port 8000 for the app to load data.

## Build output

`npm run build` (or `make build` from the root) writes a static site to `frontend/dist/`: `index.html`, the hashed JavaScript and CSS in `dist/assets/`, and the files from `public/` (`favicon.ico`, `robots.txt`). Nothing runs on a server. Any static file server can serve the folder if it answers unknown paths such as `/vocabulary/3` with `index.html`, so the router can show the page; `npm run preview` does that. The asset paths start with `/assets/`, so the site must be served at the root of its domain.

## Configuration

`VITE_API_BASE_URL` sets the base URL of the API. It defaults to `/api`, which the dev server proxies to the backend. Example override: `http://localhost:8000/api`.

## Structure of `src/`

- `main.tsx`: the browser entry, loaded by `index.html`; `router.tsx` creates the router and its query client
- `routes/`: file-based routes (dashboard, vocabulary list and detail, review)
- `components/`: the app shell and UI components
- `services/`: `VocabService` types, the HTTP client (`http.ts`) and an in-memory test double (`mock.ts`)
- `hooks/`, `lib/`: shared hooks and helpers
- `test/`: component and flow tests
