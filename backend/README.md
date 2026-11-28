# VocabKasten backend

FastAPI app with SQLite persistence. The API contract is [`openapi.yaml`](../openapi.yaml), and the testing standards are in [`_docs/testing-standards.md`](../_docs/testing-standards.md).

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

From the repo root, `make run-backend` does the same (and `make run` starts the frontend too).

- API documentation: http://localhost:8000/docs
- Generated OpenAPI schema: http://localhost:8000/openapi.json
- API routes are served under `/api`

### Serving the built frontend

In development the frontend runs on its own dev server (Vite, port 8080). To have the backend serve the built frontend instead, so that one server runs the whole app (as in the Docker image), build it and point `VOCABKASTEN_FRONTEND_DIR` at the output:

```sh
(cd ../frontend && npm run build)
VOCABKASTEN_FRONTEND_DIR=../frontend/dist uv run uvicorn app.main:app --port 8000
```

Then open http://localhost:8000. How requests are answered (`app/frontend.py`):

- API and docs routes first, as before. An unknown `/api/...` path is a JSON 404, never the page
- A file in the build, such as `/favicon.ico` or `/assets/index-1a2b3c.js`, is served. Files under `assets/` have a hash in their name and are cached by browsers for a year
- A missing file (the last part of the path has a dot, such as `/assets/old.js`) is a 404
- Any other path is a page URL (`/review`, `/vocabulary/3`) and gets `index.html` with status 200, which is never cached. The frontend's router then shows the page, or its own "Page not found" for unknown URLs

### Running on PostgreSQL

SQLite is the default. To use PostgreSQL instead, set `VOCABKASTEN_DATABASE_URL` to a PostgreSQL URL with the `psycopg` driver (installed with the backend). Nothing else changes. For a local PostgreSQL in Docker:

```sh
docker run -d --name vocabkasten-postgres \
  -e POSTGRES_USER=vocab -e POSTGRES_PASSWORD=vocab -e POSTGRES_DB=vocabkasten \
  -p 5432:5432 -v vocabkasten-pgdata:/var/lib/postgresql/data postgres:17-alpine

VOCABKASTEN_DATABASE_URL=postgresql+psycopg://vocab:vocab@localhost:5432/vocabkasten uv run uvicorn app.main:app --port 8000
```

`make run` works the same way with the variable set. The tables are created on the first start, as with SQLite. The URL's parts are `postgresql+psycopg://<user>:<password>@<host>:<port>/<database>`. The `POSTGRES_*` variables only apply the first time the container starts on an empty volume. `docker stop vocabkasten-postgres` and `docker start vocabkasten-postgres` stop it and start it again, keeping the data.

