# VocabKasten MVP backlog

**Status:** Proposed, awaiting approval. No GitHub Issues have been created.
**Assessed:** 2026-11-07, against `_docs/spec.md`, `openapi.yaml`, and the code in `frontend/`.

## 1. Repository assessment

**Summary:** the UI is largely complete but runs on a browser-storage mock. There is no backend, end-to-end testing, or CI. The repository has no existing GitHub Issues or pull requests to reuse.

**How this was checked:**

- Frontend type check and build pass, and 16 of 16 Vitest tests pass.
- Lint fails with 63 Prettier errors and 7 warnings.
- UI behavior was assessed from the code and tests, not by using the app in a browser.

| Spec area | Status | Evidence and gap |
| --- | --- | --- |
| Quick capture, incomplete entries (§5.1, §6.1) | Implemented on mock | `routes/vocabulary.index.tsx` |
| Edit, complete, delete with confirmation (§5.2, §6.2, §6.3) | Implemented on mock | `routes/vocabulary.$id.tsx` |
| Search by term and meaning (§6.4) | Implemented on mock | Reloads on every keystroke (T17) |
| Flashcard review flow (§5.4, §6.5) | Partial | Finished cards return after leaving the page (T02) |
| Scheduling rules (§6.6) | Partial | Correct and tested, but in the frontend; the spec requires the backend (T06) |
| Dashboard (§6.7) | Implemented on mock | Stats must be derived by the backend (T10) |
| Navigation and UX states (§7) | Implemented | Dashboard, Vocabulary, Review; loading, empty, and error states exist |
| API contract (§9) | Implemented | `openapi.yaml`, committed but not pushed |
| Frontend service layer (§9) | Partial | `VocabService` exists; no HTTP client (T12) |
| FastAPI backend (§10) | Not implemented | `backend/` is empty |
| SQLite persistence, cascade delete (§6.3, §8) | Not implemented | Data is only in browser `localStorage` |
| Backend tests with pytest (§10) | Not implemented | Depends on the backend |
| Playwright tests (§10) | Not implemented | Not installed (T14) |
| GitHub Actions CI (§10) | Not implemented | No `.github/` folder (T04) |
| Run and test documentation (§3) | Partial | `frontend/README.md` is about Lovable; no root README (T16) |

### Bug confirmed during assessment

**Finished review cards come back (T02).** A throwaway test finished a three-card session, unmounted the page, and remounted it with the same query client. The real queue was empty, but the page showed "Card 1 of 3" with `die Sehnsucht`. Reviewing those cards again would wrongly lengthen their schedule. The test was removed afterwards.

### Repository issues to resolve

- `AGENTS.md` links to `_docs/process.md`, which does not exist.
- `frontend/AGENTS.md` still contains Lovable rules that contradict the move to Claude Code (T15).
- `frontend/` has both `bun.lock` and `package-lock.json` (T01).
- `uv` is required by `AGENTS.md` but is not installed in this Codespace (T03).
- The root `.gitignore` will not cover SQLite files or Python build output (T03).

## 2. Decisions needed

The tasks below assume the recommended option. Changing a decision changes the tasks named.

| # | Decision | Recommendation | Why | Affects |
| --- | --- | --- | --- | --- |
| D1 | Which frontend package manager? | npm | `README` documents it, `package-lock.json` exists, and `bun` is not installed here | T01, T04 |
| D2 | Alembic migrations or `create_all` at startup? | `create_all`, documented, with F2 done before anyone stores real data | The spec allows either. During the MVP the database holds no data worth keeping (D4), so a schema change is just a reset, while Alembic would need a migration for each change. `create_all` never alters existing tables, so once real words are stored, schema changes need F2. Switching later costs about an hour: set up Alembic, generate one baseline migration from the same models, and run `alembic stamp head` on existing databases. | T03, T05, F2 |
| D3 | Which is the API source of truth? | `openapi.yaml`, enforced by a test against FastAPI's generated schema | The spec names the generated schema, but the frontend and backend need a contract to build against first | T11 |
| D4 | Keep words saved in the browser mock? | No, start with an empty database | The current data is seed and test data. Import is follow-up F3. | T13 |
| D5 | CORS or a Vite dev proxy? | CORS, with allowed origins configured by environment variable | `openapi.yaml` already assumes a separate backend origin, and it is the same in tests | T03, T12 |

## 3. Prioritized backlog

Tasks are listed in implementation order. Issues were filed by priority, P0 first, so issue numbers follow priority rather than this order. T04 and T14 are deferred and have no issue yet.

- **P0:** the MVP does not work without it.
- **P1:** the spec requires it, but the app works without it.
- **P2:** polish, can be cut if time runs short.

