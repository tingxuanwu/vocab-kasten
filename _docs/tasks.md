# VocabKasten MVP backlog

**Status:** Approved. Each task is groomed in its GitHub issue, which is the source of truth (linked in §3). This file holds only the current state, decisions and backlog order.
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
| T21 | No issue (done, `2d932cf`) | Review empty state explains that new words are due the next day | P2 | Frontend | T13 |
| T22 | No issue (done) | Dashboard wording: words reviewed vs. reviews per day | P2 | Frontend | T13 |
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
| F8 | [#61](https://github.com/tingxuanwu/vocab-kasten/issues/61) Limit a review session to about 20 cards, then end it with an encouraging card such as "You just reviewed 20 words! Way to go!" and two choices: start another session if due words remain, or stop | Owner request, 2026-11-09. Today a session is the whole due queue (`routes/review.tsx`), so a large batch of new words makes one very long session. The queue order (most overdue first, #7) decides which 20 come first. To decide when grooming: the exact size and whether it is a setting; whether a 20-card session takes the first 20 from `GET /api/review-queue` in the frontend or the backend gets a `limit` parameter; how "Again" cards count; and how the end card relates to the existing "Nice work!" screen and "Review again" practice round (F6). Optionally later: a cap on new cards per day. Changes spec §5.4 and §6.5, so the spec is updated in the same task. After #10 |
| F9 | Accept only real IANA zone names for the dashboard's `timezone`: today `localtime` and `Factory` return 200 because the check also reads the system zone folder, so the result can differ by machine. Check against the `tzdata` package's list instead | From #8's QA, 2026-11-09. Harmless today (the frontend sends the browser's IANA name). Small backend change plus tests. A repeated `?timezone=` using one of the values goes to #12's contract notes |
| F10 | Protect the app before any shared or public deployment: an access gate at the hosting layer, or real accounts | No authentication in the MVP (spec §4). Only needed if someone else could reach the app |
| F11 | Personal production setup, separate from development: one Docker image in which FastAPI serves the built frontend and `/api` from one origin (no reverse proxy), the backend without reload, and its own database in a named volume, configured by environment variables; development keeps its own database | Owner wants to run it as a personal app and practise dev vs. prod. **Revised 2026-11-26:** the owner's Docker plan replaces the reverse-proxy idea. Order: two-stage Dockerfile with SQLite (T25, #48), then Postgres, docker-compose, integration and E2E tests against the container, deploy, CD. Needs T24 (#46) first (static build; it replaces F1) and F2 before real data is stored (so updates keep the data) |
| F12 | User accounts: register, log in and log out with session cookies (`HttpOnly`, same origin through the proxy), passwords hashed with a vetted library (e.g. argon2), every entry owned by a user, and each user sees only their own data. Not included at first: password reset by email, third-party login, email verification | Owner decision 2026-11-09: post-MVP feature, also as practice. Not in the MVP (spec §4), so add an Accounts section to the spec first. Needs #10 and F2 first (a new `users` table and `user_id` on entries, keeping existing words by assigning them to the first account); can come before or after F11: a local production setup on your own machine doesn't need login, only a shared or public one does (F10). Tests per `_docs/testing-standards.md` §9 (401 without login, 404 for another user's entries). Covers the "real accounts" option of F10 |
| F13 | Warn when an entry was changed in another window or tab since it was loaded, instead of the last save silently winning | Proposed during #10's grooming, 2026-11-09; owner agreed it is a follow-up. Today the last save wins (#10). Needs a way to detect the change, such as comparing `updated_at` on save |
| F14 | Stop the console 404 after deleting an entry: remove the entry's detail query (`removeQueries` on `queryKeys.entry(id)`) before navigating away, plus a test that the detail endpoint isn't called again after a delete | Found in the owner's manual test of #10, 2026-11-11. After a delete the open detail page refetches the deleted entry and the browser console logs `GET /api/entries/{id} 404`. Harmless: no toast, no visible error, and the 404 is the correct answer. Owner decided to leave it for now; re-check after the MVP |
| F15 | The dashboard chart's screen-reader label includes the daily counts (for example "Review activity this week: Monday 3, Tuesday 0, …"), and the E2E test reads today's count from that label instead of the `chart-day` test IDs | Found while checking T14 (#43), 2026-11-25. Today screen readers announce only "Review activity this week (every review counts)", so the daily numbers are visual only (WCAG 1.1.1). axe doesn't flag it, because the label exists. Small change in `frontend/src/routes/index.tsx`. Owner to decide whether to do it |

Spec §4 lists the features excluded from the MVP, such as AI features and accounts. They are not repeated here.