## Configuration

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `VOCABKASTEN_DATABASE_URL` | `sqlite:///data/vocabkasten.db` (relative to `backend/`, so `backend/data/vocabkasten.db`) | [SQLAlchemy database URL](https://docs.sqlalchemy.org/en/20/core/engines.html#database-urls). A relative SQLite path (three slashes) is resolved against `backend/`, not the shell's folder. An absolute path takes four slashes: `sqlite:////home/me/vocab.db`. Query parameters such as `?timeout=30` are passed to SQLAlchemy. Missing folders of a SQLite file are created on startup. Spaces around the value are ignored; an empty value, an in-memory SQLite database or a database whose driver isn't installed stops the server at startup. PostgreSQL: `postgresql+psycopg://user:password@host:5432/database`, see [Running on PostgreSQL](#running-on-postgresql). If PostgreSQL can't be reached, startup fails |
| `VOCABKASTEN_CORS_ORIGINS` | `http://localhost:8080` (the frontend dev server) | Comma-separated list of allowed browser origins. Spaces around commas are ignored. An empty value allows no origins |
| `VOCABKASTEN_FRONTEND_DIR` | unset (serve only the API) | The built frontend folder to serve next to the API, usually `../frontend/dist`. See [Serving the built frontend](#serving-the-built-frontend). A relative path is resolved against `backend/`. Startup fails if the folder has no `index.html` (not built yet) or the value is empty |
| `VOCABKASTEN_CLOCK_OFFSET_FILE` | unset (the real time) | **Test-only, set only by `docker-compose.e2e.yaml` (the end-to-end test stack, `make test-e2e`). Never set it for real use.** Path to a file holding a whole number of seconds (0 or more). `get_now()` adds it to the real UTC time and reads the file again on every call, so the E2E tests can move a running backend's time forward. A missing or empty file means 0. Any other content (a negative number, a decimal, text) makes every request that needs the time fail with an error naming the variable |

Supported databases: SQLite and PostgreSQL (#50). SQLite-specific setup (foreign keys on, creating the file's folder) only runs for SQLite URLs. IDs are 64-bit on both: `INTEGER` in SQLite, `BIGINT` in PostgreSQL. Other databases would need their driver installed and aren't tested. Passwords in the URL are never shown in errors or in the settings' `repr`.

The old variable `VOCABKASTEN_DATABASE_PATH` was replaced by `VOCABKASTEN_DATABASE_URL` and is rejected: if it is set, startup fails and shows the equivalent `sqlite:///<path>` URL, even when `VOCABKASTEN_DATABASE_URL` is set too.

The database starts empty. Tables are created on startup with SQLAlchemy's `create_all` (decision D2 in `_docs/tasks.md`), which never changes existing tables. During the MVP, reset the database after a schema change by deleting the file.

## Test

```sh
uv run pytest
```

From the repo root, `make test` runs these tests and then the frontend tests.

Each test uses its own temporary database, so the tests never create or change the development database.

To run the same tests on PostgreSQL, set `VOCABKASTEN_TEST_DATABASE_URL` to a database for tests only. Its name must end in `_test`, because every table in it is dropped before each test; any other name stops the run. With the container from [Running on PostgreSQL](#running-on-postgresql):

```sh
docker exec vocabkasten-postgres psql -U vocab -d vocabkasten -c 'CREATE DATABASE vocabkasten_test'   # once
VOCABKASTEN_TEST_DATABASE_URL=postgresql+psycopg://vocab:vocab@localhost:5432/vocabkasten_test uv run pytest
```

The header of the run says which database is used. The few tests about SQLite itself (its file, `PRAGMA`s, table SQL) are skipped there. Checks of the database's own error text accept both wordings (`CHECK_VIOLATION`, `FOREIGN_KEY_VIOLATION` in `conftest.py`).

Fixtures in `tests/conftest.py`:

- `client`: a `TestClient` for an app on the test's temporary database, with its clock replaced by `clock`.
- `clock`: the time the app sees. It starts at `2026-01-10T12:00:00Z` (`clock.now`) and only changes when a test calls `clock.advance(days=…, hours=…, minutes=…, seconds=…)`, so no API test reads the real clock.
- `make_entry(**fields)`: creates an entry through `POST /api/entries`, asserts 201 and returns the response JSON.
- `db` and `session_factory`: sessions on the same temporary database, for reading it directly.

## Layout

```
app/
  main.py       app factory: CORS, startup, /api router, and the built frontend as the fallback
  frontend.py   serves the built frontend: files, index.html for page URLs, 404 for /api and missing files
  clock.py      get_now dependency: the only place that reads the real clock (UTC), plus the test-only offset
  config.py     settings from environment variables, database URL checks, ConfigurationError
  database.py   engine, SQLite-only setup (foreign keys, file folder), sessions, get_db dependency
  models/       SQLAlchemy models: vocabulary_entries and review_events, UTC timestamp column type
  schemas/      Pydantic request and response schemas, named after the openapi.yaml components
  services/     pure rules, `now` passed in, no database
    scheduling.py  complete, due, intervals
    dashboard.py   calendar week (Monday to Sunday) in a time zone, distinct entries and events per day
  api/          routers, one module per resource (#5 to #8)
    entries.py  POST, GET /api/entries (list and search), and GET, PUT, DELETE /api/entries/{id}
    reviews.py  POST /api/entries/{id}/reviews, GET /api/review-queue and GET /api/review-events
    dashboard.py  GET /api/dashboard: total entries, distinct words reviewed this week, reviews per day
tests/
  conftest.py   settings, client, clock, make_entry, session_factory and db fixtures with a temporary database
  test_entries.py  create, get, list, search, update and delete entries through the API, incl. the delete cascade
  test_reviews.py  submit reviews, the review queue and review events through the API
  test_dashboard.py  dashboard week rules without a database, and GET /api/dashboard through the API
  test_database.py  database URL, startup errors, SQLite setup
  test_models.py   tables, constraints (incl. interval and count checks), cascade deletes, text and timestamps
  test_schemas.py  validation, JSON output and the match with openapi.yaml
  test_scheduling.py  scheduling rules with a fixed `now`, no database
  test_clock.py  get_now with and without the test-only clock offset file (#43)
  test_frontend.py  serving the built frontend: page fallback, files, caching, 404s, API unchanged, settings (#48)
  test_contract.py  openapi.yaml against the schema FastAPI generates, with mutation tests that prove differences are reported
```

## Data model notes

- Deleting an entry deletes its review events. The foreign key has `ON DELETE CASCADE`, so this also happens for deletes that bypass the ORM, and it depends on the `PRAGMA foreign_keys=ON` listener in `database.py`. `DELETE /api/entries/{id}` runs a SQL `DELETE` on the entry and leaves the review events to the database; `test_deleting_an_entry_deletes_its_review_events` in `test_entries.py` proves the cascade through the API on a real SQLite file (spec §6.3).
- IDs are integers that are never reused. The schemas turn them into strings for the API. How this holds per database:
  - SQLite: through the models' `sqlite_autoincrement` option (`AUTOINCREMENT`, which makes SQLite add its own `sqlite_sequence` table). Tested.
  - PostgreSQL: through the integer primary key's sequence, which never hands out a value twice, so no extra option is needed. Not tested on PostgreSQL yet.
  - Other databases aren't supported.
- Timestamps are stored as UTC and read back as timezone-aware UTC values. Saving a timestamp without timezone information raises an error.
- `review_events.result` has a database `CHECK` constraint allowing only `again` and `remembered`.
- Intervals and the remembered count have named database `CHECK` constraints (#21), so the database rejects bad values even from raw SQL:
  - `ck_vocabulary_entries_interval_days_positive`: `interval_days` is null or at least 1.
  - `ck_vocabulary_entries_consecutive_remembered_non_negative`: `consecutive_remembered` is at least 0.
  - `ck_review_events_previous_interval_days_positive`: `previous_interval_days` is null or at least 1.
  - `ck_review_events_next_interval_days_positive`: `next_interval_days` is at least 1.

  `openapi.yaml` and the response schemas (`PositiveDays` in `app/schemas/types.py`) have the same minimums. Which intervals are allowed (1, 3, 7, 14, 30) is a scheduling rule and lives only in `app/services/scheduling.py`, so there's no upper limit here.

  A database file created before this change keeps its old tables without these checks, because `create_all` never alters an existing table (decision D2). To tell, run `sqlite3 backend/data/vocabkasten.db ".schema vocabulary_entries"`: an old file shows no `ck_` constraint names. The rows #5 and #6 write (interval 1 or null, count 0) already satisfy the checks, so an old file keeps working, only without the database enforcing them; the guards in `app/services/scheduling.py` still raise on a stored interval below 1 or a negative count. To get the checks during the MVP, delete the development database file (`backend/data/vocabkasten.db` by default) and restart. Once real data is kept, this is handled by migrations, follow-up F2 (Alembic) in [`_docs/tasks.md`](../_docs/tasks.md#follow-ups-not-mvp).
- `EntryInput` limits the editable text fields (`term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250 characters), defined once in `app/schemas/entry.py` as `MAX_LENGTHS` and counted on the value as submitted, before blank-to-null. The database columns themselves have no length limit.
- The models don't set `created_at`, `updated_at` or any scheduling values; the caller does (#4 to #8). The entries endpoints read "now" once per request from `get_now` in `app/clock.py`.
- Search (`GET /api/entries?search=…`) filters in Python, not SQL: the value is stripped, and `term` and `meaning` are compared with `str.lower()` as plain substrings. So `ÄPFEL` finds `Äpfel`, `%` and `_` match literally, `ß` isn't treated as `ss`, and it works the same on any database. The list is sorted newest first, by `created_at` and then `id`, both descending.
- `GET /api/entries/{id}` takes the ID as a string and only looks up canonical decimal IDs that fit in a 64-bit signed integer. Anything else (`01`, `+1`, `abc`, ...) is a 404, never a 422.
- `PUT /api/entries/{id}` replaces every editable field: an omitted optional field becomes null, and an omitted meaning makes the entry incomplete. Server-owned fields in the body (`id`, timestamps, schedule) and unknown fields are ignored, not checked. `updated_at` is set to "now"; `created_at` never changes. The schedule changes only through `schedule_after_edit` in `app/services/scheduling.py`, called with the stored and new meanings and the stored schedule before anything is modified, and its result is stored as is: the endpoint doesn't validate or repair stored values, so a complete entry stored without a schedule keeps it on a meaning change. Review events are kept on update. `PUT` and `DELETE` use the same canonical-ID rule as `GET` (404 otherwise), and `PUT` validates the body first, so an invalid body to an unknown ID is a 422.
- `POST /api/entries/{id}/reviews` reschedules only through `schedule_after_review` in `app/services/scheduling.py`, called before anything on the entry changes. A review changes only `interval_days`, `consecutive_remembered` and `next_review_at`; `updated_at` stays, because it records the learner's last edit. The new schedule and the review event are saved in one commit, so if storing the event fails, the schedule is unchanged. Entries that are not yet due are accepted ("Review again"); an entry without a meaning returns 409, an unknown or non-canonical ID 404, and an invalid body 422 (checked first). "Now" is read once per request, so the event's `reviewed_at` and the new `next_review_at` come from the same instant. Every submission is a separate review; nothing is deduplicated.
- `GET /api/review-queue` returns the entries `is_due` accepts (complete by the service's blank check, `next_review_at` at or before now), ordered by `next_review_at` and then `id`, both ascending.
- `GET /api/dashboard` derives everything on each request: `total_entries` counts every entry (complete or not), and `reviewed_this_week` and `weekly_activity` come from `review_events` in the ISO calendar week, Monday to Sunday, that contains today in the `timezone` query parameter (default `UTC`). An event belongs to the date its `reviewed_at` falls on in that zone; only Monday to today count, so days after today are 0. The week and dates are computed in `app/services/dashboard.py`. `timezone` must exactly match a name in `zoneinfo.available_timezones()`; anything else (unknown, wrong case, blank, an offset) is a 422 on `["query", "timezone"]`.
- Time zones come from the `tzdata` package (a runtime dependency), so the backend does not depend on the system's time zone data, for example in a slim Docker image. `test_time_zones_work_from_the_tzdata_package_without_system_data` proves this with `PYTHONTZPATH` pointing at no data.
- `GET /api/review-events` lists events by `reviewed_at` and then `id`, both ascending. `entry_id` filters by entry: omitting it returns every event, an unknown or non-canonical value returns `[]`, and a blank value (empty or whitespace-only) is rejected with 422 rather than read as "no filter".
