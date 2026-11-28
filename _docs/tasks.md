# VocabKasten MVP backlog

**Status:** Approved. Tasks are filed as GitHub Issues (linked in §3).
**Assessed:** 2026-11-07, against `_docs/spec.md`, `openapi.yaml`, and the code in `frontend/`. Current state updated 2026-11-28.

## 1. Repository assessment

### Current state (updated 2026-11-28)

Update this table when an issue changes what exists. It replaces the status table that used to be in `_docs/testing-standards.md` §0. Don't record test counts here; QA reports them on each issue.

| Area | State |
| --- | --- |
| Frontend | React 19, TypeScript (`strict`), TanStack Router and Query, Vite 8, Tailwind, Radix/shadcn UI. A client-only single-page app: `index.html` loads `src/main.tsx`, and nothing renders on a server. TanStack Start, its Lovable Vite config and nitro were removed (T24, #46). The UI is largely complete. All data access goes through `VocabService` (`src/services/types.ts`). The app runs on the backend: `src/services/index.ts` selects the HTTP client (`src/services/http.ts`, #9), with nothing in `localStorage` (#10). `src/services/mock.ts` is an in-memory test double for component tests, and `scheduler.ts` is gone; scheduling lives in the backend (#10). Finished review cards no longer come back (#1) |
| Frontend tooling | Vitest tests pass. `npx tsc --noEmit` passes. `npm run lint` exits 0 (7 `react-refresh` warnings remain). `npm` is the package manager; only `package-lock.json` exists (#11) |
| Backend | FastAPI, SQLAlchemy, SQLite or PostgreSQL (psycopg), pytest, managed with `uv`. Done: skeleton (#2), models and schemas (#3), scheduling (#4), database URL (#19), entries create/get/list/search (#5), update/delete (#6), interval constraints (#21), review queue, submission and events (#7), dashboard (#8). All MVP endpoints in `openapi.yaml` exist. The engine uses `pool_pre_ping`, so the app recovers after a PostgreSQL restart instead of answering 500 (T28, #55). It runs on PostgreSQL as well as SQLite, and the backend tests also run on PostgreSQL when `VOCABKASTEN_TEST_DATABASE_URL` is set (T26, #50). Tables are still created at startup, without migrations (D2, F2) |
| Docker | Two-stage `Dockerfile` (T25, #48): a Node stage builds the frontend, and the Python stage runs FastAPI with uvicorn as a non-root user, serving `/api` and the built frontend from one origin, with a health check on `GET /api/dashboard`. On its own the image uses SQLite in the volume `vocabkasten-data`. `docker-compose.yaml` (T27, #52) adds PostgreSQL (`postgres:17-alpine`): settings from the git-ignored `.env`, the app starts only after Postgres is healthy, only the app's port is published, and the data is in the volume `pgdata`. Not deployed anywhere yet (F10, F11) |
| Integration | HTTP client `createHttpService` and the Vite dev proxy for `/api` to port 8000 done (#9). The app runs on the backend: every page reads and writes through the HTTP client, queries retry once for temporary failures, and pages show their errors when the backend is down (#10) |
| Contract test | `backend/tests/test_contract.py` compares `openapi.yaml` with the generated schema and runs with `uv run pytest` (#12) |
| End-to-end tests | Playwright suite in the root `e2e/` package (T14, #43): 4 journeys, an axe scan of the four pages and routing checks for direct loads, reloads and unknown URLs (`routing.spec.ts`, T24, #46), run with `make test-e2e` (or `cd e2e && npm test`) against its own docker compose stack (T29, #56): the Docker image on PostgreSQL, project `vocabkasten-e2e`, app on 127.0.0.1:18100, started and always removed by Playwright's global setup and teardown through `integration/stack.py`, with a guard so it only ever runs against that stack. The backend's time moves through the test-only `VOCABKASTEN_CLOCK_OFFSET_FILE` in a bind-mounted folder, set only in `docker-compose.e2e.yaml` |
| Compose integration tests | `integration/` (T28, #55), its own uv project: pytest and httpx check the Docker image on PostgreSQL through `docker-compose.yaml` plus the test-only `docker-compose.test.yaml` (9 scenarios, including recovery after a Postgres restart). `make test-integration` starts its own stack (project `vocabkasten-it`, port 127.0.0.1:18000, throwaway credentials) and always removes it; it never uses `.env` or the owner's stack, volume or image |
| CI | `.github/workflows/ci.yml` (T04, #39): a `backend` job and a `frontend` job on every pull request and push to `main`, plus a report-only `e2e` job (`continue-on-error: true`) that runs Playwright against the compose stack (T14, #43; T29, #56) and a report-only `integration` job that runs `make test-integration` (T28, #55) |
| Tooling | `Makefile` at the repo root (T23, #36): `make install`, `make run` (both dev servers), `make test`, `make test-e2e` (T14, #43), `make test-integration` (T28, #55), `make lint`, `make build`, `make docker-build` and `make docker-run` (T25, #48), `make compose-up` and `make compose-down` (T27, #52), and `make screenshots`, which takes the README screenshots on demo data in the E2E stack (#59); `make help` lists them. `make build` (`npm run build`) writes a static site to `frontend/dist/`: `index.html`, hashed assets in `assets/`, `favicon.ico` and `robots.txt`, servable by any static file server that falls back to `index.html`; `npm run preview` serves it on port 4173 (T24, #46). The Docker image serves it (T25, #48) |
| Docs | `_docs/` is current. Root `README.md` (#14), rewritten for first-time readers with screenshots (#59). Developer details are in `_docs/development.md`, `e2e/README.md` and `integration/README.md` (#59). `frontend/AGENTS.md`, `frontend/README.md` and `frontend/src/routes/README.md` describe the client-only build; the Lovable notes and `frontend/.lovable/` are gone (T24, #46, which absorbed #13). The only mention of Lovable outside `_docs/` is the history sentence in the root README |

### Original assessment, 2026-11-07

The rest of this section is the assessment as first written. It is the baseline spec §15 refers to; the table above shows what has changed since.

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
| Run and test documentation (§3) | Partial | `frontend/README.md` is about Lovable; no root README (T16, #14) |

### Bug confirmed during assessment

**Finished review cards come back (T02).** A throwaway test finished a three-card session, unmounted the page, and remounted it with the same query client. The real queue was empty, but the page showed "Card 1 of 3" with `die Sehnsucht`. Reviewing those cards again would wrongly lengthen their schedule. The test was removed afterwards.

### Repository issues found (all resolved)

- `AGENTS.md` linked to `_docs/process.md`, which did not exist. Resolved: the file exists.
- `frontend/AGENTS.md` contained Lovable rules that contradicted the move to Claude Code (T15). Resolved in T24 (#46), which absorbed #13.
- `uv` was required by `AGENTS.md` but not installed in the Codespace. Resolved in T03 (#2).
- The root `.gitignore` did not cover SQLite files or Python build output. Resolved in T03 (#2).

### Owner observations, 2026-11-08

The owner tried the app in the browser (`npm run dev`, still on the browser-storage mock until #10) and reported two things. Checked against the spec, the code and the tests. Neither is an MVP bug; both are proposed as follow-ups F4 to F6 below. No issues filed yet.

**1. "The same word can be added as an entry more than once."** Confirmed, and intended.

- Frontend: `createEntry` in `services/mock.ts` only rejects a blank term. The capture field in `routes/vocabulary.index.tsx` saves and shows "Saved “…”" with no check.
- Backend: `POST /api/entries` (#5, PR #24) has no check either, and `test_same_term_twice_creates_two_entries` in `backend/tests/test_entries.py` pins that, as #5 requires ("Creating the same term twice creates two entries").
- Spec: §6.1 says the learner decides what counts as one entry and the submitted text is kept as typed; §1 makes capture frictionless. Blocking or merging duplicates would break both: "die Bank" (bench) and "die Bank" (bank) are legitimately two entries.
- Recommendation: a **non-blocking reminder**, never a block. The word is saved as usual; the success toast then says it is already in the collection, with a link to the existing entry. Post-MVP (F4). Whether it also applies when an edit changes a term to match another entry is still to be decided (raised in #6).
- What "similar" means, first version: the same term after trimming, collapsing inner spaces and ignoring case (with ß and ẞ as in #5's search), also when one side has a leading article (der, die, das): "Sehnsucht" and "die Sehnsucht" match. Not included: umlaut spellings ("Strasse"), which can follow once #23 lands; other forms ("Apfel" and "Äpfel"), typos, and similar meanings (spec §14, AI).
- Shape: frontend only. After a save, call the existing `listEntries(search)` with the term without its article, then compare the results client-side with the rule above, excluding the entry just saved. No backend or `openapi.yaml` change. Build it after #10, so it is tested against the real search. If the check fails, the save still counts and no reminder is shown.

**2. "Reviewing has to finish the whole round to count; leaving and coming back restarts the round."** Not what the code does. Each answer is saved at once; what restarts is the counter, and the practice round.

- Each card is saved the moment Again or Remembered is pressed: `submit` in `routes/review.tsx` calls `services.submitReview` per card, which updates the schedule and records a review event (`services/mock.ts`). Nothing is saved at the end of the round. This matches spec §6.5: a review is complete when the outcome is submitted.
- On return, the page loads the queue again (#1, merged in PR #16). Answered cards are no longer due, so only the remaining cards come back. But the counter starts again at "Card 1 of" the smaller total, and the "You reviewed N words" count starts from zero. Nothing says "1 reviewed earlier". That is most likely what looked like a restart.
- Evidence: `src/test/review-queue.test.tsx` passes 10 of 10 (run 2026-11-08). "shows only the remaining cards after answering one and returning" goes from "Card 2 of 3" to "Card 1 of 2" with the second word; "shows nothing to review after finishing a session and returning" shows "Nothing to review right now".
- A card that was revealed but not answered comes back on return ("still shows a card that was revealed but not answered"), as §6.5 requires.
- Genuine gap: the "Review again" practice round is a snapshot of all complete words held only in the page (`frontend/AGENTS.md`). Leaving it drops it ("shows the due queue, not the practice cards, after leaving a practice round"); pressing "Review again" again starts from card 1 with every complete word, including the ones just practised. Those answers were saved too and changed the schedule, as #7 allows.
- Recommendation: no bug fix. Post-MVP UX follow-ups F5 (show progress on return) and F6 (resume a practice round). Both build on #1's behaviour and belong after #10, so they use the backend's queue (#7) and review events.

## 2. Decisions needed

The tasks below assume the recommended option. Changing a decision changes the tasks named.

| # | Decision | Recommendation | Why | Affects |
| --- | --- | --- | --- | --- |
| D1 | Which frontend package manager? | npm | `README` documents it, `package-lock.json` exists, and `bun` is not installed here | T01, T04 |
| D2 | Alembic migrations or `create_all` at startup? | `create_all`, documented, with F2 done before anyone stores real data | The spec allows either. During the MVP the database holds no data worth keeping (D4), so a schema change is just a reset, while Alembic would need a migration for each change. `create_all` never alters existing tables, so once real words are stored, schema changes need F2. Switching later costs about an hour: set up Alembic, generate one baseline migration from the same models, and run `alembic stamp head` on existing databases. | T03, T05, F2 |
| D3 | Which is the API source of truth? | `openapi.yaml`, enforced by a test against FastAPI's generated schema | The spec names the generated schema, but the frontend and backend need a contract to build against first | T11 |
| D4 | Keep words saved in the browser mock? | No, start with an empty database | The current data is seed and test data. Import is follow-up F3. | T13 |
| D5 | CORS or a Vite dev proxy? | Vite dev proxy for development; CORS, with allowed origins by environment variable, for separate-origin setups. Revised by the owner 2026-11-09 (was: CORS only) | In the Codespace, forwarded ports are private (GitHub login cookie), so a cross-origin call from port 8080 to 8000 without credentials is blocked, and making 8000 public would expose the unauthenticated API. Same-origin `/api` also suits cookie-based sessions later. CORS stays for tests and for setups where frontend and backend are separate origins | T03, T12 |

## 3. Prioritized backlog

Tasks are listed in implementation order. Issues were filed by priority, P0 first, so issue numbers follow priority rather than this order. T04 has issue #39. T14 has issue #43. T24 has issue #46. T25 has issue #48. T26 has issue #50. T27 has issue #52. T28 has issue #55. T29 has issue #56.

- **P0:** the MVP does not work without it.
- **P1:** the spec requires it, but the app works without it.
- **P2:** polish, can be cut if time runs short.

| ID | Issue | Task | Priority | Area | Depends on |
| --- | --- | --- | --- | --- | --- |
| T01 | [#11](https://github.com/tingxuanwu/vocab-kasten/issues/11) | Frontend baseline: one package manager, lint passing | P1 | Frontend | D1 |
| T02 | [#1](https://github.com/tingxuanwu/vocab-kasten/issues/1) | Fix finished review cards reappearing | P0 | Frontend | None |
| T03 | [#2](https://github.com/tingxuanwu/vocab-kasten/issues/2) | Backend skeleton | P0 | Backend | D2, D5 |
| T04 | [#39](https://github.com/tingxuanwu/vocab-kasten/issues/39) | GitHub Actions CI | P1 | Testing | T01, T03 |
| T05 | [#3](https://github.com/tingxuanwu/vocab-kasten/issues/3) | Database models and API schemas | P0 | Backend | T03 |
| T06 | [#4](https://github.com/tingxuanwu/vocab-kasten/issues/4) | Scheduling service | P0 | Backend | T03 |
| T18 | [#19](https://github.com/tingxuanwu/vocab-kasten/issues/19) | Configure the database with a connection URL | P1 | Backend | T05 |
| T19 | [#21](https://github.com/tingxuanwu/vocab-kasten/issues/21) | Reject zero and negative intervals in the contract, schemas and database | P1 | Backend | T05 |
| T07 | [#5](https://github.com/tingxuanwu/vocab-kasten/issues/5) | Create, get, list, and search entries | P0 | Backend | T05, T06 |
| T08 | [#6](https://github.com/tingxuanwu/vocab-kasten/issues/6) | Update and delete entries | P0 | Backend | T07 |
| T09 | [#7](https://github.com/tingxuanwu/vocab-kasten/issues/7) | Review queue, submission, and events | P0 | Backend | T07 |
| T10 | [#8](https://github.com/tingxuanwu/vocab-kasten/issues/8) | Dashboard endpoint | P0 | Backend | T05 |
| T11 | [#12](https://github.com/tingxuanwu/vocab-kasten/issues/12) | Contract test against `openapi.yaml` | P1 | Testing | T07–T10, D3 |
| T12 | [#9](https://github.com/tingxuanwu/vocab-kasten/issues/9) | Frontend HTTP client | P0 | Integration | D5 |
| T13 | [#10](https://github.com/tingxuanwu/vocab-kasten/issues/10) | Switch the frontend to the real backend | P0 | Integration | T08, T09, T10, T12, D4 |
| T14 | [#43](https://github.com/tingxuanwu/vocab-kasten/issues/43) | Playwright end-to-end tests | P1 | Testing | T04, T13 |
| T15 | [#13](https://github.com/tingxuanwu/vocab-kasten/issues/13) | Remove Lovable leftovers | P1 | Frontend | T13 |
| T16 | [#14](https://github.com/tingxuanwu/vocab-kasten/issues/14) | Project README | P1 | Docs | T13 |
| T17 | [#15](https://github.com/tingxuanwu/vocab-kasten/issues/15) | Keep search results stable while typing | P2 | Frontend | T13 |
| T20 | [#23](https://github.com/tingxuanwu/vocab-kasten/issues/23) | Search finds umlauts and ß from ae, oe, ue and ss | P2 | Backend | T07 |
| T21 | No issue yet | Review empty state explains that new words are due the next day | P2 | Frontend | T13 |
| T22 | No issue yet | Dashboard wording: words reviewed vs. reviews per day | P2 | Frontend | T13 |
| T23 | [#36](https://github.com/tingxuanwu/vocab-kasten/issues/36) | Makefile: one command each to run, test and lint | P2 | Tooling | T01, T03, T12 |
| T24 | [#46](https://github.com/tingxuanwu/vocab-kasten/issues/46) | Static frontend build that the backend can serve. Does F1 and absorbs T15 (#13) | P1 | Frontend | T13, T14 |
| T25 | [#48](https://github.com/tingxuanwu/vocab-kasten/issues/48) | Docker image: backend serves the frontend, SQLite in a volume. Done together with the owner, step by step, without the PM/Engineer/QA subagents | P1 | Backend, tooling | T24 |
| T26 | [#50](https://github.com/tingxuanwu/vocab-kasten/issues/50) | PostgreSQL: the backend runs on Postgres as well as SQLite; backend tests on both. Done together with the owner, step by step | P1 | Backend | T25 |
| T27 | [#52](https://github.com/tingxuanwu/vocab-kasten/issues/52) | docker-compose: Postgres and the app together, settings from `.env`, health checks. Done together with the owner, step by step | P1 | Tooling | T25, T26 |
| T28 | [#55](https://github.com/tingxuanwu/vocab-kasten/issues/55) | Integration tests (pytest + httpx, `integration/`) against an isolated docker-compose test stack; fixes `pool_pre_ping` (scenario 9) | P1 | Testing | T27 |
| T29 | [#56](https://github.com/tingxuanwu/vocab-kasten/issues/56) | Playwright E2E runs only against its own docker-compose stack (project `vocabkasten-e2e`, bind-mounted test clock, guard against other targets); `make test-e2e` and CI job `e2e` keep their names, the dev-server mode is removed | P1 | Testing | T28 |

**Order, not dependency:** T18 comes after T06 and before T07. It only needs T05, but it changes `app/config.py`, `app/database.py` and `tests/conftest.py`, which T07 to T10 build on, so it goes in before the endpoints. T18 was filed after the others, so its ID is out of order in this table. T19 comes after T18 and before T09: it only needs T05, but T09 is the first task that writes review events and intervals above 1 (T07 and T08 only write 1 or null, through the scheduling service), so the contract, schemas and database should reject invalid intervals by then. Its ID is out of order for the same reason. T20 only needs T07 and can go in any time after it. It was filed later as a follow-up from #5, so it is listed last.

**Can run in parallel:** T02 at any time; T05 and T06; T08, T09, and T10; T12 alongside all backend work, because it builds against `openapi.yaml`.

### Follow-ups, not MVP

| ID | Follow-up | Reason |
| --- | --- | --- |
| F1 | Replace `@lovable.dev/vite-tanstack-config` with a direct Vite and TanStack Start setup | Riskier than the MVP needs; the app builds with it today. **Moved into T24 (#46)** on 2026-11-26: a static build needs it. T24 uses plain Vite and TanStack Router, without TanStack Start |
| F2 | Adopt Alembic migrations | Required before anyone stores real data, such as the owner's own vocabulary, because `create_all` cannot change existing tables. See D2. Do this before adding real vocabulary; without it, a schema change means deleting the database. |
| F3 | Import words from browser `localStorage` into the database | Only worthwhile if someone has real data in the mock |
| F4 | Remind, without blocking, when a captured word is already in the collection | Owner request, 2026-11-08. Spec §6.1 lets the learner decide what one entry is, so duplicates stay allowed. Frontend only, using the existing search; after #10, optionally #23 for umlaut spellings. Also to decide: whether the reminder covers editing a term so it matches another entry, not only capture (raised in #6, where `PUT` allows it) |
| F5 | Show review progress when returning to Review, for example "2 reviewed today, 1 to go" | Answers are saved one by one, but the counter restarts at "Card 1 of" the remaining total, which reads as a restart. After #10; today's count can come from review events (#7) |
| F6 | Resume a "Review again" practice round after leaving Review | Practice rounds are a page-only snapshot and start over from card 1. Not required by the spec. After #10 |
| F7 | Close two database-check test gaps from #21's QA: a raw SQL `UPDATE` to a bad value for `consecutive_remembered`, `previous_interval_days` and `next_interval_days` (only `interval_days` is tested), and saving a `ReviewEvent` with an interval below 1 through the ORM (only the entry case is tested) | Test-only. The checks work (QA checked both by hand, 2026-11-09); nothing catches a regression. **Moved into #7 (T09)** on 2026-11-09, as its "Database checks" criteria |
| F8 | Limit a review session to about 20 cards, then end it with an encouraging card such as "You just reviewed 20 words! Way to go!" and two choices: start another session if due words remain, or stop | Owner request, 2026-11-09. Today a session is the whole due queue (`routes/review.tsx`), so a large batch of new words makes one very long session. The queue order (most overdue first, #7) decides which 20 come first. To decide when grooming: the exact size and whether it is a setting; whether a 20-card session takes the first 20 from `GET /api/review-queue` in the frontend or the backend gets a `limit` parameter; how "Again" cards count; and how the end card relates to the existing "Nice work!" screen and "Review again" practice round (F6). Optionally later: a cap on new cards per day. Changes spec §5.4 and §6.5, so the spec is updated in the same task. After #10 |
| F9 | Accept only real IANA zone names for the dashboard's `timezone`: today `localtime` and `Factory` return 200 because the check also reads the system zone folder, so the result can differ by machine. Check against the `tzdata` package's list instead | From #8's QA, 2026-11-09. Harmless today (the frontend sends the browser's IANA name). Small backend change plus tests. A repeated `?timezone=` using one of the values goes to #12's contract notes |
| F10 | Protect the app before any shared or public deployment: an access gate at the hosting layer, or real accounts | No authentication in the MVP (spec §4). Only needed if someone else could reach the app |
| F11 | Personal production setup, separate from development: one Docker image in which FastAPI serves the built frontend and `/api` from one origin (no reverse proxy), the backend without reload, and its own database in a named volume, configured by environment variables; development keeps its own database | Owner wants to run it as a personal app and practise dev vs. prod. **Revised 2026-11-26:** the owner's Docker plan replaces the reverse-proxy idea. Order: two-stage Dockerfile with SQLite (T25, #48), then Postgres, docker-compose, integration and E2E tests against the container, deploy, CD. Needs T24 (#46) first (static build; it replaces F1) and F2 before real data is stored (so updates keep the data) |
| F12 | User accounts: register, log in and log out with session cookies (`HttpOnly`, same origin through the proxy), passwords hashed with a vetted library (e.g. argon2), every entry owned by a user, and each user sees only their own data. Not included at first: password reset by email, third-party login, email verification | Owner decision 2026-11-09: post-MVP feature, also as practice. Not in the MVP (spec §4), so add an Accounts section to the spec first. Needs #10 and F2 first (a new `users` table and `user_id` on entries, keeping existing words by assigning them to the first account); can come before or after F11: a local production setup on your own machine doesn't need login, only a shared or public one does (F10). Tests per `_docs/testing-standards.md` §9 (401 without login, 404 for another user's entries). Covers the "real accounts" option of F10 |
| F13 | Warn when an entry was changed in another window or tab since it was loaded, instead of the last save silently winning | Proposed during #10's grooming, 2026-11-09; owner agreed it is a follow-up. Today the last save wins (#10). Needs a way to detect the change, such as comparing `updated_at` on save |
| F14 | Stop the console 404 after deleting an entry: remove the entry's detail query (`removeQueries` on `queryKeys.entry(id)`) before navigating away, plus a test that the detail endpoint isn't called again after a delete | Found in the owner's manual test of #10, 2026-11-11. After a delete the open detail page refetches the deleted entry and the browser console logs `GET /api/entries/{id} 404`. Harmless: no toast, no visible error, and the 404 is the correct answer. Owner decided to leave it for now; re-check after the MVP |
| F15 | The dashboard chart's screen-reader label includes the daily counts (for example "Review activity this week: Monday 3, Tuesday 0, …"), and the E2E test reads today's count from that label instead of the `chart-day` test IDs | Found while checking T14 (#43), 2026-11-25. Today screen readers announce only "Review activity this week (every review counts)", so the daily numbers are visual only (WCAG 1.1.1). axe doesn't flag it, because the label exists. Small change in `frontend/src/routes/index.tsx`. Owner to decide whether to do it |

Spec §4 lists the features excluded from the MVP, such as AI features and accounts. They are not repeated here.

## 4. Groomed tasks

Archived as written at grooming time. The GitHub issue is the current version of each task, and new tasks are groomed in their issue only (see `_docs/team/pm.md`).

### T01: Frontend baseline: one package manager, lint passing ([#11](https://github.com/tingxuanwu/vocab-kasten/issues/11))

**Priority:** P1. **Depends on:** D1.

## Goal

The frontend has one package manager and a clean lint run, so CI can enforce both.

## Acceptance criteria

- [ ] `frontend/` contains `package-lock.json`, and no longer contains `bun.lock` or `bunfig.toml`
- [ ] `npm ci` succeeds in a fresh clone
- [ ] `npm run lint` exits with 0 and reports no errors
- [ ] `npm test` passes with no tests removed (currently 150 tests in 10 files)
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
  - `tests/conftest.py` provides the temporary-database `client` fixture described in `_docs/testing-standards.md` §3
- Services use the SQLAlchemy session directly. Don't add a separate repository or store layer (spec §15: no premature abstraction)
- Do not add endpoints that are not in `openapi.yaml`, including a health check
- Follow `_docs/testing-standards.md`

### T04: GitHub Actions CI ([#39](https://github.com/tingxuanwu/vocab-kasten/issues/39))

**Priority:** P1. **Depends on:** T01, T03 (both done; T11 and T23 are also done, so the contract test and the Makefile exist). Groomed 2026-11-25. Goal for the project: a credible, visible CI for a Test Automation Engineer portfolio. T14 (Playwright) depends on this task.

## Goal

Every push to `main` and every pull request automatically runs the backend and frontend checks in GitHub Actions, as two separate jobs, and the README shows a status badge for the result.

## Checked on this machine (2026-11-25)

So the criteria below are realistic:

- `cd backend && uv run pytest`: 788 passed (about 17 s), including `tests/test_contract.py`. Each API test uses its own temporary SQLite file (`tmp_path`), so no dev database (`backend/data/`) and no network are needed.
- `cd frontend && npm test`: 10 files, 150 tests passed (about 17 s). `src/test/setup.ts` blocks real network requests, so no network is needed.
- `npm run lint`: 0 errors, 7 `react-refresh` warnings (allowed). `npx tsc --noEmit` passes. `npm run build` passes (about 10 s, writes `frontend/.output/`, which is git-ignored). `git status` stays clean after all of them.
- Versions: `backend/.python-version` is `3.13` and `pyproject.toml` has `requires-python = ">=3.12"`. Node is **not pinned** anywhere (no `.nvmrc`, no `engines`); the machine here has Node 24 and npm 11. `uv.lock` and `frontend/package-lock.json` exist.
- Makefile: `make test` runs backend then frontend tests in one target, and `make lint` runs lint then `tsc`. The jobs must report separately (and the backend job must not install Node, the frontend job must not install Python), so CI calls the underlying commands, not `make test`. Those commands are the same ones the Makefile runs. This is stated in the workflow as a comment, so the two cannot drift unnoticed.

## Acceptance criteria

Checkable locally (before pushing):

- [ ] `.github/workflows/ci.yml` exists and is valid YAML. `name: CI`
- [ ] Triggers: `push` to `main` and `pull_request` (any base branch is fine). No `pull_request_target`, no `schedule`
- [ ] Two jobs with separate names, `backend` and `frontend`, with no `needs` between them, so they run in parallel and each shows its own result
- [ ] Backend job: `astral-sh/setup-uv` (with the uv cache on, keyed on `backend/uv.lock`), Python taken from `backend/.python-version` (no hard-coded version in the workflow), then in `backend/`: `uv sync --locked` and `uv run pytest`. The contract test runs as part of pytest and is not skipped
- [ ] Frontend job: `actions/setup-node` with `cache: npm` and `cache-dependency-path: frontend/package-lock.json`, then in `frontend/`: `npm ci`, `npm run lint`, `npx tsc --noEmit`, `npm test`, `npm run build`, each as its own named step, so the Actions UI shows which one failed. Lint warnings do not fail the job (as today)
- [ ] Node version: pinned to one major version in the workflow (24, the version used in development), so a new Node release cannot turn the build red by itself
- [ ] Every third-party `uses:` is pinned: either to a full version tag or to a commit SHA with the version in a comment (owner's choice, question 3). No `@main`, `@master` or `@latest`
- [ ] Least privilege: top-level `permissions: contents: read` and nothing else. No secrets are referenced, and none are needed
- [ ] Every job has `timeout-minutes` (10 is enough: the slowest job is about 1 minute plus install)
- [ ] `concurrency` with a group per workflow and ref and `cancel-in-progress: true` for pull requests, so a newer push cancels the older run of the same branch. A run on `main` is not cancelled by a later push to `main` (use `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`)
- [ ] The workflow needs no database server, no service container and no env var: it runs on a plain `ubuntu-latest` runner. (A comment in the file says where a Postgres `services:` block would go later)
- [ ] The workflow is structured so T14 can add a third job without touching the two existing ones (see "How T14 extends this" below). A short comment in the file marks the place
- [ ] README: a CI status badge at the top of the root `README.md` (`https://github.com/tingxuanwu/vocab-kasten/actions/workflows/ci.yml/badge.svg?branch=main`, linking to the workflow's page). The sentence "There are no end-to-end browser tests and no CI yet" (Testing section) and the "Status and roadmap" paragraph that lists GitHub Actions CI as not done are updated: CI exists, E2E (T14) still does not. The word "CI/CD" is not used. The README still makes no claim about deployment
- [ ] `_docs/testing-standards.md`: the §0 table row "CI" and the §12 heading change from [Planned] to [Exists], and the §12 contract-test row drops "until CI exists". Gates that CI does not run yet (audit, coverage, Playwright) keep their [Proposed] or [Planned] labels. `_docs/tasks.md` §1 "Current state" (the CI row and the "no CI" sentence) is updated, and the backlog row links this issue
- [ ] `git status` is clean after the checks above, and no file other than the ones named under Constraints changed

Only verifiable after pushing (QA uses `gh`; the owner's account is `tingxuanwu`):

- [ ] The workflow is visible in the Actions tab, and a push of the task branch (or the pull request) starts a run: `gh run list --workflow=ci.yml --branch <branch>` shows it
- [ ] The run is green, with both jobs `completed` and `success`: `gh run view <run-id>` lists the jobs `backend` and `frontend`, and `gh run view <run-id> --log` shows the pytest summary (788 passed or more) and the vitest summary (150 passed or more)
- [ ] Every frontend step listed above appears as its own step in `gh run view <run-id> --json jobs`
- [ ] Caches work: a second run on the same branch logs a cache hit for uv and for npm (`gh run view <run-id> --log | grep -i "cache hit\|cache restored"`)
- [ ] A deliberately failing backend test on a temporary branch turns the `backend` job red and leaves `frontend` green; a deliberately failing frontend test does the reverse. Each is checked once, then the temporary branch is deleted and nothing from it reaches `main` (do not open a mergeable PR for it, or close it unmerged)
- [ ] Pushing a second commit to a pull request branch while the first run is still going cancels the first run (`gh run list` shows `cancelled`)
- [ ] After the pull request is merged, the run on `main` is green and the README badge shows "passing" (a badge reads the latest run on `main`, so it can only be confirmed after the merge)

## How T14 extends this

T14 adds a third job, `e2e`, to the same file. It must not need a rewrite of T04:

- `e2e` uses the same setup steps (setup-uv, setup-node, `uv sync`, `npm ci`), and starts the backend with a temporary SQLite file and the frontend, as `_docs/testing-standards.md` §4 describes
- It installs the Playwright browsers (`npx playwright install --with-deps chromium`), and caches them
- It uploads the Playwright HTML report, and traces and screenshots on failure, with `actions/upload-artifact` (`if: always()`, a short `retention-days`). This is the only addition to `permissions` if any is needed; uploading artifacts does not need extra permissions
- Per `_docs/testing-standards.md` §12, the job is report-only (`continue-on-error: true`) until the suite has been stable for a week, then it becomes a required check
- A job-level `needs: [backend, frontend]` is optional: it saves runner minutes when the unit tests are red

Later, not in T04 or T14: a backend test run against a Postgres service container (the `backend` job gets a `strategy.matrix` or a second job with `services: postgres`), and a CD job (a separate workflow file, run on `main` only, with its own `permissions` and environment). Both would sit beside this workflow without changing it.

## Out of scope

- The Playwright job and report artifacts, moved to T14 (no issue yet, see backlog)
- A backend test run against PostgreSQL, a Docker build, and any deployment or CD job. Spec §4 and §10 exclude them from the MVP; this task only keeps the door open. No follow-up issue is filed
- Report-only steps from `_docs/testing-standards.md` §12: `npm audit`, coverage reports. They are [Proposed] there and need new dev dependencies (coverage) or an owner decision. No follow-up issue yet; the owner decides if they are wanted (question 4)
- A backend linter or formatter (none installed; see the decided question on T23)
- Matrix runs over several Python or Node versions, and Windows or macOS runners
- Branch protection and required checks on `main`: a GitHub setting that only the owner can change, not a file in the repo. See question 1
- Dependabot, CodeQL and other security workflows
- Changing the Makefile. CI does not call `make`, see "Checked on this machine"

## Constraints

- Files: `.github/workflows/ci.yml` (new), `README.md` (badge and the two sentences above), `_docs/testing-standards.md` (the status labels above), `_docs/tasks.md` (status lines). No change to `backend/`, `frontend/src/`, `package.json`, `pyproject.toml` or the Makefile. If a Node version file (`.nvmrc`) is wanted instead of the pin in the workflow, that is question 2
- Run steps from the right folder with `working-directory:` (or `defaults.run.working-directory` per job), not `cd` chains
- Describe this as CI, not CI/CD (spec §10)
- Tests must stay isolated (temporary SQLite files, no network), as the commands are today. CI must not need secrets (`_docs/testing-standards.md` §10)
- Use ready-made actions only from `actions/*` and `astral-sh/setup-uv`. No other third-party actions
- The Engineer cannot see a green run before pushing. Validate the YAML locally (for example `uv run --with pyyaml python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml'))"`; `actionlint` is optional and not to be installed into the project), run the same commands locally, then push and check with `gh run watch`. Fix-forward commits on the task branch are fine
- Commit the workflow and the doc changes as separate commits
- Expected effort: 45 to 60 minutes, most of it waiting for runs

## Open questions for the owner

1. Branch protection: after the first green run, should `main` require the `backend` and `frontend` checks before a PR merges (`_docs/testing-standards.md` §12 proposes it)? It is a repository setting (Settings, Branches), not part of this task's files. Note that required checks are matched by job name, so the job names `backend` and `frontend` should not change afterwards
2. Node version: pin `24` in the workflow only (the default in this task), or also add `frontend/.nvmrc` so local tools and CI read one file? The second needs an extra file outside `.github/`
3. Pin actions to a version tag (`@v4`, readable, the default) or to a full commit SHA with a version comment (stricter supply-chain practice, a stronger portfolio signal, a bit more upkeep)?
4. Should `npm audit --audit-level=high` run as a report-only step? It is cheap, needs nothing new, and may show findings. Default here: not included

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
- A controllable `clock` fixture (`_docs/testing-standards.md` §6), moved to #4 and #5, which are the first tasks that need "now"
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
- Follow `_docs/testing-standards.md`: use a real temporary database and never mock it, use fixtures rather than a factory library, and name tests after the behaviour they check

### T06: Scheduling service ([#4](https://github.com/tingxuanwu/vocab-kasten/issues/4))

**Priority:** P0. **Depends on:** T03.

## Goal

The scheduling rules of spec §6.1, §6.2, §6.5, §6.6 and §8.3 live in one pure backend module, `app/services/scheduling.py`, with pytest tests that use a fixed time and no database or web code. #5 (create), #6 (update) and #7 (review queue and submission) then call it instead of computing `interval_days`, `consecutive_remembered`, `next_review_at` or "complete" and "due" themselves.

## Acceptance criteria

The service

- [ ] `app/services/scheduling.py` exists and imports nothing from `fastapi`, `sqlalchemy`, `pydantic`, `app.models`, `app.schemas`, `app.database` or `app.config`. Checked by reading its imports
- [ ] It never reads the real clock: `grep -nE "datetime\.now|utcnow|date\.today|time\.time" backend/app/services/` finds nothing. Every function that needs the current time takes it as a `now` argument
- [ ] It exposes these names, which #5 to #7 rely on:
  - `Schedule`, a frozen dataclass with `interval_days: int | None`, `consecutive_remembered: int` and `next_review_at: datetime | None`
  - `is_complete(meaning) -> bool`
  - `is_due(meaning, next_review_at, now) -> bool`
  - `schedule_for_new_entry(meaning, now) -> Schedule`
  - `schedule_after_edit(old_meaning, new_meaning, current: Schedule, now) -> Schedule`
  - `schedule_after_review(meaning, current: Schedule, result, now) -> ReviewOutcome`, where `ReviewOutcome` is a frozen dataclass with `schedule: Schedule`, `previous_interval_days: int | None` and `next_interval_days: int`
  - `IncompleteEntryError`, raised when an incomplete entry is reviewed, so #7 can map it to 409
- [ ] None of the functions change their arguments. They return new values

"Complete" (spec §6.1, §8.3)

- [ ] `is_complete` returns `False` for `None`, `""`, `" "`, `"   "`, `"\t\n"`, a non-breaking space `" "` and an ideographic space `"　"`
- [ ] `is_complete` returns `True` for `"apples"`, `" apples "` and `"a"`. Surrounding spaces don't make a meaning blank, and the text isn't changed
- [ ] `is_complete` agrees with `EntryInput` from #3 on every value above and on a zero-width space `"​"` (which is not whitespace, so it counts as a meaning): a test checks that `is_complete(v)` is `True` exactly when `EntryInput(term="x", meaning=v).meaning is not None`. Python's `str.strip()` is the rule, as in `EntryInput`

New entry (spec §6.1, `POST /entries` in `openapi.yaml`)

- [ ] With a non-blank meaning, `schedule_for_new_entry` returns `interval_days` 1, `consecutive_remembered` 0 and `next_review_at` exactly `now + 1 day`
- [ ] With a missing, empty or whitespace-only meaning it returns `interval_days` null, `consecutive_remembered` 0 and `next_review_at` null

Edit (spec §6.2, the table under `PUT /entries/{id}` in `openapi.yaml`)

- [ ] Blank to non-blank: `interval_days` 1, `consecutive_remembered` 0, `next_review_at` exactly `now + 1 day`
- [ ] Blank to non-blank ignores whatever `current` holds. With a stale `current` of interval 30, count 5 and a past `next_review_at`, the result is still 1, 0 and `now + 1 day`
- [ ] Non-blank to blank: `interval_days` null, `consecutive_remembered` 0, `next_review_at` null. This includes a change to whitespace only, such as `"apples"` to `"   "`
- [ ] Non-blank to a different non-blank value (`"apples"` to `"apple"`, and `"apples"` to `" apples "`): `current` is returned unchanged, including an overdue `next_review_at`, a count of 4 and an interval of 30
- [ ] Blank to blank (`None` to `"   "`, `""` to `None`): `current` is returned unchanged
- [ ] Re-completing after a clear restarts the schedule: an entry with count 4 and interval 30 has its meaning cleared (null, 0, null), then gets a meaning again, and ends up with 1, 0 and `now + 1 day` for the `now` of that second edit

Review (spec §6.5, §6.6, `POST /entries/{id}/reviews` in `openapi.yaml`)

- [ ] `remembered` uses the interval for the new count, tested with `pytest.mark.parametrize` so each row is its own case: count before 0 gives count 1 and 3 days, 1 gives 2 and 7, 2 gives 3 and 14, 3 gives 4 and 30, 4 gives 5 and 30, 29 gives 30 and 30, and 100 gives 101 and 30
- [ ] The count keeps increasing past 4, and the interval stays capped at 30 days. It never goes above 30
- [ ] Starting from a newly completed entry (1, 0, due tomorrow), five `remembered` reviews in a row, each fed the previous result, give intervals 3, 7, 14, 30 and 30 and counts 1 to 5
- [ ] `again` gives `interval_days` 1 and `consecutive_remembered` 0, whatever the count before: tested with counts 0, 1, 4 and 12 (interval 30)
- [ ] `remembered` after `again` gives count 1 and 3 days, even when the streak before the `again` was long
- [ ] `next_review_at` is exactly `now + interval_days` days for every result, as a `timedelta(days=…)` on the instant. Tested with `now` values that have seconds and microseconds, which are kept
- [ ] `previous_interval_days` is the `interval_days` of `current` before the review, and `next_interval_days` equals the new `interval_days`. The first review of a newly completed entry gives previous 1 (as #7 expects). A `remembered` after a 30-day interval gives previous 30, next 30. An `again` after an interval of 14 gives previous 14, next 1
- [ ] If `current.interval_days` is null although the meaning is non-blank (stored data from before these rules), the review still schedules normally from the count and `previous_interval_days` is null
- [ ] An entry that isn't due yet can still be reviewed and is rescheduled as usual from the review time. A `remembered` one hour after completion gives 3 days from that moment, not from the old due date
- [ ] Reviewing an entry whose meaning is missing, empty or whitespace-only raises `IncompleteEntryError` and returns nothing
- [ ] `result` may be `"again"`, `"remembered"` or the `ReviewResult` members from `app.schemas` (a `StrEnum`, so the same strings). Any other value, such as `"maybe"`, `"Remembered"` or `""`, raises `ValueError`

Due (spec §8.3, `GET /review-queue` in `openapi.yaml`)

- [ ] An entry whose `next_review_at` is exactly `now` is due
- [ ] One microsecond after `now` is not due, and one microsecond before is due
- [ ] A complete entry with a null `next_review_at` is not due
- [ ] An entry with a blank meaning is not due, even if a past `next_review_at` is still stored
- [ ] The comparison is by instant, not by clock reading: `next_review_at` 10:00 `Z` and `now` 11:00 `+01:00` is due, and `next_review_at` 10:00 `+00:00` with `now` 10:59 `+01:00` is not

Time zones (spec §8.4, matching #3's `UTCDateTime`)

- [ ] A `now` without timezone information makes `schedule_for_new_entry`, `schedule_after_edit`, `schedule_after_review` and `is_due` raise `ValueError` rather than guess. A naive `next_review_at` passed to `is_due` does too
- [ ] Every `next_review_at` the service returns is timezone-aware **in UTC** (`tzinfo` is `datetime.UTC`), even when `now` is in another zone: `now` 10:30 `+01:00` on 2026-01-10 gives `next_review_at` 09:30 `Z` on 2026-01-11 for a 1-day interval. This matters because sessions use `expire_on_commit=False`, so #5 to #7 return the service's value as it is, without a database round trip
- [ ] A day is exactly 24 hours, not a local calendar day. Across the Europe/Berlin change from summer time on 2026-10-25, a 1-day interval from 2026-10-24 12:00 Berlin (10:00 `Z`) gives 2026-10-25 10:00 `Z`, which is 11:00 Berlin. This matches the frontend's `addDays` and spec §6.6 ("review timestamp plus the selected interval")

Guarding inputs

- [ ] A negative `current.consecutive_remembered` makes `schedule_after_review` raise `ValueError`. QA on #3 found that the interval fields accept negative numbers, so the service doesn't trust stored values blindly
- [ ] A `current.interval_days` of 0 or less passed to `schedule_after_review` or `schedule_after_edit` raises `ValueError`
- [ ] Every interval the service returns is one of 1, 3, 7, 14 or 30, or null for an incomplete entry. A test runs a long mixed sequence of `again` and `remembered` and checks this after each step

Tests and docs

- [ ] The tests are in `backend/tests/test_scheduling.py`, next to the existing test files. They use fixed, timezone-aware constants such as `T0 = datetime(2026, 1, 10, 12, tzinfo=UTC)`, never the real clock, and don't patch `datetime` globally or add a time-freezing library
- [ ] The tests are named after the behaviour, for example `test_again_after_a_long_streak_resets_to_one_day`, and need no database fixture
- [ ] `uv run pytest` passes from `backend/`, including all existing tests from #2 and #3, and the development-database guard in `tests/conftest.py` still passes
- [ ] `backend/README.md` lists `app/services/` under Layout as the scheduling rules, and `tests/test_scheduling.py` under tests
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist and the `grep` output of the "never reads the real clock" criterion

## Out of scope

- Reading, saving or committing anything: calling the service from `POST /entries` (#5), `PUT /entries/{id}` (#6) and the review submission and queue (#7), storing the review event, saving the schedule and event in one transaction, and mapping `IncompleteEntryError` to 409 (#7)
- Filtering and sorting the review queue in SQL. #7 may filter in the database, but must give the same answer as `is_due` (complete, `next_review_at` at or before now)
- A controllable `clock` fixture and an app-level clock dependency (`_docs/testing-standards.md` §6). This service takes `now` as an argument, so its tests need no fixture. Moved to #5, the first task whose endpoints need "now"
- Database or Pydantic constraints that reject negative or zero intervals in `interval_days`, `previous_interval_days` and `next_interval_days`. `openapi.yaml` has no `minimum` for them and #4 doesn't change the contract or #3's models. Moved to [#21](https://github.com/tingxuanwu/vocab-kasten/issues/21): give those fields `minimum: 1` in `openapi.yaml`, `ge=1` in the schemas and a `CHECK` in the models
- Database URL configuration, moved to #19. This task doesn't touch `app/config.py`, `app/database.py` or `tests/conftest.py`
- Removing the frontend copy of the rules in `frontend/src/services/scheduler.ts`, which goes away when the frontend uses the backend (#10)
- Adaptive or configurable intervals, ease factors and daily limits, excluded by spec §4 and §6.6

## Constraints

- Stay inside `backend/`. New files: `app/services/__init__.py`, `app/services/scheduling.py` and `tests/test_scheduling.py`. Change `backend/README.md` only for the Layout lines
- Don't change the models, `app/database.py`, `app/config.py`, `app/main.py` or `tests/conftest.py`. The one change allowed in `app/schemas/` is to make `EntryInput`'s blank-to-null check use the service's blank check, so the two can't drift apart. If you do, all #3 tests must still pass unchanged
- No new dependencies. Use the standard library (`datetime`, `dataclasses`, `timedelta`). Keep the interval table in one place, as data (for example `(3, 7, 14, 30)`), not as a chain of `if` statements
- The spec is the source of truth (§6.1, §6.2, §6.6, §8.3, §8.4), with the tables in `openapi.yaml` under `POST /entries`, `PUT /entries/{id}` and `POST /entries/{id}/reviews`. `frontend/src/services/scheduler.ts`, `mock.ts` and `services.test.ts` show the same rules and are a useful reference, but where they differ from these criteria (the frontend doesn't validate inputs, and JavaScript's `trim()` treats a few rare characters such as U+FEFF differently from Python's `strip()`), follow these criteria
- Use `ValueError` for invalid input. `IncompleteEntryError` may subclass it, but tests check for `IncompleteEntryError` itself (`_docs/testing-standards.md` §8.3)
- Follow `_docs/testing-standards.md`, especially §2 (backend scheduling tests, `parametrize` for the interval table, `now` as an argument), §7 (never mock the scheduler) and the §8.1 and §8.2 rules for blank values and time boundaries

### T18: Configure the database with a connection URL ([#19](https://github.com/tingxuanwu/vocab-kasten/issues/19))

**Priority:** P1. **Depends on:** T05. **Order:** implement after T06 and before T07.

## Goal

The server picks its database from one environment variable, `VOCABKASTEN_DATABASE_URL`, which holds a SQLAlchemy database URL. It still defaults to the same SQLite file as today. The SQLite-only setup runs only for SQLite, so a later task can add another database, such as PostgreSQL, by installing a driver and setting the URL, without changing the code that builds the engine (spec §10: "Keep database-specific assumptions limited").

## Acceptance criteria

Choosing the database

- [ ] With `VOCABKASTEN_DATABASE_URL` unset, `uv run uvicorn app.main:app --port 8000` from `backend/` creates and uses `backend/data/vocabkasten.db`, including the missing `data/` folder, exactly as before
- [ ] With `VOCABKASTEN_DATABASE_URL=sqlite:////<absolute path>/other.db`, the app creates and uses that file, and it doesn't create or change the default file
- [ ] A relative SQLite path is resolved against `backend/`, not the shell's current folder: `sqlite:///data/other.db` resolves to `backend/data/other.db`. A test checks the resolved URL after changing the current folder to somewhere else (`monkeypatch.chdir(tmp_path)`)
- [ ] A missing parent folder of a SQLite file is created on startup, as in #2: `sqlite:///<tmp>/missing/nested/vocab.db` creates both folders and the file
- [ ] Query parameters in the URL are kept and passed to SQLAlchemy: `sqlite:///<tmp>/vocab.db?timeout=30` starts, and the resolved URL still has `timeout=30`
- [ ] Leading and trailing spaces around the variable's value are ignored
- [ ] Starting twice in a row against the same URL succeeds both times
- [ ] After a restart on the same URL, an entry saved before it is still there (the existing #3 test, now driven by the URL)

Invalid configuration fails at startup with a clear message

Each case below makes `create_app()` raise one configuration error class defined in `app/config.py`, so `uvicorn` exits before serving anything. The message names `VOCABKASTEN_DATABASE_URL` and says what's wrong. A test covers each case.

- [ ] An unparseable value, such as `not a url`, fails with a message saying it isn't a valid database URL and giving an example (`sqlite:///data/vocabkasten.db`)
- [ ] An unknown database, such as `nosuchdb://localhost/vocab`, fails with a message naming the unknown dialect `nosuchdb`
- [ ] A known database whose driver isn't installed, such as `postgresql+psycopg://vocab:s3cret@localhost/vocab`, fails with a message naming the missing driver (`psycopg`) and saying that only SQLite is supported out of the box. The app doesn't try to connect anywhere
- [ ] An empty or whitespace-only value fails, rather than silently falling back to the default database
- [ ] An in-memory SQLite URL fails with a message saying the app needs a database file: `sqlite://`, `sqlite:///:memory:` and `sqlite:///file:vocab?mode=memory&uri=true` are each rejected. Reason: the app must persist data (spec §4), and an in-memory SQLite database exists per connection, so each pooled connection would see its own empty database without the foreign-key and table setup of the others
- [ ] The old variable `VOCABKASTEN_DATABASE_PATH` is no longer read. If it is set, startup fails with a message saying it was replaced by `VOCABKASTEN_DATABASE_URL` and showing the equivalent URL form (`sqlite:///<path>`). This applies whether or not `VOCABKASTEN_DATABASE_URL` is also set, so an old shell or `.env` can't silently point the server at a different database than the one the user expects

Credentials are never shown

- [ ] For the missing-driver URL above, the error message, the exception's `repr` and the traceback printed by `uvicorn` don't contain `s3cret`. The username and host may appear, the password is shown as `***` or left out
- [ ] An unparseable value that contains a password-like part, such as `postgresql://vocab:s3cret@`, doesn't echo `s3cret` in the error
- [ ] `repr(settings)` and `str(settings)` don't contain the password of a URL with credentials, so logging the settings object can't leak it
- [ ] Nothing in `app/` logs or prints the database URL with its password. Startup may log the URL only in its masked form

Database-specific code is confined to SQLite

- [ ] The `PRAGMA foreign_keys=ON` connect listener is attached only when the URL's dialect is SQLite. The existing test that opens two connections and checks `PRAGMA foreign_keys` returns 1 on each still passes
- [ ] Creating a missing parent folder happens only for a SQLite file URL. `init_db` no longer takes a file path argument: it gets what it needs from the engine or the URL
- [ ] Apart from comments, docstrings and the model dialect option `sqlite_autoincrement`, SQLite-specific code in `app/` is only in `app/config.py` (the default URL and the in-memory check) and `app/database.py`, inside code that runs only for the SQLite dialect. Checked by reading the code (`grep -rn -i "sqlite\|pragma" backend/app`), and the issue comment records the grep output
- [ ] `make_engine` takes the database URL, not a file path, and works for any dialect SQLAlchemy can load, with no SQLite assumptions outside the SQLite branch
- [ ] The models from #3 are unchanged except where a dialect option has to move. Their column types stay portable (`Integer`, `Text`, the `UTCDateTime` decorator over `DateTime`, and the non-native `Enum` with a `CHECK` constraint)
- [ ] `backend/README.md` states how "IDs are never reused" holds per database: on SQLite through `sqlite_autoincrement` (tested); on PostgreSQL through the integer primary key's sequence, which never hands out a value twice, so no extra option is needed. It says this hasn't been tested on PostgreSQL yet and that other databases aren't supported

Tests and the development-database guard

- [ ] `uv run pytest` passes from `backend/`, including all existing tests from #2, #3 and #4. `tests/test_scheduling.py` needs no database and isn't changed
- [ ] The import guard at the top of `tests/conftest.py` sets `VOCABKASTEN_DATABASE_URL` to a temporary SQLite file and removes `VOCABKASTEN_DATABASE_PATH` from the environment, so a developer who still has the old variable set can run the tests
- [ ] The session-scoped `development_database_is_untouched` guard still checks `backend/data/vocabkasten.db` and its folder, and still passes. Running `uv run pytest` neither creates nor changes the development database
- [ ] `tests/test_app.py::test_module_level_app_does_not_use_the_development_database_during_tests` checks the module-level app's resolved database URL against the default URL instead of `database_path`
- [ ] The `settings`, `client`, `session_factory` and `db` fixtures in `tests/conftest.py` build a `sqlite:///` URL to the test's `tmp_path` file. Tests that inspect the file directly with `sqlite3` (`table_names` in `tests/test_models.py`) keep using that path
- [ ] The env-var tests in `tests/test_database.py` (`test_database_path_defaults_to_backend_data_folder`, `test_database_path_comes_from_environment_and_default_file_is_not_created`, `test_relative_database_path_is_resolved_against_backend_folder`) are rewritten for the URL: default, value from the environment, relative path resolution. The subprocess test in `tests/test_models.py` (`test_app_startup_creates_the_tables_without_the_test_importing_the_models`) sets `VOCABKASTEN_DATABASE_URL` instead of the old variable
- [ ] Every test that builds `Settings(database_path=…)` builds `Settings(database_url=…)` instead: the `settings` fixture in `tests/conftest.py`, `test_startup_creates_the_database_file_and_missing_parent_folders` and `test_starting_twice_against_the_same_file_succeeds` in `tests/test_database.py`, and the subprocess script and `test_a_database_file_without_tables_gets_both_tables_on_the_next_start` in `tests/test_models.py`. `grep -rn "Settings(database_path" backend/` finds nothing
- [ ] No test needs a PostgreSQL server, a network connection or a new dependency. The missing-driver test relies on `psycopg` not being installed and fails with a clear message if it ever is

Docs and repository hygiene

- [ ] The Configuration table in `backend/README.md` replaces `VOCABKASTEN_DATABASE_PATH` with `VOCABKASTEN_DATABASE_URL`, showing the default (`sqlite:///data/vocabkasten.db`, relative to `backend/`), an absolute-path example (four slashes), and a note that the old variable is rejected. It says SQLite is the only supported database in the MVP
- [ ] `backend/README.md` and the code comments no longer mention `VOCABKASTEN_DATABASE_PATH` except in that note. `grep -rn VOCABKASTEN_DATABASE_PATH backend/` finds only the rejection check, its test and the README note
- [ ] The root `.gitignore` still covers the default database and its journal files (`backend/data/`, `*.db`, `*.db-journal`, `*.db-wal`, `*.db-shm`). After running the app and the tests, `git status` shows no database files

## Out of scope

- A PostgreSQL driver (`psycopg` or another), PostgreSQL tests, a PostgreSQL server in the Codespace, Docker or Docker Compose, and CI against PostgreSQL. Spec §4 and §10 exclude PostgreSQL and Docker from the MVP. This task only keeps the door open (spec §10). No follow-up issue is filed, because adding PostgreSQL is not MVP work
- Portable, case-insensitive search for `ÄPFEL` → `Äpfel`. That belongs to #5, which must not rely on SQLite-only behaviour such as its ASCII-only `LOWER` and `LIKE` folding, and must not rely on PostgreSQL-only behaviour such as `ILIKE` either
- Schema migrations. Tables are still created with `create_all` (decision D2). Moving to Alembic is follow-up F2 in [`_docs/tasks.md`](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp), which is the point where a second database would also need its own migration path
- Connection pool tuning, timeouts, retries and SSL options for server databases. They can be passed as URL query parameters, which this task keeps, but nothing is tuned or tested
- Reading settings from a `.env` file. The app keeps reading only the process environment
- Changing the CORS setting (`VOCABKASTEN_CORS_ORIGINS`) or any endpoint
- `CHECK` constraints on the interval and count columns, moved to #21, which comes after this task. This task adds no constraints to the models

## Constraints

- Stay inside `backend/`. Change `.gitignore` only if the default database location changes (it shouldn't)
- Don't change `app/schemas/`, `app/services/` or `tests/test_scheduling.py` (from #4)
- Don't add dependencies. Use SQLAlchemy's own URL handling (`sqlalchemy.engine.make_url`, `URL.set(database=…)`, `URL.render_as_string(hide_password=True)`) rather than parsing the string by hand
- `app/config.py` reads and resolves the URL and owns the configuration error class. `Settings` exposes the resolved URL as `database_url` and no longer has a `database_path` field. Keep a constant for the default SQLite file path, because the test guard uses it
- `app/database.py` owns the per-dialect setup: the foreign-key listener and creating the file's folder, both only for SQLite. Check the dialect from the URL or `engine.dialect.name`, not by string matching on the raw value
- `create_app(settings)` stays the entry point, and tests keep passing a `Settings` object directly rather than editing global config (`_docs/testing-standards.md` §3)
- Don't use `StaticPool` or any other workaround to make in-memory SQLite work. It is rejected (see above)
- Don't add an allow-list of dialects: any database SQLAlchemy can load with an installed driver is accepted, and the README says only SQLite is supported and tested
- Don't connect to the database while reading the configuration. The first connection happens in `init_db` at startup, as today
- Follow `_docs/testing-standards.md`: real temporary SQLite databases, never a mocked database, tests named after the behaviour, and the §13 checklist in the issue comment

### T19: Reject zero and negative intervals in the contract, schemas and database ([#21](https://github.com/tingxuanwu/vocab-kasten/issues/21))

**Priority:** P1. **Depends on:** T05. **Order:** implement after T18 and before T09. Follow-up from T06 (#4), whose Out of scope moved it here. T07 (#5) and T08 (#6), already merged, write `interval_days` (1 or null) and `consecutive_remembered` (0) on create, and keep or reset them on edit, always through the scheduling service. T09 (#7) is the first task that writes review events and intervals above 1. Re-checked against `main` after #5 and #6 on 2026-11-09.

## Goal

An interval of 0 days or less can't be described by the contract, returned by the API or stored in the database. `interval_days`, `previous_interval_days` and `next_interval_days` are at least 1 in `openapi.yaml`, in the Pydantic response schemas and as a `CHECK` constraint in the database, with null still allowed where the field is nullable. `consecutive_remembered` gets the matching database `CHECK` (at least 0), which `openapi.yaml` and the schema already have. Today only the scheduling service from #4 guards against these values.

## Acceptance criteria

Contract (`openapi.yaml`)

- [ ] `VocabularyEntry.interval_days` has `minimum: 1` and stays `type: [integer, 'null']`
- [ ] `ReviewEvent.previous_interval_days` has `minimum: 1` and stays `type: [integer, 'null']`
- [ ] `ReviewEvent.next_interval_days` has `minimum: 1` and stays `type: integer`
- [ ] `VocabularyEntry.consecutive_remembered` keeps `minimum: 0`. Nothing else in `openapi.yaml` changes, and the examples (`interval_days: 1`) stay valid

Pydantic schemas (`app/schemas/`)

- [ ] `VocabularyEntry.interval_days`, `ReviewEvent.previous_interval_days` and `ReviewEvent.next_interval_days` use `ge=1`, through one shared type in `app/schemas/types.py` (for example `PositiveDays = Annotated[int, Field(ge=1)]`, next to `NonNegativeInt`), so the three can't drift apart
- [ ] For each of the three fields, 1 is accepted, and 0 and -1 are rejected with a `ValidationError` that names only that field. Tested with `pytest.mark.parametrize`, so each field and value is its own case
- [ ] `interval_days` null and `previous_interval_days` null are still accepted. `next_interval_days` null is still rejected
- [ ] A review event for the first review of a new entry (`previous_interval_days` 1, `next_interval_days` 3) and one with `previous_interval_days` null both still validate
- [ ] `consecutive_remembered` keeps `ge=0`: 0 is accepted and -1 rejected (the existing #3 test still passes)
- [ ] `EntryInput` is unchanged. It still ignores the extra fields the edit form sends, so a body with `interval_days: 0` or `consecutive_remembered: -1` is accepted and those values are dropped, not rejected with 422. A new test in `tests/test_schemas.py`, next to `test_entry_input_ignores_the_extra_fields_the_edit_form_sends`, checks that such a body parses to only the five editable fields
- [ ] Through the API: `test_ignored_fields_are_not_type_checked` in `tests/test_entries.py` (#6) gets a third case, `{"interval_days": 0}`, so `PUT /api/entries/{id}` with it in the body returns 200 and the stored schedule is unchanged. Its existing two cases stay as they are
- [ ] `model_json_schema()` shows `minimum: 1` for the three fields: on the integer option inside `anyOf` for the nullable two, directly for `next_interval_days`, and `minimum: 0` for `consecutive_remembered`

Contract match (extends the #3 test in `tests/test_schemas.py`)

- [ ] A test compares `minimum` for every property of every class in `SCHEMA_CLASSES` (`tests/test_schemas.py`) between `openapi.yaml` and `model_json_schema()`, looking inside `anyOf` for nullable fields. It fails if either side has a `minimum` the other doesn't, or a different value
- [ ] `test_required_and_nullable_fields_match_openapi` still passes unchanged, so the nullable fields stay nullable on both sides

Database (`app/models/`)

- [ ] `vocabulary_entries` has a named `CHECK` constraint so `interval_days` is null or at least 1, and a second one so `consecutive_remembered` is at least 0
- [ ] `review_events` has a named `CHECK` constraint so `previous_interval_days` is null or at least 1, and one so `next_interval_days` is at least 1. The existing `NOT NULL` on `next_interval_days` and the `result` check stay
- [ ] The constraint names follow one pattern, such as `ck_vocabulary_entries_interval_days_positive`, and each appears in the table's SQL in `sqlite_master` after startup on a new database file
- [ ] Inserting through raw SQL (`text("INSERT ...")`, which bypasses the ORM and Pydantic) with `interval_days` 0 or -1, `previous_interval_days` 0 or -1, `next_interval_days` 0 or -1, or `consecutive_remembered` -1 raises `IntegrityError` matching `CHECK constraint failed`, and nothing is stored. One parametrized case per column and value
- [ ] A raw SQL `UPDATE` that sets a stored entry's `interval_days` to 0 is rejected the same way, and the stored value is unchanged when read back in a new session
- [ ] Saving through the ORM with `interval_days=0` raises `IntegrityError` on commit, and the entry isn't stored
- [ ] Interval 1 and `consecutive_remembered` 0 are stored and read back unchanged. Null `interval_days` (an incomplete entry) and null `previous_interval_days` are still stored and read back as null. The existing #3 tests for these (`test_new_entry_without_consecutive_remembered_stores_zero_and_allows_nulls`, `test_review_event_previous_interval_can_be_null`) still pass unchanged
- [ ] A new entry saved without `consecutive_remembered` still gets 0 from the server default and passes its check

Scheduling service and existing databases

- [ ] The guards in `app/services/scheduling.py` from #4 stay as they are: `schedule_after_edit` and `schedule_after_review` still raise `ValueError` for a stored interval of 0 or less, and `schedule_after_review` for a negative count. `test_negative_stored_count_raises_value_error`, `test_review_with_a_zero_or_negative_interval_raises_value_error` and `test_edit_with_a_zero_or_negative_interval_raises_value_error` in `tests/test_scheduling.py` pass unchanged. The guards now protect against old database files that were created before these checks existed
- [ ] `backend/README.md` "Data model notes" lists the new checks. It says a database file created before this change keeps the old tables without the checks, because `create_all` never alters an existing table (decision D2), and that the fix during the MVP is to delete the development database file (`backend/data/vocabkasten.db` by default) and restart. It says how to tell: `sqlite3 backend/data/vocabkasten.db ".schema vocabulary_entries"` shows no `ck_` constraint names on an old file. It also says that rows written by #5 and #6 (interval 1 or null, count 0) already satisfy the checks, so an old file keeps working, only without the database enforcing them. It links follow-up F2 (Alembic) in `_docs/tasks.md` as the way this is handled once real data is kept. The existing sentence about resetting the database by deleting the file, above "Test", stays
- [ ] Starting the app on a database file that already has the old tables without the checks still succeeds: `init_db` in `app/database.py` calls `create_all`, which skips tables that exist, so nothing is altered and no error or warning is raised. A test in `tests/test_models.py` checks this by creating the old tables with raw SQL first (the `CREATE TABLE` statements as they are on `main` before this change), inserting one valid entry, starting the app with `create_app(Settings(...))` and a `TestClient`, as `test_a_database_file_without_tables_gets_both_tables_on_the_next_start` does, and then checking that the tables' SQL in `sqlite_master` is exactly as before (no `ck_` names) and the entry reads back unchanged
- [ ] The entries API from #5 and #6 is unchanged: every test in `tests/test_entries.py` passes. The values its tests store directly (`set_stored_schedule` with intervals 7, 14 and 30 and counts 2 to 4, `add_review_events` with intervals 1 and 3) already satisfy the checks, so none of them is edited

Tests

- [ ] New model tests are in `tests/test_models.py` and new schema tests in `tests/test_schemas.py`, named after the behaviour, for example `test_zero_interval_is_rejected_by_the_database`
- [ ] `uv run pytest` passes from `backend/`, including all existing tests from #2 to #6 and #19, and the development-database guard in `tests/conftest.py` still passes
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist and the `CREATE TABLE` SQL of both tables from `sqlite_master` on a new database

## Out of scope

- An upper limit such as `maximum: 30`. The allowed values (1, 3, 7, 14, 30) are a scheduling rule owned by `app/services/scheduling.py` (#4, spec §6.6). Putting them in the contract or the database would mean changing three places whenever the table changes. No follow-up is filed
- Migrating existing database files. `create_all` never alters tables (decision D2); a reset is the MVP answer, and Alembic is follow-up F2 in [`_docs/tasks.md`](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp)
- Any change to `app/api/`, and turning an `IntegrityError` or a response `ValidationError` into an HTTP response. The endpoints that write these fields (#5 and #6, merged, and #7) only store values from the scheduling service, so a violation is a bug and a 500 is the right result
- Bad values in an old database file. A row with an interval below 1 or a negative count can only get into a file created before this change by editing it by hand. After this change, reading such a row through `GET /api/entries` or `GET /api/entries/{id}` fails with 500, because `VocabularyEntry` no longer validates it (the whole list fails, not only that entry), and `PUT` already fails with 500 from the scheduling guard. That is expected; the fix is the reset in the README. No follow-up is filed
- Frontend changes. `frontend/src/types` and `scheduler.ts` don't validate the intervals; the frontend moves to the backend in #10
- Checks on other columns (timestamps, text lengths, `next_review_at` being set whenever `interval_days` is). Not part of this task, and not needed for the MVP

## Constraints

- Change only `openapi.yaml`, `backend/app/schemas/types.py`, `backend/app/schemas/entry.py`, `backend/app/schemas/review.py`, `backend/app/models/vocabulary_entry.py`, `backend/app/models/review_event.py`, `backend/README.md`, `backend/tests/test_models.py`, `backend/tests/test_schemas.py` and, only to add the one parametrized case above, `backend/tests/test_entries.py`. Don't change `app/api/`, `app/services/`, `app/clock.py`, `app/config.py`, `app/database.py`, `app/main.py` or `tests/conftest.py`, and don't change or remove any existing test or assertion (adding the case to `test_ignored_fields_are_not_type_checked` is the one exception)
- Use SQLAlchemy `CheckConstraint` in `__table_args__` with explicit names, written in portable SQL (`interval_days IS NULL OR interval_days >= 1`, no SQLite functions), keeping the dialect options already there (`sqlite_autoincrement`). Don't use ORM `@validates` hooks instead: the database itself must reject the value, also for raw SQL
- Don't change column types, nullability or defaults
- No new dependencies
- Follow `_docs/testing-standards.md`: real temporary SQLite databases from the `db` and `session_factory` fixtures, never a mocked database, `parametrize` for the field and value combinations, and the §8.1 and §8.2 rules for boundary values (1 accepted; 0 and -1 rejected)

### T07: Create, get, list, and search entries ([#5](https://github.com/tingxuanwu/vocab-kasten/issues/5))

**Priority:** P0. **Depends on:** T05, T06.

## Goal

`POST /api/entries`, `GET /api/entries` (list and search) and `GET /api/entries/{id}` behave as `openapi.yaml` specifies, using the #3 models and schemas and the #4 scheduling service. The app gets one clock dependency that endpoints use to read "now", and the tests get a `clock` fixture that controls it. #6 to #8 then reuse both.

## Acceptance criteria

The clock (moved here from #3 and #4, `_docs/testing-standards.md` §6 and §7)

- [ ] `app/clock.py` provides a FastAPI dependency, for example `get_now`, that returns the current time as a timezone-aware `datetime` in UTC (`tzinfo is datetime.UTC`). Endpoints get "now" only through this dependency
- [ ] Only this module reads the real clock. `grep -rnE "datetime\.now|utcnow|date\.today|time\.time" backend/app/` finds exactly one line, in `app/clock.py`
- [ ] A test calls the real dependency and checks that the result is UTC-aware and within a few seconds of `datetime.now(UTC)`
- [ ] `tests/conftest.py` has a `clock` fixture. It starts at a fixed, timezone-aware time (for example `2026-01-10T12:00:00Z`), has a `now` attribute or method, and `advance(days=…)` moves it forward. `hours`, `minutes` and `seconds` work too, as in `timedelta`
- [ ] The `client` fixture injects the `clock` fixture into the app (by `app.dependency_overrides` or through `create_app`), so no API test reads the real clock. A test that uses `client` and `clock` together controls the same time
- [ ] A test creates an entry, calls `clock.advance(hours=1)`, creates another, and gets `created_at` values exactly one hour apart
- [ ] `tests/conftest.py` has a `make_entry(**fields)` fixture that creates an entry through `POST /api/entries`, asserts 201 and returns the response JSON. #6 to #8 reuse it

Create (`POST /api/entries`)

- [ ] Creating with only `{"term": "die Sehnsucht"}` returns 201 with all 11 `VocabularyEntry` fields present: `meaning`, `explanation`, `example_sentence`, `example_translation`, `next_review_at` and `interval_days` are null, and `consecutive_remembered` is 0
- [ ] `id` is a JSON string of decimal digits, such as `"1"`, not a number
- [ ] `created_at` and `updated_at` both equal the clock's time exactly and are equal to each other. They are ISO 8601 strings with a timezone, for example `2026-01-10T12:00:00Z`
- [ ] Creating with `{"term": "gemütlich", "meaning": "cosy"}` returns `interval_days` 1, `consecutive_remembered` 0 and `next_review_at` exactly `created_at` plus 24 hours. The schedule comes from `schedule_for_new_entry` in `app/services/scheduling.py`, and the endpoint doesn't compute intervals or dates itself
- [ ] A `meaning` of `""`, `"   "` or a non-breaking space (U+00A0) is returned as null, and the entry is unscheduled (null `next_review_at` and `interval_days`)
- [ ] `"  der Weg "` is returned exactly as submitted, spaces included. So is a meaning such as `" apples "`
- [ ] Empty or whitespace-only `explanation`, `example_sentence` and `example_translation` are returned as null. Filled ones are returned exactly as submitted
- [ ] The full example from `openapi.yaml` (`gemütlich` with meaning, example sentence and translation) is returned with every field unchanged, umlauts included
- [ ] Creating the same term twice creates two entries with different IDs
- [ ] Unknown fields are ignored, not rejected: a body that also contains `id: "999"`, `created_at: "2000-01-01T00:00:00Z"`, `interval_days: 30`, `next_review_at` and `consecutive_remembered: 5` returns 201 with the server's own values for those fields
- [ ] The response has no required `Location` header, because `openapi.yaml` defines none. Tests don't assert one
- [ ] The 201 response body equals the body of a later `GET /api/entries/{id}` for that ID, and the matching item in `GET /api/entries`

Create: validation errors (422)

- [ ] A missing `term`, `""`, `"   "` and `" "` each return 422. The body is FastAPI's default validation error (`HTTPValidationError` in `openapi.yaml`): `detail` is a list, and one item has `loc` `["body", "term"]` with a `msg` and a `type`
- [ ] A `term` or `meaning` that isn't a string (`123`, `true`, `["a"]`) returns 422 naming that field
- [ ] A missing body, a body that isn't valid JSON and a JSON array instead of an object each return 422, not 500
- [ ] Length limits through the API, one parametrized case per field (`term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250): a value of exactly the limit returns 201 and is stored unchanged. One character more returns 422 with a `detail` item whose `loc` is `["body", "<field>"]` and whose `type` is `string_too_long`
- [ ] A term of 100 non-ASCII characters (for example 100 × `ä`) returns 201, so the limit counts characters, not bytes
- [ ] After any 422, `GET /api/entries` shows that nothing was stored

Get (`GET /api/entries/{id}`)

- [ ] Getting the ID of an entry returns 200 with that entry, also when other entries exist
- [ ] An unknown ID such as `999` returns 404 with the body `{"detail": "Entry not found"}`
- [ ] IDs that aren't the canonical form of an existing ID return the same 404, never 422 or 500: `abc`, `0`, `-1`, `1.0`, `01`, `+1`, `1_0`, `%201` (a leading space), `١` (Arabic-Indic digit one) and `99999999999999999999` (too large for a 64-bit integer). One parametrized case each, with an entry `1` stored, so `01` and `+1` don't find it
- [ ] The path parameter is declared as a string, so the generated OpenAPI schema shows `id` with `type: string`, as in `openapi.yaml`

List (`GET /api/entries` without `search`)

- [ ] An empty database returns 200 and `[]`
- [ ] Complete and incomplete entries are both listed
- [ ] The list is newest first by `created_at`. Entries with the same `created_at` (the clock wasn't advanced between them) are ordered by ID, highest first, so the entry created last comes first. The order is the same on repeated calls
- [ ] Each item has the same 11 fields as a single `GET`

Search (`GET /api/entries?search=…`)

- [ ] `?search=`, `?search=%20%20` and a tab-only value return every entry, in the same order as no parameter
- [ ] Search finds a substring of `term` or of `meaning`: `weg` finds `der Weg`, and `apple` finds the entry with meaning `apples`
- [ ] Search ignores case: `SEHN` finds `die Sehnsucht`, and `ÄPFEL` and `äpfel` both find `Äpfel`
- [ ] `STRAßE` and `STRAẞE` (capital sharp s, U+1E9E) find `die Straße`. `strasse` doesn't find it and `ß` doesn't find `Wasser`, because `ß` and `ss` aren't treated as equal
- [ ] Leading and trailing whitespace in the search value is ignored, and inner spaces count: `%20der%20Weg%20` finds `der Weg`, and `r W` finds it too, but `derWeg` doesn't
- [ ] Incomplete entries are found by their term
- [ ] An entry whose meaning is null doesn't cause an error and isn't matched by its meaning
- [ ] `explanation`, `example_sentence` and `example_translation` aren't searched: a word that appears only in an example sentence isn't found
- [ ] `%` and `_` match literally: with entries `100%`, `a_b` and `ab`, `?search=%25` returns only `100%`, and `?search=_` returns only `a_b`. A backslash (`%5C`) and a single quote are also matched literally and don't cause an error
- [ ] Search results are in the same newest-first order as the list
- [ ] A search that matches nothing returns 200 and `[]`
- [ ] An unknown query parameter, such as `?q=x`, is ignored and returns the full list

Tests, docs and the round trip

- [ ] The API tests are in `backend/tests/test_entries.py` and use the `client`, `clock` and `make_entry` fixtures (and `db` or `session_factory` where a test reads the database directly). Every test runs on its own temporary database, and the development-database guard in `tests/conftest.py` still passes
- [ ] Each test asserts the status code and the response body, not only one of them (testing standards §3 and §8.3)
- [ ] `uv run pytest` passes from `backend/`, including all existing tests from #2, #3, #4 and #19
- [ ] `backend/README.md` Layout lists `app/clock.py`, the entries router in `app/api/` and `tests/test_entries.py`, and the tests section mentions the `clock` and `make_entry` fixtures
- [ ] Round-trip check from the real frontend origin. Start the backend from `backend/` with a throwaway database, `VOCABKASTEN_DATABASE_URL=sqlite:////tmp/vocabkasten-roundtrip.db uv run uvicorn app.main:app --port 8000`, and with `VOCABKASTEN_CORS_ORIGINS` unset, so the default origin `http://localhost:8080` applies. Start the frontend dev server (`npm run dev` in `frontend/`) and open it at `http://localhost:8080`. From that page's browser console, a `fetch` that `POST`s `{"term": "Äpfel", "meaning": "apples"}` with `Content-Type: application/json` to `http://localhost:8000/api/entries`, followed by a `GET` of `http://localhost:8000/api/entries`, succeeds without a CORS error. The response contains the entry with `Äpfel` unchanged, `created_at` close to the real current time, and timestamps in ISO 8601 with a timezone. If the page is opened from a different origin, for example a forwarded Codespaces URL, set `VOCABKASTEN_CORS_ORIGINS` to that origin and record it. The issue comment records the commands, the origin and both responses
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist, the §8.2 edge cases marked as tested or not applicable, and the output of the `grep` from the clock criterion

## Out of scope

- Update and delete, and what an edit does to `updated_at` and the schedule, moved to #6
- The review queue and review submission, which are the first users of `is_due` and of `clock.advance(days=…)` across a due date, moved to #7
- The dashboard, moved to #8
- Rejecting zero or negative intervals in the contract, schemas and database, moved to #21. This task only stores what `schedule_for_new_entry` returns (1 or null)
- The length-limit rules themselves (code points, counted before blank-to-null), which #3 defines and tests in `tests/test_schemas.py`. This task only checks that the API applies them. Showing the limits in the frontend is #10
- Calling these endpoints from the frontend's HTTP client, moved to #9, and switching the UI to them, moved to #10
- Comparing the whole generated schema with `openapi.yaml`, moved to #12
- Pagination, which the frontend and spec don't call for. The list returns every entry
- Not planned: treating composed and decomposed Unicode as equal (user decision, 2026-11-08)
- Matching `ae`/`oe`/`ue`/`ss` to umlauts and `ß`, moved to #23
- Searching in SQL, for example through a lowercased search column. Not needed for a single learner's collection, and it would need a schema change (decision D2)

## Constraints

- Stay inside `backend/`: the router in `app/api/` (for example `app/api/entries.py`, included in `api_router`), the clock in `app/clock.py`, fixtures in `tests/conftest.py`, tests in `tests/test_entries.py` and `README.md`. Don't change `openapi.yaml`, `app/models/`, `app/schemas/` or `app/services/scheduling.py`. If one of them looks wrong, say so in the issue comment instead
- Use the #3 schemas as they are: `EntryInput` for the request body and `VocabularyEntry` as the response model. Don't return ORM objects directly (spec §9), and don't configure `EntryInput` to forbid extra fields
- Use `schedule_for_new_entry(meaning, now)` from #4 for the new entry's schedule, with the `now` from the clock dependency. Read "now" once per request, so `created_at`, `updated_at` and `next_review_at` come from the same instant
- Get the session through `get_db` from `app/database.py`, and get the database only from the app's settings, so `VOCABKASTEN_DATABASE_URL` (#19) decides which database is used
- Search must work the same on any database (#19). Don't use SQLite's `LOWER()` or `LIKE`, which only fold ASCII, or PostgreSQL's `ILIKE`. Filter in Python: strip the search value with `str.strip()`, compare with `str.lower()` on both sides and use a plain substring test. That also makes `%` and `_` literal without escaping. Use `lower()`, not `casefold()`, which would make `ß` equal `ss`
- Sort by `created_at` descending, then `id` descending. Sorting in SQL is fine, because it doesn't depend on the dialect
- Keep the path parameter a string (`id: str`). Look an entry up only if the value is canonical decimal digits (no sign, no leading zero, no spaces, ASCII digits only) and fits in a 64-bit signed integer; otherwise return 404 without querying. Don't use `int` in the path signature, which makes FastAPI return 422
- Return 404 with `HTTPException(status_code=404, detail="Entry not found")`, which gives the `Error` shape in `openapi.yaml`. Use FastAPI's default 422 handler unchanged
- Return 201 from `POST`. No `Location` header is needed
- Tests follow `_docs/testing-standards.md`: a real temporary SQLite database, no mocking of the database or the scheduling service, no time-freezing library and no patching of `datetime`. Names describe the behaviour, for example `test_search_ignores_case_for_umlauts`. Use German test data with umlauts and ß
- Don't add dependencies

### T08: Update and delete entries ([#6](https://github.com/tingxuanwu/vocab-kasten/issues/6))

**Priority:** P0. **Depends on:** T07.

## Goal

`PUT /api/entries/{id}` and `DELETE /api/entries/{id}` behave as `openapi.yaml` specifies, in `app/api/entries.py` next to #5's endpoints. An edit replaces the editable fields, sets `updated_at` from the clock and changes the schedule only through `schedule_after_edit` from #4. A delete removes the entry and, through the database cascade, all of its review events, and an API test proves it (spec §6.3, §8.2).

## Acceptance criteria

Update: replacing the fields (`PUT /api/entries/{id}`)

- [ ] A `PUT` with a valid `EntryInput` body returns 200 with all 11 `VocabularyEntry` fields, and the stored entry has the new `term`, `meaning`, `explanation`, `example_sentence` and `example_translation`
- [ ] It is a full replacement, as `openapi.yaml` says: an optional field that is omitted, or sent as `null`, becomes null. Updating an entry that has an explanation and both example fields with only `{"term": …, "meaning": …}` returns those three as null
- [ ] Omitting `meaning` on a complete entry makes it incomplete and clears its schedule, like a blank meaning (see Scheduling)
- [ ] `term`, and any meaning or detail with content, are stored exactly as sent: `"  der Weg "` and `" apples "` come back unchanged, spaces included, and so does the umlaut example `gemütlich` / `Das Café ist sehr gemütlich.`
- [ ] A `meaning` of `""`, `"   "`, a tab `"\t"` or a non-breaking space (U+00A0) is returned as null. Empty or whitespace-only `explanation`, `example_sentence` and `example_translation` are returned as null
- [ ] The term `<img src=x onerror=alert(1)>` is stored and returned literally by the `PUT` response and by a following `GET` (testing standards §10)
- [ ] `id` and `created_at` are unchanged after any `PUT`
- [ ] `updated_at` equals the clock's time at the `PUT`, exactly: create at `2026-01-10T12:00:00Z`, `clock.advance(hours=2)`, update, and `updated_at` is `2026-01-10T14:00:00Z` while `created_at` stays `2026-01-10T12:00:00Z`. A `PUT` that sends the same values again still moves `updated_at` to the current clock time
- [ ] The `PUT` response body equals the body of a following `GET /api/entries/{id}` and the matching item in `GET /api/entries`
- [ ] Updating one entry changes no other entry: with three entries stored, the other two are identical before and after
- [ ] The list order doesn't change when an entry is updated, because it is ordered by `created_at`: create A, advance the clock, create B (list is B, A), update A, and the list is still B, A
- [ ] Search sees the new text: after changing a meaning from `apples` to `pears`, `?search=pears` finds the entry and `?search=apples` doesn't

Update: fields the server owns (the edit form's body)

- [ ] The edit form sends back the whole entry it loaded. A test takes the JSON of `GET /api/entries/{id}`, changes `meaning`, sends it as the `PUT` body, and gets 200 with the new meaning
- [ ] Client-sent `id: "999"`, `created_at` and `updated_at` of `2000-01-01T00:00:00Z`, `interval_days: 30`, `next_review_at: "2000-01-02T00:00:00Z"`, `consecutive_remembered: 5` and an unknown `favourite: true` are ignored, also when the body has a meaning. Two cases:
  - Blank to non-blank meaning with those fields: the response has the server's `id`, the original `created_at`, `updated_at` = clock now, `interval_days` 1, `consecutive_remembered` 0 and `next_review_at` = clock now + 24 hours
  - Non-blank to a different non-blank meaning with those fields: the stored schedule is returned unchanged, not the client's values
- [ ] Ignored fields aren't type-checked either: `interval_days: "abc"` or `consecutive_remembered: -1` in the body still returns 200
- [ ] The entry in the path is the one updated. A body with `id: "2"` sent to `/api/entries/1` changes entry 1 and leaves entry 2 unchanged, and no entry `999` is created by a body `id` of `999`

Update: scheduling (spec §6.1, §6.2, the table under `PUT /entries/{id}` in `openapi.yaml`)

- [ ] Blank to non-blank: an entry created without a meaning, updated one hour later (`clock.advance(hours=1)`) with `meaning: "longing"`, returns `interval_days` 1, `consecutive_remembered` 0 and `next_review_at` exactly the `PUT`'s clock time plus 24 hours (not `created_at` plus 24 hours). `next_review_at` minus `updated_at` is exactly one day, because "now" is read once per request
- [ ] Non-blank to blank: a complete entry updated with `meaning` null, `""`, `"   "`, `"\t"` or U+00A0 (one parametrized case each) returns `interval_days` null, `consecutive_remembered` 0 and `next_review_at` null. With a null `next_review_at` and a null meaning it can't be due (`is_due` is false), so #7's queue won't show it
- [ ] Non-blank to a different non-blank (`"apples"` to `"pears"`, and `"apples"` to `" apples "`): the schedule is returned unchanged. Tested on an entry whose schedule was first set through `db` to `interval_days` 30, `consecutive_remembered` 4 and an overdue `next_review_at`: all three come back exactly as stored
- [ ] Editing only `term`, `explanation`, `example_sentence` or `example_translation` of a complete entry leaves `interval_days`, `consecutive_remembered` and `next_review_at` unchanged (spec §6.2)
- [ ] Blank to blank (no meaning, then `meaning: "   "`): the entry stays unscheduled (null, 0, null)
- [ ] Clear, then re-add: a complete entry with interval 30 and count 4 (set through `db`) has its meaning cleared (null, 0, null), the clock moves forward 3 days, the meaning is added again, and the result is 1, 0 and the second `PUT`'s time plus 24 hours
- [ ] The schedule comes from `schedule_after_edit(old_meaning, new_meaning, current, now)` in `app/services/scheduling.py`, called with the stored meaning, the new meaning from `EntryInput`, the stored schedule and the clock's `now`. The endpoint doesn't compute intervals or dates itself, and doesn't validate, clamp or normalise the stored schedule: whatever the service returns is stored
- [ ] Invariant after every `PUT` in these tests: `meaning` is null exactly when `next_review_at` and `interval_days` are null. A shared assertion helper checks this in each scheduling test
- [ ] Stored data the API can't produce: a complete entry stored through `db` with no schedule (`interval_days` null, `next_review_at` null, count 0, as data from before the scheduling rules would be) keeps that null schedule on a non-blank to non-blank `PUT`, because the contract says "Unchanged". A test pins this, so changing it is a deliberate decision. Clearing the meaning and adding it again gives it a normal schedule (1, 0, now + 1 day), and a test shows that too
- [ ] The new values and the new schedule are saved in one commit. The endpoint calls `schedule_after_edit` before it changes the stored entry, so if the service raises `ValueError` (for example on a stored `interval_days` of 0 in a database file from before #21), nothing is saved. Checked by reading the code. No test is needed: #21's `CHECK` constraints will make that data impossible to insert, so such a test would break when #21 lands
- [ ] Review events are kept on update: an entry with two review events (inserted through `db`) still has both after a `PUT` that changes the meaning, and after one that clears it. Only a delete removes them (spec §6.3)

Update: validation and errors

- [ ] A missing `term`, `null`, `""`, `"   "` and `" "` each return 422 with a `detail` item whose `loc` is `["body", "term"]`
- [ ] A `term` or `meaning` that isn't a string (`123`, `true`, `["a"]`) returns 422 naming that field
- [ ] A missing body, a body that isn't valid JSON and a JSON array instead of an object each return 422, not 500
- [ ] Length limits, one parametrized case per field (`term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250): a value of exactly the limit returns 200 and is stored unchanged, and one character more returns 422 with a `detail` item whose `loc` is `["body", "<field>"]` and whose `type` is `string_too_long`
- [ ] Over the limit with non-ASCII characters: a term of 100 × `ä` returns 200, and 101 × `ä` returns 422 with `type` `string_too_long`
- [ ] After any 422, `GET /api/entries/{id}` returns the entry exactly as before the `PUT`, `updated_at` and schedule included
- [ ] An unknown ID such as `999`, with a valid body, returns 404 with the body `{"detail": "Entry not found"}`, and `GET /api/entries` shows that no entry was created (`PUT` never creates)
- [ ] The non-canonical IDs from #5's `test_non_canonical_id_returns_404` (`abc`, `0`, `-1`, `1.0`, `01`, `+1`, `1_0`, `%201`, `١`, `99999999999999999999`, and the rest of that list) return the same 404 for `PUT` with a valid body, never 422 or 500, with entry `1` stored and unchanged afterwards. Reuse that parameter list rather than copying it
- [ ] An invalid body sent to an unknown ID returns 422, not 404, because FastAPI validates the body before the endpoint runs. A test pins this order
- [ ] `PUT` on an entry that was deleted returns 404

Delete (`DELETE /api/entries/{id}`)

- [ ] Deleting an entry returns 204 with an empty body (`response.content == b""`)
- [ ] Afterwards `GET /api/entries/{id}` returns 404 and `GET /api/entries` no longer lists it. The other entries are still listed, unchanged and in the same order
- [ ] Deleting the same ID a second time returns 404 with `{"detail": "Entry not found"}`
- [ ] An unknown ID such as `999` and the non-canonical IDs from #5's list return 404 with `{"detail": "Entry not found"}`, never 422 or 500, and entry `1` is still stored afterwards
- [ ] The ID of a deleted entry isn't reused: create 1 and 2, delete 2, create again, and the new entry's ID is `"3"`
- [ ] Cascade to review events, proven through the API on the real database: entries A and B each have review events inserted directly through `db` (`ReviewEvent` rows, because review submission is #7), at least two for A. After `DELETE` of A returns 204, a new session from `session_factory` finds no `review_events` row with A's ID and all of B's events unchanged
- [ ] Deleting an entry without review events works the same (204, then 404 on `GET`)

Generated schema

- [ ] The routes have the `operationId`s from `openapi.yaml`: `updateEntry` and `deleteEntry`
- [ ] In `/openapi.json`, `PUT` and `DELETE` on `/api/entries/{id}` declare `id` as a path parameter with `type: string`, as #5's test checks for `GET`
- [ ] The `DELETE` response is declared as 204 with no response body

Create: gaps from #5's QA (cheap, same file, so included here)

- [ ] On `POST`, a body with `meaning: "cosy"` plus client-sent `interval_days: 30`, `next_review_at: "2000-01-02T00:00:00Z"`, `consecutive_remembered: 5`, `created_at` and `id: "999"` returns 201 with `interval_days` 1, `consecutive_remembered` 0, `next_review_at` = clock now + 24 hours, `created_at` = clock now and the server's ID
- [ ] On `POST`, the term `<img src=x onerror=alert(1)>` is stored and returned literally by the response, `GET` and `?search=%3Cimg`
- [ ] On `POST`, a term of 101 × `ä` returns 422 with `type` `string_too_long`
- [ ] On `POST`, a tab-only `meaning` (`"\t"`) is returned as null and the entry is unscheduled

Tests and docs

- [ ] The tests are in `backend/tests/test_entries.py`, in new `Update` and `Delete` sections, and use the `client`, `clock`, `make_entry`, `db` and `session_factory` fixtures. Every test runs on its own temporary database, and the development-database guard in `tests/conftest.py` still passes
- [ ] Each test asserts the status code and the response body, including follow-up `GET`s (testing standards §3 and §8.3)
- [ ] `uv run pytest` passes from `backend/`, including all existing tests from #2, #3, #4, #5 and #19
- [ ] `backend/README.md` Layout lists `PUT` and `DELETE` for `entries.py` and describes `test_entries.py` as covering update and delete too. "Data model notes" says that `PUT` replaces every editable field (omitted optional fields become null), ignores server-owned fields, and changes the schedule only through `schedule_after_edit`, without repairing stored values. It also says the cascade is tested through the API (spec §6.3: "documented in the implementation")
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist, the §8.2 edge cases marked as tested or not applicable, and the §8.1 row "Delete cascades to review events" marked as covered by an API test on a real database

## Out of scope

- `PATCH` and partial updates. The frontend sends the whole entry, and the contract has only `PUT`. Not planned
- The review queue (`GET /review-queue`), review submission and `GET /review-events`, moved to #7. This task inserts review events through `db` and checks "not in the queue" as a null `next_review_at`. #7 then shows the same thing through its endpoints
- Dashboard counts after a delete ("Reviews of a deleted entry no longer count"), moved to #8. The cascade proven here is what makes that true
- Rejecting zero or negative intervals and negative counts in the contract, schemas and database, moved to #21. This task stores only what `schedule_after_edit` returns. A stored negative `consecutive_remembered` would make the response fail validation (500), which #21's `CHECK` prevents
- Validating, normalising or repairing stored schedule values: an interval outside 1/3/7/14/30, or a complete entry with no schedule. The API never writes such values, and the database starts empty (decision D4). Not planned for the MVP. Revisit when real data is migrated (F2, Alembic), as part of that migration
- Warning when an edit makes a term the same as another entry's. Duplicates are allowed (spec §6.1). The non-blocking reminder, and whether it also covers edits, is F4 in [`_docs/tasks.md`](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp)
- Concurrency checks such as `ETag` and `If-Match`, or a "last write wins" warning. The app is single-user (spec §4). Not planned
- Undo and soft delete. Review history isn't kept after a delete (spec §6.3). Not planned
- The frontend edit form, delete confirmation and their HTTP calls, moved to #9 (HTTP client) and #10 (switch to the backend)
- Comparing the whole generated schema with `openapi.yaml`, moved to #12. Note for #12: FastAPI adds a 422 response to `DELETE /entries/{id}` because it has a path parameter, but the endpoint never returns 422 there
- The length-limit and blank-to-null rules themselves, which #3 defines in `app/schemas/entry.py` and tests in `tests/test_schemas.py`. This task only checks that `PUT` applies them

## Constraints

- Stay inside `backend/`: `app/api/entries.py`, `tests/test_entries.py` and `README.md`. Don't change `openapi.yaml`, `app/models/`, `app/schemas/`, `app/services/scheduling.py`, `app/clock.py` or `tests/conftest.py`. None of the criteria need a change there. If one of them looks wrong, say so in the issue comment instead
- Use the #3 schemas as they are: `EntryInput` for the `PUT` body and `VocabularyEntry` as the response model. Don't return ORM objects directly (spec §9), and don't configure `EntryInput` to forbid extra fields
- Use `schedule_after_edit` and `Schedule` from #4, with the `now` from the `get_now` dependency. Read "now" once per request, so `updated_at` and `next_review_at` come from the same instant. Don't change `created_at`
- Reuse #5's helpers in `app/api/entries.py`: `_parse_id` for the canonical-ID rule, `NOT_FOUND` for the 404 detail, and `_to_response`. Keep the path parameter a string (`id: str`). Return 404 with `HTTPException(status_code=404, detail="Entry not found")`, and use FastAPI's default 422 handler unchanged
- Delete with the ORM (`db.delete(entry)` then commit) or a SQL `DELETE`. Either relies on the model's `ON DELETE CASCADE` and the `PRAGMA foreign_keys=ON` listener. Don't delete review events by hand in the endpoint, so the test proves the database cascade
- Return 204 with no body from `DELETE`, for example `status_code=204` with `response_class=Response` and no response model
- Get the session through `get_db` from `app/database.py`
- Tests follow `_docs/testing-standards.md`: a real temporary SQLite database, no mocking of the database or the scheduling service, no time-freezing library and no patching of `datetime`. Insert review events and set stored schedules through the `db` fixture with the models, and read results back through a new session from `session_factory`. Names describe the behaviour, for example `test_deleting_an_entry_deletes_its_review_events`. Use German test data with umlauts and ß
- Don't add dependencies

### T09: Review queue, submission, and events ([#7](https://github.com/tingxuanwu/vocab-kasten/issues/7))

**Priority:** P0. **Depends on:** T07 (merged). Re-groomed 2026-11-09 against the code after #5, #6 and #21 were merged. Includes follow-up F7.

## Goal

`POST /api/entries/{id}/reviews`, `GET /api/review-queue` and `GET /api/review-events` behave as `openapi.yaml` specifies, in a new `app/api/reviews.py`. A submission reschedules the entry only through `schedule_after_review` from #4 and stores one review event in the same commit. The queue holds exactly the entries the service's `is_due` accepts, most overdue first (spec §5.4, §6.5, §6.6, §8.2, §8.3).

## Acceptance criteria

Submit a review (`POST /api/entries/{id}/reviews`, body `ReviewInput`)

- [ ] A complete entry created at the clock fixture's start (`2026-01-10T12:00:00Z`) and reviewed one day later with `{"result": "remembered"}` returns 200 with all 11 `VocabularyEntry` fields: `interval_days` 3, `consecutive_remembered` 1, `next_review_at` exactly the review time plus 3 days (`2026-01-14T12:00:00Z`). The response is the entry, not the event
- [ ] `{"result": "again"}` on an entry with `interval_days` 14 and `consecutive_remembered` 3 (set through `db`) returns `interval_days` 1, `consecutive_remembered` 0 and `next_review_at` = review time + 24 hours
- [ ] The sequence from a new entry, all `remembered`, gives intervals 3, 7, 14, 30, 30 and counts 1 to 5. Then `again` gives 1 and 0, and the next `remembered` gives 3 and 1 again
- [ ] The schedule comes from `schedule_after_review(meaning, current, result, now)` in `app/services/scheduling.py`, called with the stored meaning, the stored schedule as a `Schedule`, the submitted result and the clock's `now`. The endpoint doesn't compute intervals, counts or dates itself. "Now" is read once per request, so `next_review_at` and the event's `reviewed_at` come from the same instant
- [ ] A review changes only `interval_days`, `consecutive_remembered` and `next_review_at`. `term`, `meaning`, the details, `created_at` **and `updated_at`** are unchanged, because `updated_at` records the learner's last edit (the frontend mock doesn't change it on review either). A test pins this
- [ ] The response body equals a following `GET /api/entries/{id}`
- [ ] Each successful submission stores exactly one review event, read back through a new session from `session_factory`: `vocabulary_entry_id` the entry, `reviewed_at` the clock's time, `result` as submitted, `previous_interval_days` the stored `interval_days` before the review and `next_interval_days` the new `interval_days`
- [ ] The first review of a new complete entry records `previous_interval_days` 1 (its starting interval)
- [ ] A complete entry stored through `db` with no schedule (`interval_days` null, `next_review_at` null, count 0, as data from before the scheduling rules would be) can be reviewed: 200, `remembered` gives interval 3, and the event's `previous_interval_days` is null. This is the only way the API produces a null previous interval, and a test pins it
- [ ] Not-yet-due entries are accepted, because "Review again" relies on it (`openapi.yaml`): an entry created now (due tomorrow) and reviewed immediately returns 200 and is rescheduled as usual
- [ ] Repeated submissions on the same day are separate reviews. Submitting `remembered` twice at the same clock time returns 3 then 7, stores two events with `previous_interval_days` 1 then 3, and both have the same `reviewed_at`. The backend doesn't deduplicate (see Out of scope)
- [ ] Reviews of one entry change no other entry and add no events to other entries

Submit a review: errors (each also checks that nothing changed)

- [ ] An incomplete entry (created without a meaning) returns 409 with exactly `{"detail": "Incomplete entries cannot be reviewed"}` for both results. The 409 comes from catching `IncompleteEntryError` from the service, not from a separate completeness check in the endpoint
- [ ] An entry whose meaning was cleared with `PUT` after two reviews returns 409, and still has its two earlier events
- [ ] A complete entry stored through `db` with a whitespace-only meaning (`"   "`, which the API itself would store as null) returns 409
- [ ] A missing `result`, `null`, `"maybe"`, `""`, `"Remembered"`, `"AGAIN"`, `" again"`, `1` and `true` each return 422 with a `detail` item whose `loc` is `["body", "result"]`
- [ ] A missing body, a body that isn't valid JSON and a JSON array each return 422, not 500
- [ ] An unknown ID such as `999` returns 404 with `{"detail": "Entry not found"}`. So do the non-canonical IDs from #5's `NON_CANONICAL_IDS` in `tests/test_entries.py` (`abc`, `0`, `-1`, `01`, `99999999999999999999` and the rest), never 422 or 500. Reuse that list, don't copy it
- [ ] Reviewing an entry that was deleted returns 404
- [ ] An invalid body sent to an unknown ID, or to an incomplete entry, returns 422, because FastAPI validates the body first. A test pins this order
- [ ] After every 404, 409 and 422 above, no review event exists for that entry (or at all, for unknown IDs), and `GET /api/entries/{id}` (where it exists) returns the entry exactly as before, `updated_at` and schedule included

Submit a review: one transaction

- [ ] The new schedule and the event are saved in one commit. The endpoint calls `schedule_after_review` before it changes the stored entry, so a `ValueError` from the service saves nothing (checked by reading the code)
- [ ] If storing the event fails, the entry's schedule is unchanged. Tested on the real database, without mocking: the test adds a SQLite trigger to the temporary database through `db` (`CREATE TRIGGER … BEFORE INSERT ON review_events BEGIN SELECT RAISE(ABORT, 'test'); END`), submits a review, and checks that the request fails (the default `TestClient` re-raises the database error; `raise_server_exceptions=False` gives a 500 instead, either is fine), then that a new session sees the entry's `interval_days`, `consecutive_remembered` and `next_review_at` unchanged and no event

Review queue (`GET /api/review-queue`)

- [ ] An empty database returns 200 with `[]`
- [ ] The queue contains exactly the stored entries for which `is_due(meaning, next_review_at, now)` from `app/services/scheduling.py` is true, as full `VocabularyEntry` objects equal to their `GET /api/entries/{id}`. Filtering by `next_review_at` in SQL first is fine, but `is_due` decides
- [ ] Excluded: an entry without a meaning; a complete entry not yet due; a complete entry with a null `next_review_at` (stored through `db`); and an entry stored through `db` with a whitespace-only meaning and an overdue `next_review_at`, which proves the queue uses the service's blank check, not `meaning IS NOT NULL`
- [ ] Time boundary (testing standards §8.2): an entry created at the clock start is not in the queue at start + 1 day − 1 second, is in it at exactly start + 1 day (`<=`), and is still in it at start + 1 day + 1 second
- [ ] Order is `next_review_at` ascending, most overdue first: three entries with overdue dates set through `db` come back oldest date first, whatever their creation order. Entries with the same `next_review_at` are ordered by ID ascending, so the order is deterministic (the test clock makes equal timestamps common)
- [ ] After a review the entry leaves the queue, and it comes back when the clock reaches its new `next_review_at`
- [ ] An entry whose meaning is cleared with `PUT` leaves the queue; one that is deleted leaves it too
- [ ] Not-yet-due complete entries stay out of the queue even though they can be reviewed (the "Review again" round is built by the frontend from the entry list, not from this endpoint)

Review events (`GET /api/review-events`)

- [ ] An empty database returns 200 with `[]`
- [ ] Each event has the six `ReviewEvent` fields from `openapi.yaml`, with `id` and `vocabulary_entry_id` as JSON strings and `reviewed_at` as an ISO 8601 UTC timestamp, for example `2026-01-11T12:00:00Z`
- [ ] Events from several entries are returned oldest first by `reviewed_at`. Events with the same `reviewed_at` are ordered by ID ascending, which is submission order
- [ ] `?entry_id=<id>` returns only that entry's events, in the same order
- [ ] An unknown `entry_id` (`999`) returns 200 with `[]`. So do the non-canonical values from `NON_CANONICAL_IDS` (`abc`, `01`, `-1`, `99999999999999999999` and the rest; none of them is blank), never 422 or 500
- [ ] Omitting `entry_id` returns every event
- [ ] A present but blank `entry_id` is rejected, fail closed (owner decision, 2026-11-09), and never treated as "no filter" or as `[]`:
  - `?entry_id=` returns 422 with a single `detail` item whose `loc` is `["query", "entry_id"]` and whose `type` is `string_too_short`
  - `?entry_id=%20%20` (two spaces) and `?entry_id=%09` (a tab) return 422 with a single `detail` item whose `loc` is `["query", "entry_id"]` and whose `type` is `string_pattern_mismatch`
  - The tests send the raw query string (`client.get("/api/review-events?entry_id=")`), so the client library can't drop the empty value, and each test first stores at least one event so a wrong 200 with every event would be visible
  - To tell empty from missing, the parameter is declared optional with no empty-string default, for example `entry_id: Annotated[str | None, Query(min_length=1, pattern=r"\S")] = None`. A plain `str` with default `""` (as the current draft has) can't make the distinction and doesn't meet this criterion
- [ ] Events created through `POST …/reviews` show up here with the values the submission stored
- [ ] After `DELETE /api/entries/{id}`, that entry's events are gone from both the filtered and the unfiltered list, and other entries' events are unchanged (the database cascade from #3 and #6, now shown through the API)

Generated schema

- [ ] The routes are under the `Reviews` tag with the `operationId`s from `openapi.yaml`: `submitReview`, `getReviewQueue` and `listReviewEvents`
- [ ] In `/openapi.json`, `POST /api/entries/{id}/reviews` declares `id` as a path parameter with `type: string` and declares the 404 and 409 responses
- [ ] In `/openapi.json`, `GET /api/review-events` declares `entry_id` as a query parameter with `required: false` whose string schema has `minLength: 1` and `pattern: \S`, and declares a 422 response. FastAPI writes the optional parameter as `anyOf: [{type: string, minLength: 1, pattern: \S}, {type: null}]`; that is fine here, and the exact comparison with `openapi.yaml` is #12's
- [ ] `openapi.yaml` is updated for this one parameter: under `GET /review-events`, the `entry_id` schema gets `minLength: 1` and `pattern: '\S'`, and its description says that an unknown ID returns an empty list, that omitting it returns every event, and that an empty or whitespace-only value returns 422. The 422 `ValidationError` response is already listed there and stays

Database checks: follow-up F7, moved here from #21's QA

- [ ] In `tests/test_models.py`, a raw SQL `UPDATE` that sets `consecutive_remembered` to -1 on an entry, and one that sets `previous_interval_days` or `next_interval_days` to 0 on a review event, each raise `IntegrityError` ("CHECK constraint failed"), and a new session still reads the old value. This extends `test_raw_update_to_a_zero_interval_is_rejected_and_the_value_is_kept`, which only covers `interval_days`
- [ ] In `tests/test_models.py`, saving a `ReviewEvent` with `previous_interval_days` 0 or `next_interval_days` 0 through the ORM raises `IntegrityError` on commit and stores no event, like `test_zero_interval_saved_through_the_orm_is_rejected_and_not_stored` does for entries

Tests and docs

- [ ] The API tests are in a new `backend/tests/test_reviews.py`, using the `client`, `clock`, `make_entry`, `db` and `session_factory` fixtures. Every test runs on its own temporary database, and the development-database guard in `tests/conftest.py` still passes
- [ ] No mocking of the database or the scheduling service, no time-freezing library and no patching of `datetime`: time moves only through `clock.advance(...)`. Stored schedules and events that the API can't produce are set through `db` with the models. German test data with umlauts and ß (`die Straße`, `Äpfel`, `gemütlich`)
- [ ] Each test asserts the status code and the response body (testing standards §8.3)
- [ ] `uv run pytest` passes from `backend/`, including all existing tests
- [ ] `backend/README.md` Layout lists `reviews.py` with its three routes and `test_reviews.py`. "Data model notes" says that a review changes only the three schedule fields (not `updated_at`), stores the entry and its event in one commit, and accepts not-yet-due entries. It also says that `GET /api/review-events` rejects a blank `entry_id` with 422
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist and the §8.2 edge cases marked as tested or not applicable, and marks these §8.1 rows as covered at the API layer: "An entry without a meaning is incomplete and not in review" (queue endpoint) and "Each review is stored with its previous and next interval"

## Out of scope

- Limits on session length or daily reviews, pagination of the queue or the events. The spec has none. Not planned
- Deduplicating double clicks or retries (idempotency keys). Every `POST` is a review, as the spec's "Review again" needs. Preventing a double click is the review page's job; the frontend already submits one card at a time. Not planned
- Undoing a review or editing review events. Not planned
- Returning the event from `POST …/reviews`. The contract returns the entry. Not planned
- The dashboard's weekly counts from review events, moved to #8
- The frontend's HTTP calls for review, moved to #9 (HTTP client) and #10 (switch to the backend)
- Showing review progress on return, and resuming a "Review again" round: follow-ups F5 and F6 in [`_docs/tasks.md`](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp)
- Comparing the whole generated schema with `openapi.yaml`, moved to #12. Note for #12: FastAPI writes the optional `entry_id` as `anyOf` string or null, while `openapi.yaml` writes a plain optional string
- Database files created before #21, which lack the interval checks: a stored interval of 0 there makes `schedule_after_review` raise and the request fail with 500. Not handled; the README tells developers to recreate the file, and F2 (Alembic) covers real data
- Validating or repairing stored schedules outside 1/3/7/14/30. Not planned for the MVP, as in #6

## Constraints

- Stay inside `backend/`: new `app/api/reviews.py`, `app/api/__init__.py` (include the router), new `tests/test_reviews.py`, `tests/test_models.py` (F7 tests only) and `README.md`. The one exception outside `backend/` is the `entry_id` parameter of `GET /review-events` in `openapi.yaml` (see Generated schema); change nothing else there. Don't change `app/models/`, `app/schemas/`, `app/services/scheduling.py`, `app/clock.py` or `app/api/entries.py`. If a criterion looks wrong, say so in the issue comment instead
- Reuse what exists rather than adding new helpers: from `app/api/entries.py`, `_get_or_404` (canonical-ID rule plus 404), `_parse_id` (for a non-blank `entry_id`, an unparsable value means `[]`), `NOT_FOUND` and `_to_response`, plus the `DbSession` and `Now` dependency aliases; `get_now` from `app/clock.py`; `get_db` from `app/database.py`. Keep the path parameter a string (`id: str`)
- Use the #3 schemas as they are: `ReviewInput` for the body, `VocabularyEntry` for the submit and queue responses, and `app.schemas.review.ReviewEvent` for the events list. The model and the schema are both called `ReviewEvent`, so import one under an alias, as `entries.py` does with `EntryModel`. Don't return ORM objects (spec §9)
- Pass the result to the service as its string value (`body.result.value`)
- Return 409 with `HTTPException(status_code=409, detail="Incomplete entries cannot be reviewed")`, and use FastAPI's default 422 handler unchanged
- Test helpers: reuse `NON_CANONICAL_IDS`, `set_stored_schedule` and `review_events_of` from `tests/test_entries.py` by importing them by name (never `import *`, which would collect that file's tests a second time), or move them into `tests/conftest.py` and update `test_entries.py`'s use of them. Don't copy them
- Tests follow `_docs/testing-standards.md` §5, §7 and §8. Names describe the behaviour, for example `test_not_yet_due_entry_can_be_reviewed`
- Don't add dependencies

### T10: Dashboard endpoint ([#8](https://github.com/tingxuanwu/vocab-kasten/issues/8))

**Priority:** P0. **Depends on:** T05. The tests reuse helpers from T08 and T09 (#6, #7), both merged.

## Goal

`GET /api/dashboard` returns the three values the dashboard shows (spec §6.7): how many entries exist, how many distinct words were reviewed in the current calendar week, and how many reviews happened on each day of that week. Every value is computed from `vocabulary_entries` and `review_events` on each request. Days and the week are calendar days in the time zone the client passes (`openapi.yaml` `getDashboardStats`).

**Definitions** (owner decisions, 2026-11-09):

- **Today** is the date of the injected "now" (`get_now`) in the requested zone. With no `timezone` parameter the zone is `UTC`.
- **This week** is the ISO calendar week, Monday to Sunday, in that zone, that contains today. It is not a rolling seven days and not "the last 168 hours". An event belongs to a date if `reviewed_at`, converted to the zone, falls on that date.
- **Counted events** are those on the dates from Monday to today. Reviews cannot be in the future through the API. If a future-dated event is stored anyway (for example through the database), it counts if its date is today, and does not count at all if its date is after today, so days after today always have `count: 0`.
- **`total_entries`**: every row in `vocabulary_entries`, complete and incomplete, regardless of the week.
- **`reviewed_this_week`**: the number of distinct `vocabulary_entry_id` values among counted events. A word reviewed several times counts once.
- **`weekly_activity`**: exactly seven `{date, count}` items, Monday first through Sunday. `count` is the number of counted events on that date (every repeat counts). Days without events, including days after today, have `count: 0`.
- **Not returned** (spec §6.7): no study-days metric, no due-today count, no accuracy or recall percentage, no new-words-this-week metric, and no motivational message (the message is static frontend text). The response has exactly the three fields of `DashboardStats`.

## Acceptance criteria

The clock fixture starts at `2026-01-10T12:00:00Z`, a Saturday, in the week Monday `2026-01-05` to Sunday `2026-01-11`. Examples use it, or `clock.advance(...)` from it. "Event at T" means a `ReviewEvent` row with `reviewed_at` T, submitted through `POST /api/entries/{id}/reviews` at that clock time or added through the `db` fixture.

Route and shape

- [ ] `GET /api/dashboard` returns 200 with exactly the keys `total_entries`, `reviewed_this_week` and `weekly_activity`, and each `weekly_activity` item has exactly `date` (a `YYYY-MM-DD` string) and `count`
- [ ] The generated OpenAPI schema has the route under tag `Dashboard`, with `operationId` `getDashboardStats`, an optional string query parameter `timezone`, a 200 response of `DashboardStats` and a 422 response
- [ ] An empty database returns `total_entries: 0`, `reviewed_this_week: 0` and the seven dates `2026-01-05` to `2026-01-11`, each with `count: 0`

Total

- [ ] `total_entries` counts complete and incomplete entries: two entries with a meaning and one captured without (`Äpfel`) give 3
- [ ] `total_entries` counts entries that were never reviewed and entries created in earlier weeks, so it does not depend on the week
- [ ] Deleting an entry lowers `total_entries` by one on the next request

Reviewed this week and daily activity

- [ ] One word reviewed three times on one day and a second word reviewed once give `reviewed_this_week: 2`, and that day's `count: 4`
- [ ] One word reviewed on three different days of the week gives `reviewed_this_week: 1` and `count: 1` on each of those three days
- [ ] Both `again` and `remembered` events count
- [ ] Two events with the same `reviewed_at` count as two (as `test_two_reviews_at_the_same_time_are_stored_as_two_reviews` stores them)
- [ ] An entry that was reviewed and then lost its meaning through `PUT` (so it is now incomplete) still counts in `reviewed_this_week` and in `weekly_activity`, because its events are kept (#7), and it still counts in `total_entries`
- [ ] After deleting an entry with events this week, its events no longer count in `reviewed_this_week` or `weekly_activity` (the database cascade removes them)
- [ ] `reviewed_this_week` is never greater than `total_entries`. A test reviews several entries this week, including one that later became incomplete, deletes one of them, and checks `reviewed_this_week <= total_entries` before and after the delete
- [ ] The sum of the seven counts equals the number of counted events, and `reviewed_this_week` is 0 exactly when every count is 0
- [ ] Calling the endpoint twice without changes returns the same body, and calling it stores nothing (no table changes, no new rows)

Week boundaries (no `timezone`, so UTC)

- [ ] `weekly_activity` dates are seven consecutive calendar dates, the first a Monday and the last a Sunday, and today's date is one of them
- [ ] An event at `2026-01-05T00:00:00Z` (Monday, first moment of the week) counts on `2026-01-05`; an event at `2026-01-04T23:59:59Z` (Sunday of the previous week) is not counted anywhere
- [ ] The week, not elapsed time, decides: after advancing to Monday `2026-01-12T12:00:00Z`, an event at `2026-01-11T12:00:00Z` (only 24 hours earlier, but last Sunday) does not count
- [ ] An event later on today's date than "now" (added through `db`, for example `2026-01-10T20:00:00Z`) counts on today; an event on a later date of the week (`2026-01-11T09:00:00Z`) does not count, and `2026-01-11` stays at `count: 0`
- [ ] Today is Sunday: with now `2026-01-11T12:00:00Z`, the dates are `2026-01-05` to `2026-01-11` and today is the last item
- [ ] Today is Monday: with now `2026-01-12T12:00:00Z`, the dates are `2026-01-12` to `2026-01-18`, today is the first item, and the six later days have `count: 0`
- [ ] The week rolls over on Monday: with events on several days of `2026-01-05` to `2026-01-11`, advancing the clock to `2026-01-12T00:00:00Z` gives `reviewed_this_week: 0` and every count 0 (both values reset), while `total_entries` is unchanged. At `2026-01-11T23:59:59Z` the previous week's values are still returned

Time zones

- [ ] An event at `2026-01-09T23:30:00Z` counts on `2026-01-10` with `?timezone=Europe/Berlin` (00:30 local) and on `2026-01-09` with no parameter and with `?timezone=UTC`
- [ ] With `?timezone=Europe/Berlin`, an event at `2026-01-04T23:00:00Z` (Monday 00:00 in Berlin) counts on `2026-01-05`, and one at `2026-01-04T22:59:59Z` (Sunday 23:59:59 in Berlin) is not counted
- [ ] The time zone puts today in a different week: with now `2026-01-12T03:30:00Z` (Sunday 22:30 in New York, Monday 04:30 in Berlin), `?timezone=America/New_York` returns `2026-01-05` to `2026-01-11` and `?timezone=Europe/Berlin` returns `2026-01-12` to `2026-01-18`. An event at `2026-01-12T01:00:00Z` counts on `2026-01-11` for New York and on `2026-01-12` for Berlin, and `reviewed_this_week` includes it in both
- [ ] Spring daylight-saving change in the week: with now `2026-03-29T21:30:00Z` (Sunday 23:30 CEST) and `?timezone=Europe/Berlin`, the dates are exactly `2026-03-23` to `2026-03-29`. An event at `2026-03-22T23:00:00Z` (Monday 00:00 CET) counts on `2026-03-23`, one at `2026-03-22T22:59:59Z` is not counted, and one at `2026-03-29T21:59:00Z` (23:59 CEST on the 23-hour day) counts on `2026-03-29`
- [ ] Autumn daylight-saving change in the week: with now `2026-10-25T22:30:00Z` (Sunday 23:30 CET) and `?timezone=Europe/Berlin`, the dates are exactly `2026-10-19` to `2026-10-25`, with no date repeated. An event at `2026-10-18T22:00:00Z` (Monday 00:00 CEST) counts on `2026-10-19`, one at `2026-10-18T21:59:59Z` is not counted, and events at `2026-10-24T22:30:00Z` and `2026-10-25T22:30:00Z` (00:30 and 23:30 local on the 25-hour day) both count on `2026-10-25`
- [ ] The Monday after a change: with now `2026-03-30T10:00:00Z` and `?timezone=Europe/Berlin`, the dates are exactly `2026-03-30` to `2026-04-05`
- [ ] An unknown zone (`?timezone=Mars/Olympus`), a wrong-case name (`?timezone=europe/berlin`), a path-like value (`?timezone=../etc/passwd`), a fixed offset (`?timezone=+01:00`) and a blank value (`?timezone=` and `?timezone=%20`) each return 422 in FastAPI's validation error format (`HTTPValidationError` in `openapi.yaml`): `detail` is a list whose item has `loc` `["query", "timezone"]`
- [ ] `UTC`, `Europe/Berlin` and `America/New_York` are accepted

Time zone data (`tzdata`)

- [ ] `tzdata` is a runtime dependency: it is listed in `[project] dependencies` in `backend/pyproject.toml` (not in the `dev` group) and locked in `backend/uv.lock`
- [ ] Time zones work without usable system time zone data, from the `tzdata` package alone. A test runs `sys.executable` in a subprocess, once with `PYTHONTZPATH=""` (empty string, so `zoneinfo.TZPATH` is `()` and no system directory is searched; the subprocess asserts this) and once with `PYTHONTZPATH` set to an empty temporary directory (so `zoneinfo.TZPATH` is `("<that dir>",)`, which holds no zone files). In both runs `ZoneInfo("Europe/Berlin")` loads, `2026-01-09T23:30:00Z` converts to the date `2026-01-10` in it, and `"Europe/Berlin"` is in `zoneinfo.available_timezones()`, so both the conversion and the 422 validation work

Docs

- [ ] `openapi.yaml` describes the calendar week: the `getDashboardStats` description (now "the last seven calendar days in the given time zone, including today") says the ISO week, Monday to Sunday, in the given time zone, that contains today; `DashboardStats.reviewed_this_week` says distinct entries reviewed from Monday to today; `weekly_activity` says Monday first through Sunday, with days after today at 0; and the example's dates start on a Monday (for example `2026-11-02` to `2026-11-08`; today's `2026-11-01` is a Sunday)
- [ ] `_docs/testing-standards.md` §8.1 row "Dashboard stats are derived…" is reworded to the calendar week and records the API coverage (test names in `test_dashboard.py`, #8), as #5 to #7 did for their rows
- [ ] `_docs/testing-standards.md` §8.2 "Week boundaries" is reworded to the calendar-week rule (for example: a review at Monday 00:00 local counts, one at Sunday 23:59:59 local the day before doesn't; check across midnight in local time and on the Monday the week rolls over), replacing "a review 6 days and 23 hours ago counts"
- [ ] `backend/README.md` lists `api/dashboard.py` and `services/dashboard.py` in its layout and notes that time zones come from the `tzdata` package, so the backend does not depend on the system's time zone data (for example in a slim Docker image)
- [ ] `_docs/testing-standards.md` §5's backend layout shows the real flat `backend/tests/` (`conftest.py`, `test_app.py`, `test_entries.py`, `test_reviews.py`, `test_dashboard.py` and so on), without the `unit/`, `api/` and `contract/` subfolders that were never adopted

## Out of scope

- Metrics the spec excludes (§6.7): study days, due today, accuracy, new words this week. Not a follow-up; the spec rules them out
- Frontend changes, in #10 (T13): sending the browser's time zone ("`getDashboardStats` sends the browser's IANA time zone"); showing days after today as empty or upcoming slots rather than "0"; changing the chart's aria-label from "Review activity over the last seven days" to "this week" (`frontend/src/routes/index.tsx`); and changing the mock's `getDashboardStats` (`frontend/src/services/mock.ts`), which still uses a rolling seven days
- Checking `openapi.yaml` against the generated schema for every route: #12 (T11)
- Per-user statistics: there are no users in the MVP (spec §4)
- Changing the fields of `DashboardStats` or `DailyActivity`. Only descriptions change (see Docs)

## Constraints

- Stay inside `backend/` (including `pyproject.toml`, `uv.lock` and `README.md`), plus the `openapi.yaml` description and example changes and the `_docs/testing-standards.md` updates above. No frontend changes, and no other `openapi.yaml` changes (paths, parameters, fields, types)
- New router `backend/app/api/dashboard.py` (`router = APIRouter(tags=["Dashboard"])`, path `/dashboard`, `operation_id="getDashboardStats"`, `summary="Get dashboard statistics"`, `response_model=DashboardStats`, a `422` entry in `responses`), included in `backend/app/api/__init__.py`. Reuse `DbSession` and `Now` from `app/api/entries.py`, as `app/api/reviews.py` does. Return the existing `DashboardStats` and `DailyActivity` from `app/schemas/dashboard.py`; do not add schemas. Its comment "Exactly seven days, oldest first" may be updated to "Monday to Sunday"
- Put the date logic in a pure function in a new `backend/app/services/dashboard.py` (for example taking the events' `(vocabulary_entry_id, reviewed_at)` pairs, `now` and a `ZoneInfo`), unit-tested without a database, like `app/services/scheduling.py`. It raises `ValueError` for a `now` without timezone information, as the scheduling service does
- Derive everything per request: `COUNT` over `vocabulary_entries`, and a query on `review_events`. Do not store counters or add columns or tables (spec §6.7, §8.3)
- Assign events to days by converting each `reviewed_at` to the zone and taking its date. Compute Monday with date arithmetic on today's date (`today - timedelta(days=today.weekday())`) and the seven dates as Monday plus 0 to 6 days, never by subtracting 24-hour periods from now. Count only events whose local date is from Monday to today. The SQL may narrow events with a generous lower bound, for example `reviewed_at >= now - 8 days`, and Python decides exactly, as `get_review_queue` does with `is_due`
- Validate `timezone` as a query parameter with a Pydantic validator (for example `Annotated[str, Query(), AfterValidator(...)]`, default `"UTC"`), so FastAPI produces the standard 422 body. Do not raise `HTTPException(422, detail="...")`, whose string `detail` does not match `HTTPValidationError`. A name is valid only if it is in `zoneinfo.available_timezones()` (exact match; compute once and cache), so wrong case is rejected on every platform, including case-insensitive file systems
- Add `tzdata` with `uv add tzdata` (owner decision, 2026-11-09: the backend will likely run in Docker later, where slim or Alpine images may lack system time zone data). This changes `backend/pyproject.toml` and `backend/uv.lock`. Add no other dependency
- Read "now" only through `get_now`; tests use the `clock` fixture and `clock.advance(...)`, never the real clock or a time-freezing library
- Tests in `backend/tests/test_dashboard.py` (flat, next to the existing files). Reuse fixtures from `tests/conftest.py` (`client`, `clock`, `db`, `session_factory`, `make_entry`, `CLOCK_START`) and helpers from `tests/test_reviews.py` (`reviewed`, `put`, `strasse`, `incomplete`) and `tests/test_entries.py`, importing them as `test_reviews.py` does. To place an event at an exact time, add a `ReviewEvent` through `db` (like `add_review_events` in `test_entries.py`) or advance the clock and submit a review
- Use real German data in tests (`die Straße`, `Äpfel`, `Feierabend machen`)
- Follow `_docs/testing-standards.md` (§5 naming, §8). `uv run pytest` passes with no skipped tests

### T11: Contract test against `openapi.yaml` ([#12](https://github.com/tingxuanwu/vocab-kasten/issues/12))

**Priority:** P1. **Depends on:** T07–T10 (#5–#8, all merged), D3. Nothing else: the contract already includes #21's interval minimums and #7's `entry_id` rule. Re-groomed 2026-11-13 against the finished backend.

## Goal

One pytest file, `backend/tests/test_contract.py`, fails whenever `openapi.yaml` and the schema the running app serves at `GET /openapi.json` (FastAPI's generated schema, fetched through the `client` fixture) stop matching in a way that changes what a client sends or receives. `openapi.yaml` is the source of truth (D3): when they differ, the code is fixed, not the contract, unless the owner decides otherwise.

**What is compared**, per operation (an operation is a method plus a path; the `servers` URL path `/api` is prepended to every `openapi.yaml` path, because FastAPI's paths already include it):

- The set of paths and methods, and each `operationId`
- Parameters (name, location, `required`), including the path-level `EntryId` parameter that `openapi.yaml` shares by `$ref`
- The request body: whether it is required, and its `application/json` schema
- The set of response status codes, and for each success response (2xx) whether it has a body and the `application/json` schema of that body. 204 has no body on both sides
- Schemas are compared after resolving every `$ref` (compare the resolved structure, not component names, so renaming a component alone does not fail). Per schema: `type`, `format`, `enum`, `required` (as a set), `properties` (each recursively), `items`, `minimum`, `maximum`, `minLength`, `maxLength`, `pattern`, `minItems`, `maxItems`, `default`

**What is ignored** (each has a reason; the test names them in a comment):

- `info`, `servers`, `tags`, `security`, `summary`, `description`, `title`, `example(s)`, and the order of anything
- Nullable spelling: `type: [string, 'null']` in `openapi.yaml` equals `anyOf: [{type: string}, {type: 'null'}]` in the generated schema. Both reduce to "type string, nullable". For an optional query parameter (`search`, `entry_id`) FastAPI writes `anyOf` with `null` while `openapi.yaml` writes a plain string: the nullable flag is ignored on parameters
- `additionalProperties: true` on `EntryInput` in `openapi.yaml` versus no `additionalProperties` in the generated schema: absent means true, so no difference
- 422 responses. FastAPI adds one to every operation with a path or query parameter or a body, including `GET` and `DELETE /entries/{id}`, which never return 422 (see F9 and #6's notes). `HTTPValidationError` also differs from FastAPI's `ValidationError` (`required`, extra `input` and `ctx`). Rule: ignore 422 on the generated side; a 422 that `openapi.yaml` declares must exist in the generated schema, and its body is not compared
- Error response bodies (404 and 409): see the open question below. Compare only that the status codes exist

## Differences found today (2026-11-13)

Compared with a throwaway script, before any normalization the two files differ only in the ways above. After normalization the comparison of paths, parameters, request bodies, success responses and every schema in the table finds **no meaningful difference**; the test should pass on the first run with no change to `openapi.yaml` or the app. If the Engineer finds a real difference the groomer missed, resolve it per D3 (code follows `openapi.yaml`); anything that needs a change to `backend/app/` or to the contract goes to the owner as a question on the issue, not decided in this task.

One real gap, left as an owner question: `openapi.yaml` declares the 404 and 409 bodies as `Error` (`{detail: string}`), but the routes declare these responses with only a description (`responses={404: {"description": ...}}`), so FastAPI's schema has no body schema for them. The runtime body is right (API tests assert it); only the declaration is missing. Closing it needs `model=Error` on the routes' `responses` and an `Error` class in `app/schemas/`: a backend change.

## Acceptance criteria

- [ ] `backend/tests/test_contract.py` exists and passes on the current repo with `uv run pytest`, with no skipped test and no change to `openapi.yaml`, `backend/app/` or `pyproject.toml`
- [ ] The test compares `openapi.yaml` with the schema from `client.get("/openapi.json")` on exactly the points in "What is compared", and ignores exactly the points in "What is ignored"
- [ ] A failure names the operation and the difference in plain words, for example `PUT /api/entries/{id}: 200 response schema: property "meaning" is missing in the generated schema`. A bare `assert a == b` of two big dicts does not count
- [ ] The comparison is a function that takes two parsed schemas and returns a list of differences, so tests can feed it altered copies. The main test asserts the list is empty for the real pair
- [ ] Mutation tests in the same file apply each change below to a deep copy, to the `openapi.yaml` side and to the generated side in turn, and assert that the comparison reports a difference naming the changed item:
  - [ ] An endpoint removed (a path, and one method of a path that has several)
  - [ ] An endpoint renamed (`/review-queue` becomes `/review-queues`)
  - [ ] A success status code changed (`POST /entries` 201 becomes 200; `DELETE /entries/{id}` 204 becomes 200)
  - [ ] A request field removed, and one renamed (`EntryInput.term`)
  - [ ] A response field removed, and one renamed (`VocabularyEntry.interval_days`), including a field of a nested schema (`DashboardStats.weekly_activity` items: `DailyActivity.count`)
  - [ ] A field moved into or out of `required` (`VocabularyEntry.meaning`; `EntryInput.term`)
  - [ ] A field's type changed (`consecutive_remembered` from integer to string) and a limit changed (`EntryInput.term` `maxLength` 100 becomes 99)
  - [ ] A parameter removed or made required (`GET /dashboard` `timezone`)
- [ ] Ignored differences do not fail: the same mutation helper turns `type: [string, 'null']` into the `anyOf` form (and back), adds a 422 response to `GET /entries/{id}` on the generated side, and changes a `description`, `summary` and `example` on both sides. The comparison reports nothing
- [ ] Demonstrated by hand once, then reverted, and noted in the issue comment: remove a field from a Pydantic response class and rename a path in `openapi.yaml`, run `uv run pytest backend/tests/test_contract.py`, see the failure message, revert both (`git status` clean)
- [ ] `_docs/testing-standards.md` is updated: the §0 table row and the §3 "Contract test" row (currently `backend/tests/contract/`) move from [Planned] to [Exists] with the real path `backend/tests/test_contract.py` (the folder is flat, §5); the backend file lists in §2 and §5 name the new file; the §12 gate row keeps its place (CI is T04 and does not exist yet) and notes that until then the test runs as part of `uv run pytest` (§11). `_docs/tasks.md` §1 "Contract test" and `backend/README.md`'s tests list are updated to match

## Out of scope

- Generating frontend types from the schema, because `types.ts` is small enough to maintain by hand
- Checking runtime behavior, such as the body of a real 404 or the repeated `?timezone=` case from F9. API tests cover it; this test compares declarations
- Declaring the `Error` body on 404 and 409 in the generated schema: needs a backend change, so it waits for the owner's answer (open question). Tracked as the owner question below; file a follow-up issue if the owner says yes
- Running the test in CI: T04 is deferred. The test is part of `uv run pytest`

## Constraints

- Files: `backend/tests/test_contract.py` (new), plus the doc edits in the last criterion. No change to `backend/app/`, `openapi.yaml`, `backend/pyproject.toml` or `uv.lock`
- No new dependency. Read `openapi.yaml` with PyYAML, as `tests/test_schemas.py` already does (`yaml.safe_load`; PyYAML arrives with `uvicorn[standard]`). Do not add a schema-diff or OpenAPI library; resolve `$ref` with a small local function (all refs in both files are local `#/components/...`)
- Find `openapi.yaml` from the test file's location (`Path(__file__).resolve().parents[2] / "openapi.yaml"`), not from the working directory
- Use the `client` fixture, so the app is the real one on a temporary database. Do not import the module-level `app`
- Tests are flat in `backend/tests/` and follow `_docs/testing-standards.md` (§5 naming). Scope is about one hour: one comparison function (about 100 lines) and the mutation tests. Do not extend it to error body schemas or runtime responses
- Ignore representation differences that do not change meaning, as listed above

## Open questions for the owner

1. 404 and 409 bodies: should the generated schema declare the `Error` body (`responses={404: {"model": Error}}`, a small backend change, which would let the contract test compare these bodies too), or is a status-code check enough? This task assumes status codes only.

### T12: Frontend HTTP client ([#9](https://github.com/tingxuanwu/vocab-kasten/issues/9))

**Priority:** P0. **Depends on:** D5 (revised 2026-11-09: Vite dev proxy). Builds against the merged backend (#5 to #8). Re-groomed 2026-11-09 against the code.

## Goal

A new `VocabService` implementation, `createHttpService()` in `frontend/src/services/http.ts`, calls the real backend (`backend/app/api/`, described by `openapi.yaml`) and behaves like the mock from the UI's point of view: same return values, `null` for an unknown entry in `getEntry`, and the same error classes (`ValidationError`, `NotFoundError`). In development the browser talks only to the Vite dev server: a dev proxy in `frontend/vite.config.ts` forwards `/api` to the backend at `http://localhost:8000`, and the client's default base URL is the relative `/api` (same origin). Nothing in the app uses the client yet; #10 switches `services/index.ts` over.

**Method to request mapping** (paths are relative to the base URL, which already ends in `/api`, by default the relative `/api`; `{id}` is `encodeURIComponent(id)`):

| `VocabService` method | Request | Success | Resolves to |
| --- | --- | --- | --- |
| `listEntries(search?)` | `GET /entries`, plus `?search=` only when `search` has a non-whitespace character | 200 | the JSON array |
| `getEntry(id)` | `GET /entries/{id}` | 200 | the entry. **404 resolves to `null`** |
| `createEntry(input)` | `POST /entries`, JSON body | 201 | the created entry |
| `updateEntry(id, input)` | `PUT /entries/{id}`, JSON body | 200 | the updated entry |
| `deleteEntry(id)` | `DELETE /entries/{id}` | 204, no body | `undefined` |
| `getReviewQueue()` | `GET /review-queue` | 200 | the JSON array |
| `submitReview(id, result)` | `POST /entries/{id}/reviews`, body `{"result": result}` | 200 | the rescheduled entry (not the event) |
| `listReviewEvents(entryId?)` | `GET /review-events`, plus `?entry_id=` only when `entryId` has a non-whitespace character | 200 | the JSON array |
| `getDashboardStats()` | `GET /dashboard?timezone=<browser's IANA zone>` | 200 | the JSON object |

**Error mapping** (all methods):

| Response | Result |
| --- | --- |
| 404 from `getEntry` | resolves `null` |
| 404 from any other method | rejects with `NotFoundError` |
| 409 (`submitReview` on an incomplete entry; body `{"detail": "Incomplete entries cannot be reviewed"}`) | rejects with `ValidationError`, as the mock does |
| 422 (FastAPI's `HTTPValidationError`: `detail` is a list of `{loc, msg, type}`) | rejects with `ValidationError` |
| Any other non-2xx status (400, 500, 502, …) | rejects with an `Error` that is neither `ValidationError` nor `NotFoundError` |
| `fetch` itself rejects (backend down, CORS refused, DNS) | rejects with an `Error` that is neither class |
| A success status whose body isn't the expected JSON (for example `VITE_API_BASE_URL` points at the Vite dev server, which answers `200 text/html`) | rejects; never resolves with `undefined`, a string or an empty list |

Backend facts the client relies on (checked against the code, 2026-11-09): IDs are JSON strings of canonical decimal integers (`"42"`); an ID no entry can have (`"seed-1"`, `"abc"`, `"007"`) gives 404, never 422. Error bodies are `{"detail": "<string>"}` for 404 and 409, and `{"detail": [ … ]}` for 422. Only `PUT` and `POST` take a body. Through the dev proxy, requests are same-origin and CORS doesn't apply. The backend's CORS stays unchanged for setups where frontend and backend are separate origins (tests, other deployments, or `VITE_API_BASE_URL` pointing straight at port 8000): it allows only the `Content-Type` request header and the origins in `VOCABKASTEN_CORS_ORIGINS` (default `http://localhost:8080`, the Vite dev server's fixed port). The dashboard's `timezone` must be an exact IANA name (`Europe/Berlin`, also legacy names such as `Asia/Calcutta`), otherwise 422; without it the backend uses `UTC`. Its week is the calendar week, Monday to Sunday, in that zone (#8).

**Owner decisions, 2026-11-09:**

- **Dev proxy (revises D5).** In the Codespace, forwarded ports are private and need the GitHub login cookie. A cross-origin call from the forwarded 8080 URL to the forwarded 8000 URL with `credentials: "omit"` would be blocked, and making port 8000 public would expose the unauthenticated API. So `/api` goes through the Vite dev server, and the client defaults to the relative `/api`. Same-origin requests also keep the door open for cookie-based sessions later. `VITE_API_BASE_URL` stays as an optional override, and a `baseUrl` option overrides both
- **Blank review-event filter fails closed.** `listReviewEvents("")` and `listReviewEvents("   ")` reject with `ValidationError` without sending a request, consistent with the backend's 422. `listReviewEvents()` (no argument) still returns every event
- **Rejected time zone.** If the backend rejects the browser's zone (422), the dashboard shows its existing error; there is no silent retry in UTC. A missing zone or `Etc/Unknown` omits the parameter, so the backend uses UTC

## Acceptance criteria

All are checked by Vitest tests in `frontend/src/services/http.test.ts`, with `vi.spyOn(globalThis, "fetch")` returning `Response` objects whose bodies are shaped like `openapi.yaml` (its `VocabularyEntry` and `DashboardStats` examples, for instance). No real backend is needed.

Requests

- [ ] Each of the nine methods sends the HTTP method and URL in the table above, and resolves to the parsed response body (for `deleteEntry`, `undefined`)
- [ ] With no `VITE_API_BASE_URL` (unset, empty or whitespace, tested with `vi.stubEnv`), `listEntries()` requests the relative URL `/api/entries`. With `VITE_API_BASE_URL=http://localhost:8000/api`, it requests `http://localhost:8000/api/entries`. A `baseUrl` passed to `createHttpService` wins over both. A trailing slash is handled: `/api/` gives `/api/entries` and `http://localhost:8000/api/` gives `http://localhost:8000/api/entries`, never `…/api//entries`
- [ ] An ID is percent-encoded in the path: `getEntry("a/b")` requests `…/entries/a%2Fb`, and `getEntry("Äpfel")` requests `…/entries/%C3%84pfel`. An ID that is empty, `.` or `..` (which the URL parser would turn into another path, such as the list) sends no request: `getEntry` resolves `null`, and the other methods reject with `NotFoundError`
- [ ] `createEntry` and `updateEntry` send exactly the five editable fields that are present in the input (`term`, `meaning`, `explanation`, `example_sentence`, `example_translation`), as typed: `{ term: "  die Bank ", meaning: "" }` is sent as `{"term":"  die Bank ","meaning":""}`, with no trimming or blank-to-null conversion (the backend does that). `updateEntry` called with a whole loaded entry (`{ ...entry }`, as the edit page does) sends no `id`, `created_at`, `updated_at`, `next_review_at`, `interval_days` or `consecutive_remembered`
- [ ] `submitReview("42", "remembered")` sends `POST …/entries/42/reviews` with the body `{"result":"remembered"}`
- [ ] `POST` and `PUT` send `Content-Type: application/json`. `GET` and `DELETE` send no body and no `Content-Type`. No request sends any other custom header, so the backend's CORS rules (only `Content-Type` allowed) are never violated

Search and filter parameters

- [ ] `listEntries()`, `listEntries("")` and `listEntries("   ")` send no `search` parameter
- [ ] `listEntries("Äpfel & Birnen")` arrives intact: `new URL(requestedUrl, "http://localhost").searchParams.get("search")` is exactly `Äpfel & Birnen`, and the URL has no second parameter named `Birnen`. The same holds for `a+b` (stays `a+b`, not `a b`), `100%`, `#1` and `Straße`
- [ ] A non-blank search is sent as typed, untrimmed (`" Äpfel "` arrives as `" Äpfel "`); the backend trims
- [ ] `listReviewEvents()` sends no `entry_id` parameter and resolves every event
- [ ] `listReviewEvents("")` and `listReviewEvents("   ")` reject with `ValidationError` and send no request, so `entry_id=` is never sent (owner decision above)
- [ ] `listReviewEvents("42")` sends `?entry_id=42`

Dashboard time zone

- [ ] `getDashboardStats()` sends `timezone` set to `Intl.DateTimeFormat().resolvedOptions().timeZone`, read on each call (not once at import), and correctly encoded: `America/Argentina/Buenos_Aires` arrives intact
- [ ] With a `timeZone` option returning `Europe/Berlin`, the request has `?timezone=Europe/Berlin`
- [ ] When the detected zone is empty, `undefined` or `Etc/Unknown` (what browsers report when they can't tell), no `timezone` parameter is sent, so the backend uses UTC
- [ ] A 422 from the dashboard rejects with `ValidationError` and is not retried: `fetch` was called once (owner decision above)

Responses and errors

- [ ] `getEntry` resolves `null` on a 404 with `{"detail":"Entry not found"}`, and also on a 404 with an empty or non-JSON body
- [ ] `updateEntry`, `deleteEntry` and `submitReview` reject with `NotFoundError` on a 404
- [ ] `submitReview` rejects with `ValidationError` on a 409 with `{"detail":"Incomplete entries cannot be reviewed"}`
- [ ] `createEntry` and `updateEntry` reject with `ValidationError` on a 422 with a FastAPI body (`{"detail":[{"loc":["body","term"],"msg":"…","type":"string_pattern_mismatch"}]}`)
- [ ] A 500 with a plain-text body (`Internal Server Error`) rejects for a list method (`listEntries`), for `getEntry`, and for a write (`createEntry`), with an error that is neither `ValidationError` nor `NotFoundError` and isn't a raw JSON `SyntaxError`
- [ ] A rejected `fetch` (`new TypeError("Failed to fetch")`) rejects `listEntries` and `getDashboardStats`; they never resolve to `[]` or empty stats
- [ ] `deleteEntry` resolves `undefined` on a 204 with no body, and the test proves the body isn't read (for example the `Response` has a `null` body, or `json` is spied on and not called)
- [ ] A 200 with `Content-Type: text/html` and an HTML body rejects for `listEntries` and `getEntry`
- [ ] Error messages are useful in the console: a string `detail` is used as the message (`"Entry not found"`); otherwise the message names the method, path and status (`"GET /entries failed with 500"`). Messages never include the request body

No credentials (`_docs/testing-standards.md` §9)

- [ ] No request has an `Authorization` header, and every request is made with `credentials: "same-origin"`, so cookies go only to the page's own origin (a private Codespaces port needs its login cookie on `/api`) and never to another origin

Dev proxy (`frontend/vite.config.ts`)

- [ ] `vite.config.ts` passes `vite: { server: { proxy: { "/api": … } } }` to the existing `defineConfig` from `@lovable.dev/vite-tanstack-config`, with target `http://localhost:8000`, keeping the `/api` prefix (no `rewrite`; the backend serves under `/api`). The `tanstackStart` option and the file's header comment stay; no plugin is added and no port or host is set (the wrapper already provides them, see the comment)
- [ ] With the backend running (from `backend/`: `VOCABKASTEN_DATABASE_URL=sqlite:////tmp/vocabkasten-proxy.db uv run uvicorn app.main:app --port 8000`) and the frontend dev server running (`npm run dev` in `frontend/`), QA checks with `curl`, no browser needed:
  - `curl -si http://localhost:8080/api/entries` returns `200` with `content-type: application/json` and the same body as `curl -s http://localhost:8000/api/entries`
  - `curl -si -X POST http://localhost:8080/api/entries -H 'Content-Type: application/json' -d '{"term":"Äpfel"}'` returns `201` with `"term":"Äpfel"`, and the entry then appears in `curl -s http://localhost:8000/api/entries`
  - `curl -si 'http://localhost:8080/api/review-events?entry_id='` returns the backend's `422` JSON body, and `curl -si http://localhost:8080/api/entries/999999` its `404` `{"detail":"Entry not found"}`, so error statuses and bodies pass through unchanged
  - `curl -si 'http://localhost:8080/api/dashboard?timezone=Europe/Berlin'` returns `200` with seven `weekly_activity` days
  - `curl -s http://localhost:8080/` still serves the app's HTML, and `curl -si http://localhost:8080/vocabulary` isn't proxied (it returns the app, not the backend's `{"detail":"Not Found"}`)
  - With the backend stopped, `curl -si http://localhost:8080/api/entries` returns a 5xx error, not the app's HTML with `200`

  The issue comment records the commands and responses

Behaviour and checks

- [ ] `createHttpService()` makes no request and doesn't touch `window` when called, so importing it during server-side rendering is safe. The relative default URL is only used in the browser, because all data routes are `ssr: false`
- [ ] Every test file restores its spies (`afterEach(() => vi.restoreAllMocks())`, and `vi.unstubAllEnvs()` where env is stubbed); the test file starts with `// Issue #9: …`
- [ ] `npm test` and `npx tsc --noEmit` pass in `frontend/`, the existing tests are unchanged, and `npx prettier --check src/services/http.ts src/services/http.test.ts` passes
- [ ] `services/index.ts` still uses the mock, and the app behaves exactly as before

## Out of scope

- Selecting this client in `services/index.ts`, running the app against the backend in a browser, and changing the mock's rolling-seven-day `getDashboardStats`: #10 (T13)
- Documenting the dev proxy and the optional `VITE_API_BASE_URL` override in the project README: #14 (T16)
- Showing server error details in the UI. Not a follow-up: the existing generic messages meet spec §7
- A proxy for `vite preview` or a production build: F11
- Request timeouts, retries and cancellation. Not a follow-up: TanStack Query already retries failed queries, and the app talks to a local backend
- Validating response bodies at runtime (for example with `zod`). Not a follow-up: #12 (T11) checks the backend against `openapi.yaml`
- Making the backend's `timezone` check stricter (`localtime`, `Factory`): F9

## Constraints

- New files: `frontend/src/services/http.ts` (exporting `createHttpService(options?: { baseUrl?: string; timeZone?: () => string | undefined })`, which returns a `VocabService`) and `frontend/src/services/http.test.ts`. A private `.d.ts` for `import.meta.env` typing may go in `frontend/src/services/` if needed; otherwise use `import.meta.env["VITE_API_BASE_URL"]` (`noPropertyAccessFromIndexSignature` is on)
- Changes to existing files: `frontend/vite.config.ts`, only to add the `vite.server.proxy` entry above; and the stale comment on `DashboardStats.weekly_activity` in `types.ts` ("Last 7 days, oldest first") may become "Current calendar week, Monday to Sunday, in the browser's time zone". Do not change the `VocabService` interface, the error classes, `index.ts`, `mock.ts`, `scheduler.ts`, UI components, `package.json` or anything in `backend/` (CORS stays as it is)
- Use the global `fetch`, called as `fetch(url: string, init)` so tests can read the URL. Build query strings with `URLSearchParams` and path IDs with `encodeURIComponent`. No new dependency (`_docs/testing-standards.md` §0), no MSW (§7)
- Read the base URL when `createHttpService` is called, and the time zone on each `getDashboardStats` call
- Map errors with the existing `ValidationError` and `NotFoundError` from `types.ts`. Other failures may use a new error class exported from `http.ts` (for example `HttpError` with a `status`), but not one added to `types.ts`
- Don't read error bodies as JSON without checking: an error body may be empty, plain text or HTML
- Keep scheduling and completeness rules out of the client: it doesn't check whether a term is blank or an entry is complete before sending; the backend decides (spec §15)
- `LOVABLE_API_KEY` and other secrets do not belong in this client
- Follow `_docs/testing-standards.md` §5 (naming), §7 (the HTTP-client row, restore mocks), §8.3 (assert the specific error class) and §9. Use German test data (`die Straße`, `Äpfel`, `Feierabend machen`)

### T13: Switch the frontend to the real backend ([#10](https://github.com/tingxuanwu/vocab-kasten/issues/10))

**Priority:** P0. **Depends on:** T08, T09, T10, T12, D4. Re-groomed 2026-11-09 against the code after #9.

## Goal

Every page reads and writes its data through the real backend, using the HTTP client from #9 (`createHttpService()` in `frontend/src/services/http.ts`), selected in `frontend/src/services/index.ts`. Data survives a refresh, a backend restart and a second browser; nothing is kept in `localStorage`. The approved design stays as it is, apart from the changes listed here: the dashboard shows the calendar week Monday to Sunday (#8), with days after today as empty "upcoming" slots, and pages show a visible error instead of hanging or crashing when the backend is unreachable or an entry was changed in another browser.

**What exists now (checked 2026-11-09 on `feat/10-frontend-on-real-backend`, from main after #9):**

- `services/index.ts` still exports `services = createMockService({ storageKey: "vocabkasten.mock.v1", seed: true, latencyMs: 150 })`, so the app runs on seed data in `localStorage`.
- `http.ts` implements all nine `VocabService` methods, maps 404/409/422 to `NotFoundError`/`ValidationError`, and throws its own `HttpError` (`status` is the HTTP status, or `null` when no response arrived) for everything else. It sends the browser's IANA time zone to the dashboard. `vite.config.ts` proxies `/api` to `http://localhost:8000`; the default base URL is the relative `/api`.
- All four data routes (`index.tsx`, `vocabulary.index.tsx`, `vocabulary.$id.tsx`, `review.tsx`) have `ssr: false`, a `Loading` state and an `ErrorNote` for failed queries, and toasts for failed mutations.
- `scheduler.ts` (the frontend copy of the scheduling rules) is used by `mock.ts`, and by the two routes only for `isComplete` (the "No meaning yet" badge and the "Review again" practice cards).
- Tests: `src/services/services.test.ts` tests the scheduler and the mock; `src/test/review-queue.test.tsx` and `src/test/vocabulary-flows.test.tsx` spy on `services.*` with a `createMockService` (testing standards §7); `src/services/http.test.ts` spies on `fetch`. There is no dashboard component test.
- The dashboard chart still has `aria-label="Review activity over the last seven days"`, shows every day with a count of 0 the same way (a small grey stub), and the mock's `getDashboardStats` still uses a rolling seven days. Spec §6.7 still says "the last seven days" although #8 settled on the calendar week.
- The app's `QueryClient` (`src/router.tsx`) uses TanStack's defaults: a failed query is retried 3 times with back-off, so with the backend down each page shows "Loading…" for about 7 seconds before its error.
- The edit page copies the loaded entry into the form on every new `q.data`, so a background refetch (for example on window focus) after the entry changed in another browser replaces what the learner is typing.

## Acceptance criteria

**Switching to the backend**

- [ ] `frontend/src/services/index.ts` exports `services = createHttpService()`. No app code (anything under `frontend/src/` that isn't a test) imports `mock.ts`: `grep -rn "mock" frontend/src --include=*.ts --include=*.tsx` finds only test files and `mock.ts` itself
- [ ] There is no fallback to the mock and no switch to turn it back on: if the backend can't be reached, the page shows its error (see below), never seed or browser data
- [ ] The app neither reads nor writes `localStorage` for vocabulary data: `grep -rn "localStorage" frontend/src` finds nothing outside tests. Old data under the key `vocabkasten.mock.v1` in a browser is left untouched (F3 may import it later)
- [ ] A Vitest test proves the switch without a backend: with `fetch` spied on, `services.listEntries()` from `@/services` requests `/api/entries`

**With frontend and backend both running (manual and QA checks, see "How to check" below)**

- [ ] The first run against a new database shows the empty states, with no seed words: Dashboard 0 and 0 with an empty week, Vocabulary "Your collection is empty. Capture your first word above.", Review "Nothing to review right now"
- [ ] A captured word still appears after a browser refresh, and after restarting the backend
- [ ] A word captured in one browser appears in a second browser (or a private window) after a refresh, showing the data is no longer in `localStorage`
- [ ] Editing, adding a meaning, deleting (with its confirmation), and searching (including `Äpfel` found by `äpfel`, and `die Straße`) all work from the UI
- [ ] A due card can be revealed and answered with Again and with Remembered, and its next review date updates (`GET /api/entries/{id}` shows the new `next_review_at`); after the last card the "Nice work! You reviewed N words." screen appears, and "Review again" starts a practice round with every complete word
- [ ] The dashboard's numbers and chart match the actions taken: a word reviewed twice today adds 1 to "Reviewed this week" and 2 to today's bar
- [ ] An old link such as `/vocabulary/seed-1` (a mock ID) shows "This entry doesn't exist." with "Back to vocabulary", not an error or a crash. So does `/vocabulary/999999`

**Errors and stale data**

- [ ] With the backend stopped, each page shows its existing error message rather than crashing or loading forever: Dashboard "Couldn't load your progress. Please try again.", Vocabulary "Couldn't load your vocabulary.", an entry "Couldn't load this entry.", Review "Couldn't load your review cards.". The message appears within about 3 seconds (see the retry decision), and the page loads normally once the backend is back and the page is reloaded
- [ ] With the backend stopped, saving a captured word, saving an edit, deleting, and answering a card each show their existing error toast, keep the typed text or the current card, and stay on the same page
- [ ] Queries are retried at most once, and only for failures that may be temporary: an `HttpError` with `status` `null` or 500 and above. A `ValidationError`, a `NotFoundError` or an `HttpError` with a 4xx status is not retried. The retry rule is one exported function, used by the app's `QueryClient` in `src/router.tsx` and covered by a unit test. Mutations keep TanStack's default (no retry)
- [ ] Deleting an entry that was already deleted elsewhere (the backend answers 404, `NotFoundError`) shows "This entry was already deleted." and returns to `/vocabulary`, instead of an error that repeats on every click
- [ ] Saving an edit to an entry that was deleted elsewhere (`NotFoundError`) shows the error "This entry no longer exists.", keeps the typed text in the form, and stays on the page
- [ ] Answering a card whose entry was deleted elsewhere (`NotFoundError`), or lost its meaning elsewhere (the 409, `ValidationError`), shows "This word was changed elsewhere, so it was skipped." and moves to the next card (or the end screen). The skipped card isn't counted in "You reviewed N words". Any other failure keeps today's behaviour: "Couldn't record that review. Please try again." and the same card stays
- [ ] The edit form is filled from the entry once, when it first loads. A refetch in the background (window focus, or another browser changing the entry) doesn't overwrite what the learner has typed. Saving sends the form as it is; the last save wins
- [ ] Pressing Save twice, or Enter twice, quickly in the quick-capture field creates one entry: the submit handler ignores a submit while a save is in flight. Clicking Again or Remembered twice quickly records one review (the buttons are already disabled while pending; a test proves it)
- [ ] There are no uncaught errors in the browser console in any of the cases above

**Dashboard: calendar week**

- [ ] The chart shows seven columns, Monday to Sunday, in the order the backend returns them, with their weekday labels (Mon … Sun)
- [ ] Days after today (the browser's local date) are shown as upcoming slots: no count, no bar and no grey stub, and the weekday label in a lighter tone. Days up to and including today look as they do now: a bar with its count, or the small grey stub for 0
- [ ] On a Monday, Tuesday to Sunday are upcoming. On a Sunday, no day is upcoming
- [ ] The chart's `aria-label` is "Review activity this week"
- [ ] A new component test, `src/test/dashboard.test.tsx`, covers: Wednesday (Mon to Wed shown, Thu to Sun upcoming), Monday and Sunday, the aria-label, and the error state when `getDashboardStats` rejects with `new HttpError("…", null)`. It fixes "today" with `vi.useFakeTimers({ toFake: ["Date"] })` and `vi.setSystemTime(...)` and restores real timers afterwards, and serves fixed `DashboardStats` through `vi.spyOn(services, "getDashboardStats")`
- [ ] The mock's `getDashboardStats` uses the same calendar week as the backend (`openapi.yaml` `getDashboardStats`): Monday to Sunday in local time, only reviews from Monday to today count, days after today are 0, each word counts once in `reviewed_this_week`. Its tests in `services.test.ts` cover a review last Sunday not counting on Monday and days after today being 0

**Text length limits**

The same limits as #3: `term` 100, `meaning` 250, `explanation` 1000, `example_sentence` 250, `example_translation` 250 characters. The frontend enforces them with a **visible inline error before submit, not the HTML `maxLength` attribute**. `maxLength` silently cuts off pasted text, and spec §6.1 says the learner's text must not be rewritten.

- [ ] Typing or pasting text longer than a field's limit into the quick-capture field or any edit-form field keeps all of the text in the field. Nothing is cut off
- [ ] Submitting with an over-limit field shows an inline error under that field, in the same style as the existing "can't be empty" error, naming the limit, for example "Keep this under 100 characters". No request is sent to the backend, and the typed text stays in the form
- [ ] A value of exactly the limit submits and saves. Once the text is shortened to the limit, the error goes away on the next submit
- [ ] Several over-limit fields in the edit form each show their own error
- [ ] The frontend counts the same way as the backend: Unicode code points of the raw value, before trimming. A term of 100 `😀` is accepted, even though JavaScript's `"😀".length` is 2, and `" "` followed by 100 letters is rejected. A whitespace-only optional field over its limit is rejected, as in #3
- [ ] If the backend still returns a 422 for a save, for example because the limits drift apart, the page shows a visible error message, keeps the typed text, and stays on the same page: the edit form doesn't navigate to `/vocabulary`, and the capture field isn't cleared. A Vitest component test covers this for both the capture field and the edit form, with the service rejecting with `ValidationError` (`mockRejectedValueOnce`, see `_docs/testing-standards.md` §7)
- [ ] Vitest tests cover the inline limit errors for the capture field and the edit form, including the exact-limit, one-over and emoji cases

**Mock, scheduler and tests**

- [ ] `mock.ts` stays as the in-memory test double for component tests and is no longer used by the app. Its `storageKey` (`localStorage`) and `latencyMs` options and code are removed; `now` and `seed` stay. Its header comment says it is a test double
- [ ] `scheduler.ts` is deleted. The scheduling helpers the mock needs move into `mock.ts` as private (not exported) code. `isBlank` and `isComplete`, which the UI uses for display only, move to `types.ts`, with a comment that the backend decides review eligibility
- [ ] The `describe("scheduler")` unit tests in `services.test.ts` are removed; the rules are tested in `backend/tests/test_scheduling.py` (#4). The mock-service tests stay as tests of the test double
- [ ] No test makes a real network request: `src/test/setup.ts` replaces `globalThis.fetch` with a function that rejects with a clear message ("Unexpected network request in a test: <url>"). It is a plain assignment, not a `vi.spyOn`, so `vi.restoreAllMocks()` doesn't undo it. `http.test.ts` keeps working with its own spies
- [ ] Component tests cover each page's error state with the service rejecting with `new HttpError("…", null)` (dashboard, vocabulary list, entry page, review), and the stale-data and double-submit cases above
- [ ] All existing Vitest tests pass, changed only where this issue requires (the removed scheduler tests, the mock's dashboard week). `npm test` and `npx tsc --noEmit` pass in `frontend/`, and `npx prettier --check` passes on every changed or new file

**Documents**

- [ ] Spec §6.7: "review activity over the last seven days" becomes "review activity in the current calendar week, Monday to Sunday" (the decision from #8)
- [ ] `frontend/AGENTS.md` architecture notes (the three lines about `mock.ts`, `scheduler.ts` and `ssr: false`) say that `services/index.ts` uses the HTTP client, that scheduling lives in the backend and `mock.ts` is a test double, and that data routes use `ssr: false` because the client calls the relative `/api` in the browser. The rest of the file is #13
- [ ] `_docs/testing-standards.md`: §2 (no frontend scheduler), §3 and §6 (the mock is a test double without `storageKey`), §7 (the `fetch` guard in `setup.ts`) and the §8.1 "Covered by" column (frontend scheduler tests removed; new dashboard, error and stale-data component tests named) match the code
- [ ] `_docs/tasks.md` §1 "Current state": Frontend and Integration rows say the app runs on the backend

**How to check**

**QA, without a browser.** Run both servers on a throwaway database:

```bash
# terminal 1, from backend/
VOCABKASTEN_DATABASE_URL=sqlite:////tmp/vocabkasten-t13.db uv run uvicorn app.main:app --port 8000
# terminal 2, from frontend/
npm run dev
```

Then, all through the dev server's proxy on port 8080, record commands and responses in the issue comment:

- `curl -s http://localhost:8080/src/services/index.ts` shows the module the browser gets, importing and calling `createHttpService`, not `createMockService`
- Capture, list, search, edit, review and dashboard through `http://localhost:8080/api/...` (`POST /entries`, `GET /entries?search=äpfel`, `PUT /entries/{id}`, `POST /entries/{id}/reviews`, `GET /dashboard?timezone=Europe/Berlin`), then restart the backend and show the entries are still there
- To make a card due without waiting a day: `sqlite3 /tmp/vocabkasten-t13.db "UPDATE vocabulary_entries SET next_review_at = '2026-01-01 00:00:00.000000' WHERE id = 1"`, then `GET /review-queue` returns it
- With the backend stopped, `curl -si http://localhost:8080/api/entries` returns a 5xx, which the client turns into `HttpError` (covered by `http.test.ts`)
- The UI behaviour itself is checked by the component tests above. QA states which criteria in "With frontend and backend both running" were checked with `curl` and which are left for the owner's browser test

**Owner's manual test checklist** (in a browser, right after this issue; same two terminals, open the forwarded port 8080):

1. New database: Dashboard shows 0 and 0 and an empty week, with the days after today faded and no bars; Vocabulary and Review show their empty states
2. Capture `die Straße`, `Äpfel` and `Feierabend machen`. Each shows "Saved …" and appears in the list. Paste a 101-character word: the inline limit error appears and nothing is cut off
3. Refresh the page: the words are still there. Stop and restart the backend, refresh: still there
4. Open the app in a private window: the same words appear
5. Open `Äpfel`, add the meaning "apples" and an example, save: back on the list, the "No meaning yet" badge is gone. Search `äpfel` and `apples`: it is found
6. Make it due (the `sqlite3` command above with its ID), open Review: the card appears. Reveal, answer Remembered: "Nice work! You reviewed 1 word." Press "Review again": a practice round with every complete word
7. Dashboard: "Reviewed this week" is 1, today's bar shows the reviews, later days are faded
8. Delete `Feierabend machen` (confirm): it is gone from the list and stays gone after a refresh
9. Two windows: open the same entry in both, delete it in one, then press Delete in the other: "This entry was already deleted." and back to the list
10. Stop the backend and visit each page: each shows its error message within a few seconds, no blank page. Try to capture a word: an error toast, and the text stays in the field. Start the backend and reload: everything works again
11. Keyboard only: capture a word with Enter, reveal and answer a card with Tab and Enter

## Owner decisions, 2026-11-09

The owner reviewed and accepted these.


1. **No mock fallback.** The app always uses the backend. If it is down, pages show their error, never seed data or a silent switch back to browser storage (fail-closed). Example: with uvicorn stopped, the Vocabulary page says "Couldn't load your vocabulary." instead of showing the five seed words
2. **`mock.ts` stays, as a test double only.** Component tests keep using `createMockService` through `vi.spyOn(services, …)` (testing standards §7), which keeps them fast and deterministic. Its `localStorage` and latency options go, since nothing in the app uses them. Old browser data is left in place, unused (F3)
3. **`scheduler.ts` is deleted.** The app no longer contains scheduling rules (spec §6.6, §15; testing standards §2). The mock keeps a private copy so that, in tests, an answered card leaves the queue the way it does on the backend. `isComplete` stays in the UI for display only, in `types.ts`
4. **Upcoming days on the dashboard.** Days after today show only a faded weekday label, no bar, no number and no grey stub, so "not yet" looks different from "no reviews". Example: on Monday 9 November, Monday shows its bar or stub and Tuesday to Sunday are faded. "Today" is the browser's local date, the same zone the dashboard request sends
5. **One retry, and only for temporary failures.** With the backend down, the error appears after about 2 seconds instead of about 7. A 404 or 422 is never retried, because asking again gives the same answer
6. **Changes made in another browser.** Deleting an already deleted entry counts as done ("This entry was already deleted.", back to the list) instead of an error that can never succeed. Saving to a deleted entry shows "This entry no longer exists." and keeps the text so it can be copied. A review card that was deleted or lost its meaning elsewhere is skipped with a message, so the session can't get stuck on it
7. **The edit form isn't refilled in the background.** Once loaded, what the learner types isn't replaced by a refetch; the last save wins. Example: editing `Äpfel` in one window while another window changes it, then switching back, keeps the typing. Detecting such conflicts is follow-up F13
8. **Spec §6.7 wording.** "The last seven days" becomes the calendar week, matching #8's decision; no behaviour change beyond #8

## Out of scope

- Importing browser data, moved to F3 ([follow-ups](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#follow-ups-not-mvp))
- Automated browser tests, moved to T14 (Playwright, deferred, see the [backlog](https://github.com/tingxuanwu/vocab-kasten/blob/main/_docs/tasks.md#3-prioritized-backlog))
- The "Loading…" flash on every search keystroke, now longer with real latency: #15 (T17)
- Remaining Lovable text in `frontend/AGENTS.md` and elsewhere: #13 (T15). How to run both servers in the README: #14 (T16)
- A text alternative for the chart that reads out each day's count: not needed for the MVP (owner, 2026-11-09). The chart keeps its `aria-label`
- Warning when an entry was changed in another window since it was loaded: F13
- Progress on return, resuming a practice round, session size: F5, F6, F8
- A production build or a proxy for `vite preview`: F11
- A different message for "server unreachable" than for other errors. Not a follow-up: the existing generic messages meet spec §7 (decided in #9)

## Constraints

- Change only `frontend/src/` (`services/index.ts`, `mock.ts`, `types.ts`, deleting `scheduler.ts`, the four route files, `router.tsx`, `src/test/setup.ts` and tests), `frontend/AGENTS.md` (the three lines above), `_docs/spec.md` §6.7, `_docs/testing-standards.md` and `_docs/tasks.md` §1. No changes to `http.ts`'s behaviour, `openapi.yaml`, `vite.config.ts` or `backend/`
- The swap happens in `services/index.ts` only; routes keep importing `services` and `queryKeys` from `@/services`
- Keep `ssr: false` on all data routes: the relative `/api` only works in the browser
- Preserve the approved UI (spec §7, §15). New text and states reuse the existing styles (`ErrorNote`, `text-destructive`, `toast.error`/`toast.success`/`toast.info`); no new components, libraries or dependencies
- Use the error classes as they are: `ValidationError` and `NotFoundError` from `types.ts`, `HttpError` from `http.ts`. Decide on the class (and `HttpError.status`), never on message text
- Define the five length limits once in `frontend/src/services/types.ts` next to `EntryInput` and use them in both forms. They must match `maxLength` in `openapi.yaml`'s `EntryInput`. Count with code points (`[...value].length` or `Array.from(value).length`), not `value.length`. The length errors appear only when a limit is exceeded; no character counter
- Tests follow `_docs/testing-standards.md` §5 to §8: German test data, `findBy*`/`waitFor`, assert the specific error class, restore mocks and timers, the comment `// Issue #10: …` at the top of new test files

### T14: Playwright end-to-end tests ([#43](https://github.com/tingxuanwu/vocab-kasten/issues/43))

**Priority:** P1. **Depends on:** T04 (#39), T13 (#10). Groomed 2026-11-25 with the owner. The rules and the reasons for each journey are in `_docs/testing-standards.md` §4. This section is the build-and-check list.

## Goal

Four Playwright tests show that the main journeys work across the real frontend, backend and database, plus an accessibility scan of the four pages. They run locally with one command and in CI as a report-only `e2e` job.

## Checked against the code (2026-11-25)

So the Engineer meets no surprises:

- Clock: `get_now` in `app/clock.py` is the only source of "now". `app/api/entries.py` wraps it as `Now`, and the entries, reviews, review-queue and dashboard endpoints all use `Now`. The scheduling and dashboard services take `now` as an argument. So the offset file moves time for every endpoint the journeys touch. The browser's clock is separate: the dashboard's "today" and the `timezone` it sends come from the browser, which is why journey 4 doesn't move the clock
- Backend: started with `uv run uvicorn app.main:app --port 8000` from `backend/` (as in `make run-backend`). Settings in `app/config.py`: `VOCABKASTEN_DATABASE_URL` (an absolute SQLite path needs four slashes, `sqlite:////tmp/…/e2e.db`; missing folders are created) and `VOCABKASTEN_CORS_ORIGINS` (not needed, the browser calls same-origin `/api`). Tables are created on startup
- Frontend: `npm run dev`. The Lovable Vite config forces port 8080 with `strictPort`, so a busy port fails rather than moving. `vite.config.ts` forwards `/api` to `http://localhost:8000`, so the backend must use port 8000. `src/services/index.ts` uses the HTTP service (relative `/api`), not the mock
- Vitest only includes `src/**/*.{test,spec}.{ts,tsx}` in `frontend/`, and the E2E suite lives in the root `e2e/` folder with its own `package.json`, so the two never mix
- Deleting an entry deletes its review events (`ON DELETE CASCADE`), so the per-test reset and journey 4's "0 reviewed this week" hold
- A review can be submitted for a word that isn't due (`openapi.yaml`, `submitReview`). The body is `{"result": "again" | "remembered"}`. The first Again gives `interval_days` 1 and the first Remembered gives 3 (`app/services/scheduling.py`)
- This Codespace: uv 0.13.7, Node 24, npm 11. Playwright isn't a project dependency yet. Chromium builds are already in `~/.cache/ms-playwright`, but run `npx playwright install chromium` after adding the package so the browser matches its version. `sudo` works, so `--with-deps` is possible if system libraries are missing

UI texts and roles the tests rely on (all exist today):

- Navigation: `nav` named "Primary" with links "Dashboard", "Vocabulary", "Review"
- Vocabulary: the capture field is labelled "Quick capture" and its button is "Save". Each entry is a link (the card) whose name starts with the term. An incomplete entry shows "No meaning yet"; a complete one shows its meaning instead
- Entry page: fields labelled "German word or phrase *", "Meaning (English)" and others. The save button is "Save changes", and after saving the app goes back to Vocabulary. "Delete" doesn't open a modal: it shows an inline `role="alertdialog"` named "Confirm deletion" with its own "Delete" and "Cancel" buttons. After deleting, the app goes back to Vocabulary
- Review: "Reveal answer", then "Again" and "Remembered". The meaning isn't in the page before reveal. The end screen's heading is "Nice work!" after at least one answer, otherwise "Nothing to review right now", and it has a "Review again" button. The term shown has `data-testid="card-term"` (already used by component tests)
- Dashboard: two stat cards, "Words & phrases collected" and "Words reviewed this week". The number is the element right after the label text, with no accessible link between them (component tests read it with `nextElementSibling`). The chart is `role="img"` named "Review activity this week (every review counts)". Its count isn't in the accessible name, so read it from the existing test IDs: each day is a `chart-day`, days after today have `data-upcoming`, so today is the last `chart-day` without `data-upcoming`. Its count text is "1" for one review and empty for none (only the weekday label, such as "Wed", is left)

## Acceptance criteria

Test clock (backend)

- [ ] `app/clock.py`: when `VOCABKASTEN_CLOCK_OFFSET_FILE` is set, `get_now()` returns the real UTC time plus the whole number of seconds in that file, read again on every call. A missing or empty file means 0. Content that isn't a whole number, or a negative number, raises an error naming the variable, rather than being ignored
- [ ] When the variable isn't set, `get_now()` behaves exactly as today. A backend test pins this
- [ ] Backend tests cover: unset, offset 0, a positive offset, a missing file, an empty file, and invalid content. They use `tmp_path` and `monkeypatch`. The existing `clock` fixture keeps working unchanged
- [ ] `backend/README.md` documents the variable as test-only, used only by the E2E setup

Setup

- [ ] The suite is its own npm package in the repository root: `e2e/package.json` (private, `"type": "module"`) with `@playwright/test` and `@axe-core/playwright` as dev dependencies, and `e2e/package-lock.json` committed. `frontend/package.json` and its lockfile are unchanged. Chromium only. Owner decision 2026-11-25: E2E tests the whole app, so it sits beside `backend/` and `frontend/`, not inside either
- [ ] `e2e/playwright.config.ts` starts both servers with `webServer`, each with `cwd` set relative to the config file: the backend (`uv run uvicorn app.main:app --port 8000` in `../backend`, with `VOCABKASTEN_DATABASE_URL` pointing to a new SQLite file in a temporary folder and `VOCABKASTEN_CLOCK_OFFSET_FILE` set) and the frontend dev server (`npm run dev` in `../frontend`, which needs `npm ci` there first) on port 8080, which forwards `/api` (D5). `workers: 1`, `fullyParallel: false`. Traces and screenshots are kept on failure
- [ ] `reuseExistingServer: false` for both servers. Otherwise a backend already running from `make run` would be reused, and the per-test reset would delete the owner's real entries. If port 8000 or 8080 is busy, the run fails with Playwright's "port already used" error
- [ ] The temporary folder is created once and its path kept in `process.env` (for example `process.env.VOCABKASTEN_E2E_DIR ??= mkdtempSync(…)`). Playwright loads the config again in each worker process, so a plain `mkdtempSync` would give the tests a different offset file from the one the backend reads
- [ ] Tests live in `e2e/tests/`, and helpers in `e2e/support/` (API seeding, database reset, clock). `npm test` in `frontend/` doesn't pick them up
- [ ] Before each test, every entry is deleted through the API and the clock offset is set back to 0. Each test passes when run alone (`npx playwright test -g "<name>"`) and in any order
- [ ] `e2e/package.json` has an npm script `test` that runs `playwright test`, so `cd e2e && npm test` runs the suite. A `make test-e2e` target runs the same command (the Makefile's other targets are unchanged). The development database `backend/data/vocabkasten.db` is unchanged after a run (compare its checksum before and after, or check that it doesn't exist if it didn't before)
- [ ] Locators use roles, labels and visible text (`getByRole`, `getByLabel`, `getByText`), per §10. No new `data-testid` unless a control has no accessible name, and then the markup is fixed first
- [ ] No fixed waits (`waitForTimeout`). Rely on Playwright's auto-waiting assertions

Journey 1: capture, then complete (`capture-and-complete.spec.ts`)

- [ ] Capture a term with no meaning through the Vocabulary page. It's listed with "No meaning yet"
- [ ] With the clock moved forward 25 hours, Review shows "Nothing to review right now", so an incomplete word isn't in the queue even after a day
- [ ] With the clock back at 0, open the entry from its card in Vocabulary, fill "Meaning (English)" and click "Save changes". The app returns to Vocabulary, where the card shows the meaning and "No meaning yet" is gone
- [ ] Review still shows "Nothing to review right now" (a new word is due the next day)

Journey 2: review a due card (`review.spec.ts`)

- [ ] Seed one complete word through the API, then move the clock forward 25 hours
- [ ] Review shows the term and not the meaning. After "Reveal answer" the meaning shows
- [ ] After **Remembered**, the session-end screen ("Nice work!") appears
- [ ] After a page reload, Review shows "Nothing to review right now"
- [ ] "Review again" shows the same word (the practice round includes words that aren't due)

Journey 3: Again and Remembered schedule differently (`review.spec.ts`)

- [ ] Seed two complete words, move the clock forward 25 hours, and answer one with **Again** and the other with **Remembered** in the Review page. The test reads which term is on the card before answering, rather than assuming the queue order
- [ ] Through `GET /api/entries/{id}`: the Again word has `interval_days` 1 and the Remembered word 3, and each `next_review_at` is the backend's "now" (real time plus the offset) plus that interval, within ±1 minute

Journey 4: delete updates the list and the dashboard (`delete.spec.ts`)

- [ ] Seed two complete words through the API, and one review for the first one (`POST /api/entries/{id}/reviews`). The clock is not moved
- [ ] The dashboard shows 2 words collected, 1 word reviewed this week, and today's bar at 1. Read the numbers from the page, not from the API, as described under "Checked against the code"
- [ ] Open the first word, click Delete, then click "Delete" inside the "Confirm deletion" alert dialog. It's gone from Vocabulary, and the other word is still there
- [ ] Navigate to the dashboard with the "Dashboard" link in the Primary navigation (not a reload, so a stale cache would show up): 1 word collected, 0 reviewed this week, and today's bar at 0

Accessibility (`accessibility.spec.ts`)

- [ ] `@axe-core/playwright` scans Dashboard, Vocabulary, an entry page and Review with a revealed card, with seeded data. The test fails on `serious` or `critical` violations and prints them. Any violations found are fixed in this task if small, or recorded as a follow-up issue and excluded by rule ID with a comment linking it

CI

- [ ] `.github/workflows/ci.yml` gets a third job, `e2e`, as described in T04's "How T14 extends this". The `backend` and `frontend` jobs are unchanged
- [ ] The job sets up uv and Node like the others, installs Chromium with `npx playwright install --with-deps chromium`, runs `npm ci` in both `frontend/` and `e2e/` (`actions/setup-node` with `cache-dependency-path` listing both lockfiles), then `npm test` with `working-directory: e2e`, and uploads the HTML report and failure traces with `actions/upload-artifact` (`if: always()`, `retention-days: 7`)
- [ ] `continue-on-error: true` (report-only, §12), with a comment saying it becomes required after a week of passing runs
- [ ] A pushed run shows the `e2e` job green, with 5 tests passed in the log

Docs

- [ ] `_docs/testing-standards.md`: §0 "End-to-end" and "Accessibility" rows, §4, §5 "E2E" and §11 "End-to-end" change from [Planned] to [Exists], and §11 gives the real command and what it starts
- [ ] `README.md` (Testing section) and `_docs/tasks.md` §1 state that E2E tests exist, and the backlog row links the issue

## Out of scope

- Checking every interval (3, 7, 14, 30) or the dashboard calculations in the browser: covered by `test_scheduling.py`, `test_reviews.py` and `test_dashboard.py`
- Cancelling a delete, validation messages, and the end-of-session buttons on their own: component tests cover them, or would be enough
- Other browsers, mobile viewports and visual comparison
- Making the `e2e` job required on `main`: an owner decision after a week of passing runs, and a GitHub setting
- Running against a production build (`npm run build` plus preview): the dev server's `/api` forwarding is what the app uses today

## Constraints

- Files: `backend/app/clock.py`, a new backend test file for the clock (`backend/tests/test_clock.py`), `backend/README.md`, `e2e/**` (`package.json`, `package-lock.json`, `playwright.config.ts`, `tsconfig.json`, `.gitignore` for Playwright's report and results folders, `tests/`, `support/`), `Makefile` (the `test-e2e` target only), `.github/workflows/ci.yml`, `README.md`, `_docs/testing-standards.md`, `_docs/tasks.md`. Changes to `frontend/src/` only if the accessibility scan finds a small fix
- No test-only API endpoints, and no writing to the SQLite file from tests. Time moves only through the clock offset file (`_docs/testing-standards.md` §4)
- Seed data through the public API. Use the UI only for the steps a test is checking
- Move the clock 25 hours, not exactly 24, so a word due "one day later" is clearly due
- Follow `_docs/testing-standards.md` §4, §5, §10 and §12
- Commit the clock change, the Playwright setup with tests, and the CI job as separate commits

### T15: Remove Lovable leftovers ([#13](https://github.com/tingxuanwu/vocab-kasten/issues/13))

**Priority:** P1. **Depends on:** T13. **Folded into T24 (#46)** on 2026-11-26 (owner decision): T24 rewrites the same files (`__root.tsx`, the Lovable error reporting, `frontend/AGENTS.md`) and covers these criteria. #13 is closed when T24 passes QA.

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

**Priority:** P1. **Depends on:** T13 (done), T23 (the Makefile, done). Re-groomed 2026-11-13 against the current repo.

## Goal

Someone who has never seen the project, such as a recruiter or a hiring manager, can understand what VocabKasten is, how it was built and how far it has got, and can install, run and test it from the README alone. The README is the front page of the repository and should present the project well, without claiming anything that does not exist.

## Acceptance criteria

Every command, URL, path and variable in the README is checked against the repo by running or opening it. No criterion is met "by reading it once".

### Product and scope

- [ ] A root `README.md` opens with a one-sentence description and a short product section: what VocabKasten does (capture German words, complete them later with a meaning and details, review flashcards with Again/Remembered, rule-based spaced repetition, a weekly dashboard) and who it is for (spec §1, §2). It states the MVP scope in a few bullets and what is excluded (spec §4)
- [ ] A screenshot or GIF of the app is shown, or a placeholder is marked as follows: exactly one line `<!-- TODO(owner): screenshot or GIF of the review flow -->` directly under the product section, and no broken image link. Subagents have no browser, so the owner supplies the image (open question 1). A broken `![...](...)` pointing at a missing file fails this criterion

### Tech stack and architecture

- [ ] A tech stack list matches `package.json` and `pyproject.toml` (checked by reading both): React, TypeScript, TanStack Start/Router/Query, Vite, Tailwind, Vitest on the frontend; FastAPI, Pydantic, SQLAlchemy, SQLite, pytest, `uv` on the backend. No technology is listed that is not in those files
- [ ] A short architecture section (a few sentences or a small diagram in text) says: the browser calls `/api`, the Vite dev server proxies it to the backend on port 8000, all frontend data access goes through the `VocabService` layer (`frontend/src/services`), and scheduling rules live in the backend (`backend/app/services/scheduling.py`). Each path named in it exists

### Quick start (fresh clone)

- [ ] Prerequisites are listed: GNU make, `uv` (with a link or pointer to `backend/README.md` Setup), Node.js with npm. Python is not listed as a prerequisite unless `uv` cannot fetch it (it downloads the version in `backend/.python-version`; the README says so or says nothing)
- [ ] The README documents the Makefile commands `make help`, `make install`, `make run`, `make run-backend`, `make run-frontend`, `make test`, `make lint` and `make build`, each with a one-line description that matches `make help`. Each one is run exactly as written, from the root of a fresh `git clone` in an empty folder (after `make install` for the others), and works: `make install` exits 0; `make run` makes http://localhost:8080 load and `curl -s localhost:8080/api/dashboard` return JSON, and Ctrl-C stops both servers; `make run-backend` serves http://localhost:8000/docs; `make run-frontend` answers on port 8080; `make test`, `make lint` and `make build` exit 0. The README says which ports are fixed (8000 and 8080, decided in T23)
- [ ] It tells the reader to open http://localhost:8080 and says the database starts empty (no seed data, decision D4), and where the file is (`backend/data/vocabkasten.db`)
- [ ] The README does not tell the reader to run `npm i`, `npm run dev` or `bun` for the normal path; `npm` is named as the only frontend package manager

### Environment variables

- [ ] Every environment variable the code reads is listed with its default and meaning, and nothing else. Checked with `grep -rn "environ\|import.meta.env" backend/app frontend/src`: backend `VOCABKASTEN_DATABASE_URL` (default `sqlite:///data/vocabkasten.db`, relative to `backend/`) and `VOCABKASTEN_CORS_ORIGINS` (default `http://localhost:8080`), both as in `backend/app/config.py`; frontend `VITE_API_BASE_URL` (default: the relative `/api` through the dev proxy; override example `http://localhost:8000/api`, as in `frontend/src/services/http.ts`). The removed `VOCABKASTEN_DATABASE_PATH` is mentioned at most as "removed, rejected at startup". If a new variable has been added by the time the work starts, it is added too. The README may link to `backend/README.md` Configuration for the long description, but the table of names and defaults is in the README itself
- [ ] The dev proxy is documented: in dev the browser calls `/api` on port 8080 and Vite forwards it to `http://localhost:8000` (set in `frontend/vite.config.ts`). This closes the item moved to T16 from #12
- [ ] One documented override is run and works: for example `VOCABKASTEN_DATABASE_URL=sqlite:////tmp/x.db make run-backend` creates that file after the first request

### Data and API

- [ ] The delete cascade is stated in plain words in the README: deleting a vocabulary entry also deletes all of its review history (spec §6.3), the app asks for confirmation first, and the history is not kept afterwards. The README names the test that covers it (`test_deleting_an_entry_deletes_its_review_events` in `backend/tests/test_entries.py`, which exists)
- [ ] An API section links to `openapi.yaml` (as the contract), says where the interactive docs are while the backend runs (http://localhost:8000/docs) and lists the resources in a short table (entries, reviews and the review queue, review events, dashboard) with routes that exist in `openapi.yaml`. It says the contract is checked against the generated FastAPI schema by a test
- [ ] Links to `_docs/spec.md` and `openapi.yaml` work (relative links that resolve on GitHub, and the files exist)

### Testing

- [ ] A testing section gives the commands for every suite that exists and each works as written: `make test` (both), `cd backend && uv run pytest`, `cd frontend && npm test`, and `make lint` (ESLint and `tsc --noEmit`). It describes the approach in a few sentences and names what is tested: backend unit tests for the scheduling rules with a fixed clock, API integration tests against a temporary SQLite file per test, the contract test (`backend/tests/test_contract.py`, `openapi.yaml` against the generated schema), the delete cascade, and frontend Vitest tests of the HTTP client and the components. It links to `_docs/testing-standards.md`. It does not state test counts or coverage percentages
- [ ] It says there are no end-to-end browser tests and no CI yet (see Status)

### How it is built

- [ ] A "How this project is built" section explains, accurately and in a short passage: the specification came first (`_docs/spec.md`), work was split into a prioritized backlog of GitHub issues (`_docs/tasks.md`), each issue is groomed with acceptance criteria before any code is written, one issue at a time on its own branch and pull request, using three roles run as AI agents (PM, Engineer, QA) whose instructions are in `_docs/team/` and whose process is in `_docs/process.md`. QA only gives PASS or FAIL against the acceptance criteria. The owner reviews and merges every pull request. Links to `_docs/process.md`, `_docs/team/pm.md`, `_docs/team/software-engineer.md` and `_docs/team/qa-engineer.md` all resolve. It says plainly that Claude Code was used for the agents (no vague "AI-powered" wording), and it does not claim the workflow was used for work that was done another way: the first version of the frontend was generated with Lovable (see the Lovable criterion below)
- [ ] The Lovable history is stated once, factually and briefly: the first frontend prototype was generated with Lovable, and development moved to Claude Code (owner decision, 2026-11-07), so Lovable is no longer used. If the owner would rather not mention it, that is open question 3, and then the README is silent on it

### Known limits, status and roadmap

- [ ] A "Known limits" section lists, each as a plain statement: no authentication or user accounts (one learner, anyone who can reach the API can read and change all data); SQLite only, one file, no migrations (tables are created at startup and a schema change means deleting the file, decision D2); no deployment (it runs on a laptop with the two dev servers, no Docker, no hosting); the dashboard week is the calendar week Monday to Sunday in the browser's time zone; no import of existing words. Each statement is true of the repo at the time
- [ ] A "Status and roadmap" section is honest and dated: it says the MVP is implemented end to end (frontend on the real backend, all endpoints in `openapi.yaml` exist) and says which MVP items from spec §4 are not done: automated end-to-end tests (T14) and GitHub Actions CI (T04), both deferred. It lists a few next steps taken from the follow-ups in `_docs/tasks.md` (for example importing words, migrations, a personal production setup) and links to `_docs/tasks.md` rather than copying the list. The word "production-ready" does not appear
- [ ] The README makes no claim about CI, Docker, cloud deployment, badges, authentication, AI-generated content, a live demo URL or a licence, none of which exist. No CI badge, no "Deployed at" link. (If a licence is wanted, that is open question 4, not part of this task)
- [ ] A `grep -in "lovable" README.md` finds only the single factual line allowed above

### Other docs in scope

- [ ] `frontend/README.md` no longer describes Lovable as the way to develop the project: the "Build with Lovable" section, the Lovable project link and the `npm i` / `npm run dev` clone instructions are gone. It becomes a short frontend README (what it is, the commands `npm ci`, `npm run dev`, `npm test`, `npm run lint`, `npm run build`, the structure of `src/` and the `VITE_API_BASE_URL` variable) that points to the root README for the full set-up. It no longer says "create a vocabulary saving and review application" or that the app runs on a mock. `grep -in lovable frontend/README.md` finds nothing
- [ ] `backend/README.md` is checked for stale facts only (commands, variables, paths, the test file list, the test commands). The PM's check on 2026-11-13: it has no Lovable text, and its variables, commands and file list matched the code. Anything found stale is fixed; if nothing is stale, the file is not changed
- [ ] `frontend/AGENTS.md` is not edited by this task. Its `LOVABLE:BEGIN/END` block is removed by #13 (T15), whose first criterion covers exactly that and keeps the architecture notes. The `@lovable.dev/vite-tanstack-config` build dependency stays (F1). If #13 is not merged when this task is checked, the README is unaffected, because it does not rely on `frontend/AGENTS.md`

### Final check

- [ ] Every relative link in `README.md` and `frontend/README.md` resolves to an existing file or anchor (checked by following each one, for example in the GitHub preview or with a link checker run once)
- [ ] The Engineer runs the quick-start in a fresh `git clone` into an empty folder and notes in the PR which commands were run and their results. QA repeats the Makefile commands and the environment-variable check independently

## Out of scope

- Deployment guides, excluded by spec §10; a personal production setup is F11
- Documenting CI and Playwright, added with T04 and T14; the README says only that they do not exist yet
- Removing `frontend/AGENTS.md` Lovable text and the `reportLovableError`/meta leftovers: #13 (T15)
- Adding a licence or a live demo
- Producing the screenshot or GIF: owner task (open question 1)
- Changing the Makefile, application code, tests or `openapi.yaml`. If the README work finds a command that does not work, report it on the issue as a follow-up instead of changing code in this task

## Constraints

- Stay inside `README.md` and `frontend/README.md`, and `backend/README.md` only to correct stale facts. `_docs/tasks.md` is updated by the PM, not by the Engineer
- Write in plain English, short sentences, no marketing words, no emoji. Facts over adjectives: say what exists
- Take command names and defaults from the Makefile and the code, not from memory; do not copy numbers (tests, endpoints) that will go stale
- Run every documented command before finishing
- Expected effort: 45 to 60 minutes, including the fresh-clone run

## Open questions for the owner

1. Screenshot or GIF: please provide one (the review flow is the most telling) as `docs/images/...` or similar, or say it may be skipped. Until then the README carries the `TODO(owner)` comment from the criteria. Adding the file touches a folder outside the allowed files, so this is done by the owner or approved in the issue.
2. Name and tagline: the repo and spec say VocabKasten, `frontend/README.md` says "Vocab Voyage". This task assumes VocabKasten everywhere. Is that right, and should the README carry a one-line tagline you choose?
3. Should the README mention that the first frontend prototype came from Lovable? This task assumes one factual line, because it is true and explains the history. Say if you would rather leave it out.
4. Add a licence, and if so which? This task assumes none and does not mention one.
5. Should the README name the AI tooling explicitly (Claude Code, agent roles PM/Engineer/QA)? This task assumes yes, because the workflow is part of what the portfolio shows.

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

### T20: Search finds umlauts and ß from ae, oe, ue and ss ([#23](https://github.com/tingxuanwu/vocab-kasten/issues/23))

**Priority:** P2. **Depends on:** T07.

Learners without a German keyboard usually type `ae`, `oe`, `ue` and `ss` instead of `ä`, `ö`, `ü` and `ß`. Today (#5) search compares with `str.lower()` only, so `Aepfel` doesn't find `Äpfel` and `strasse` doesn't find `Straße`. This task changes matching only. #5's criterion "`strasse` doesn't find `die Straße` and `ß` doesn't find `Wasser`" is intentionally superseded by this issue (user decision, 2026-11-08).

## Goal

`GET /api/entries?search=…` treats `ä`/`ae`, `ö`/`oe`, `ü`/`ue` and `ß`/`ss` as equal, in any case and in both directions, by folding the search value and the stored `term` and `meaning` the same way before the substring test. Stored text is never changed, and every other search rule from #5 stays as it is.

## Acceptance criteria

The rule

- [ ] Search folds the search value and each entry's `term` and `meaning` with the same function, in this order: `str.strip()` (search value only, as in #5), then `str.lower()`, then replace `ä` with `ae`, `ö` with `oe`, `ü` with `ue` and `ß` with `ss`. An entry matches if the folded value is a substring of the folded `term` or of the folded `meaning`
- [ ] The folding is one small function (for example `fold_for_search(text: str) -> str` in the entries router or a `app/services/` module) with unit tests of its own: `fold_for_search("Äpfel") == "aepfel"`, `fold_for_search("STRAẞE") == "strasse"`, `fold_for_search("Müll") == "muell"`, `fold_for_search("Öl") == "oel"`, `fold_for_search("der Weg") == "der weg"`

ASCII replacements find umlauts and ß

- [ ] `Aepfel`, `aepfel` and `AEPFEL` each find `Äpfel`
- [ ] `strasse`, `STRASSE` and `Strasse` each find `die Straße`
- [ ] `Muell` finds `der Müll`, and `oel` finds `das Öl`
- [ ] Partial values work across the replacement: `aepf` finds `Äpfel`, `stras` and `strass` find `die Straße`, and `mue` finds `der Müll`

Umlauts and ß find ASCII spellings (the other direction)

- [ ] `Äpfel` and `äpfel` find an entry the learner saved as `Aepfel`
- [ ] `Straße` and `ß` find an entry saved as `Strasse`
- [ ] `Müll` finds an entry saved as `Muell`

Mixed spellings and case

- [ ] `Straße`, `STRAßE`, `STRAẞE` (capital sharp s, U+1E9E), `strasse` and `straße` each find `die Straße`, and each returns the same results
- [ ] A value that mixes both spellings, such as `Straße der Aepfel`, finds an entry with term `Strasse der Äpfel`
- [ ] `ÄPFEL` and `äpfel` still find `Äpfel`, and `SEHN` still finds `die Sehnsucht` (the #5 case rules still hold)

Broader matches that come with the rule (accepted, not bugs)

- [ ] With entries `die Maße` and `die Masse`, `masse` finds both, and `Maße` finds both too
- [ ] `ß` finds `das Wasser`, because `ß` folds to `ss`
- [ ] `ue` finds the naturally spelled `das Feuer`, `neue` and `die Quelle`, and `ü` finds them too, because they contain `ue`
- [ ] `ä` finds `Michael` and `ö` finds `der Poet`, because they contain `ae` and `oe`
- [ ] A single letter also matches its umlaut: `a` finds `Äpfel` and `u` finds `der Müll`
- [ ] These cases are tested as accepted behaviour, with test names that say so (for example `test_search_umlaut_folding_also_matches_natural_ue`), so a later change to the rule has to change a test on purpose

Meaning field

- [ ] The same folding applies to `meaning`, although meanings are in English (spec §2): an entry with meaning `blue` is found by `ü`, and an entry with meaning `Zürich` is found by `zuerich`

Stored text is unchanged

- [ ] An entry created as `Äpfel` with meaning `apples` is returned by a folded search with `term` exactly `Äpfel`. An entry created as `Aepfel` is returned with `term` exactly `Aepfel`. The search response items equal the `GET /api/entries/{id}` body for the same entry
- [ ] No new column or table: `app/models/` is unchanged, and nothing folded is written to the database

The #5 rules still hold

- [ ] Leading and trailing whitespace is ignored and inner spaces count: `%20Aepfel%20` finds `Äpfel`, and `strasse` doesn't find an entry `Stra sse`
- [ ] `?search=`, `?search=%20%20` and a tab-only value still return every entry
- [ ] `%` and `_` still match literally (`?search=%25` returns only `100%`, `?search=_` returns only `a_b`), and a backslash or single quote doesn't cause an error
- [ ] Incomplete entries are found by their folded term: an entry `die Straße` with no meaning is found by `strasse`. An entry whose meaning is null doesn't cause an error
- [ ] `explanation`, `example_sentence` and `example_translation` still aren't searched: `strasse` doesn't find an entry whose only `Straße` is in its example sentence
- [ ] Results are still newest first by `created_at`, then `id`. With `Äpfel` created before `Aepfel`, `aepfel` returns `Aepfel` first and `Äpfel` second
- [ ] A value that matches nothing after folding, such as `xyz`, returns 200 and `[]`

Supersession, tests and docs

- [ ] The #5 tests that assert `strasse` doesn't find `die Straße` and `ß` doesn't find `Wasser` are replaced by the tests above (not left failing or skipped). The `test_entries.py` search tests that don't involve these four letters are unchanged and pass
- [ ] The `openapi.yaml` description of the `search` parameter says that `ä`/`ae`, `ö`/`oe`, `ü`/`ue` and `ß`/`ss` are treated as equal in both directions, with `Aepfel` finds `Äpfel` and `strasse` finds `Straße` as examples. Only that description text changes
- [ ] The search line in `backend/README.md` no longer says `ß` isn't treated as `ss`, and describes the folding instead
- [ ] `uv run pytest` passes from `backend/`, including all existing tests
- [ ] The issue comment includes the `_docs/testing-standards.md` §13 checklist and the §8.2 Unicode and search wildcard edge cases marked as tested

## Out of scope

- The frontend mock search in `frontend/src/services/mock.ts`. It keeps its current behaviour and is replaced by the backend in #10, which then gets this matching for free
- Keeping search results stable while typing, moved to #15
- Treating composed and decomposed Unicode as equal (`A` + U+0308 and `Ä`). Not planned (user decision, 2026-11-08). So a term saved with a decomposed `ä` isn't found by `aepfel`; that's accepted
- Folding other accents, for example `cafe` finding `Café` or `e` finding `é`. Not requested; only the four German replacements are in this decision. No follow-up filed
- Ranking exact spellings above folded matches. Results keep the #5 newest-first order
- Searching in SQL or adding a folded search column (decision D2, #19)
- Changing what is saved: the term and meaning are never rewritten to either spelling (spec §6.1)

## Constraints

- Stay inside `backend/`: the search code in `app/api/entries.py` (or a small helper module in `app/services/` that it calls), tests in `tests/test_entries.py` (and a unit test file for the folding function if it lives in `app/services/`), `README.md`, plus the `search` parameter description in `openapi.yaml`. Don't change `app/models/`, `app/schemas/`, `app/clock.py` or the scheduling service
- Keep filtering in Python, so it works the same on SQLite and PostgreSQL (#19). Don't use SQL `LOWER()`, `LIKE`, `ILIKE`, collations or database extensions
- Use `str.lower()` followed by the four replacements. Don't use `str.casefold()`, `unicodedata` normalization or a transliteration library, which change more than the four letters this issue covers
- Apply the same fold to the search value, `term` and `meaning`, so both directions work with one rule
- Don't change the response, the status codes or the order of results
- Tests follow `_docs/testing-standards.md`: real temporary SQLite database through the `client`, `clock` and `make_entry` fixtures, assert status code and body, behaviour-describing names, German test data
- Don't add dependencies

### T21: Review empty state explains that new words are due the next day (no issue yet)

**Priority:** P2. **Depends on:** T13 (done). Owner decision 2026-11-11 (option A, wording only), after manual testing.

## Goal

When the learner opens Review with nothing due, the page says why (new words are scheduled for the next day) and points to "Review again" for practising now. No scheduling, spec or backend change.

## Acceptance criteria

Observed: after adding a word with a meaning, Review says "Nothing to review right now" and the word only appears after pressing "Review again". That is correct per spec §5.2 and §6.1: the first review is due one day after the meaning is saved (the backend sets `next_review_at = created_at + 24h`). "Review again" is the practice round (F6) listing all complete entries.

- [ ] With nothing due (the `done === 0` case), the heading still reads "Nothing to review right now"
- [ ] Below it, the text says that new words are scheduled for the next day and that the learner can practise them now with "Review again". Suggested copy: "New words are scheduled for the next day. You can practise them now with Review again." The engineer may adjust the phrasing, but both ideas must be there and the button label stays exactly "Review again"
- [ ] The old text "Words with a meaning will show up here when they're due." is gone
- [ ] After finishing a session (the `done > 0` "Nice work!" screen), the "You reviewed N words." line stays and a second sentence says the same thing (new words are scheduled for the next day; "Review again" practises now), so the finished screen does not leave the learner guessing
- [ ] Singular and plural of "You reviewed 1 word." / "N words." are unchanged
- [ ] The buttons "Go to vocabulary" and "Review again" behave as before: "Review again" still loads the practice round of all complete entries, and shows "Loading…" while pending
- [ ] With no entries at all, the same empty text is shown and nothing breaks (no error, "Review again" still works and leads back to the same screen)
- [ ] Tests: a component test in `src/test/review-queue.test.tsx` (or `vocabulary-flows.test.tsx`) pins the new text in the empty case and in the finished case, so a later change to the wording must change a test on purpose. The owner asked for this test case so the behaviour can be re-checked later
- [ ] The existing tests that find "Nothing to review right now" (`review-queue.test.tsx` lines 61, 71, 108) and "Nice work!" still pass unchanged; `npx vitest run` and `npx tsc --noEmit` pass

## Out of scope

- Changing when a word is first due, or any scheduling, spec §5.2/§6.1 or backend change. The next-day rule stays
- Showing review progress when returning to Review: F5
- Resuming or changing the "Review again" practice round: F6
- The 20-card session limit and its end card: F8
- Showing when the next word is due. Not requested; no follow-up filed

## Constraints

- Stay inside `frontend/src/routes/review.tsx` and the frontend tests in `frontend/src/test/`
- Text only: no new components, queries, props or service calls
- Keep the existing look (same classes, same layout); no emojis
- Tests follow `_docs/testing-standards.md`; assert what the learner sees

### T22: Dashboard wording: words reviewed vs. reviews per day (no issue yet)

**Priority:** P2. **Depends on:** T13 (done). Owner decision 2026-11-11 (option A, text only), after manual testing.

## Goal

The dashboard says clearly that the tile counts words and the bar chart counts reviews, so bars adding up to more than the number of words no longer looks like a bug. No backend or `openapi.yaml` change.

## Acceptance criteria

Observed: the tile "Reviewed this week" is the number of distinct words (`DashboardStats.reviewed_this_week` in `openapi.yaml`; spec §6.7 "Words reviewed this week"). The bar chart counts review events per day and repeats each count (`DailyActivity.count`). Both match the contract, but the screen does not say so.

- [ ] The tile label reads "Words reviewed this week" (was "Reviewed this week"); its value is unchanged
- [ ] The chart is labelled as reviews. The visible heading of the chart card changes from "This week" to "Reviews per day", and the accessible name of the chart (`role="img"`) changes from "Review activity this week" to "Review activity this week (every review counts)"
- [ ] The tile and the chart can be told apart on screen: one says words, the other says reviews
- [ ] A word reviewed three times in one week counts once in the tile and three times in the chart, and the labels do not contradict that (checked with the stats of such a case)
- [ ] The text still follows spec §6.7: no study-days metric, no due-today count, no recall percentage or accuracy, no new-words-this-week metric, and no extra explanatory paragraph that introduces one
- [ ] The other tile ("Words & phrases collected"), the greeting, the buttons, the bar counts, the faded upcoming days and the empty state are unchanged
- [ ] Tests that must be updated for the new labels: `src/test/dashboard.test.tsx` line 57 (`findByRole("img", { name: "Review activity this week" })`; the name is a string match, so it must become the new full name) and line 98 (`getByText("Reviewed this week")` must become "Words reviewed this week"). The other grep hits for "Review activity" / "Reviewed this week" are only in `routes/index.tsx`
- [ ] Tests: a dashboard test pins all three new labels (tile, heading, chart name) and the words-versus-reviews case above, so a later change to the wording must change a test on purpose. The owner asked for this test case so the behaviour can be re-checked later
- [ ] `npx vitest run` and `npx tsc --noEmit` pass

## Out of scope

- Any change to what is counted, to `GET /api/dashboard`, `openapi.yaml` or the spec. Spec §6.7 already says "Words reviewed this week" for the tile and "review activity" for the chart
- Showing the number of reviews as a second tile or a total on the chart. Not requested; it would add a metric §6.7 does not list. No follow-up filed
- Making the chart count distinct words per day (a contract change). Not requested

## Constraints

- Stay inside `frontend/src/routes/index.tsx` and `frontend/src/test/dashboard.test.tsx`
- Text and `aria-label` only: no new components, no change to the `Stat` component or the chart's layout
- Use plain wording suitable for a learner; no emojis
- Tests follow `_docs/testing-standards.md`

### T23: Makefile: one command each to run, test and lint ([#36](https://github.com/tingxuanwu/vocab-kasten/issues/36))

**Priority:** P2. **Depends on:** T01 (npm, lint passing), T03 (backend with `uv`), T12 (the Vite proxy of `/api` to port 8000). All done. Added 2026-11-13 at the owner's request, so the owner can run the project without remembering which folder and tool each part uses.

## Goal

A `Makefile` at the repository root gives one command each to install, run, test, lint and build the project, from the repo root, in a fresh clone after `make install`. `make test` and `make lint` fail (non-zero exit) if any part fails, so CI (T04) can call them later.

## Targets

| Target | What it runs |
| --- | --- |
| `make help` (the default, plain `make` runs it) | Prints every target with a one-line description |
| `make install` | `cd backend && uv sync`, then `cd frontend && npm ci` |
| `make run-backend` | `cd backend && uv run uvicorn app.main:app --port 8000` |
| `make run-frontend` | `cd frontend && npm run dev` (port 8080, proxies `/api` to localhost:8000) |
| `make run` | Backend and frontend dev servers together; Ctrl-C stops both |
| `make test` | `cd backend && uv run pytest`, then `cd frontend && npm test` |
| `make lint` | `cd frontend && npm run lint`, then `cd frontend && npx tsc --noEmit` |
| `make build` | `cd frontend && npm run build` |

## Acceptance criteria

- [ ] `/Makefile` exists at the repo root and `make` with no target prints the help text: all eight targets above, each with a one-line description, exit code 0. `make help` prints the same
- [ ] Every target above is declared in `.PHONY`
- [ ] After `git clone` into an empty folder and `make install`, no other manual step is needed for the targets below (checked in a fresh clone, not only in the working copy)
- [ ] `make install` creates `backend/.venv` and `frontend/node_modules` and exits 0. Running it a second time also exits 0
- [ ] `make run-backend` starts the API: `curl -s localhost:8000/openapi.json` returns JSON while it runs
- [ ] `make run-frontend` starts the dev server: `curl -sI localhost:8080` returns 200 while it runs
- [ ] `make run` starts both: with it running, `curl -s localhost:8080/api/dashboard` returns JSON through the proxy (the backend answers), and the page at http://localhost:8080 loads its data
- [ ] Ctrl-C (SIGINT) in the terminal running `make run` stops both servers: afterwards `curl localhost:8000` and `curl localhost:8080` both fail to connect, and `pgrep -af "uvicorn|vite"` lists no process left from this run. Checked by hand once and noted in the issue comment
- [ ] If one server in `make run` exits on its own (for example port 8000 is already taken), the other is stopped too and `make run` exits non-zero. No process is left running
- [ ] `make test` runs the backend tests and then the frontend tests, and exits 0 on the current repo. The output shows both the pytest summary and the vitest summary
- [ ] `make test` exits non-zero when only the backend part fails, and when only the frontend part fails. Checked by hand by making one test fail temporarily, then reverting (`git status` clean). A failing backend part does not hide the frontend result: both parts run, and the exit code reports any failure
- [ ] `make lint` runs the frontend lint and the type check, and exits 0 on the current repo (the 7 existing `react-refresh` warnings are allowed, they do not fail the command)
- [ ] `make lint` exits non-zero when only lint fails, and when only the type check fails (checked by hand with a temporary change, then reverted). Both parts run even if the first fails
- [ ] `make build` exits 0 and produces the frontend build output. No build output is added to git (`git status` shows nothing new that is not ignored; if the output folder is not in `.gitignore`, add it)
- [ ] A missing tool gives a readable message, not a stack of errors: with `uv` or `npm` not on the `PATH`, `make install` prints which tool is missing and a pointer to `backend/README.md` (for `uv`) or to install Node, and exits non-zero
- [ ] Targets work from the repo root and also with `make -C /path/to/repo <target>` from another folder (recipes do not depend on the current folder)
- [ ] The comment at the top of the Makefile says it needs GNU make, and each target has a `##` description used by `help`
- [ ] `_docs/tasks.md` §1 "Current state" mentions the Makefile and the commands (one line), and `backend/README.md` gets one line under "Run" and under its tests section pointing to `make run-backend` and `make test`

## Out of scope

- Docker and Docker Compose: F11 covers the personal production setup
- CI: T04 is deferred. This task only makes `make test` and `make lint` suitable for CI to call later
- The root README and run instructions in it: T16 (#14). T16 may link to the Makefile afterwards; this task does not touch `README.md` or `frontend/README.md`
- Postgres or any database other than SQLite
- A backend linter or formatter (none is installed; adding one is a new dependency). A backend lint step is an owner question below
- Windows without WSL, BSD make or other `make` flavours
- Production serving (`npm run preview`, running without reload, process managers)
- Playwright end-to-end tests (T14), `npm run format`, `npm run test:watch`

## Constraints

- Files: `/Makefile` (new), the two doc lines in the last criterion, and `.gitignore` only if the build output folder is missing from it. No change to `backend/`, `frontend/src/`, `package.json` or `pyproject.toml`
- No new dependency: GNU make, `uv`, `npm` and a POSIX shell only. Do not add `concurrently`, `npm-run-all`, `honcho` or similar
- Do not add a root `package.json`. The frontend stays in `frontend/` and the backend in `backend/`
- Use `.PHONY` for every target, `cd <dir> && ...` or `$(MAKE) -C <dir>` style recipes that do not rely on the caller's folder, and `$(MAKE)` for any recursive call
- `make run` has to clean up its children without `make -j` or extra tools: start both servers as background jobs of one shell recipe, `trap` INT, TERM and EXIT to kill them, and `wait`. The Engineer checks that `uv run` and `npm run dev` pass the signal on to the real server process (uvicorn and vite), since a signal to the wrapper alone can leave the child alive. If not, run the servers through `exec` or kill the whole process group
- `make test` and `make lint` run every part and then fail if any part failed (for example collect the status of each part in a shell variable, or use `-` plus a final check). Stopping at the first failure does not meet the acceptance criteria
- Expected effort: 30 to 45 minutes, including the by-hand checks. The recipe for `run` is the only fiddly part
- Follow `_docs/testing-standards.md` where it applies. A Makefile has no automated test here; the checks above are done by hand and noted on the issue

## Decided questions

Decided by the owner on 2026-11-13. The task's assumptions stand:

1. `make lint` covers the frontend only (lint and type check). No Python linter.
2. Fixed ports 8000 and 8080, no `BACKEND_PORT` override.
3. `make test` runs the backend and frontend tests one after the other.
4. `make build` only builds, without running lint or tests first.
5. `make install` uses `npm ci`.

### T24: Static frontend build that the backend can serve ([#46](https://github.com/tingxuanwu/vocab-kasten/issues/46))

**Priority:** P1. **Depends on:** T13 (#10), T14 (#43), both done. Groomed 2026-11-26. Does F1 (replace the Lovable Vite config) and absorbs T15 (#13), which is closed when this task passes QA (owner decision 2026-11-26). It is the first step of the owner's Docker plan (2026-11-26): a two-stage Dockerfile in which FastAPI serves these files (the next issue, not filed yet), then Postgres, docker-compose, integration and E2E tests against the container, deploy and CD.

## Goal

`npm run build` writes a plain static site to `frontend/dist/` (`index.html`, hashed assets, `favicon.ico`, `robots.txt`), which works from any static file server that falls back to `index.html`. Nothing renders on a server and nothing from Lovable or Cloudflare is left in the build. Development, unit tests, lint, the type check, the E2E suite and CI keep working.

## Approach (recommended, question 1)

Drop TanStack Start and build a client-only app with plain Vite and TanStack Router. Option B, keeping Start in SPA mode, is the fallback. All three options were tried in a scratch copy on 2026-11-26 (no repository files changed):

| Option | What `npm run build` writes | Result |
| --- | --- | --- |
| A. Today: Lovable config, SSR, nitro | `.output/public/` (assets, `favicon.ico`, `robots.txt`, `_headers`) and a Cloudflare Worker in `.output/server/`, also `.wrangler/` | **No `index.html`.** Needs a server-side JavaScript runtime |
| B. Lovable config with `nitro: false` and `tanstackStart.spa: { enabled: true, prerender: { outputPath: "/index.html" } }` | `dist/client/index.html` plus assets, and an unused `dist/server/` | Works with a static server, and all 5 E2E tests pass against it. **But the shell is prerendered at `/`:** it contains the Dashboard's `<title>` and header. On a direct load of `/vocabulary` or `/review`, the Primary navigation keeps marking **Dashboard** as the current page (`aria-current="page"` and its highlighted style) after load and reload, because hydration doesn't fix attributes. React logs hydration error #418 on `/` and unknown URLs. The E2E suite doesn't notice either problem. Keeps the Lovable package, Start, `server.ts` and `start.ts`, which would then do nothing |
| **C. Plain Vite + TanStack Router** (`@tanstack/router-plugin/vite`, `@vitejs/plugin-react`, `@tailwindcss/vite`, all already installed), a root `index.html` and `src/main.tsx` | `dist/index.html` (0.6 kB, an empty mount point), `dist/assets/`, `favicon.ico`, `robots.txt`; 508 kB in total. The build takes about 2.4 s, against about 18 s today | `tsc` clean, `vitest` 150 of 150, lint clean apart from 2 Prettier fixes in the new config. All 5 E2E tests pass against both the dev server (`/api` proxy) and the static build. Deep links and reload show the right page, title and current navigation link. No hydration errors. Unknown URLs show the app's 404 page. When a route's code throws, "This page didn't load" appears |

Why C:

- The app uses nothing from Start. Every route already has `ssr: false` (the HTTP client calls a relative `/api` that only works in the browser), there are no server functions, `start.ts` only adds middleware for server requests and functions, and `server.ts` only wraps SSR errors
- No hydration at all, so the class of bug found in B can't happen
- Fewer moving parts for the Docker image: one folder (`dist/`), copied as is, and no Node runtime in the final image
- Three dependencies go (`@lovable.dev/vite-tanstack-config`, `@tanstack/react-start`, `nitro`) and five files go (`server.ts`, `start.ts`, `lib/error-capture.ts`, `lib/error-page.ts`, `lib/lovable-error-reporting.ts`). That is F1, plus most of T15's code criteria

What the prototype changed (a guide, not a mandate): `vite.config.ts` uses Vite's `defineConfig` with `tanstackRouter({ target: "react", autoCodeSplitting: true })` (first), `react()`, `tailwindcss()` and `tsConfigPaths()`, plus `server: { host: "::", port: 8080, strictPort: true, proxy: { "/api": { target: "http://localhost:8000" } } }` (the values the Lovable config forced). A new `frontend/index.html` has `<div id="root">` and loads `/src/main.tsx`. That file creates the router with the existing `getRouter()`, registers its type with `declare module "@tanstack/react-router"`, imports `./styles.css`, and renders `<RouterProvider>` with `createRoot`. `__root.tsx` loses `shellComponent`/`RootShell`, `<Scripts />`, the `styles.css?url` link and the Lovable reporting, and renders `<HeadContent />` inside `RootComponent`, so each route's `head()` still sets the title. `routeTree.gen.ts` regenerates without the `@tanstack/react-start` block.

## Checked against the code (2026-11-26)

- `frontend/vite.config.ts` wraps `@lovable.dev/vite-tanstack-config` 2.26.5. It adds devtools, `tanstackStart`, React, Tailwind, tsconfig paths, nitro with the `cloudflare-module` preset, and port 8080 with `strictPort` and `host: "::"`. The `/api` proxy is the project's own setting
- `make build` and CI's "Build" step both run `npm run build`; `make run` and the E2E config run `npm run dev`. With option C none of these commands change. `frontend/.gitignore` already ignores `dist`
- `vitest.config.ts` is separate from `vite.config.ts` (its own React plugin and `@` alias), so the Vitest setup doesn't depend on the build config. `src/test/app-routing.test.tsx` and `src/router.test.ts` use `routeTree` and `getRouter()`, both kept
- The E2E suite (`e2e/`) opens `/`, `/vocabulary`, `/vocabulary/<id>` and `/review` directly and reloads `/review`. It runs against `npm run dev` on port 8080 and relies on `strictPort`
- Nothing tests the error page or the 404 page today, in Vitest or E2E
- `vite preview` (`npm run preview`, port 4173) serves `dist/` with an `index.html` fallback and reuses `server.proxy`, so `/api` is forwarded there too. It also answers a missing asset such as `/assets/missing.js` with `index.html` and status 200. That is fine for checking, but the FastAPI server in the next issue must return 404 for it
- Docs that name TanStack Start or SSR: the root `README.md` (Tech stack line), `frontend/README.md`, `frontend/src/routes/README.md`, `frontend/AGENTS.md` (the `ssr: false` note), comments in `src/router.tsx` ("One client per request … SSR") and the `server-only` rule in `eslint.config.js`

## Acceptance criteria

Build output

- [ ] After `rm -rf dist .output .wrangler` in `frontend/`, `npm run build` (and `make build`) exits 0 and writes `frontend/dist/` with `index.html`, `assets/` (JS and CSS with hashed names), `favicon.ico` and `robots.txt`
- [ ] The build creates no `.output/`, `.wrangler/`, `wrangler.json`, `_headers`, `dist/server/` or any other server bundle
- [ ] `dist/index.html` contains no page content: its `<title>` is the app's general title ("VocabKasten — German vocabulary notebook"), not a page title such as "Dashboard — VocabKasten"
- [ ] Every script and stylesheet in `dist/index.html` uses a root-absolute path (`/assets/…`) to a file that exists in `dist/assets/`, so pages at deeper URLs such as `/vocabulary/3` load them
- [ ] `git status` is clean after the build

Served as static files (with `make run-backend` running, `npm run build`, then `npm run preview` and http://localhost:4173)

- [ ] `/` shows the Dashboard with the backend's numbers
- [ ] Opening `/vocabulary`, `/review` and `/vocabulary/<id of an existing entry>` directly in the address bar, and again after a browser refresh, shows that page with its title ("Vocabulary — VocabKasten", "Review — VocabKasten", "Edit entry — VocabKasten"). The Primary navigation marks that page's link as current (`aria-current="page"`), not Dashboard
- [ ] `/vocabulary/99999` shows "This entry doesn't exist."
- [ ] An unknown URL such as `/does-not-exist/deeper` shows the "404" / "Page not found" page, and its "Go home" link opens the Dashboard. (The HTTP status is 200, because every unknown path falls back to `index.html`. See question 4)
- [ ] `/favicon.ico` returns the icon (200, `image/x-icon`) and the tab shows it. `/robots.txt` returns the same content as `frontend/public/robots.txt`
- [ ] The browser console shows no errors and no hydration warnings (React error #418, "hydration") after a direct load of each of the four pages
- [ ] When a route throws, the "This page didn't load" page appears with "Try again" and "Go home", and the error is logged to the console. Manual check: in Playwright, fulfil `/assets/review-*.js` with `throw new Error("boom")`, then open `/review`

Development

- [ ] `make run` starts both servers. http://localhost:8080 shows the app with the backend's data, and the browser's network panel shows `/api/…` requests answered through port 8080 (the dev proxy, D5)
- [ ] The dev server stays on port 8080: if the port is busy, `npm run dev` fails instead of moving to another port. It still listens on all interfaces, so the Codespace's port forwarding works
- [ ] Editing visible text in a route file while `npm run dev` runs updates the page without a restart

Tests and CI

- [ ] `npm run lint` exits 0 (only the existing `react-refresh` warnings, no new ones), `npx tsc --noEmit` passes, and `npm test` passes with no tests removed or skipped (150 today)
- [ ] `make test-e2e` passes all existing tests, unchanged
- [ ] A new `e2e/tests/routing.spec.ts` opens `/review` and `/vocabulary/<seeded id>` directly and checks the page title and the current navigation link, reloads and checks again, and checks that an unknown URL shows "Page not found". It uses roles and text (`_docs/testing-standards.md` §10), not test IDs
- [ ] The error page has an automated check: a Vitest or Playwright test makes a route throw and expects "This page didn't load". It fails when `errorComponent` is removed from `__root.tsx`
- [ ] The pushed run is green: `backend`, `frontend` (including its Build step) and `e2e`, with the new tests in the e2e log

Removing Start and Lovable (F1, and T15 if question 2 is yes)

- [ ] `frontend/package.json` no longer lists `@lovable.dev/vite-tanstack-config`, `@tanstack/react-start` or `nitro`. `package-lock.json` is updated by npm, and `npm ci` succeeds in a clean checkout. The `overrides.rolldown` pin is removed if the build, dev server and tests pass without it, otherwise it stays with a comment in the PR saying why
- [ ] `src/server.ts`, `src/start.ts`, `src/lib/error-capture.ts`, `src/lib/error-page.ts` and `src/lib/lovable-error-reporting.ts` are deleted, and nothing imports them
- [ ] `src/routes/__root.tsx` has no `shellComponent`, `Scripts`, `reportLovableError` or `twitter:site` `@Lovable`. The route files no longer set `ssr: false`
- [ ] `src/routeTree.gen.ts` is regenerated and no longer declares `@tanstack/react-start`
- [ ] `frontend/.lovable/` is deleted (owner approved, 2026-11-26)
- [ ] `vite.config.ts` lists its plugins explicitly, keeps the `/api` proxy, and has no comments about Lovable, Workers or edge compression. `eslint.config.js` no longer refers to TanStack Start
- [ ] `frontend/AGENTS.md` has no Lovable block. Its architecture notes are kept, and the `ssr: false` note becomes: the app is a client-only SPA, `npm run build` writes static files to `frontend/dist/`, and in development Vite forwards `/api` to the backend
- [ ] The root `README.md` (Tech stack line), `frontend/README.md` and `frontend/src/routes/README.md` say TanStack Router rather than TanStack Start, and the README states where the build output goes
- [ ] Searching the repository for "lovable", case-insensitive and excluding `node_modules/`, `.git/` and `_docs/`, finds only the history sentence in the root `README.md`, which is kept on purpose
- [ ] `_docs/tasks.md` §1 "Current state" (Frontend, Tooling and Docs rows) describes the new build

## Out of scope

- The Docker image and FastAPI serving `frontend/dist/`, including the `index.html` fallback, real 404s for missing assets and unknown `/api/…` paths, and cache headers: the next issue, to be filed with the owner's approval
- Updating spec §4 and §10, and the README's "Not part of the MVP … Docker" sentence: also the next issue, because that task adds Docker. This task adds no Docker, so the spec stays true until then
- Postgres, docker-compose, deployment and a CD workflow: later issues in the owner's order, not filed
- Running the E2E suite against the built files in CI: part of the "integration and E2E tests" step against the container, after the Docker issue
- Server-side rendering or prerendering pages for search engines: a personal app with no public pages
- The 7 existing `react-refresh` lint warnings
- Follow-ups F14 and F15

## Constraints

- Files: `frontend/` (`vite.config.ts`, new `index.html`, new `src/main.tsx`, `src/routes/*.tsx`, `src/router.tsx` comments, `src/routeTree.gen.ts`, the deleted files above, `package.json`, `package-lock.json`, `eslint.config.js`, `tsconfig.json` only if needed, `AGENTS.md`, `README.md`, `src/routes/README.md`), `e2e/tests/` (the new spec), the root `README.md` and `_docs/tasks.md`. No backend changes. `Makefile`, `.github/workflows/ci.yml` and `e2e/playwright.config.ts` should not need changes; if one does, say why in the PR
- Use only packages that are already installed (`vite`, `@vitejs/plugin-react`, `@tailwindcss/vite`, `@tanstack/router-plugin`, `@tanstack/react-router`, `vite-tsconfig-paths`, or Vite's `resolve.tsconfigPaths`). No new dependencies and no static-server package
- Keep URLs, routes, page titles and the visual design as they are. Keep the `/api` dev proxy (D5) and port 8080 with `strictPort`
- Keep one `QueryClient` per router from `getRouter()`. `shouldRetryQuery` and its tests stay as they are
- Follow `_docs/testing-standards.md`. The by-hand checks under "Served as static files" are noted on the issue by QA
- Commit separately: (1) the build switch (config, `index.html`, `main.tsx`, root route, dependencies), (2) removing the Lovable files and updating the docs, (3) the new E2E and error-page tests
- Expected effort: 1.5 to 2.5 hours. The prototype took the build switch to green in under an hour; the docs and tests are the rest

## Decisions (owner, 2026-11-26)

1. Approach: plain Vite + TanStack Router (option C). TanStack Start is dropped
2. #13 (T15) is folded into this task and closed when this task passes QA
3. `frontend/.lovable/` is deleted in this task (owner approved, so its "ask before deleting" note is satisfied). Add a criterion check: the folder is gone
4. Unknown page URLs answering with the app's 404 page and HTTP status 200 is acceptable for now. Whether FastAPI returns a real 404 for non-route paths is decided when the Docker issue is groomed
5. Spec §4 and §10 are updated in the Docker issue

### T28: Integration tests against the docker-compose stack ([#55](https://github.com/tingxuanwu/vocab-kasten/issues/55))

**Priority:** P1. **Depends on:** #52 (T27, done). **Backlog ID:** T28. Groomed 2026-11-27.

Step 4a of the owner's Docker plan. The scenario list (1–9) was agreed with the owner on 2026-11-27. The owner reviews this grooming before implementation; see "Open questions for the owner" at the end.

## Goal

`make test-integration` builds the image, starts its own compose stack (the app on Postgres, from `docker-compose.yaml` plus a test override) under a separate project name with throwaway credentials and a throwaway volume, runs pytest + httpx tests for scenarios 1–9 against it, and always removes that stack with `down -v`. The owner's own stack, volume, `.env` and image are never touched. Scenario 9 (the app recovers after Postgres restarts) is shown failing first, then fixed with `pool_pre_ping`.

## Checked against the code (2026-11-27)

- `docker-compose.yaml`: `app` builds `.` and tags it `image: vocabkasten`, publishes `8000:8000`; `db` publishes no port; volume `pgdata`; credentials come from `.env` through `${POSTGRES_*:?}` interpolation; both services have health checks and `restart: unless-stopped`
- Compose reads `.env` from the project directory for interpolation, and variables exported in the shell override it. Override files **append** to `ports:` lists, so a test override needs `ports: !override` (Compose v2.24.4+; v5.6.1 in the Codespace) or the test stack would also try to bind 8000
- `Dockerfile`: runs as `useradd --uid 1000 app`; health check `GET /api/dashboard` every 30 s (every 1 s during the 30 s start period); default `VOCABKASTEN_DATABASE_URL=sqlite:////data/vocabkasten.db`
- `backend/app/database.py`: `make_engine` calls `create_engine(database_url)` with no `pool_pre_ping`. After a Postgres restart, the pooled connection is dead, so the first request should answer 500; SQLAlchemy then drops the pool and later requests work. The app's own health check also reads the database and can "use up" the dead connection first, which would hide the bug (see criteria)
- `backend/app/frontend.py`: `index.html` gets `Cache-Control: no-cache`, files under `assets/` get `public, max-age=31536000, immutable`; `/api/...` paths with no route are a JSON 404; a missing file (last path part has a dot) is a 404; other paths get `index.html`
- `backend/tests/conftest.py`: tests can run on Postgres when `VOCABKASTEN_TEST_DATABASE_URL` names a database ending in `_test`. The CI `backend` job has no Postgres
- `.gitignore` ignores `.env` and `.env.*`, so a committed test env file must not be named `.env.test` (for example `integration/compose-test.env` is fine)
- CI: jobs `backend`, `frontend`, `e2e` (report-only via `continue-on-error: true`, testing standards §12)

## Acceptance criteria

Test stack isolation

- [ ] A committed `docker-compose.test.yaml` at the repo root is used together with `docker-compose.yaml` (`docker compose -p <test project> -f docker-compose.yaml -f docker-compose.test.yaml ...`). Its header comment says what it is for and that it is test-only
- [ ] The test project name is one fixed constant (for example `vocabkasten-it`), different from the default project `vocab-kasten`. Every `docker compose` call in the tests, the Makefile and CI passes it with `-p`. The code refuses to run (clear message, non-zero exit) if the project name would be `vocab-kasten`
- [ ] The test stack's volume, containers and network are named after the test project (`docker volume ls` shows `<test project>_pgdata` while it runs); the owner's `vocab-kasten_pgdata` volume is never created, mounted or removed by the tests
- [ ] The test stack uses its own committed, test-only Postgres user, password and database, never values from `.env`: the run passes when `.env` is missing, when `.env` holds other values, and when `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` with other values are exported in the shell. Checked with `docker compose -p <test project> exec db psql -U <test user> -d <test db> -c 'select 1'`
- [ ] The test image gets its own tag (for example `vocabkasten-it`, via `image:` in the override), so a test run never retags the owner's `vocabkasten` image. `docker image inspect vocabkasten` shows the same image ID before and after a run (when it existed before)
- [ ] The test override does not publish a Postgres port
- [ ] The app's host port in the test stack is not 8000 and is bound to `127.0.0.1` only (`ports: !override`). With the owner's normal stack running (`make compose-up`, on 8000), `make test-integration` passes, and afterwards the normal stack is still running and its words are unchanged
- [ ] If the test port is already in use, the run fails before the tests start with a message that names the port and how to change it, not with a stack trace or a hang

Base URL and waiting

- [ ] The tests get the app's base URL in one place (a session fixture), built from the test port (or read with `docker compose -p <test project> port app 8000`). It is re-read after every container restart if the port can change. No test hard-codes `localhost:8000`
- [ ] Nothing waits with a fixed `sleep`. Every wait is a poll with a deadline (`up --wait --wait-timeout`, or polling `docker compose ps` / an HTTP request until it succeeds), and a timeout fails with a message saying what was being waited for, plus the last `docker compose logs` of the services involved

Lifecycle and cleanup

- [ ] Before starting, the run removes a leftover test stack from an earlier aborted run (`down -v` on the test project), so a stale volume or container never leaks state into a new run
- [ ] After the run, `down -v --remove-orphans` on the test project always runs: when all tests pass, when a test fails, when a test errors, and on Ctrl-C. Afterwards `docker ps -a` and `docker volume ls` show nothing from the test project
- [ ] An opt-in variable (for example `VOCABKASTEN_IT_KEEP=1`) keeps the stack after the run for debugging and prints the command to remove it. Unset (the default), the stack is removed
- [ ] When Docker or Docker Compose is missing, or the daemon isn't reachable, `make test-integration` fails (non-zero exit) with one line saying which, instead of passing or skipping silently

Scenarios (one or more tests each, in `integration/`)

- [ ] 1. Healthy start: `up -d --build --wait` returns 0, and `docker compose ps` reports both `db` and `app` as `running` and `healthy`
- [ ] 2. Built frontend: `GET /` is 200, `text/html`, `Cache-Control: no-cache`, and contains `<div id="root">`. A script under `/assets/` that `index.html` links to (found by parsing the HTML, not a hard-coded hash) is 200 with `Cache-Control: public, max-age=31536000, immutable`
- [ ] 3. SPA fallback: `GET /review` and `GET /vocabulary/<id of an existing entry>` are 200 with the same body as `GET /`. `GET /missing.png` is 404. `GET /api/nope` is 404 with `application/json` and a `detail` field
- [ ] 4. API through the container: create (201), list (contains it), get (200), submit a review (200, `interval_days` changes as in `openapi.yaml`), dashboard (counts reflect the entry and the review), delete (204), then get is 404 and the list no longer contains it
- [ ] 5. Data in Postgres: after creating an entry over HTTP, `docker compose exec db psql` with the test credentials finds its term in the entries table. `/data/vocabkasten.db` does not exist in the app container (the image's SQLite default isn't used)
- [ ] 6. Persistence: an entry created before `docker compose restart app` is still returned by `GET /api/entries/<id>` once the app is healthy again
- [ ] 7. Postgres not reachable from the host: `docker compose port db 5432` prints no mapping (or exits non-zero), and `docker inspect` of the db container shows no published ports. The check does not rely on "nothing answers on localhost:5432", which another local Postgres could break
- [ ] 8. Non-root: the app's main process (PID 1 in the app container) runs as uid 1000, checked from `/proc/1/status` or `docker compose top`, not only from `exec id -u`
- [ ] 9. Recovery after `docker compose restart db`: once `db` is healthy again, the **first** request to an endpoint that reads the database (for example `GET /api/entries`) returns 200 and lists the entry created before the restart, and a following `POST /api/entries` returns 201. The app container was not restarted in between (same container `StartedAt`)

Scenario 9 test-first, and the fix

- [ ] The scenario 9 test is committed before the fix, without `xfail` or `skip`, and fails against the unfixed code in 3 of 3 runs (deterministic: the app's health check must not be able to consume the dead connection before the test's first request, for example by making that request right after `db` is healthy, or by lengthening the app's health check interval in the test override only). The failing output (the 500 on the first request) is pasted in the PR description with the commit hash
- [ ] `make_engine` in `backend/app/database.py` creates the engine with `pool_pre_ping=True` (for every dialect; SQLite keeps its foreign-key listener), with a one-line comment saying why
- [ ] After the fix, scenario 9 passes in 3 of 3 runs
- [ ] A backend test covers the fix without Docker: on Postgres (`VOCABKASTEN_TEST_DATABASE_URL` set), it opens a connection through the app, kills that server connection (`pg_terminate_backend` from a second connection), and checks that the next request is 200. It fails without `pool_pre_ping`, and on SQLite it is skipped with a reason. Plain `uv run pytest` in `backend/` still passes on SQLite

Data between tests

- [ ] Tests don't depend on each other or on their order: each starts by deleting all entries through the API on the throwaway database (or uses unique terms and checks only its own data), and `uv run pytest -k <one scenario>` passes on its own. Tests that restart containers (6, 9) wait until the stack is healthy again before ending

Make, CI and docs

- [ ] `make test-integration` (listed by `make help`) runs the whole flow from the repo root: no `.env` needed, the stack is started and removed, and the exit code is pytest's. `make test` is unchanged (it doesn't need Docker)
- [ ] A new CI job `integration` in `.github/workflows/ci.yml` runs the same flow on `ubuntu-latest`, prints `docker compose version`, has a `timeout-minutes`, prints `docker compose logs` of the test project when the job fails, and removes the stack in an `if: always()` step. Required or report-only as the owner decides (question 1)
- [ ] The pushed run shows the `integration` job with all 9 scenarios passing, and the existing jobs still green
- [ ] Root `README.md` "Testing" lists `make test-integration`, what it needs (Docker only, plus uv), and that it never touches your `.env`, volume or image. The Make targets table lists it
- [ ] `_docs/testing-standards.md`: §3 has a row for the compose integration tests (what they prove, where, [Exists]), §11 has their commands, §12 has the CI gate row
- [ ] `_docs/tasks.md` §1 "Current state" mentions the integration tests and the `pool_pre_ping` fix

## Out of scope

- Playwright E2E against the compose stack, including the test clock bind mount: #56 (T29). This task only makes the test override and stack lifecycle reusable for it
- Bad-configuration scenarios (missing `.env` value, wrong password, password not in the logs): later, agreed with the owner 2026-11-27. Proposed follow-up, not filed
- Postgres for the backend unit test job in CI (a `services: postgres:` block so `VOCABKASTEN_TEST_DATABASE_URL` tests, including the new `pool_pre_ping` test, run in CI): proposed follow-up, not filed
- Caching Docker layers in CI (buildx GitHub Actions cache) to speed up the `integration` job: proposed follow-up, not filed
- What the app answers while Postgres is down (500 vs. 503, a readiness endpoint): not part of scenario 9
- Deployment and CD

## Constraints

- Files: new `integration/` (tests, `conftest.py`, its uv project files, a committed test env file if used), new `docker-compose.test.yaml`, `backend/app/database.py` (only `pool_pre_ping`), one new backend test file or test in `backend/tests/test_database.py`, `Makefile`, `.github/workflows/ci.yml`, `README.md`, `_docs/testing-standards.md`, `_docs/tasks.md`. `docker-compose.yaml`, `Dockerfile` and `.env.example` stay unchanged; if one has to change, say why in the PR
- Tools: pytest and httpx only, managed with uv (AGENTS.md). Docker is driven with `subprocess` calling the `docker compose` CLI; no testcontainers or other new libraries
- The test credentials are throwaway values used only by the test stack; use letters, digits, `-` and `_` (they go into a URL)
- Follow `_docs/testing-standards.md` (no skips to get green, a flaky test is a bug)
- Commit separately: (1) the test stack and scenarios 1–8 green, (2) scenario 9 failing, (3) the `pool_pre_ping` fix and its backend test, (4) Make target, CI job and docs
- Expected effort: 2 to 3 hours, most of it the stack lifecycle and CI

## Open questions for the owner

1. CI job: required or report-only? Recommended: report-only (`continue-on-error: true`) for a week, then required, as with `e2e`
2. Test host port: recommended a fixed `127.0.0.1:18000`, changeable with an env variable (for example `VOCABKASTEN_IT_PORT`). A random port avoids every conflict but can change on `restart app`, and #56 needs a stable URL
3. Layout: recommended `integration/` as its own uv project (`pyproject.toml` with pytest and httpx as dev dependencies, `uv.lock`, `package = false`), like `e2e/` is its own npm package, instead of reusing `backend/`'s environment
4. `make test` or only `make test-integration`? Recommended only `make test-integration`: it needs Docker, builds an image and takes minutes
5. Test image tag `vocabkasten-it` (so the owner's `vocabkasten` tag is never overwritten): recommended yes

### T29: Playwright E2E against the docker-compose stack ([#56](https://github.com/tingxuanwu/vocab-kasten/issues/56))

**Priority:** P1. **Depends on:** #55 (T28, done). **Backlog ID:** T29. Groomed 2026-11-27, re-groomed the same day as compose only (owner decision).

Step 4b of the owner's Docker plan.

## Goal

The Playwright suite (`e2e/`) runs only against its own compose stack: the Docker image with the built frontend, on PostgreSQL, under the project `vocabkasten-e2e` with throwaway credentials and volume. The backend's test clock is moved through a bind-mounted host folder. `make test-e2e` and the CI job `e2e` keep their names and run this. Playwright's global setup and teardown start and always remove the stack through the #55 lifecycle (`integration/stack.py`). The dev-server mode (two `webServer`s on a temporary SQLite file) is removed; it stays recoverable from git history (#43). The suite refuses to run against anything other than its own throwaway stack.

## Checked against the code (2026-11-27)

- `e2e/playwright.config.ts`: two `webServer`s (backend `uvicorn` on 8000 with a temporary SQLite file and `VOCABKASTEN_CLOCK_OFFSET_FILE`; Vite on 8080), `workers: 1`, `globalTeardown` removes the temp folder. `use.baseURL` is `FRONTEND_URL` (`http://localhost:8080`), while the `api` fixture (`support/fixtures.ts`) opens its own request context on `BACKEND_URL` (`http://localhost:8000`). Both come from `support/env.ts`, which also creates the temp folder (`mkdtempSync`, mode `0700`) and shares it with worker processes through `VOCABKASTEN_E2E_DIR`
- Only `playwright.config.ts`, `support/env.ts` and `support/fixtures.ts` name a port or `localhost`. The five spec files, `support/api.ts`, `support/pages.ts` and `support/clock.ts` use relative paths or imports from `env.ts`, so they work unchanged on one base URL. `fixtures.ts` needs only its `baseURL: BACKEND_URL` changed (or `BACKEND_URL` set to the stack URL in `env.ts`)
- `e2e/` imports nothing from `frontend/` or `backend/` (`e2e/tsconfig.json` includes only its own files), so after the change an E2E run needs neither `npm ci` in `frontend/` nor `uv sync` in `backend/`: the image builds both. It does need Docker, uv (for `integration/stack.py`), `npm ci` in `e2e/` and Chromium
- The frontend calls relative `/api` (`frontend/src/services/http.ts`; `VITE_API_BASE_URL` is unset in the image build), and FastAPI serves pages and `/api` from one origin, so CORS (`backend/app/config.py`) and the Vite proxy are no longer involved. `backend/app/frontend.py` answers page URLs without a dot with `index.html`, so `/does-not-exist/deeper` (routing spec) still shows the app's 404 page
- `integration/stack.py` hard-codes project `vocabkasten-it`, `VOCABKASTEN_IT_PORT` (default 18000), the two compose files and `compose-test.env` as module constants. It already has the Docker checks, leftover removal, port check, `up --build --wait`, `remove_completely()` (retries `down -v`, ignores Ctrl-C) and `check_project_name`. It has no command line entry point
- `docker-compose.test.yaml`: `image: vocabkasten-it`, `ports: !override` to `127.0.0.1:${VOCABKASTEN_IT_PORT:-18000}:8000`, app health check `interval: 1h`. Neither it nor `docker-compose.yaml` sets `VOCABKASTEN_CLOCK_OFFSET_FILE`
- The app runs as uid 1000. In this Codespace the host user is uid 1000 too and the Docker daemon sees the Codespace's file system, so a bind mount of a temp folder works. On `ubuntu-latest` the runner is uid 1001. Checked: a `0700` folder from `mkdtemp` mounted `:ro` is readable by uid 1000 (same owner) and **not** by uid 1001 (`Permission denied`). A bind-mount source that doesn't exist yet is created by Docker as root, and the runner can't write into it
- Postgres vs. SQLite in the UI: search filters in Python (`backend/app/api/entries.py`), so case and umlaut matching is unchanged; the list orders by `created_at desc, id desc` and the review queue by `next_review_at, id`, both deterministic; the app sets all timestamps through `get_now()`. IDs keep counting up on Postgres after the reset, but no spec uses a fixed ID. No spec is expected to behave differently; the criteria still ask for repeated runs
- Docs that describe the dev-server setup today: `Makefile` (comment above `test-e2e`: "starts both servers itself", "Needs `npm ci` in frontend/ and e2e/"), `README.md` (Make targets table and "Testing"), `backend/README.md` (`VOCABKASTEN_CLOCK_OFFSET_FILE` row: "set only by `e2e/playwright.config.ts`"), `_docs/testing-standards.md` §4 "Environment"/"Time"/"In CI", §11 "End-to-end", and the `e2e` job comment in `ci.yml`

## Acceptance criteria

Compose only

- [ ] `e2e/playwright.config.ts` has no `webServer`, and `e2e/` no longer creates a SQLite file or reads `E2E_TARGET`; `grep -rn "webServer\|sqlite\|8080\|localhost" e2e --include=*.ts` (outside `node_modules`) finds nothing
- [ ] One base URL, `http://127.0.0.1:<port>` (not `localhost`, which can resolve to `::1` while the port is bound to `127.0.0.1` only), defined in one place (`e2e/support/env.ts`), is used for the pages (`use.baseURL`) and the `api` fixture
- [ ] The five spec files, `support/api.ts` and `support/pages.ts` are unchanged (`git diff main -- e2e/tests e2e/support/api.ts e2e/support/pages.ts` is empty), and no test is skipped. `support/fixtures.ts` changes only its base URL
- [ ] At the start, the run prints one line with the project and base URL (for example `E2E stack: vocabkasten-e2e on http://127.0.0.1:18100`)

The E2E stack, isolated

- [ ] The stack is `docker-compose.yaml` + `docker-compose.test.yaml` + a new committed `docker-compose.e2e.yaml` (header: test-only, for E2E), with `--env-file integration/compose-test.env`, under the project `vocabkasten-e2e` (one constant), different from `vocab-kasten` and `vocabkasten-it`
- [ ] The app's host port defaults to `127.0.0.1:18100`, changeable with `VOCABKASTEN_E2E_PORT`; a port already in use stops the run before `up` with a message naming the port and the variable, and no tests run
- [ ] The E2E image has its own tag `vocabkasten-e2e`; `docker image inspect vocabkasten` and `docker image inspect vocabkasten-it` show the same IDs before and after a run (when they existed)
- [ ] `make test-integration` and `make test-e2e` started at the same time in two terminals both pass, and neither removes the other's containers or volume
- [ ] With the owner's stack running (`make compose-up` on 8000), `make test-e2e` passes, and afterwards that stack is still running and its words are unchanged (owner check)
- [ ] The run passes with no `.env`, and with `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` exported as other values; the `vocab-kasten` project and `vocab-kasten_pgdata` volume are never created, started, stopped or removed

Guard: only ever against the throwaway stack

The suite deletes every entry and moves the clock before each test, so it must never reach other data.

- [ ] There is no setting that points the suite at another URL or host: no env variable or CLI option for the base URL or host; only the port is configurable, and the host is always `127.0.0.1`
- [ ] `VOCABKASTEN_E2E_PORT=8000` (the owner's port) is refused before anything starts, with a clear message
- [ ] The project name is checked like `check_project_name`: `vocab-kasten` and `vocabkasten-it` are refused with a clear message (a unit test in `integration/` covers both)
- [ ] Before the first test, global setup checks that the base URL's port is the one `docker compose -p vocabkasten-e2e port app 8000` reports, and that the app container of that project has `VOCABKASTEN_CLOCK_OFFSET_FILE` set (only the E2E stack has it). If either check fails, the run stops with a message saying which, and no entry is deleted
- [ ] The `cleanState` fixture (or `api`) refuses to run when global setup has not confirmed the stack (for example a marker set by global setup is missing), so a run with a hand-edited config or skipped setup fails with a clear message instead of deleting entries

The test clock

- [ ] `VOCABKASTEN_CLOCK_OFFSET_FILE` is set only in `docker-compose.e2e.yaml`: `grep VOCABKASTEN_CLOCK docker-compose.yaml docker-compose.test.yaml Dockerfile` finds nothing, and the integration stack's app env doesn't contain it
- [ ] Global setup creates a new host folder for the clock before `up`, which is bind-mounted read-only (`:ro`) into the app. The e2e override uses `${VAR:?message}` for the folder, so compose refuses to start without it
- [ ] The folder is `0755` and the file `0644`, set explicitly (not left to `mkdtemp` and the umask), and the runner can write the file. Checked with `docker compose -p vocabkasten-e2e exec app cat <container path>`, which prints the offset the test last wrote. The CI job (runner uid 1001, container uid 1000) passes the specs that move the clock
- [ ] `review.spec.ts`, `capture-and-complete.spec.ts` and the Review step of `accessibility.spec.ts` pass, so a clock change reaches the next API answer in the container
- [ ] The folder is removed with the stack, also after a failure

Lifecycle and cleanup (reusing #55)

- [ ] The stack is started and removed through `integration/stack.py`, made configurable for a second stack (project, port variable and default, compose files, image tag) with a small command line entry point that Playwright's global setup and teardown call through `uv run`. No second copy of the lifecycle in TypeScript or shell. `make test-integration` still passes unchanged
- [ ] Adding another stack later means adding a new override file and one new stack definition, not changing the lifecycle code (no such stack is added now)
- [ ] `npx playwright test -g "<name>"` in `e2e/` works on its own and runs that test against a fresh stack. `make test-e2e` runs `npm test` in `e2e/`
- [ ] Before `up`, a leftover `vocabkasten-e2e` stack from an aborted run is removed (`down -v`), so every run starts on an empty database
- [ ] `down -v --remove-orphans` on `vocabkasten-e2e` always runs: after passing tests, a failing test, a failing `up` (for example a broken build; global setup cleans up itself, since teardown may not run then), and Ctrl-C during `up` and during the tests. Afterwards `docker ps -a` and `docker volume ls` with `--filter label=com.docker.compose.project=vocabkasten-e2e` show nothing
- [ ] `VOCABKASTEN_E2E_KEEP=1` keeps the stack and clock folder and prints the command that removes both; unset, both are removed
- [ ] Docker missing, Compose missing, the daemon unreachable, or uv missing: `make test-e2e` fails with one line saying which, non-zero exit, no tests run
- [ ] The exit code of `make test-e2e` is Playwright's (non-zero on a failing test)

Data between tests

- [ ] The existing `cleanState` fixture (clock reset, `deleteAllEntries()` through the API) is the reset, on the throwaway Postgres database; `e2e/` has no direct database access
- [ ] Each spec passes alone (`-g` on one test from each of the five spec files)

Stability on Postgres

- [ ] The full suite passes 3 of 3 times in a row with `make test-e2e` locally, and in the pushed CI run. A test that fails only here is fixed or gets an issue (testing standards §12); `EXCLUDED_RULES` in `accessibility.spec.ts` stays empty unless an exclusion has a comment and a linked issue

Make, CI and docs

- [ ] `make test-e2e` (description in `make help` updated) needs Docker with Compose, uv, `npm ci` in `e2e/` and Chromium, and not `npm ci` in `frontend/` or `uv sync` in `backend/`. `make test`, `make run` and `make test-integration` are unchanged
- [ ] The CI job `e2e` keeps its name and stays report-only (`continue-on-error: true`, to become required after a week of green runs). It installs uv (cache keyed on `integration/uv.lock`), the `e2e/` packages and Chromium, and no longer installs `backend/` or `frontend/` dependencies. It prints `docker compose version`, has a `timeout-minutes` that allows for the image build, prints `docker compose -p vocabkasten-e2e ... logs` on `failure()`, removes the stack in an `if: always()` step, and still uploads `playwright-report`
- [ ] The pushed run shows `e2e` with all specs passing, and `backend`, `frontend` and `integration` still green
- [ ] Root `README.md` ("Testing" and the Make targets table), the `Makefile` comment above `test-e2e`, and the `e2e` job comment in `ci.yml` describe the compose stack: what it needs, that it never touches your `.env`, stack, volume or image, the port, `VOCABKASTEN_E2E_PORT`/`VOCABKASTEN_E2E_KEEP`, and that it can run next to `make run` and `make compose-up` (no more "stop `make run` first")
- [ ] `_docs/testing-standards.md`: §4 "Environment", "Time" and "In CI" describe the compose stack, the bind-mounted clock and the guard; §0 and §11 list the new prerequisites and commands; §12's Playwright row stays report-only
- [ ] `backend/README.md`'s `VOCABKASTEN_CLOCK_OFFSET_FILE` row says it is set only by `docker-compose.e2e.yaml`
- [ ] `_docs/tasks.md` §1 "Current state" says E2E runs against the compose stack
- [ ] The header comment of `docker-compose.test.yaml` mentions that the E2E stack builds on it too

## Out of scope

- A read-only smoke suite against a deployed dev or prod URL (it must not delete data or move the clock, so it is a separate suite, not this one with another URL): proposed follow-up, not filed
- CD and deployment: later steps of the Docker plan
- Extra stacks or override files per environment: the lifecycle is made easy to extend, but none is added now
- Moving the browser's clock (the dashboard's "today" comes from the browser): unchanged from #43
- New journeys only possible on compose (for example a Postgres restart seen from the browser): proposed follow-up, not filed
- Caching Docker layers in CI (buildx cache) for `integration` and `e2e`: proposed follow-up, not filed (also listed in #55)
- A fast E2E mode against the dev servers: removed by owner decision; recoverable from git history (#43)
- Firefox and WebKit: Chromium only, as in #43

## Constraints

- Files: `e2e/playwright.config.ts`, `e2e/support/env.ts`, `e2e/support/global-teardown.ts`, `e2e/support/fixtures.ts` (base URL and the guard only), `e2e/support/clock.ts` (only if the file permissions need it), a new global setup file in `e2e/support/`, `e2e/package.json` (scripts only); `integration/stack.py` and a unit test for it (existing behaviour and tests kept); new `docker-compose.e2e.yaml`; `docker-compose.test.yaml` (header comment only); `Makefile`; `.github/workflows/ci.yml`; `README.md`; `backend/README.md` (one row); `_docs/testing-standards.md`; `_docs/tasks.md`. The spec files, `support/api.ts`, `support/pages.ts`, `docker-compose.yaml`, `Dockerfile`, `.env.example`, `backend/app/` and `frontend/` stay unchanged; if one has to change, say why in the PR
- Tools: Playwright and the existing `e2e/` packages, `integration/`'s uv project (no new Python packages), the `docker compose` CLI. No testcontainers, no new npm packages
- Never start, stop or remove the `vocab-kasten` project, and never pass `.env` to the E2E stack
- Follow `_docs/testing-standards.md` (no skips to get green; a flaky test is a bug)
- Commit separately: (1) `stack.py` made configurable, its CLI and the e2e override, (2) the Playwright switch to compose with global setup, teardown and the guard, green locally, (3) Make target, CI job and docs
- Expected effort: 2 to 3 hours

## Decided by the owner (2026-11-27)

- Compose only: no dev-server mode, no `E2E_TARGET`; `make test-e2e` and CI job `e2e` keep their names; the job stays report-only for a week, then required; artifact stays `playwright-report`
- Separate stack `vocabkasten-e2e`, own image tag, `127.0.0.1:18100` (`VOCABKASTEN_E2E_PORT`), can run next to `make test-integration`
- Clock setting only in `docker-compose.e2e.yaml`
- Playwright global setup and teardown start and stop the stack through `integration/stack.py`
- A guard so the suite runs only against its own throwaway stack

## Open questions for the owner

1. `make install`: also run `npm ci` in `e2e/` and `uv sync` in `integration/`, so one command prepares every test? Recommended: leave `make install` as it is (dev setup only) and list the E2E prerequisites in the README; `uv run` syncs `integration/` by itself
2. Every run, including `-g` on one test, rebuilds the image (`up --build`, cached layers make it seconds when nothing changed) and starts a fresh stack. Recommended: keep that, so a run always tests the current code on an empty database; `VOCABKASTEN_E2E_KEEP=1` is there for debugging, but the next run still starts fresh
3. CI `timeout-minutes` for `e2e`: recommended 25 (a cold image build took about 2 minutes locally, plus Chromium and the suite)

## 5. GitHub Issues

Done on 2026-11-08: the backlog and decisions D1–D5 were approved, and issues #1–#15 were filed in priority order, P0 first. Each issue is labeled with its priority and area.

Not filed yet:

- T04 (CI) and T14 (Playwright), deferred by the owner for now
- F1–F3, follow-ups outside the MVP

Filed later: #23 (T20) on 2026-11-08, a follow-up from #5 approved by the owner.

Filed later: #36 (T23, Makefile) on 2026-11-13. Not filed yet: T21 and T22, two wording tasks from the owner's manual test on 2026-11-11 (option A for both).

Filed later: #46 (T24) by the owner, groomed 2026-11-26.

Filed later: #55 (T28) and #56 (T29) by the owner on 2026-11-27. #55 groomed 2026-11-27; #56 groomed 2026-11-27 after #55 was merged, then re-groomed as compose only after the owner's review.

Groomed by the PM so far: #1 (T02). Once an issue is groomed, the issue is the source of truth; its section here is kept in sync.
