# VocabKasten testing standards

**Status:** Approved 2026-11-08
**Applies to:** `frontend/`, `backend/`, and CI
**Based on:** `_docs/spec.md` §10 and `openapi.yaml`

This document holds the rules for how we test: layers, conventions, mocking, edge cases, commands, gates and the Definition of Done. It does not track project status. What's built and which issues are done is in `_docs/tasks.md` §1, and the real test results are what QA reports on each issue.

Every section labels the tools and practices it describes:

- **[Exists]** is in the repository today and works.
- **[Planned]** is already a backlog task, so it is agreed scope that hasn't been built yet.
- **[Proposed]** is a new recommendation from this document. It needs approval before anyone builds it.

Tools that aren't installed appear only under [Planned] or [Proposed], and the reason is given.

---

## 0. Tools available

Use only what is listed as installed. Installing anything else needs an issue that allows it (§14).

| Area | Installed and used **[Exists]** | Not installed |
| --- | --- | --- |
| Frontend | Vitest 4 with jsdom, React Testing Library, `@testing-library/jest-dom`. Config in `frontend/vitest.config.ts` (includes `src/**/*.{test,spec}.{ts,tsx}`); `frontend/src/test/setup.ts` stubs `window.scrollTo` and `window.matchMedia` and blocks real network requests (§7). Type check with `npx tsc --noEmit` (no npm script). ESLint with Prettier (`npm run lint`, exits 0; warnings allowed) | |
| Backend | pytest, FastAPI's `TestClient` (`httpx`), SQLite, `tzdata`. `uv` manages dependencies (see `backend/README.md` Setup) | |
| Contract test | `backend/tests/test_contract.py` (T11, #12): `openapi.yaml` checked against FastAPI's generated schema, in plain pytest with PyYAML and no extra package | |
| End-to-end | **[Exists]** T14 (#43): Playwright (`@playwright/test`), Chromium only, in its own npm package `e2e/` at the repository root (`e2e/package.json`, `e2e/playwright.config.ts`). Browsers are installed with `npx playwright install chromium`. Since T29 (#56) it runs against its own docker compose stack, so it also needs Docker with the compose plugin and uv (for `integration/stack.py`), but not `npm ci` in `frontend/` or `uv sync` in `backend/` | |
| Compose integration | **[Exists]** T28 (#55): pytest and httpx in their own uv project `integration/`, driving Docker through the `docker compose` CLI with `subprocess` (no testcontainers) | |
| CI | GitHub Actions | **[Exists]** T04: `.github/workflows/ci.yml`, a `backend` job and a `frontend` job |
| Coverage | | `@vitest/coverage-v8` and `pytest-cov`. **[Proposed]** as a report-only CI step (§12) |
| Accessibility | **[Exists]** T14 (#43): `@axe-core/playwright` in `e2e/`, used only by `e2e/tests/accessibility.spec.ts` (§10) | No axe in unit tests (§10) |

Authentication is out of MVP scope (spec §4), so there is nothing to test for it (§9).

---

## 1. Testing philosophy and quality principles

1. **Test behaviour the learner or the API client can observe**, not implementation details. A good test names a rule from the spec or an acceptance criterion from an issue, and fails when that rule breaks.
2. **Test each rule at the lowest layer that can prove it**, and add a higher-layer test only to show the pieces are wired together. The scheduling table (spec §6.6) belongs in unit tests. "Finished cards don't come back" (issue #1) needs a component test, because the bug was in the UI's caching.
3. **Tests are deterministic.** They don't use the real clock, the network, shared databases, real `localStorage` from earlier tests, random ordering, or fixed sleeps.
4. **A bug fix starts with a failing test.** The repository already does this: commit `dc0c8c2` added failing tests for #1, and `ddb0812` fixed them. Keep both commits separate so the history shows the test failing first.
5. **Coverage is a prompt for questions, not a target.** There's no blanket percentage. What's required is the list of business rules in §8.1, each covered by at least one test.
6. **Keep the suite fast and boring.** The whole frontend suite runs in about 10 seconds. A test that needs a sleep, a retry or a comment explaining that it's flaky is a bug in the test.
7. **Don't add frameworks to solve problems we don't have.** Every tool proposed below is tied to a specific gap.

---

## 2. Unit testing strategy

**What counts as a unit:** pure functions and single classes with no I/O, such as scheduling rules, derived states (`isComplete`, `isDue`), blank-string handling and date arithmetic.

### Frontend [Exists]

- The frontend has no scheduling rules: the backend owns them (spec §6.6), and `scheduler.ts` was removed in T13 (#10). The in-memory test double `mock.ts` keeps a private copy only so that, in component tests, an answered card leaves the queue as it does on the backend. The rules are tested in the backend, not through that copy.
- Frontend unit tests cover pure UI helpers, such as the query retry rule (`src/router.test.ts`).
- Pass a fixed `Date` for "now". Don't let tests depend on `new Date()`. When a component reads the clock itself (the dashboard's "today"), fix it with `vi.useFakeTimers({ toFake: ["Date"] })` and `vi.setSystemTime(...)`, and restore real timers afterwards.

### Backend [Exists]

Scheduling is a backend service (`app/services/scheduling.py`, spec §6.6). Its tests in `backend/tests/test_scheduling.py` are the only tests of the rule table. The contract test is `backend/tests/test_contract.py` (§3).

- The scheduling service takes `now` as an argument or as an injected clock. Tests never patch `datetime` globally.
- Use `pytest.mark.parametrize` for the interval table, so each row of spec §6.6 is reported as a separate case.

```python
# backend/tests/test_scheduling.py  (illustrative; see the real file for names)
import pytest
from datetime import datetime, timedelta, timezone
from app.services.scheduling import next_schedule

T0 = datetime(2026, 1, 10, 12, tzinfo=timezone.utc)

@pytest.mark.parametrize("consecutive_before, expected_interval", [
    (0, 3), (1, 7), (2, 14), (3, 30), (4, 30), (10, 30),
])
def test_remembered_uses_the_interval_for_the_streak(consecutive_before, expected_interval):
    result = next_schedule(consecutive_before, "remembered", now=T0)
    assert result.interval_days == expected_interval
    assert result.next_review_at == T0 + timedelta(days=expected_interval)

def test_again_resets_streak_and_interval_to_one_day():
    result = next_schedule(3, "again", now=T0)
    assert (result.consecutive_remembered, result.interval_days) == (0, 1)
```

---

## 3. Integration testing strategy

The project has three kinds of integration test. The table shows what each one proves.

| Kind | Proves | Where | State |
| --- | --- | --- | --- |
| **Service tests** | The in-memory test double behaves like the backend: create, update, review, delete, search, dashboard week | `src/services/services.test.ts` against `createMockService` | [Exists] |
| **Component and route tests** | A route renders the right state and calls the service correctly: loading, empty, error, navigation, query caching | `src/test/*.test.tsx` | [Exists] |
| **API tests** | HTTP endpoints, validation, status codes, persistence and cascade deletes against a real SQLite database | `backend/tests/test_entries.py`, `test_reviews.py`, `test_dashboard.py` | [Exists] (#5 to #8) |
| **Contract test** | `openapi.yaml` and FastAPI's generated schema agree | `backend/tests/test_contract.py` | [Exists] (#12) |
| **Compose integration tests** | The Docker image works on PostgreSQL with `docker-compose.yaml`: healthy start, built frontend and cache headers, page URL fallback, the API, data in Postgres, persistence across an app restart, no Postgres port on the host, non-root app process, recovery after a Postgres restart. Run against their own stack (project `vocabkasten-it`, `docker-compose.test.yaml`, throwaway credentials), never the owner's `.env`, stack, volume or image | `integration/tests/` (own uv project: pytest and httpx, Docker driven through the `docker compose` CLI) | [Exists] (T28, #55) |

### Service tests [Exists]

`createMockService` is an in-memory test double: it keeps its state in memory only, with no `localStorage` and no latency. Its only options are `now` and `seed`. Use a fresh `createMockService({ now })` per test, with a controllable clock:

```ts
function setup() {
  let current = T0;
  const svc = createMockService({ now: () => current });
  return { svc, advance: (days: number) => (current = new Date(current.getTime() + days * DAY_MS)) };
}
```

The business rules themselves are tested by the backend's API tests. The mock service tests check only the test double, and stay for as long as component tests use it.

### Component and route tests [Exists]

- Render the route's component directly (`Route.options.component`) inside a `QueryClientProvider` with `retry: false`.
- If the behaviour depends on the cache surviving navigation, **share one `QueryClient` across mounts**, as `review-queue.test.tsx` does. A fresh client per mount would have hidden bug #1.
- Query by role, label and visible text (`getByRole("button", { name: "Reveal answer" })`, `getByLabelText("Meaning (English)")`). Use `data-testid` only when there's no accessible name, for example `card-term`.
- Prefer `findBy*` and `waitFor` over manual delays.

### API tests [Exists]

- Use FastAPI's `TestClient` with a **temporary SQLite database for each test**. Override the database dependency rather than editing global config. Note that `TestClient` needs `httpx` installed.
- Assert the status code **and** the response body shape for every endpoint.
- Turn on foreign keys for every connection, and test that they're on (T03 acceptance criterion).

```python
# backend/tests/conftest.py  (illustrative)
@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_schema(engine)
    app.dependency_overrides[get_db] = session_factory(engine)
    yield TestClient(app)
    app.dependency_overrides.clear()
```

```python
# backend/tests/test_entries.py  (illustrative)
def test_deleting_an_entry_also_deletes_its_review_events(client, make_entry, clock):
    entry = make_entry(term="Haus", meaning="house")
    clock.advance(days=1)
    client.post(f"/api/entries/{entry['id']}/reviews", json={"result": "remembered"})

    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204
    assert client.get(f"/api/entries/{entry['id']}").status_code == 404
    assert count_review_events(entry["id"]) == 0
```

Use the paths and status codes defined in `openapi.yaml`, not the ones in this example.

---

## 4. End-to-end testing strategy [Exists, T14]

Decided 2026-11-25, built in T14 (#43). The step-by-step design and acceptance criteria are in `_docs/tasks.md`, T14.

- **Tool:** Playwright, as the spec names it (§10), in the root `e2e/` package (§5).
- **What E2E is for:** checking that the real frontend, backend and database work together. Each test checks something no lower layer can see: that a click was saved, that the page shows fresh data after a change, or that a rule depends on the frontend and backend agreeing. Calculations (intervals, dashboard counts, week boundaries) are already tested in the backend and stay there.
- **Scope: 4 journeys**, plus one accessibility scan (§10):
  1. **Capture, then complete.** Capture a term with no meaning. It shows "No meaning yet" in Vocabulary and isn't in Review. Open it, add an English meaning and save. The label is gone.
  2. **Review a due card.** The meaning stays hidden until "Reveal answer". After **Remembered**, a page reload shows "Nothing to review right now", and "Review again" shows the word. *Why the reload:* the card leaves the screen after any answer, so only a reload, which asks the backend for the due queue again, shows that the answer was saved. *Why "Review again" shows it:* that practice round lists every complete word, due or not, while the normal session lists only due words.
  3. **Again and Remembered schedule differently.** Answer one due word with **Again** and another with **Remembered**. Through the API, the first has `interval_days` 1 and the second 3, each with `next_review_at` about that many days after the review (±1 minute). Only the difference between the two buttons is checked here. The full 1/3/7/14/30 sequence stays in `test_scheduling.py` and the API tests.
  4. **Delete updates the list and the dashboard.** Seed a word reviewed today. The dashboard shows it under collected words, reviewed this week and today's bar. Delete it with confirmation. It's gone from Vocabulary, and on the dashboard all three numbers have dropped. *Why:* the backend tests already check the numbers. This checks that the dashboard doesn't show cached, out-of-date numbers.
- **Not in E2E:** each scheduling interval, every validation message, cancelling a delete, the "Review again" button on its own, and visual layout. Lower layers cover them, or a component test is enough.
- **Note:** answers in a "Review again" practice round are real reviews and change the schedule (`_docs/tasks.md`, "Owner observations, 2026-11-08", point 2; allowed by #7). A test that clicks through a practice round changes due dates too.
- **Environment:** since T29 (#56), the suite runs only against its own docker compose stack: the Docker image (backend and built frontend, one origin for pages and `/api`) on PostgreSQL. The stack is `docker-compose.yaml` + `docker-compose.test.yaml` + `docker-compose.e2e.yaml` with `--env-file integration/compose-test.env` (throwaway credentials), project `vocabkasten-e2e`, image tag `vocabkasten-e2e`, app on `127.0.0.1:18100` (`VOCABKASTEN_E2E_PORT`). Playwright's global setup (`e2e/support/global-setup.ts`) starts it through `integration/stack.py` (the `E2E` stack; the same lifecycle as the integration tests, §11), and global teardown always removes it with `down -v --remove-orphans`, also after failures and Ctrl-C (`VOCABKASTEN_E2E_KEEP=1` keeps it for debugging). Every run, also `-g` on one test, rebuilds the image and starts on a fresh stack and an empty database. It never uses your `.env`, your stack, volume or image, so it runs next to `make run`, `make compose-up` and `make test-integration`. One base URL, `http://127.0.0.1:<port>`, defined in `e2e/support/env.ts`, serves the pages and the `api` fixture. There's one app and one database, so tests run one at a time (`workers: 1`). Before each test, the database is emptied through the API by deleting every entry (reviews go with them by cascade), and the test clock is reset to the real time. The dev-server mode of T14 (two `webServer`s on a temporary SQLite file) was removed; it is in the git history (#43).
- **Guard:** the suite deletes every entry and moves the clock, so it must never reach other data. There is no setting for the URL or host, only the port, and 8000 (your own app) is refused. `stack.py` refuses the project names `vocab-kasten` and `vocabkasten-it`. Before the first test, global setup checks that the base URL's port is the one `docker compose -p vocabkasten-e2e port app 8000` reports and that the app has `VOCABKASTEN_CLOCK_OFFSET_FILE` (only the E2E stack has it); if not, the run stops and no entry is deleted. Only then does it set a marker, and the `api` fixture refuses to run without it, so a run with skipped setup or a hand-edited `baseURL` fails instead of deleting entries.
- **Time:** a word becomes due one day after it gets a meaning, and E2E tests don't wait a real day. The backend has a **test-only clock offset**: when the environment variable `VOCABKASTEN_CLOCK_OFFSET_FILE` is set, `get_now()` adds the number of seconds stored in that file to the real time. A test moves time forward by writing to the file, and the backend reads it again on every request. The variable is set only in `docker-compose.e2e.yaml`. Global setup creates a new host folder for it before `up` (folder `0755`, file `0644`, set explicitly, so the app's user, uid 1000, can read it when the host user is another uid, as on GitHub's runners), which is bind-mounted read-only at `/e2e-clock` and removed with the stack. Without the variable, `get_now()` returns the real time. This was chosen over editing the database directly (the tests would depend on the table layout) and over a test-only endpoint (an API that must never be switched on in production). Tests that check the dashboard don't move the clock, because the dashboard's "today" also comes from the browser's clock.
- **Seeding:** set up data through the public API (`POST /api/entries`, `POST /api/entries/{id}/reviews`), not through the UI, except for the steps the test is about. A review can be submitted for any complete word, due or not (`openapi.yaml`, `submitReview`), so a word "reviewed today" needs no clock change.
- **In CI:** the `e2e` job in `.github/workflows/ci.yml` runs `make test-e2e`, report-only (`continue-on-error: true`) until the suite has passed for a week, then a required check (§12). It installs uv, the `e2e/` packages and Chromium (not the `backend/` or `frontend/` dependencies), keeps the stack with `VOCABKASTEN_E2E_KEEP=1` so it can print the compose logs on a failure, and always removes it in a last step. It uploads the HTML report and the traces and screenshots of failed tests as the `playwright-report` artifact (kept 7 days).

---

## 5. Test naming and organisation conventions

### Frontend [Exists, with formalised conventions]

| Test type | Location | Example |
| --- | --- | --- |
| Unit and service | Next to the source file: `src/services/*.test.ts` | `services.test.ts` |
| Route and component | `src/test/<feature>.test.tsx` | `review-queue.test.tsx`, `vocabulary-flows.test.tsx`, `dashboard.test.tsx`, `backend-errors.test.tsx`, `length-limits.test.tsx` |
| Shared setup | `src/test/setup.ts` | Browser API stubs and the `fetch` guard only |

- `describe` names the feature or situation: `"review queue across visits"`, `"review queue within a session"`.
- `it` reads as a sentence describing the observable behaviour, in domain words: `"shows nothing to review after finishing a session and returning"`. Avoid names like `"works"`, `"test 1"` or `"calls invalidateQueries"`.
- If a file was written for an issue, its header comment links the issue (`// Issue #1: …`).
- **[Proposed]** When `services.test.ts` grows past about 200 lines, rename it `mock.test.ts`, after the file it tests.

### Backend [Exists]

```
backend/tests/
  conftest.py          # settings, client, clock, make_entry, db, session_factory fixtures
  test_app.py          # app factory and startup
  test_cors.py         # CORS settings
  test_database.py     # database URL, startup errors, SQLite setup
  test_models.py       # tables, constraints, cascades
  test_schemas.py      # validation, JSON output, match with openapi.yaml
  test_scheduling.py   # pure scheduling rules, no DB
  test_clock.py        # get_now and the test-only clock offset file used by E2E
  test_entries.py      # /api/entries through the API
  test_reviews.py      # reviews, review queue and review events through the API
  test_dashboard.py    # dashboard service (no DB) and /api/dashboard through the API
  test_contract.py     # openapi.yaml against FastAPI's generated schema (GET /openapi.json), with mutation tests
```

The folder is flat: one file per module or resource. Unit tests for a pure service sit in its own file (`test_scheduling.py`) or in a section of the resource's file (`test_dashboard.py`).

- Test function names state the behaviour: `test_blank_meaning_makes_entry_incomplete_and_clears_next_review`.
- Use one `assert` concept per test. Several asserts about the same outcome are fine.

### E2E [Exists, T14]

`e2e/tests/<journey>.spec.ts` in the repository root, a separate npm package (`e2e/package.json`) beside `backend/` and `frontend/`, because these tests run the whole app. Decided 2026-11-25. The frontend's Vitest never sees them. For T14: `capture-and-complete.spec.ts` (journey 1), `review.spec.ts` (journeys 2 and 3), `delete.spec.ts` (journey 4) and `accessibility.spec.ts`. Shared helpers (API seeding, database reset, clock) go in `e2e/support/`: `fixtures.ts` provides the `test` every spec imports, which empties the database through the API and resets the clock before each test. Test names read as sentences, like the frontend's `it` names.

---

## 6. Test data, fixtures and factories

### Frontend [Exists]

- **Empty service:** `createMockService()`, then create exactly the entries the test needs. This is the default.
- **Seed data:** `createMockService({ seed: true })` gives 5 entries. Three are due (`die Sehnsucht`, `gemütlich`, `unterwegs`), one isn't yet due (`Feierabend machen`), and one is incomplete (`die Schadenfreude`). Use the seed only when a test needs that realistic mix, and **say in a comment which seed facts the test relies on**, as `review-queue.test.tsx` does.
- The mock has no `storageKey`: nothing persists between tests, and the app never uses the mock (`services/index.ts` selects the HTTP client).
- Use real German data, including the awkward cases: umlauts and ß (`Äpfel`, `die Straße`), multi-word phrases (`Feierabend machen`), and articles (`die Sehnsucht`).
- **[Proposed]** Add a `src/test/factories.ts` with a `makeEntry(overrides)` helper only when 3 or more test files build `VocabularyEntry` objects by hand. Until then, create entries through the service, because that also runs the real scheduling logic.

### Backend [Exists]

- Use the pytest fixtures in `backend/tests/conftest.py`, not a factory library. The domain has two models, so `factory_boy` would add a dependency without real benefit.
  - `client` is a `TestClient` with a temporary SQLite database.
  - `clock` is a controllable clock injected into the app.
  - `make_entry` creates an entry through the API and returns the response JSON.
  - `db` and `session_factory` give direct database access for setting up state the API can't create.
- Reuse helpers from existing test files by importing them by name (for example from `test_entries.py`), rather than copying them.
- Each test gets its own database. Tests never read or write the development database (T03 acceptance criterion).
- Store and compare timestamps in UTC. Assert ISO 8601 strings that include a timezone.

---

## 7. Mocking and stubbing rules

**Rule of thumb:** mock at the system boundary, and never mock the thing you're testing.

| Boundary | Rule | Status |
| --- | --- | --- |
| `services` (frontend data access) | In component tests, point `services.*` at a real in-memory `createMockService` with `vi.spyOn(services, "listEntries").mockImplementation(svc.listEntries)`. This tests real behaviour through the production import path | [Exists] |
| Failure cases | Use `mockRejectedValueOnce(...)` on a single call, so the rest of the flow stays real. Reject with the error the HTTP client really throws: `new HttpError("…", null)` for an unreachable backend, `ValidationError` for a 409 or 422, `NotFoundError` for a 404. For an entry changed in another browser, change it through the test double instead (`svc.deleteEntry(id)`) | [Exists] |
| Router | Mock `Link` and `useNavigate` from `@tanstack/react-router` (`importOriginal`, then override). Assert on `navigate` calls instead of rendering a full router | [Exists] |
| Toasts | Use `vi.spyOn(toast, "error")` to assert error messages | [Exists] |
| Browser APIs jsdom lacks | Stub them in `src/test/setup.ts` only (`scrollTo`, `matchMedia`) | [Exists] |
| Network | No test makes a real request. `src/test/setup.ts` replaces `globalThis.fetch` with a function that rejects with "Unexpected network request in a test: <url>". It's a plain assignment, not `vi.spyOn`, so `vi.restoreAllMocks()` doesn't undo it. A test that needs `fetch` spies on it itself | [Exists] |
| Clock | Inject it: `createMockService({ now })` on the frontend, the `clock` fixture overriding the app's clock dependency on the backend. Use `vi.useFakeTimers()` only for timer-driven UI behaviour, or `vi.useFakeTimers({ toFake: ["Date"] })` when a component reads "today" itself (`dashboard.test.tsx`), and restore the real timers afterwards | [Exists] |
| Scheduler and domain rules | **Never mock.** They're the product | Rule |
| Database (backend) | **Never mock.** Use a real temporary SQLite database. The cascade delete and foreign-key behaviour only exist in the database | Rule |
| HTTP client (frontend) | `src/services/http.test.ts` (#9) tests `createHttpService` with `vi.spyOn(globalThis, "fetch")` returning `Response` objects whose bodies are shaped like `openapi.yaml` (its `VocabularyEntry`, `ReviewEvent` and `DashboardStats` examples). No real backend and no MSW. Don't add MSW unless several test files end up needing realistic network behaviour | [Exists] |

Always restore mocks: `afterEach(() => { cleanup(); vi.restoreAllMocks(); })`. Every existing test file does this.

---

## 8. Error handling and edge-case testing

### 8.1 Business rules that must be covered

Every rule below needs at least one test at the layer shown. This list replaces a coverage percentage. QA checks it on every change that touches these areas.

The last column names where the covering tests are, so QA can check that none was lost. The engineer updates it in the task that adds or moves those tests. Name tests and files; don't record counts or progress notes here.

| Rule (spec) | Layer | Covered by |
| --- | --- | --- |
| A blank or whitespace-only term is rejected (§6.1) | Service/API, UI | Service ✓ (test double), but asserts only `toThrow()` (see 8.3). API ✓ for create and update, asserting the 422 `loc` (`test_entries.py`, #5, #6) |
| An entry without a meaning is incomplete and not in review (§6.1, §8.3) | Service/API, E2E | Service ✓. API ✓ that it is unscheduled (null `next_review_at`, #5, #6). API ✓ that it is not in the review queue and can't be reviewed (409), including a whitespace-only stored meaning and a meaning cleared with `PUT` (`test_queue_holds_exactly_the_due_complete_entries`, `test_entry_whose_meaning_is_cleared_leaves_the_queue`, `test_incomplete_entry_cannot_be_reviewed`, `test_whitespace_only_stored_meaning_cannot_be_reviewed` in `test_reviews.py`, #7) |
| The first meaning sets a 1-day interval, due one day later (§6.1) | Unit, Service/API | Service ✓. Unit ✓ (`test_scheduling.py`, #4). API ✓ on create and on update (#5, #6) |
| Clearing the meaning clears the schedule. Re-adding it restarts at 1 day (§6.2) | Service/API | Service ✓. API ✓ (`test_entries.py`, #6) |
| Editing optional fields keeps the schedule (§6.2) | Service/API | Service ✓. API ✓ (`test_entries.py`, #6) |
| Intervals are 3/7/14/30/30. Again resets (§6.6) | Unit | Unit ✓ (backend `test_scheduling.py`, #4). The frontend scheduler tests were removed with `scheduler.ts` (#10) |
| Each review is stored with its previous and next interval (§6.6, §8.2) | Service/API | Service ✓. API ✓ (`test_each_review_stores_one_event_with_the_previous_and_next_interval`, `test_event_previous_interval_is_the_stored_interval_before_the_review`, `test_entry_stored_without_a_schedule_can_be_reviewed_and_records_a_null_previous_interval`, `test_two_reviews_at_the_same_time_are_stored_as_two_reviews` in `test_reviews.py`, #7) |
| Delete cascades to review events (§6.3, §8.2) | API (real DB), E2E | API ✓ on a real SQLite database (`test_deleting_an_entry_deletes_its_review_events`, #6). Model-level cascade in `test_models.py` (#3). E2E pending T14 |
| Search is case-insensitive over term and meaning, including incomplete entries and German characters (§6.4, `openapi.yaml`) | Service/API | Service ✓. API ✓, including `ÄPFEL` finding `Äpfel` (`test_search_ignores_case_for_umlauts`, #5) |
| Revealing the answer isn't a review. Only an outcome counts (§6.5) | Component | ✓ (`review-queue.test.tsx`). One review per outcome, even when clicked twice quickly (`records one review when an outcome is clicked twice quickly`, `disables both outcomes while a review is being recorded` in `backend-errors.test.tsx`, #10) |
| Finished cards don't come back on a revisit (#1) | Component | ✓ |
| Dashboard stats are derived, counting the current calendar week (Monday to today, in the requested time zone) with each word once (§6.7) | Unit, Service/API, Component | Service ✓ for the test double's calendar week (`dashboard counts reviews from Monday to today`, `dashboard doesn't count a review from last Sunday on Monday`, `dashboard shows 0 for days after today` in `services.test.ts`, #10). Component ✓ for the chart's Monday-to-Sunday columns and upcoming days (`dashboard.test.tsx`, #10). Unit ✓ for the week and day assignment without a database (`test_week_is_monday_to_sunday_around_a_saturday`, `test_service_counts_distinct_entries_and_every_event_per_day`, `test_service_ignores_events_before_monday_and_after_today` in `test_dashboard.py`, #8). API ✓ (`test_word_reviewed_three_times_counts_once_but_each_review_counts_on_its_day`, `test_total_counts_complete_and_incomplete_entries`, `test_entry_that_lost_its_meaning_still_counts_its_reviews_and_in_the_total`, `test_deleted_entry_events_no_longer_count`, `test_both_values_reset_when_the_week_rolls_over_on_monday`, `test_time_zone_puts_today_in_a_different_week`, `test_week_with_the_spring_daylight_saving_change`, `test_week_with_the_autumn_daylight_saving_change`, `test_dashboard_is_repeatable_and_stores_nothing` in `test_dashboard.py`, #8) |
| Submitted text is preserved without rewriting (§6.1) | Service/API, Component | Service ✓. API ✓ for create and update (#5, #6). Component ✓ that over-limit text is kept whole with an inline error, counted in code points, for the capture field and the edit form (`length-limits.test.tsx`, #10) |
| Each page shows a visible error when the backend can't be reached, and keeps the learner's input when a save fails (§7) | Component, Unit | Component ✓ for the dashboard (`dashboard.test.tsx`), the vocabulary list, the entry page and review, and for failed captures, edits, deletes and reviews, including a 422 (`backend-errors.test.tsx`, #10). Unit ✓ that queries retry once and only for `HttpError` with status `null` or 5xx (`src/router.test.ts`, #10) |
| Entries changed in another browser don't break a page (§7) | Component | ✓ (`backend-errors.test.tsx`, #10): deleting an already deleted entry returns to the list, saving to a deleted entry keeps the text, a review card deleted or emptied elsewhere is skipped, a background refetch doesn't refill the edit form, and a quick second capture creates one entry |

### 8.2 Edge cases to consider for every task

The engineer tests the relevant ones, and QA checks they're tested. If the PM lists them in the issue, so much the better.

- **Blank vs. empty vs. null:** `""`, `"   "`, `null` and a missing field, for `term` and `meaning`.
- **Time boundaries:** an entry due exactly at "now" counts as due (`<=`). Check the moment just before and just after.
- **Week boundaries:** the week is the calendar week, Monday to Sunday, in local time. A review at Monday 00:00 local counts, and one at Sunday 23:59:59 local the day before doesn't. Check across midnight in local time, because `weekly_activity` dates are local, and on the Monday the week rolls over (both values reset). Elapsed time doesn't decide: a review last Sunday, 24 hours ago, doesn't count on Monday.
- **Unicode:** umlauts, ß, case folding (`ÄPFEL`), and leading or trailing whitespace in search.
- **Search wildcards:** searching for `%` or `_` matches those characters literally (backend `LIKE` escaping).
- **Stale state:** an entry is deleted or loses its meaning while it's in a review session (covered for the queue in `review-queue.test.tsx`, and for answering such a card in `backend-errors.test.tsx`), or changes while its edit form is open (`backend-errors.test.tsx`).
- **Unknown IDs:** get, update, delete or review a non-existent ID.
- **Double submission:** clicking an outcome twice records one review.
- **Large inputs:** the backend limits field lengths (`MAX_LENGTHS` in `app/schemas/entry.py`). Test a value exactly at the limit and one character over, and that a long value still renders in the UI.

### 8.3 Error handling rules

- **Assert the specific error, not just that something failed.** The service throws `ValidationError` and `NotFoundError`, so tests should check `rejects.toThrow(ValidationError)` or `rejects.toBeInstanceOf(NotFoundError)`. **[Proposed]** Tighten `"rejects a blank term"`, which uses a bare `.toThrow()`.
- **The UI shows an error the learner can see and recover from.** `"keeps the same card on screen when a submission fails"` is the model: the call fails, the message is visible, and no state is lost.
- **The API returns the status codes in `openapi.yaml`** for each failure: validation errors with a field-level message, 404 for unknown IDs, and 409 or 422 where the contract says. Assert both the code and the body.
- **Unexpected exceptions don't leak stack traces** in API responses.

---

## 9. Authentication and authorization testing

**MVP status:** no authentication or authorization. The spec excludes accounts (§4), and `openapi.yaml` sets `security: []`. There's nothing to test for login, sessions or permissions, and tasks must not add auth tests or auth code.

What to test now:

- **No credentials are needed or sent.** After T12, the HTTP client test asserts that requests carry no `Authorization` header and use `credentials: "same-origin"`: the browser's own cookies go only to the page's origin (a private Codespaces port needs its login cookie on `/api`), never to another origin. The app sets no cookies itself. This keeps the contract honest.
- **CORS is the only access control.** A request from an allowed origin gets CORS headers for `GET`, `POST`, `PUT` and `DELETE`, and a request from a disallowed origin doesn't. Allowed origins come from an environment variable (T03 acceptance criterion, decision D5).

If accounts are added later (not MVP), that task must add, at minimum:

- A test that every non-public endpoint returns 401 without credentials.
- Ownership tests: user A gets 404 (not 403, which would leak that the entry exists) for user B's entries, across get, update, delete, review and search.
- Tests that dashboard stats count only the current user's data.
- An update to this section.

---

## 10. Accessibility and security testing considerations

### Accessibility

**[Exists]** The UI already uses `label htmlFor`, `aria-invalid`, `aria-describedby`, `role="status"` for loading, `role="alert"` for errors, `role="alertdialog"` for delete confirmation, `role="img"` with a label on the activity chart, and `nav aria-label="Primary"`.

Rules:

- **Testing Library queries are the first accessibility check.** If a test can't find a control with `getByRole` or `getByLabelText`, a screen-reader user probably can't either. Fix the markup rather than adding a `data-testid`.
- Assert accessibility state where it matters, for example that an invalid term field has `aria-invalid="true"` and that its error text is linked by `aria-describedby`.
- **Manual keyboard check** for any task that changes a page: you can reach and use every control with Tab, Enter, Space and Escape, focus is visible, and the review flow (reveal, then Again or Remembered) works without a mouse. QA records it in the verdict.
- **[Exists, T14]** `@axe-core/playwright` scans the four pages (Dashboard, Vocabulary, an entry, Review with a revealed card) in their own test file, `accessibility.spec.ts`, so an accessibility finding doesn't hide a journey failure. The test fails on `serious` and `critical` violations. It's a single dev dependency that reuses Playwright. Decided 2026-11-25. Don't add `jest-axe` or `vitest-axe` to unit tests: jsdom can't compute colour contrast, so they find less and duplicate the Playwright check.

### Security

The MVP is a single-user app with no auth or secrets, so the risks are mostly injection and data handling.

- **Rendering user text:** terms, meanings and examples render as text, never as HTML. A test that saves `<img src=x onerror=alert(1)>` as a term and asserts it appears literally guards this. There's no `dangerouslySetInnerHTML` in app code today. Keep it that way.
- **SQL:** queries go through SQLAlchemy with bound parameters. The search wildcard test in §8.2 also covers string building.
- **Validation:** Pydantic rejects unknown or invalid field types. Add one API test per endpoint with a malformed body.
- **Secrets:** none in the repo (see `frontend/AGENTS.md`). CI must not need secrets to run the test suite.
- **Dependencies:** `bunfig.toml` enforces a 24-hour minimum package age for bun installs. **[Proposed]** CI runs `npm audit --audit-level=high` as a report-only step at first. No new scanning tools.
- Use `/security-review` on changes that touch input handling, the API layer or CORS.

---

## 11. Test execution commands

### Frontend [Exists] (run from `frontend/`)

| Purpose | Command |
| --- | --- |
| Install | `npm ci` (npm is the package manager per D1. `bun` isn't installed) |
| Run all tests once | `npm test` |
| Watch mode | `npm run test:watch` |
| One file | `npx vitest run src/test/review-queue.test.tsx` |
| One test by name | `npx vitest run -t "keeps the same card on screen"` |
| Type check | `npx tsc --noEmit` (**[Proposed]** add `"typecheck": "tsc --noEmit"` to `package.json` in T01 or T04) |
| Lint | `npm run lint` |
| Build | `npm run build` |

### Backend [Exists] (run from `backend/`)

| Purpose | Command |
| --- | --- |
| Install `uv` (Codespace) | See `backend/README.md` Setup |
| Install dependencies | `uv sync` |
| Run all tests | `uv run pytest` |
| One file or test | `uv run pytest tests/test_entries.py -k review_events` |
| Stop at first failure, verbose | `uv run pytest -x -vv` |

### End-to-end [Exists] (run from `e2e/`)

| Purpose | Command |
| --- | --- |
| Needs | Docker with the compose plugin, and uv. No `.env`, no `npm ci` in `frontend/`, no `uv sync` in `backend/` (the image builds both) |
| Install (once) | `npm ci` in `e2e/`, then `npx playwright install chromium` (add `--with-deps` if system libraries are missing). `uv run` installs `integration/`'s packages by itself |
| Run all tests | `npm test` (from the repo root: `make test-e2e`) |
| One test by name | `npx playwright test -g "schedule the next review"` (also starts a fresh stack) |
| Another host port (default `127.0.0.1:18100`; 8000 is refused) | `VOCABKASTEN_E2E_PORT=18101 make test-e2e` |
| Keep the stack for debugging | `VOCABKASTEN_E2E_KEEP=1 make test-e2e`; the run prints the command that removes the stack and the clock folder |
| Open the last HTML report | `npm run report` |

`npm test` runs `playwright test`. Its global setup prints `E2E stack: vocabkasten-e2e on http://127.0.0.1:18100`, checks Docker, creates the clock folder, removes a leftover `vocabkasten-e2e` stack, checks that the port is free, builds the image as `vocabkasten-e2e` and waits with `up --build --wait`, then runs the guard (§4). Global teardown runs `down -v --remove-orphans` and removes the clock folder, also after failing tests and Ctrl-C; a failing `up` is cleaned up by global setup itself. The exit code is Playwright's.

### Compose integration tests [Exists, T28] (run from the repo root)

| Purpose | Command |
| --- | --- |
| Needs | Docker with the compose plugin, and uv. No `.env` |
| Run all tests | `make test-integration` (same as `cd integration && uv run pytest`) |
| One scenario | `cd integration && uv run pytest -k postgres_restart` |
| Another host port (default `127.0.0.1:18000`) | `VOCABKASTEN_IT_PORT=18001 make test-integration` |
| Keep the stack for debugging | `VOCABKASTEN_IT_KEEP=1 make test-integration`; the run prints the `down -v` command that removes it |

The run removes a leftover test stack first, builds the image as `vocabkasten-it`, waits with `up --wait`, and always runs `down -v --remove-orphans` on the project `vocabkasten-it` afterwards, also after failures and Ctrl-C.

---

## 12. CI quality gates [Exists, T04]

CI runs on every push and pull request (spec §10). It's continuous integration only. There's no deployment workflow, so don't call it CI/CD.

| Gate | Blocks merge? | Available after |
| --- | --- | --- |
| Frontend `npm ci` uses the lockfile | Yes | T01 |
| `npm run lint` with 0 errors (warnings allowed) | Yes | T01 |
| `tsc --noEmit` passes | Yes | Now |
| `npm test` passes | Yes | Now |
| `npm run build` succeeds | Yes | Now |
| `uv run pytest` passes | Yes | Now |
| Contract test (`openapi.yaml` vs. generated schema) | Yes | T11. It exists (`backend/tests/test_contract.py`) and runs as part of `uv run pytest` in the `backend` job (§11) |
| Playwright E2E | Yes, once stable for a week. Report-only before that (`e2e` job, `continue-on-error: true`) | T14 (#43). Runs in CI, against the compose stack since T29 (#56) |
| Compose integration tests (`make test-integration`) | Yes, once stable for a week. Report-only before that (`integration` job, `continue-on-error: true`) | T28 (#55). Runs in CI |
| `npm audit --audit-level=high` | No, report only | **[Proposed]** |
| Coverage report | No, report only. Never a percentage gate | **[Proposed]**, needs `@vitest/coverage-v8` and `pytest-cov` |

Rules:

- A failing gate is fixed or the change is reverted. Don't skip a test or mark it `.skip` to get a green build without a linked issue.
- A flaky test is a bug. Open an issue, fix it within the task, or quarantine it with `it.skip` and an issue link in the same commit.
- **[Proposed]** Protect `main` on GitHub so required checks must pass before a PR merges.

---

## 13. Definition of Done for testing

A task's testing is done when all of these are true:

- [ ] Every acceptance criterion in the issue is covered by at least one automated test, or the issue comment explains why it was checked by hand (for example, the keyboard check).
- [ ] Tests sit at the lowest layer that proves the behaviour (§2 to §4).
- [ ] A bug fix includes a test that failed before the fix, in its own commit or clearly marked.
- [ ] The relevant edge cases from §8.2 are tested, or noted as not applicable.
- [ ] No business rule from §8.1 that the task touches has lost coverage.
- [ ] Tests are deterministic: injected clock, isolated data, no sleeps, mocks restored.
- [ ] The full suites for the parts touched pass locally (`npm test`, `uv run pytest`), and lint and type checks pass.
- [ ] The issue comment lists the commands run and their results.
- [ ] This document is updated if the task introduces a new test layer, tool or convention.

---

## 14. How the PM, Engineer and QA agents use this document

This document sits alongside the role files in `_docs/team/` and don't replace them. The Software Engineer and QA role files reference this document directly. `_docs/process.md` links it for everyone.

### PM (optional)

The PM role file doesn't require this document. It still helps when grooming to copy the relevant edge cases from §8.2 into the acceptance criteria, and to flag any task that needs a tool that isn't installed.

### Software Engineer (`_docs/team/software-engineer.md`)

- Read §1, §5, §7 and §13 before writing tests. Use the existing patterns (service setup with an injected clock, `services` spies backed by `createMockService`, role-based queries).
- For bugs, commit the failing test first.
- Don't install a new test dependency unless the issue allows it. If one seems necessary, comment on the issue.
- Finish with the §13 checklist and paste the commands and results into the issue comment.

### QA Engineer (`_docs/team/qa-engineer.md`)

- Run the commands in §11 for every area the change touches, and report them exactly as run, with the real counts, for example: `uv run pytest`, 735 passed, 0 failed.
- Check each acceptance criterion against running code, then check the tests against §8.1 and §8.2. List any case the criteria describe that no test covers, as the role file requires. A missing test for an acceptance criterion is a finding, but the verdict is still based on the criteria and the running code.
- For UI changes, do the manual keyboard check (§10) and record it.
- Don't fix tests or code. Report findings in the issue comment.

---

## 15. Keeping this document current

- Update this document as part of the task that changes the testing setup: a new tool, layer or convention. In practice that means T01, T04, T11 and T14. Move items from [Planned] or [Proposed] to [Exists] at that point, including the §0 table.
- Don't record project status, issue progress or test counts here. Project status goes in `_docs/tasks.md` §1; test results go in the issue comment.
- Keep it short. If a section grows into a tutorial, link to the tool's docs instead.
