# VocabKasten backend

FastAPI app with SQLite persistence. The API contract is [`openapi.yaml`](../openapi.yaml), and the testing rules are in [`_docs/testing-guidelines.md`](../_docs/testing-guidelines.md).

## Setup

1. Install [uv](https://docs.astral.sh/uv/) if `uv --version` fails:

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Then open a new shell, or run `export PATH="$HOME/.local/bin:$PATH"`.

2. Install the dependencies from `backend/`. uv also downloads the Python version pinned in `.python-version` if it's missing:

   ```sh
   cd backend
   uv sync
   ```

## Run

```sh
uv run uvicorn app.main:app --port 8000
```

- API documentation: http://localhost:8000/docs
- Generated OpenAPI schema: http://localhost:8000/openapi.json
- API routes are served under `/api`

## Configuration

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `VOCABKASTEN_DATABASE_PATH` | `backend/data/vocabkasten.db` | SQLite file. A relative path is resolved against `backend/`. Missing folders are created on startup |
| `VOCABKASTEN_CORS_ORIGINS` | `http://localhost:8080` (the frontend dev server) | Comma-separated list of allowed browser origins. Spaces around commas are ignored. An empty value allows no origins |

The database starts empty. Tables are created on startup with SQLAlchemy's `create_all` (decision D2 in `_docs/tasks.md`), which never changes existing tables. During the MVP, reset the database after a schema change by deleting the file.

## Test

```sh
uv run pytest
```

Each test uses its own temporary database, so the tests never create or change the development database.

## Layout

```
app/
  main.py       app factory: CORS, startup, /api router
  config.py     settings from environment variables
  database.py   engine, foreign keys, sessions, get_db dependency
  api/          routers, one module per resource (#5 to #8)
tests/
  conftest.py   settings and client fixtures with a temporary database
```

`app/models/` and `app/schemas/` arrive with #3, and `app/services/` with #4.
