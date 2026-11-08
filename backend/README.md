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
  models/       SQLAlchemy models: vocabulary_entries and review_events, UTC timestamp column type
  schemas/      Pydantic request and response schemas, named after the openapi.yaml components
  services/     scheduling rules (scheduling.py): complete, due, intervals; pure, `now` passed in
  api/          routers, one module per resource (#5 to #8)
tests/
  conftest.py   settings, client, session_factory and db fixtures with a temporary database
  test_models.py   tables, constraints, cascade deletes, text and timestamps
  test_schemas.py  validation, JSON output and the match with openapi.yaml
  test_scheduling.py  scheduling rules with a fixed `now`, no database
```

## Data model notes

- Deleting an entry deletes its review events. The foreign key has `ON DELETE CASCADE`, so this also happens for deletes that bypass the ORM, and it depends on the `PRAGMA foreign_keys=ON` listener in `database.py`.
- IDs are integers that are never reused (`AUTOINCREMENT`, which makes SQLite add its own `sqlite_sequence` table). The schemas turn them into strings for the API.
- Timestamps are stored as UTC and read back as timezone-aware UTC values. Saving a timestamp without timezone information raises an error.
- `review_events.result` has a database `CHECK` constraint allowing only `again` and `remembered`.
- `EntryInput` limits the editable text fields (`term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250 characters), defined once in `app/schemas/entry.py` as `MAX_LENGTHS` and counted on the value as submitted, before blank-to-null. The database columns themselves have no length limit.
- The models don't set `created_at`, `updated_at` or any scheduling values; the caller does (#4 to #8).
