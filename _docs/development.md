# Development guide

Everything a developer needs beyond the [README](../README.md): local setup, all `make` targets, the Docker details, testing and CI.

## Local development

Prerequisites:

- GNU make
- [uv](https://docs.astral.sh/uv/); see the Setup section of [`backend/README.md`](../backend/README.md) for how to install it. uv downloads the Python version the backend needs (`backend/.python-version`).
- Node.js with npm

From the repository root:

```sh
make install
make run
```

Then open http://localhost:8080. The database starts empty (there is no seed data) and is created at `backend/data/vocabkasten.db` when the backend starts. Press Ctrl-C to stop both servers. The ports are fixed: the backend uses 8000 and the frontend uses 8080, and the Vite dev server forwards `/api` to the backend (`frontend/vite.config.ts`).

`make build` writes the frontend as a static site to `frontend/dist/` (`index.html`, hashed assets in `assets/`, `favicon.ico`, `robots.txt`). The backend serves it when `VOCABKASTEN_FRONTEND_DIR` points at it (see [`backend/README.md`](../backend/README.md), "Serving the built frontend"), which is what the Docker image does.

## Make targets

`make help` prints this list.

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
| `make screenshots` | Take the README screenshots on demo data (`screenshots/`); needs Docker. Run after a UI change and commit the images |
| `make lint` | Run frontend lint (eslint), then the type check (tsc); fail if either fails |
| `make build` | Build the frontend |
| `make docker-build` | Build the Docker image `vocabkasten` (frontend and backend in one image) |
| `make docker-run` | Run the Docker image on http://localhost:8000, data in the volume `vocabkasten-data`; Ctrl-C stops it |
| `make compose-up` | Start Postgres and the app with docker compose on http://localhost:8000 (needs `.env`); Ctrl-C stops both |
| `make compose-down` | Remove the compose containers; the data stays in the volume (`docker compose down -v` deletes it) |

## API and configuration

[`openapi.yaml`](../openapi.yaml) is the API contract, and a backend test (`backend/tests/test_contract.py`) checks it against the schema FastAPI generates. While the backend runs, interactive documentation is at http://localhost:8000/docs.

Everything is configured with environment variables, mainly `VOCABKASTEN_DATABASE_URL` (a SQLite file by default, or PostgreSQL). All of them are described in the Configuration sections of [`backend/README.md`](../backend/README.md#configuration) and [`frontend/README.md`](../frontend/README.md#configuration).

## The Docker image (SQLite)

```sh
docker build -t vocabkasten .
docker run --rm -p 8000:8000 -v vocabkasten-data:/data --name vocabkasten vocabkasten
```

or `make docker-build` and `make docker-run`. Then open http://localhost:8000. Only Docker is needed; Node, Python and uv are only used inside the build.

- The [`Dockerfile`](../Dockerfile) has two stages. A Node stage builds the frontend, and only its `dist/` folder is copied into the Python stage, which runs the backend with uvicorn as a non-root user. The final image is about 280 MB.
- The SQLite database is `/data/vocabkasten.db` in the named volume `vocabkasten-data`. It is separate from the development database, and it survives when the container is removed. `docker volume rm vocabkasten-data` deletes it.
- Stop the app with Ctrl-C, or `docker stop vocabkasten` from another terminal.
- Settings have defaults in the image (`VOCABKASTEN_DATABASE_URL`, `VOCABKASTEN_FRONTEND_DIR`). Override them with `docker run -e NAME=value`.
- Rebuild after changing code: the image is a snapshot. Dependency installs are cached, so a code-only rebuild takes seconds.
- [`.dockerignore`](../.dockerignore) is an allowlist: only the backend code, its dependency files and the frontend sources are sent to the build, never `node_modules`, databases or `.env` files.
- The image has a health check: the container counts as healthy once `GET /api/dashboard` answers, which also reads the database. `docker ps` shows `(healthy)`.

## Docker Compose (PostgreSQL) in detail

[`docker-compose.yaml`](../docker-compose.yaml) runs a `db` service (`postgres:17-alpine`) and an `app` service (the image above).

- **Settings:** [`.env.example`](../.env.example) lists `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. Your `.env` is git-ignored, so the real password is never committed. Compose builds the app's database URL from the same values, and stops with a message if one is missing. Use only letters, digits, `-` and `_` in the password, because it ends up inside a URL.
- **Start order:** Postgres has a health check (`pg_isready`), and the app only starts once Postgres accepts connections. `docker compose up -d --wait` returns once both are healthy.
- **Data:** in the named volume `pgdata`, separate from the SQLite databases. `docker compose down` removes the containers and keeps the data. `docker compose down -v` also deletes the data.
- **The password only applies when the volume is created.** To change it later, change it in Postgres too (`ALTER USER`), or start over with `docker compose down -v`.
- **Ports:** only the app is published (8000). Postgres isn't reachable from your machine, only from the app. For a SQL shell: `docker compose exec db psql -U vocab -d vocabkasten` (your user and database from `.env`).
- **Rebuild after changing code:** `docker compose up --build`.

## Testing in detail

```sh
make test                      # backend and frontend
cd backend && uv run pytest    # backend only
cd frontend && npm test        # frontend only
make lint                      # ESLint and tsc --noEmit
make test-integration          # the Docker image on PostgreSQL (integration/)
make test-e2e                  # Playwright on its own compose stack (e2e/)
```

- **Backend:** unit tests for the scheduling rules with a fixed clock, API tests that each use their own temporary SQLite file, a contract test that compares `openapi.yaml` with the generated schema, and a test of the delete cascade. The same tests also run on PostgreSQL when `VOCABKASTEN_TEST_DATABASE_URL` is set; see [`backend/README.md`](../backend/README.md), "Test".
- **Frontend:** Vitest tests of the HTTP client, the components, and the error page shown when a page fails.
- **Integration:** see [`integration/README.md`](../integration/README.md).
- **End-to-end:** see [`e2e/README.md`](../e2e/README.md).

The testing standards are in [`testing-standards.md`](testing-standards.md).

## CI

GitHub Actions ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) runs on every pull request and every push to `main`, in four jobs: `backend`, `frontend`, `integration` (`make test-integration`) and `e2e` (`make test-e2e`, which also uploads its HTML report). `integration` and `e2e` are report-only for now, so a red one doesn't fail the run.

## Repository history

The repository moved to a new GitHub repository on 2026-11-27, and its history was rewritten on the way. The code and the order of commits are the same, but commit IDs from before the move differ from the ones mentioned in older discussions. Issues and pull requests kept their numbers: issues were transferred, and each earlier pull request is now a closed issue labelled `migrated-pr` with its description and discussion, so a reference such as "PR #40" opens [#40](https://github.com/tingxuanwu/vocab-kasten/issues/40).