| ID | Issue | Task | Priority | Area | Depends on |
| --- | --- | --- | --- | --- | --- |
| T01 | [#11](https://github.com/tingxuanwu/vocab-kasten/issues/11) | Frontend baseline: one package manager, lint passing | P1 | Frontend | D1 |
| T02 | [#1](https://github.com/tingxuanwu/vocab-kasten/issues/1) | Fix finished review cards reappearing | P0 | Frontend | None |
| T03 | [#2](https://github.com/tingxuanwu/vocab-kasten/issues/2) | Backend skeleton | P0 | Backend | D2, D5 |
| T04 | Deferred | GitHub Actions CI | P1 | Testing | T01, T03 |
| T05 | [#3](https://github.com/tingxuanwu/vocab-kasten/issues/3) | Database models and API schemas | P0 | Backend | T03 |
| T06 | [#4](https://github.com/tingxuanwu/vocab-kasten/issues/4) | Scheduling service | P0 | Backend | T03 |
| T07 | [#5](https://github.com/tingxuanwu/vocab-kasten/issues/5) | Create, get, list, and search entries | P0 | Backend | T05, T06 |
| T08 | [#6](https://github.com/tingxuanwu/vocab-kasten/issues/6) | Update and delete entries | P0 | Backend | T07 |
| T09 | [#7](https://github.com/tingxuanwu/vocab-kasten/issues/7) | Review queue, submission, and events | P0 | Backend | T07 |
| T10 | [#8](https://github.com/tingxuanwu/vocab-kasten/issues/8) | Dashboard endpoint | P0 | Backend | T05 |
| T11 | [#12](https://github.com/tingxuanwu/vocab-kasten/issues/12) | Contract test against `openapi.yaml` | P1 | Testing | T07–T10, D3 |
| T12 | [#9](https://github.com/tingxuanwu/vocab-kasten/issues/9) | Frontend HTTP client | P0 | Integration | D5 |
| T13 | [#10](https://github.com/tingxuanwu/vocab-kasten/issues/10) | Switch the frontend to the real backend | P0 | Integration | T08, T09, T10, T12, D4 |
| T14 | Deferred | Playwright end-to-end tests | P1 | Testing | T04, T13 |
| T15 | [#13](https://github.com/tingxuanwu/vocab-kasten/issues/13) | Remove Lovable leftovers | P1 | Frontend | T13 |
| T16 | [#14](https://github.com/tingxuanwu/vocab-kasten/issues/14) | Project README | P1 | Docs | T13 |
| T17 | [#15](https://github.com/tingxuanwu/vocab-kasten/issues/15) | Keep search results stable while typing | P2 | Frontend | T13 |

**Can run in parallel:** T02 at any time; T05 and T06; T08, T09, and T10; T12 alongside all backend work, because it builds against `openapi.yaml`.

### Follow-ups, not MVP

| ID | Follow-up | Reason |
| --- | --- | --- |
| F1 | Replace `@lovable.dev/vite-tanstack-config` with a direct Vite and TanStack Start setup | Riskier than the MVP needs; the app builds with it today |
| F2 | Adopt Alembic migrations | Required before anyone stores real data, such as the owner's own vocabulary, because `create_all` cannot change existing tables. See D2. |
| F3 | Import words from browser `localStorage` into the database | Only worthwhile if someone has real data in the mock |

Spec §4 lists the features excluded from the MVP, such as AI features and accounts. They are not repeated here.

## 4. Groomed tasks

### T01: Frontend baseline: one package manager, lint passing ([#11](https://github.com/tingxuanwu/vocab-kasten/issues/11))

**Priority:** P1. **Depends on:** D1.

## Goal

The frontend has one package manager and a clean lint run, so CI can enforce both.

## Acceptance criteria

- [ ] `frontend/` contains `package-lock.json`, and no longer contains `bun.lock` or `bunfig.toml`
- [ ] `npm ci` succeeds in a fresh clone
- [ ] `npm run lint` exits with 0 and reports no errors
- [ ] `npm test` still reports 16 passing tests
- [ ] `npm run build` still succeeds
- [ ] The formatting changes are in their own commit, with no behavior changes

## Out of scope

- The 7 `react-refresh/only-export-components` warnings, which stay as warnings and do not fail lint
- Removing Lovable dependencies, moved to T15 and F1

## Constraints

- Stay inside `frontend/`
- Use the existing ESLint and Prettier configuration; do not relax any rules

### T02: Fix finished review cards reappearing ([#1](https://github.com/tingxuanwu/vocab-kasten/issues/1))

**Priority:** P0. **Depends on:** none.

## Goal

Each time the learner opens the Review page, it shows the cards that are due at that moment. During a session, the cards stay in the same order and the count stays the same until the learner leaves the page.

**Steps to reproduce today:** with at least one due card, open Review, answer every card until "Nice work!" appears, click Dashboard in the navigation, then click Review again. The finished cards are shown again as "Card 1 of N". A browser refresh hides the bug, because it clears the cache.

## Acceptance criteria

Returning to Review shows what is actually due:

- [ ] After finishing a session, going to Dashboard and back shows "Nothing to review right now"
- [ ] With three due cards, answering one, leaving, and returning shows "Card 1 of 2"
- [ ] A card that was revealed but not answered before leaving is still shown on return, because revealing alone is not a review (spec §6.5)
- [ ] On return, cards already answered never appear, not even briefly before the list updates; "Loading…" may appear instead
- [ ] A due word deleted on its edit page is not shown when Review is opened again
- [ ] A due word whose meaning was cleared on its edit page is not shown when Review is opened again

The session itself stays stable:

- [ ] During a session, the card count and order do not change after each answer
- [ ] Switching to another browser tab and back mid-session does not change the count, order, or current card
- [ ] A card answered "Again" does not reappear in the same session
- [ ] If a submission fails, the error toast appears and the same card stays on screen with the count unchanged

Existing behavior is kept:

- [ ] "Review again" still starts a practice round after a session and when nothing is due
- [ ] Leaving a practice round and returning shows the due queue, not the practice cards
- [ ] A new Vitest test remounts the Review page with the same `QueryClient` after a finished session, and fails without the fix
- [ ] `npm test` passes, including the existing test "replays complete vocabulary after finishing and when no cards are due"

## Out of scope

- Putting "Again" cards back into the same session, which the spec does not require
- Showing a card that becomes due while a session is open; it appears the next time Review is opened

## Constraints

- Stay inside `frontend/src/routes/review.tsx` and `frontend/src/test/`
- Cause: the queue query (`queryKeys.queue`) uses `staleTime: Infinity` at `review.tsx:27`, and the submission handler at `review.tsx:54–55` invalidates only `stats` and `entries`, so the cached queue is reused on every later visit
- The existing `mount()` helper in `vocabulary-flows.test.tsx` creates a new `QueryClient` on each mount, which is why the current tests miss this; the new test must reuse one client
- Fix this in how the page uses TanStack Query, not in `services/mock.ts`, so the fix still applies after the switch to the real backend (#10)
- Do not change the `VocabService` interface or the visual design

### T03: Backend skeleton ([#2](https://github.com/tingxuanwu/vocab-kasten/issues/2))

**Priority:** P0. **Depends on:** D2, D5.

## Goal

An engineer can install and start an empty FastAPI app that's backed by a SQLite file and laid out in the modules that #3 to #8 will fill in. They can also run its tests against an isolated database.

## Acceptance criteria

Setup and running

- [ ] On a machine without `uv`, following the steps in `backend/README.md` installs it. Then `uv sync` succeeds from `backend/`
- [ ] `uv run uvicorn app.main:app --port 8000`, run from `backend/`, starts the server
- [ ] `http://localhost:8000/docs` shows the API documentation, and `http://localhost:8000/openapi.json` returns the generated schema
- [ ] `GET http://localhost:8000/api/does-not-exist` returns 404 with a JSON body

Database

- [ ] With no database environment variable set, starting the app creates the SQLite file at the default location documented in `backend/README.md`, including any missing parent folder
- [ ] With the environment variable set to another path, the app uses that file and doesn't create the default one
- [ ] Starting the app twice in a row against the same file succeeds both times
- [ ] A test opens two separate connections and confirms `PRAGMA foreign_keys` returns 1 on each

CORS

- [ ] A preflight `OPTIONS` request from an allowed origin, asking for `PUT` or `DELETE` with a `Content-Type` header, receives matching `Access-Control-Allow-*` headers
- [ ] A request from an origin that isn't on the list receives no `Access-Control-Allow-Origin` header
- [ ] Allowed origins come from an environment variable holding a comma-separated list. Spaces around commas are ignored, and if the variable isn't set, the default is the frontend dev server origin documented in `backend/README.md`

Tests and repository hygiene

- [ ] `uv run pytest` passes, with at least one smoke test that loads `/openapi.json` through FastAPI's `TestClient`
- [ ] Tests use a temporary database for each test. Running `uv run pytest` neither creates nor changes the development database file
- [ ] After running the app and the tests, `git status` shows no database files, `.venv`, `__pycache__` or `.pytest_cache`

## Out of scope

- Tables, Pydantic schemas and `create_all` for real tables, moved to #3
- Scheduling logic, moved to #4
- Entry, review and dashboard endpoints, moved to #5 through #8
- CI, moved to T04 (GitHub Actions CI, deferred, see [backlog](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md))
- Demo or seed data. The database starts empty ([D4](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#2-decisions-needed)). The frontend keeps showing its own mock data until #10
- An in-memory store. Spec §4 and §10 require SQLite persistence
- Authentication, accounts and password hashing, excluded from the MVP by spec §4. `openapi.yaml` sets `security: []`
- Docker and cloud deployment, excluded by spec §4 and §10

## Constraints

- Stay inside `backend/` and the root `.gitignore`
- Use `uv` with `pyproject.toml`, as `AGENTS.md` requires, rather than the `requirements.txt` shown in spec §11
- Use FastAPI, Pydantic, SQLAlchemy, and pytest (spec §10). Add `httpx` as a dev dependency, because `TestClient` needs it
- Module layout, following spec §11. Create only what this task uses, and leave the rest to the issues named:
  - `app/main.py` creates the app, adds CORS, and includes the API router under `/api`
  - `app/config.py` reads the database path and allowed origins from environment variables
  - `app/database.py` sets up the engine and sessions, turns on foreign keys for every connection, and provides a `get_db` dependency that tests can override
  - `app/api/` holds one router module per resource, filled in by #5 to #8
  - `app/models/` is filled in by #3, `app/schemas/` by #3, and `app/services/` by #4
  - `tests/conftest.py` provides the temporary-database `client` fixture described in `_docs/testing-guidelines.md` §3
- Services use the SQLAlchemy session directly. Don't add a separate repository or store layer (spec §15: no premature abstraction)
- Do not add endpoints that are not in `openapi.yaml`, including a health check
- Follow `_docs/testing-guidelines.md`

### T04: GitHub Actions CI (deferred, no issue yet)

**Priority:** P1. **Depends on:** T01, T03.

## Goal

Every push and pull request automatically runs the frontend and backend checks.

## Acceptance criteria

- [ ] The workflow runs on pushes and pull requests, visible in the GitHub Actions tab
- [ ] The frontend job runs `npm ci`, lint, tests, and build
- [ ] The backend job runs `uv sync` and `uv run pytest`
- [ ] A deliberately failing test in either area turns the run red, confirmed on a temporary branch
- [ ] A clean run is green on `main`

## Out of scope

- The Playwright job, moved to T14
- Automatic deployment, excluded by spec §10

## Constraints

- Stay inside `.github/workflows/ci.yml`
- Tests must use an isolated database
- Describe this as CI, not CI/CD (spec §10)

### T05: Database models and API schemas ([#3](https://github.com/tingxuanwu/vocab-kasten/issues/3))

**Priority:** P0. **Depends on:** T03.

## Goal

The backend has SQLAlchemy models for vocabulary entries and review events, stored in SQLite with enforced foreign keys and cascade deletes, and Pydantic schemas that read and write the shapes in `openapi.yaml`. #5 to #8 can then build endpoints on them without changing either.

## Acceptance criteria

Tables and startup

- [ ] Starting the app on a new database file creates exactly two tables, `vocabulary_entries` and `review_events`. Check this with `uv run uvicorn app.main:app` and a fresh `VOCABKASTEN_DATABASE_PATH` as well as in a test, so table creation doesn't depend on a test happening to import the models
- [ ] A database file created by the #2 skeleton, which has no tables yet, gets both tables on the next start
- [ ] An entry saved before a restart is still there after a second `create_app` on the same file
- [ ] The `vocabulary_entries` columns are those in spec §8.1 and the `VocabularyEntry` schema in `openapi.yaml`: `id`, `term`, `meaning`, `explanation`, `example_sentence`, `example_translation`, `created_at`, `updated_at`, `next_review_at`, `interval_days` and `consecutive_remembered`
- [ ] The `review_events` columns are those in spec §8.2: `id`, `vocabulary_entry_id`, `reviewed_at`, `result`, `previous_interval_days` and `next_interval_days`
- [ ] Saving an entry without `term`, `created_at` or `updated_at` fails with an integrity error. The model does not fill in timestamps with the real clock, so #5 to #8 can control time in tests
- [ ] A new entry saved without `consecutive_remembered` stores 0. `meaning`, the other optional text fields, `next_review_at` and `interval_days` can be null
- [ ] Saving a review event with a null `vocabulary_entry_id`, `reviewed_at`, `result` or `next_interval_days` fails. `previous_interval_days` can be null
- [ ] Saving a review event with a `result` other than `again` or `remembered`, for example `maybe` or `Remembered`, fails at the database level, not only in Pydantic
- [ ] Two entries get different IDs, and an ID is not reused after its entry is deleted: delete the newest entry, create another, and its ID is higher than the deleted one

Relationships and cascade

- [ ] Saving a review event for an entry ID that doesn't exist fails with an integrity error, and nothing is stored
- [ ] Deleting an entry with raw SQL (`DELETE FROM vocabulary_entries WHERE id = …`) also deletes its review events. This proves the cascade is in the database (`ON DELETE CASCADE`), not only in the ORM
- [ ] Deleting an entry through the ORM (`session.delete(entry)`) deletes its review events, both when the events were loaded into the session and when they weren't. It does not try to set `vocabulary_entry_id` to null
- [ ] Deleting one entry leaves the review events of other entries untouched

Text

- [ ] `Äpfel`, `die Straße`, `Feierabend machen` and a term with surrounding spaces such as `"  der Weg "` read back from the database exactly as written

`EntryInput` schema

- [ ] `{"term": "die Sehnsucht"}` is valid. The four optional fields come out as null
- [ ] A missing `term`, `null`, `""`, and whitespace-only terms (`"   "`, `"\t\n"`, and a non-breaking space `" "`) are each rejected with a Pydantic `ValidationError` that names the `term` field
- [ ] A non-string `term` or `meaning`, such as `123`, is rejected rather than converted to a string
- [ ] `term` is kept exactly as submitted: `"  der Weg "` stays `"  der Weg "`
- [ ] Each optional field (`meaning`, `explanation`, `example_sentence`, `example_translation`) becomes null when it is missing, `null`, `""` or whitespace-only. A value with text keeps its surrounding spaces: `" apples "` stays `" apples "`
- [ ] Unknown fields are ignored rather than rejected. The body the edit form sends (the whole loaded entry, including `id`, `created_at`, `updated_at`, `next_review_at`, `interval_days`, `consecutive_remembered` and an unknown key like `foo`) is valid, and none of those values appear in the parsed result

`EntryInput` length limits (decided by the user)

| Field | Maximum characters |
| --- | --- |
| `term` | 100 |
| `meaning` | 250 |
| `explanation` | 1000 |
| `example_sentence` | 250 |
| `example_translation` | 250 |

A limit counts the characters of the value **exactly as submitted, before any trimming or blank-to-null conversion**. Characters are Unicode code points (Python `len()`), not bytes or UTF-16 units, and the text isn't normalised first.

- [ ] For each of the five fields, a value of exactly the maximum length is accepted, and after saving it reads back from the database unchanged
- [ ] For each of the five fields, a value one character over the maximum is rejected with a Pydantic `ValidationError` that names that field
- [ ] Limits count characters, not bytes: a term of 100 `ä` (200 bytes in UTF-8) is accepted, and a term of 50 `ß` followed by 51 `Ä` (101 characters) is rejected. A term of 100 emoji such as `😀` (one code point each, two UTF-16 units) is accepted
- [ ] Surrounding spaces count towards the limit: `" "` followed by 100 letters (101 characters) is rejected as a `term`, even though it has only 100 characters after trimming
- [ ] A whitespace-only optional field **over** its limit, such as a `meaning` of 251 spaces, is rejected with a `ValidationError`. It does not become null, because the limit is checked on the raw value before blank-to-null conversion. A whitespace-only value within the limit still becomes null as before
- [ ] `null` and missing optional fields are never affected by the limits
- [ ] A `PUT` body from the edit form, which also contains read-only fields such as `id` and `next_review_at`, is checked only on the five editable fields. Unknown fields have no length limit, because they are ignored
- [ ] The `EntryInput` component in `openapi.yaml` gives each of the five properties a `maxLength` with the values in the table above, and the `EntryInput` description says that limits are counted on the submitted value before trimming
- [ ] `EntryInput.model_json_schema()` has the same `maxLength` on each of the five fields

`ReviewInput` schema

- [ ] `{"result": "again"}` and `{"result": "remembered"}` are valid
- [ ] A missing `result`, `null`, `"Remembered"`, `"maybe"` and `""` are each rejected with a `ValidationError`

Response schemas

- [ ] `VocabularyEntry` and `ReviewEvent` can be built directly from the ORM objects (`model_validate(orm_object)`)
- [ ] In JSON output (`model_dump(mode="json")`), `id` and `vocabulary_entry_id` are strings such as `"1"`, not numbers
- [ ] All eleven `VocabularyEntry` fields and all six `ReviewEvent` fields are present in the JSON output, with null fields given as `null` rather than left out
- [ ] Timestamps serialize as ISO 8601 with a UTC offset (`Z` or `+00:00`) after being read back from SQLite in a **new** session. A test that reads the object from the session that wrote it doesn't count, because the session factory uses `expire_on_commit=False` and would return the original Python value
- [ ] A timezone-aware timestamp in another zone, such as 10:30 at `+01:00`, is stored and read back as the same instant in UTC (09:30 `Z`)
- [ ] Saving a timestamp without timezone information raises an error instead of being guessed
- [ ] `DashboardStats` accepts exactly seven `weekly_activity` items and rejects six or eight. `DailyActivity.date` serializes as `YYYY-MM-DD`
- [ ] `consecutive_remembered`, `total_entries`, `reviewed_this_week` and `count` reject negative numbers

Matching `openapi.yaml`

- [ ] The Pydantic classes are named after the `openapi.yaml` components (`EntryInput`, `ReviewInput`, `ReviewResult`, `VocabularyEntry`, `ReviewEvent`, `DashboardStats` and `DailyActivity`), because FastAPI uses class names as component names and the contract test in #12 compares them
- [ ] For each of those classes, the required fields and nullable fields in `model_json_schema()` match the component in `openapi.yaml`. A test checks this

Tests and docs

- [ ] `uv run pytest` passes from `backend/`, including all existing tests, and the development-database guard in `tests/conftest.py` still passes
- [ ] The model tests use a real temporary SQLite database through a `db` fixture (a session) added to `tests/conftest.py` and built on the existing `settings` fixture. Schema tests don't need a database
- [ ] `backend/README.md` lists `app/models/` and `app/schemas/` under Layout and no longer says they "arrive with #3"

## Out of scope

- Endpoints and routers in `app/api/`, moved to #5 (create, get, list and search), #6 (update and delete), #7 (review queue, submission and events) and #8 (dashboard)
- Scheduling rules: what `interval_days`, `consecutive_remembered` and `next_review_at` should be after a create, an edit or a review, and whether an entry is due. These move to #4. The models only store those values and the schemas only carry them
- Mapping a `ValidationError` to an HTTP 422 response and a missing entry to 404, moved to #5 to #8. FastAPI's defaults produce the `Error` and `HTTPValidationError` shapes in `openapi.yaml`, so there are no Pydantic classes for them
- A controllable `clock` fixture (`_docs/testing-guidelines.md` §6), moved to #4 and #5, which are the first tasks that need "now"
- The contract test of the whole generated schema against `openapi.yaml`, moved to #12
- Enforcing the length limits in the frontend's capture field and edit form, and showing a backend 422 for an over-limit value, moved to #10
- Alembic migrations, moved to F2 ([follow-up](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp): adopt Alembic migrations). Tables are created with `create_all` (decision D2)
- Seed or demo data. The database starts empty (D4)

## Constraints

- Stay inside `backend/`. The one exception is `openapi.yaml`, where only the `EntryInput` component may change: add the five `maxLength` values and the sentence about how they are counted
- The length limits are defined once in `app/schemas/` and checked on the raw value. If blank optional fields are turned into null in a `mode="before"` validator, that validator must check the limit first, or the limit must run before it. Otherwise an over-limit whitespace-only value would become null instead of being rejected
- Layout:
  - `app/models/` holds the SQLAlchemy models, built on the existing `Base` in `app/database.py`
  - `app/schemas/` holds the Pydantic schemas
  - The models must be imported before `init_db` calls `Base.metadata.create_all`, so starting the app always creates the tables
  - ORM class names are up to you. Pydantic class names must match `openapi.yaml`
  - Tests go in `backend/tests/` next to the existing ones, for example `tests/test_models.py` and `tests/test_schemas.py`
- Use the field names in spec §8 and `openapi.yaml` unchanged
- Use SQLAlchemy 2.0 typed mappings (`Mapped`, `mapped_column`) and Pydantic v2, both already in `pyproject.toml`. Don't add dependencies
- Use an integer primary key and turn it into a string only in the schemas. Path and query IDs stay strings (#5)
- Store timestamps as UTC (spec §8.4). SQLite drops timezone information, so convert at the column level, for example with a SQLAlchemy `TypeDecorator`, rather than in every endpoint
- Keep SQLite-specific code to a minimum (spec §10). The `PRAGMA foreign_keys` listener from #2 stays as it is. Use portable column types and dialect options, for example a `sqlite_autoincrement` table option, rather than raw SQLite SQL
- Don't expose ORM objects from the API (spec §9). The schemas are the only API shapes
- Don't put scheduling or "is this entry complete" logic in the models or schemas (that's #4). The one exception is turning blank optional fields into null in `EntryInput`, which `openapi.yaml` defines
- Don't change `app/config.py`, `app/main.py`, the CORS setup or the existing tests, except to import the models and to add the `db` fixture
- Follow `_docs/testing-guidelines.md`: use a real temporary database and never mock it, use fixtures rather than a factory library, and name tests after the behaviour they check

### T06: Scheduling service ([#4](https://github.com/tingxuanwu/vocab-kasten/issues/4))

**Priority:** P0. **Depends on:** T03.

## Goal

The scheduling rules exist as a pure, tested backend service with no database or web dependency.

## Acceptance criteria

- [ ] Five consecutive "remembered" results give intervals of 3, 7, 14, 30, and 30 days
- [ ] "Again" after any streak gives a 1-day interval and a count of 0
- [ ] A "remembered" after "again" gives 3 days
- [ ] `next_review_at` is the review time plus the interval
- [ ] Blank to non-blank meaning gives interval 1, count 0, and a due date one day later
- [ ] Non-blank to blank meaning gives a null interval, count 0, and a null due date
- [ ] Editing a meaning from one non-blank value to another changes nothing
- [ ] A whitespace-only meaning counts as blank
- [ ] An entry due exactly now counts as due
- [ ] All cases pass with a fixed clock, using no real time

## Out of scope

- Saving results, moved to T07 through T09
- Adaptive algorithms, excluded by spec §4

## Constraints

- Stay inside `backend/`
- `frontend/src/services/scheduler.ts` and its tests define the expected behavior
- Time is passed in as an argument

### T07: Create, get, list, and search entries ([#5](https://github.com/tingxuanwu/vocab-kasten/issues/5))

**Priority:** P0. **Depends on:** T05, T06.

## Goal

`POST /entries`, `GET /entries`, and `GET /entries/{id}` behave as `openapi.yaml` specifies.

## Acceptance criteria

- [ ] Creating with only a `term` returns 201 with null `meaning`, `next_review_at`, and `interval_days`
- [ ] Creating with a `meaning` returns a first review due one day later
- [ ] A missing, empty, or whitespace-only `term` returns 422
- [ ] `"  der Weg "` is returned exactly as submitted
- [ ] A blank optional field is returned as null
- [ ] Creating the same term twice creates two entries
- [ ] The list includes incomplete entries, newest first
- [ ] `?search=` with an empty or whitespace-only value returns everything
- [ ] Search matches `term` or `meaning`, ignoring case
- [ ] `?search=ÄPFEL` finds `Äpfel`
- [ ] Getting an unknown ID returns 404, including a non-numeric ID such as `abc`, which must not return 422
- [ ] Round-trip check from the real frontend origin: with the backend and the frontend dev server both running locally, a `fetch` from the frontend page's browser console that `POST`s `{"term": "Äpfel", "meaning": "apples"}` to `/api/entries`, then `GET`s `/api/entries`, succeeds without a CORS error and returns the entry with `Äpfel` unchanged and timestamps in ISO 8601 with a timezone. The issue comment records the commands and the response

## Out of scope

- Update and delete, moved to T08
- Treating `ß` and `ss` as equal in search, which the spec does not require
- Pagination and term length limits, which the frontend and spec do not call for

## Constraints

- Stay inside `backend/`, with pytest API tests against an isolated database
- SQLite's `LOWER()` and `LIKE` only fold ASCII, so they are not sufficient for search
- Keep the path parameter a string

### T08: Update and delete entries ([#6](https://github.com/tingxuanwu/vocab-kasten/issues/6))

**Priority:** P0. **Depends on:** T07.

## Goal

`PUT /entries/{id}` and `DELETE /entries/{id}` behave as `openapi.yaml` specifies.

## Acceptance criteria

- [ ] A `PUT` containing the entire loaded entry, including `id` and scheduling fields, returns 200 without applying those fields
- [ ] An omitted optional field becomes null
- [ ] Adding a meaning schedules the first review for one day later
- [ ] Clearing a meaning clears the schedule and removes the entry from the queue
- [ ] Re-adding a meaning restarts at a 1-day interval and count 0
- [ ] Editing only `explanation` leaves the schedule unchanged
- [ ] `updated_at` changes and `created_at` does not
- [ ] A blank `term` returns 422 and changes nothing
- [ ] Updating or deleting an unknown ID returns 404
- [ ] Delete returns 204 with no body, and deleting the same ID again returns 404
- [ ] After a delete, the entry's review events are gone from `GET /review-events`

## Out of scope

- Partial updates with `PATCH`, which the frontend does not use

## Constraints

- Stay inside `backend/`
- Use the service from T06
- Do not configure the input model to forbid extra fields

### T09: Review queue, submission, and events ([#7](https://github.com/tingxuanwu/vocab-kasten/issues/7))

**Priority:** P0. **Depends on:** T07.

## Goal

`GET /review-queue`, `POST /entries/{id}/reviews`, and `GET /review-events` behave as `openapi.yaml` specifies.

## Acceptance criteria

- [ ] The queue contains only complete entries that are due, most overdue first
- [ ] Incomplete and not-yet-due entries are excluded
- [ ] A submission returns 200 with the updated entry and records one review event
- [ ] A not-yet-due complete entry can still be reviewed, because "Review again" relies on it
- [ ] An incomplete entry returns 409 and records nothing
- [ ] An invalid or missing `result` returns 422 and records nothing
- [ ] An unknown ID returns 404
- [ ] The event stores the previous and next intervals
- [ ] The first review of a new entry records a previous interval of 1
- [ ] If recording the event fails, the entry's schedule is unchanged
- [ ] `GET /review-events` returns events oldest first, and `?entry_id=` filters them
- [ ] An unknown `entry_id` returns an empty list

## Out of scope

- Limits on sessions or daily reviews, which the spec does not include

## Constraints

- Stay inside `backend/`
- Use the service from T06
- Save the schedule and event in one transaction

### T10: Dashboard endpoint ([#8](https://github.com/tingxuanwu/vocab-kasten/issues/8))

**Priority:** P0. **Depends on:** T05.

## Goal

`GET /dashboard` returns statistics derived from stored data, grouped by the learner's local days.

## Acceptance criteria

- [ ] `total_entries` includes incomplete entries
- [ ] `reviewed_this_week` counts a word reviewed several times only once
- [ ] `weekly_activity` counts every review event
- [ ] `weekly_activity` always has seven consecutive dates, oldest first, ending today, with days of 0 included
- [ ] An empty database returns zeros and seven dates
- [ ] A review at 23:30 UTC on Nov 6 counts as Nov 7 with `?timezone=Europe/Berlin`, and as Nov 6 with no parameter
- [ ] Reviews older than the window are excluded
- [ ] An unknown time zone returns 422
- [ ] The dates are still seven distinct days across a daylight-saving change
- [ ] Reviews of a deleted entry no longer count

## Out of scope

- Metrics the spec excludes, such as accuracy and due-today counts (§6.7)

## Constraints

- Stay inside `backend/`
- Do not store counters; derive everything (spec §6.7)
- Compute by calendar date. Do not copy the mock's approach of subtracting 24-hour periods, which can repeat a date when clocks change.
- Include `tzdata` if the target platforms need it

### T11: Contract test against `openapi.yaml` ([#12](https://github.com/tingxuanwu/vocab-kasten/issues/12))

**Priority:** P1. **Depends on:** T07–T10, D3.

## Goal

A test fails whenever the running API and `openapi.yaml` stop matching.

## Acceptance criteria

- [ ] A pytest test compares `openapi.yaml` with FastAPI's generated schema
- [ ] Removing or renaming an endpoint in either makes it fail
- [ ] Changing a success status code in either makes it fail
- [ ] Removing or renaming a request or response field in either makes it fail
- [ ] Changing whether a field is required makes it fail
- [ ] The test passes on the finished API

## Out of scope

- Generating frontend types from the schema, because `types.ts` is small enough to maintain by hand

## Constraints

- Stay inside `backend/tests/`
- Ignore representation differences that do not change meaning, such as how nullable types are written, and FastAPI's automatically added 422 responses

### T12: Frontend HTTP client ([#9](https://github.com/tingxuanwu/vocab-kasten/issues/9))

**Priority:** P0. **Depends on:** D5.

## Goal

A `VocabService` implementation calls the API in `openapi.yaml`, ready to swap in without changing the UI.

## Acceptance criteria

All are checked by Vitest tests with `fetch` stubbed.

- [ ] Every `VocabService` method calls the method and path in `openapi.yaml`
- [ ] The base URL comes from `VITE_API_BASE_URL`, defaulting to `http://localhost:8000/api`
- [ ] A 404 from `getEntry` resolves to `null`
- [ ] A 404 from other methods rejects with `NotFoundError`
- [ ] A 409 or 422 rejects with `ValidationError`
- [ ] A 500 or network failure rejects rather than returning empty data
- [ ] `deleteEntry` resolves on a 204 without trying to parse a body
- [ ] An empty search sends no `search` parameter
- [ ] A search for `Äpfel & Birnen` is URL-encoded correctly
- [ ] `getDashboardStats` sends the browser's IANA time zone

## Out of scope

- Selecting this client in the app, moved to T13
- Showing server error details in the UI, because the current generic messages meet spec §7

## Constraints

- Stay inside `frontend/src/services/`
- Do not change the `VocabService` interface or UI components
- Use `fetch`; do not add an HTTP library
- `LOVABLE_API_KEY` and other secrets do not belong in this client

### T13: Switch the frontend to the real backend ([#10](https://github.com/tingxuanwu/vocab-kasten/issues/10))

**Priority:** P0. **Depends on:** T08, T09, T10, T12, D4.

## Goal

The app stores and reads all data through the backend, with no visible design changes.

## Acceptance criteria

With the frontend and backend both running:

- [ ] The first run against a new database shows the empty states, with no seed words
- [ ] A captured word still appears after a browser refresh
- [ ] A captured word still appears after restarting the backend
- [ ] A word appears in a second browser, showing the data is no longer in `localStorage`
- [ ] Editing, adding a meaning, deleting, and searching all work from the UI
- [ ] A due card can be revealed and answered, and its next review date updates
- [ ] The dashboard's numbers and chart match the actions taken
- [ ] With the backend stopped, each page shows its existing error message rather than crashing
- [ ] All existing Vitest tests pass

Text length limits (the same limits as #3: `term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250 characters)

The frontend enforces them with a **visible inline error before submit, not the HTML `maxLength` attribute**. `maxLength` silently cuts off pasted text, and spec §6.1 says the learner's text must not be rewritten.

- [ ] Typing or pasting text longer than a field's limit into the quick-capture field or any edit-form field keeps all of the text in the field. Nothing is cut off
- [ ] Submitting with an over-limit field shows an inline error under that field, in the same style as the existing "can't be empty" error, naming the limit, for example "Keep this under 100 characters". No request is sent to the backend, and the typed text stays in the form
- [ ] A value of exactly the limit submits and saves. Once the text is shortened to the limit, the error goes away on the next submit
- [ ] Several over-limit fields in the edit form each show their own error
- [ ] The frontend counts the same way as the backend: Unicode code points of the raw value, before trimming. A term of 100 `😀` is accepted, even though JavaScript's `"😀".length` is 2, and `" "` followed by 100 letters is rejected. A whitespace-only optional field over its limit is rejected, as in #3
- [ ] If the backend still returns a 422 for a save, for example because the limits drift apart, the page shows a visible error message, keeps the typed text, and stays on the same page: the edit form doesn't navigate to `/vocabulary`, and the capture field isn't cleared. There's no uncaught error in the browser console. A Vitest component test covers this for both the capture field and the edit form, with the service rejecting with `ValidationError` (`mockRejectedValueOnce`, see `_docs/testing-guidelines.md` §7)
- [ ] Vitest tests cover the inline limit errors for the capture field and the edit form, including the exact-limit, one-over and emoji cases

## Out of scope

- Importing browser data, moved to F3
- Automated browser tests, moved to T14

## Constraints

- The swap belongs in `frontend/src/services/index.ts`, as `AGENTS.md` architecture notes require
- Keep `mock.ts` and `scheduler.ts` for frontend tests; UI code may keep using `isComplete` for display only
- Keep `ssr: false` on data routes
- Preserve the approved UI (spec §7, §15)
- Define the five limits once in `frontend/src/services/` (for example next to `EntryInput` in `types.ts`) and use them in both forms. They must match `maxLength` in `openapi.yaml`'s `EntryInput`
- Count characters with code points (`[...value].length` or `Array.from(value).length`), not `value.length`
- The length errors appear only when a limit is exceeded and reuse the existing error styling, so the approved UI doesn't change otherwise. A character counter isn't required

### T14: Playwright end-to-end tests (deferred, no issue yet)

**Priority:** P1. **Depends on:** T04, T13.

## Goal

A small browser test suite proves the main journeys work across the real frontend, backend, and database, locally and in CI.

## Acceptance criteria

- [ ] Capture: a saved word shows "No meaning yet" and is not in Review
- [ ] Complete: adding a meaning removes that label, and the word is not due until the next day
- [ ] Review: a due card hides its meaning until revealed, and answering it removes it from the queue
- [ ] Delete: a confirmed delete removes the word, and cancelling keeps it
- [ ] Dashboard: a completed review changes the displayed counts
- [ ] Tests run against a temporary database and leave the development database unchanged
- [ ] The CI workflow runs them, and a failure turns the run red

## Out of scope

- Visual regression and cross-browser runs, because the spec asks for a small suite
- Cascade checks in the browser, already covered by T05 and T08

## Constraints

- Add files under `frontend/` and update `.github/workflows/ci.yml`
- A word is not due for a day, so create due cards by setting `next_review_at` directly in the temporary database
- Do not add test-only API endpoints

### T15: Remove Lovable leftovers ([#13](https://github.com/tingxuanwu/vocab-kasten/issues/13))

**Priority:** P1. **Depends on:** T13.

## Goal

Nothing in the repository directs people or agents back to Lovable, and the app keeps working.

## Acceptance criteria

- [ ] `frontend/AGENTS.md` no longer has Lovable rules, and its still-accurate architecture notes are kept in the root or frontend file
- [ ] The page source no longer contains `twitter:site` `@Lovable`
- [ ] Calls to `reportLovableError` and the Lovable error-reporting file are gone, and errors are still logged to the console
- [ ] The error page still appears when a route throws
- [ ] Lint, tests, and build all pass
- [ ] Searching the repository for "lovable" finds only the build dependency from F1 and anything deliberately kept

## Out of scope

- Replacing `@lovable.dev/vite-tanstack-config`, moved to F1
- The README rewrite, moved to T16

## Constraints

- Stay inside `frontend/` and `AGENTS.md`
- `.lovable/` files ask that the owner be consulted before deletion, so get approval before removing them

### T16: Project README ([#14](https://github.com/tingxuanwu/vocab-kasten/issues/14))

**Priority:** P1. **Depends on:** T13.

## Goal

Someone who has never seen the project can install, run, and test it using only the README.

## Acceptance criteria

- [ ] A root `README.md` describes the product and the MVP scope
- [ ] Following it on a fresh clone starts both frontend and backend
- [ ] It includes commands for every test suite, and they work as written
- [ ] It lists all environment variables and their defaults
- [ ] It explains that deleting an entry also deletes its review history (required by spec §6.3)
- [ ] It links to `_docs/spec.md` and `openapi.yaml`
- [ ] `frontend/README.md` no longer describes Lovable as the way to develop this project

## Out of scope

- Deployment guides, excluded by spec §10
- Documenting CI and Playwright, added with T04 and T14

## Constraints

- Stay inside `README.md` and `frontend/README.md`
- Run every documented command before finishing

### T17: Keep search results stable while typing ([#15](https://github.com/tingxuanwu/vocab-kasten/issues/15))

**Priority:** P2. **Depends on:** T13.

## Goal

Typing in search does not flash a loading state or send a request for every keystroke.

## Acceptance criteria

- [ ] While typing, the previous results stay visible until new ones arrive
- [ ] "Loading…" does not replace the list during a search
- [ ] Typing a word quickly sends one request for the final text, confirmed in the browser's network panel
- [ ] Results for an older search never overwrite those of a newer one
- [ ] Clearing the box shows all entries again
- [ ] "No matches." still appears when nothing matches
- [ ] The first page load still shows "Loading…"
- [ ] A failed search still shows the existing error message

## Out of scope

- Fuzzy matching and result highlighting, which the spec does not include

## Constraints

- Stay inside `frontend/src/routes/vocabulary.index.tsx` and its tests
- Use TanStack Query features already in the project; do not add a library
- This was found by reading the code, so confirm it in the browser first

## 5. GitHub Issues

Done on 2026-11-08: the backlog and decisions D1–D5 were approved, and issues #1–#15 were filed in priority order, P0 first. Each issue is labeled with its priority and area.

Not filed yet:

- T04 (CI) and T14 (Playwright), deferred by the owner for now
- F1–F3, follow-ups outside the MVP

Groomed by the PM so far: #1 (T02). Once an issue is groomed, the issue is the source of truth; its section here is kept in sync.
