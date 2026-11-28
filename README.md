# VocabKasten

[![CI](https://github.com/tingxuanwu/vocab-kasten/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tingxuanwu/vocab-kasten/actions/workflows/ci.yml)

A personal vocabulary notebook for people learning German: save a word the moment you meet it, add the meaning later, and review it with simple spaced repetition.

VocabKasten is a web app with a React frontend and a FastAPI backend that stores everything in a local SQLite file, or in PostgreSQL.

## What it does

The core idea is frictionless capture: you can save a German word or phrase without knowing its meaning yet and complete the entry later. It is for anyone learning German. The interface and the meanings are in English.

- Capture German words and phrases by typing or pasting. An entry without a meaning is kept as incomplete.
- Add or edit an English meaning and optional learning details later.
- Browse, search, edit and delete entries.
- Review flashcards for entries that have a meaning, answering **Again** or **Remembered**. A rule-based spaced-repetition schedule decides when each entry is due next.
- See a weekly dashboard with your review activity.

Not part of the MVP (see [`_docs/spec.md`](_docs/spec.md), section 4): AI-generated meanings or examples, user accounts and authentication, other interface languages, audio features, browser extensions, reminders, and cloud deployment. A Docker image was added after the MVP; see [Run with Docker](#run-with-docker).

## Tech stack

- Frontend: React, TypeScript, TanStack Router and Query, Vite, Tailwind CSS, Vitest. A single-page app that renders in the browser. Package manager: npm.
- Backend: Python, FastAPI, Pydantic, SQLAlchemy, SQLite or PostgreSQL (psycopg), pytest. Dependencies are managed with [uv](https://docs.astral.sh/uv/).

## Architecture

The browser calls `/api` on the frontend dev server (port 8080), and the Vite dev server forwards those requests to the backend on port 8000 (`frontend/vite.config.ts`). All frontend data access goes through the `VocabService` interface in [`frontend/src/services`](frontend/src/services), implemented by an HTTP client. The scheduling rules (intervals and due dates) live in the backend, in [`backend/app/services/scheduling.py`](backend/app/services/scheduling.py).

```
browser -> :8080 (Vite dev server) --/api--> :8000 (FastAPI) -> SQLite file
```

In the Docker image there is no dev server: FastAPI serves both the API and the built frontend from one origin.

```
browser -> :8000 (FastAPI: /api, and frontend/dist/ for everything else) -> SQLite file in a volume
```

With Docker Compose, the same image talks to PostgreSQL in a second container, on a network only the two containers share:

```
browser -> :8000 (app container) --db:5432--> PostgreSQL container -> volume pgdata
```

## Quick start

Prerequisites:

- GNU make
- [uv](https://docs.astral.sh/uv/); see the Setup section of [`backend/README.md`](backend/README.md) for how to install it. uv downloads the Python version the backend needs (`backend/.python-version`).
- Node.js with npm

From the repository root:

```sh
make install
make run
```

Then open http://localhost:8080. The database starts empty (there is no seed data) and is created at `backend/data/vocabkasten.db` when the backend starts. Press Ctrl-C to stop both servers.

The ports are fixed: the backend uses 8000 and the frontend uses 8080.

`make build` writes the frontend as a static site to `frontend/dist/` (`index.html`, hashed assets in `assets/`, `favicon.ico`, `robots.txt`). The backend serves it when `VOCABKASTEN_FRONTEND_DIR` points at it (see [`backend/README.md`](backend/README.md), "Serving the built frontend"), which is what the Docker image does.

| Command | What it does |
| --- | --- |
| `make help` | Show this list of targets |
| `make install` | Install backend (uv sync) and frontend (npm ci) dependencies |
| `make run` | Start backend and frontend together; Ctrl-C stops both |
| `make run-backend` | Start the API on http://localhost:8000 |
| `make run-frontend` | Start the dev server on http://localhost:8080 (proxies /api to port 8000) |
| `make test` | Run backend tests (pytest), then frontend tests (vitest); fail if either fails |
| `make test-e2e` | Run the Playwright end-to-end tests (`e2e/`) against their own docker compose stack; needs Docker |
| `make test-integration` | Run the integration tests (`integration/`) against their own docker compose stack; needs Docker |
| `make lint` | Run frontend lint (eslint), then the type check (tsc); fail if either fails |
| `make build` | Build the frontend |
| `make docker-build` | Build the Docker image `vocabkasten` (frontend and backend in one image) |
| `make docker-run` | Run the Docker image on http://localhost:8000, data in the volume `vocabkasten-data`; Ctrl-C stops it |
| `make compose-up` | Start Postgres and the app with docker compose on http://localhost:8000 (needs `.env`); Ctrl-C stops both |
| `make compose-down` | Remove the compose containers; the data stays in the volume (`docker compose down -v` deletes it) |

## Run with Docker

Prerequisite: Docker. Nothing else; Node, Python and uv are only used inside the build.

```sh
docker build -t vocabkasten .
docker run --rm -p 8000:8000 -v vocabkasten-data:/data --name vocabkasten vocabkasten
```

or `make docker-build` and `make docker-run`. Then open http://localhost:8000.

- The [`Dockerfile`](Dockerfile) has two stages. A Node stage builds the frontend, and only its `dist/` folder is copied into the Python stage, which runs the backend with uvicorn as a non-root user. The final image is about 280 MB.
- The SQLite database is `/data/vocabkasten.db` in the named volume `vocabkasten-data`. It is separate from the development database, and it survives when the container is removed. `docker volume rm vocabkasten-data` deletes it.
- Stop the app with Ctrl-C, or `docker stop vocabkasten` from another terminal.
- Settings have defaults in the image (`VOCABKASTEN_DATABASE_URL`, `VOCABKASTEN_FRONTEND_DIR`). Override them with `docker run -e NAME=value`.
- Rebuild after changing code: the image is a snapshot. Dependency installs are cached, so a code-only rebuild takes seconds.
- [`.dockerignore`](.dockerignore) is an allowlist: only the backend code, its dependency files and the frontend sources are sent to the build, never `node_modules`, databases or `.env` files.
- The image has a health check: the container counts as healthy once `GET /api/dashboard` answers, which also reads the database. `docker ps` shows `(healthy)`.

## Run with Docker Compose (PostgreSQL)

[`docker-compose.yaml`](docker-compose.yaml) runs the app on PostgreSQL: a `db` service (`postgres:17-alpine`) and an `app` service (the image above).

```sh
cp .env.example .env      # once; then set your own password in .env
docker compose up --build
```

or `make compose-up`. Then open http://localhost:8000. Ctrl-C stops both containers.

- **Settings:** [`.env.example`](.env.example) lists `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. Your `.env` is git-ignored, so the real password is never committed. Compose builds the app's database URL from the same values, and stops with a message if one is missing. Use only letters, digits, `-` and `_` in the password, because it ends up inside a URL.
- **Start order:** Postgres has a health check (`pg_isready`), and the app only starts once Postgres accepts connections. `docker compose up -d --wait` returns once both are healthy.
- **Data:** in the named volume `pgdata`, separate from the SQLite databases. `docker compose down` removes the containers and keeps the data. `docker compose down -v` also deletes the data.
- **The password only applies when the volume is created.** To change it later, change it in Postgres too (`ALTER USER`), or start over with `docker compose down -v`.
- **Ports:** only the app is published (8000). Postgres isn't reachable from your machine, only from the app. For a SQL shell: `docker compose exec db psql -U vocab -d vocabkasten` (your user and database from `.env`).
- **Rebuild after changing code:** `docker compose up --build`.

## API and configuration

[`openapi.yaml`](openapi.yaml) is the API contract, and a backend test (`backend/tests/test_contract.py`) checks it against the schema FastAPI generates. While the backend runs, interactive documentation is at http://localhost:8000/docs.

Everything is configured with environment variables, mainly `VOCABKASTEN_DATABASE_URL` (a SQLite file by default, or PostgreSQL). All of them are described in the Configuration sections of [`backend/README.md`](backend/README.md#configuration) and [`frontend/README.md`](frontend/README.md#configuration).

## Testing

```sh
make test                      # backend and frontend
cd backend && uv run pytest    # backend only
cd frontend && npm test        # frontend only
make lint                      # ESLint and tsc --noEmit
make test-e2e                  # Playwright end-to-end tests on their own compose stack (same as: cd e2e && npm test)
make test-integration          # the Docker image on PostgreSQL, with docker compose (integration/)
```

The backend has unit tests for the scheduling rules with a fixed clock, API integration tests that each use their own temporary SQLite file, a contract test that compares `openapi.yaml` with the generated schema, and a test of the delete cascade. The same backend tests also run on PostgreSQL when `VOCABKASTEN_TEST_DATABASE_URL` is set; see [`backend/README.md`](backend/README.md), "Test". The frontend has Vitest tests of the HTTP client, the components, and the error page shown when a page fails. The testing standards are in [`_docs/testing-standards.md`](_docs/testing-standards.md).

End-to-end tests with Playwright live in their own package, `e2e/`, beside `backend/` and `frontend/`. Four journeys (capture then complete a word, review a due card, Again versus Remembered, delete updating the list and the dashboard), an axe accessibility scan of the four pages, and routing checks (a page opened by its URL or reloaded shows its own title and current navigation link; an unknown URL shows the 404 page) run in Chromium against the Docker image (backend and built frontend) on PostgreSQL. `make test-e2e` (or `cd e2e && npm test`, or one test with `npx playwright test -g "<name>"`) builds the image as `vocabkasten-e2e` and starts its own compose stack: `docker-compose.yaml` plus the test-only `docker-compose.test.yaml` and `docker-compose.e2e.yaml`, project `vocabkasten-e2e`, throwaway credentials from `integration/compose-test.env`, app on `127.0.0.1:18100`. Every run starts on a fresh stack and an empty database, and the stack is always removed with `down -v` afterwards, also after failures and Ctrl-C. It never touches your `.env`, your compose stack, its volume or your `vocabkasten` image, so it can run next to `make run`, `make compose-up` and `make test-integration`. Set `VOCABKASTEN_E2E_PORT` to use another port (8000 is refused), or `VOCABKASTEN_E2E_KEEP=1` to keep the stack for debugging; the run then prints how to remove it. The suite only ever runs against this throwaway stack: before the first test it checks that the base URL is the port the `vocabkasten-e2e` app publishes, since every test deletes all entries. It needs Docker with the compose plugin, uv, and once: `cd e2e && npm ci && npx playwright install chromium` (add `--with-deps` if system libraries are missing); not `make install`, since the image builds the backend and frontend itself. The backend's time is moved forward through a test-only clock offset file in a new folder that is bind-mounted read-only into the app (`VOCABKASTEN_CLOCK_OFFSET_FILE`, see [`backend/README.md`](backend/README.md)).

Integration tests against docker compose live in `integration/`, their own uv project with pytest and httpx. `make test-integration` builds the image, starts the app on PostgreSQL with `docker-compose.yaml` plus the test-only `docker-compose.test.yaml`, and checks it over HTTP: a healthy start, the built frontend and its cache headers, the page URL fallback, the API, that the data is in Postgres and survives an app restart, that Postgres has no port on your machine, that the app runs as a non-root user, and that the app recovers when Postgres restarts. It needs only Docker (with the compose plugin) and uv; no `.env`. It never touches your `.env`, your compose stack, its volume or your `vocabkasten` image: the test stack has its own project name (`vocabkasten-it`), throwaway credentials (`integration/compose-test.env`), image tag `vocabkasten-it` and volume, runs on `127.0.0.1:18000` (so it can run next to `make compose-up`), and is always removed with `down -v` afterwards. Set `VOCABKASTEN_IT_PORT` to use another port, or `VOCABKASTEN_IT_KEEP=1` to keep the stack for debugging; the run then prints how to remove it.

GitHub Actions CI runs the backend and frontend checks as two separate jobs on every pull request and every push to `main`. A third job, `e2e`, runs the Playwright suite against its own compose stack (`make test-e2e`) and uploads its HTML report, and a fourth, `integration`, runs `make test-integration`; both are report-only for now, so a red `e2e` or `integration` job doesn't fail the run.

## How this project is built

The specification came first ([`_docs/spec.md`](_docs/spec.md)). The work was split into a prioritized backlog of GitHub issues ([`_docs/tasks.md`](_docs/tasks.md)). Each issue is groomed with acceptance criteria before any code is written, then built one issue at a time on its own branch and pull request.

Three roles, run as AI agents with Claude Code, do the work. The process is described in [`_docs/process.md`](_docs/process.md).

| Role | What it does | Instructions |
| --- | --- | --- |
| PM | Grooms and prioritizes issues, writing the acceptance criteria | [`_docs/team/pm.md`](_docs/team/pm.md) |
| Engineer | Implements one issue on its own branch | [`_docs/team/software-engineer.md`](_docs/team/software-engineer.md) |
| QA | Checks the result against the acceptance criteria and only answers PASS or FAIL | [`_docs/team/qa-engineer.md`](_docs/team/qa-engineer.md) |
| Owner (human) | Reviews and merges every pull request | |

The first frontend prototype was generated with Lovable; development then moved to Claude Code, and the workflow above applies to the work after that.

## Known limits

- No authentication or user accounts: there is one learner, and anyone who can reach the API can read and change all data.
- No migrations: tables are created at startup, so a schema change means deleting the SQLite file or dropping the PostgreSQL tables.
- No hosting yet: it runs on a laptop, with the two dev servers or as one Docker container. There is no access control, so don't expose the container to the internet (see the first point).
- The dashboard week is the calendar week, Monday to Sunday, in the browser's time zone.
- There is no import of existing words.

## Repository history

The repository moved to a new GitHub repository on 2026-11-27, and its history was rewritten on the way. The code and the order of commits are the same, but commit IDs from before the move differ from the ones mentioned in older discussions. Issues and pull requests kept their numbers: issues were transferred, and each earlier pull request is now a closed issue labelled `migrated-pr` with its description and discussion, so a reference such as "PR #40" opens [#40](https://github.com/tingxuanwu/vocab-kasten/issues/40).

## Status and roadmap

As of 2026-11-13 the MVP is implemented end to end: the frontend runs on the real backend, and every endpoint in `openapi.yaml` exists. GitHub Actions CI runs the backend and frontend checks. Playwright end-to-end tests exist and run in CI as a report-only job; they become a required check after a week of passing runs.

Since 2026-11-26 the app also runs as one Docker image. The backend also runs on PostgreSQL (#50), and Docker Compose starts the app with PostgreSQL (#52). Next steps: integration and end-to-end tests against the containers, then deployment. Also possible: importing words and database migrations. The full backlog and follow-ups are in [`_docs/tasks.md`](_docs/tasks.md).
