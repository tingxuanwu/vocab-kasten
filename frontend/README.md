# VocabKasten frontend

React and TypeScript app built with TanStack Start, Router and Query, Vite and Tailwind CSS. It talks to the backend through the HTTP client behind the `VocabService` interface. For what the project is and how to set up everything, see the [root README](../README.md).

From the repository root, `make install` and `make run` do the common steps. Inside `frontend/`, with npm as the only package manager:

```sh
npm ci          # install dependencies
npm run dev     # dev server on http://localhost:8080, proxies /api to port 8000
npm test        # Vitest
npm run lint    # ESLint
npm run build   # production build
```

The backend must be running on port 8000 for the app to load data.

## Configuration

`VITE_API_BASE_URL` sets the base URL of the API. It defaults to `/api`, which the dev server proxies to the backend. Example override: `http://localhost:8000/api`.

## Structure of `src/`

- `routes/`: file-based routes (dashboard, vocabulary list and detail, review)
- `components/`: the app shell and UI components
- `services/`: `VocabService` types, the HTTP client (`http.ts`) and an in-memory test double (`mock.ts`)
- `hooks/`, `lib/`: shared hooks and helpers
- `test/`: component and flow tests
