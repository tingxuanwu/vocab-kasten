# VocabKasten end-to-end tests

Playwright tests in their own npm package, beside `backend/` and `frontend/`. They run in Chromium against the Docker image (backend and built frontend) on PostgreSQL. The testing standards are in [`_docs/testing-standards.md`](../_docs/testing-standards.md), section 4.

## What is tested

- Four journeys: capture then complete a word, review a due card, Again versus Remembered, and delete updating the list and the dashboard.
- An axe accessibility scan of the four pages.
- Routing: a page opened by its URL or reloaded shows its own title and current navigation link, and an unknown URL shows the 404 page.

## Setup and running

Needs Docker with the compose plugin, uv, and once:

```sh
cd e2e && npm ci && npx playwright install chromium   # add --with-deps if system libraries are missing
```

Not `make install`: the image builds the backend and frontend itself.

```sh
make test-e2e                          # from the repo root
cd e2e && npm test                     # the same
npx playwright test -g "<name>"        # one test
```

## The test stack

Global setup builds the image as `vocabkasten-e2e` and starts its own compose stack through [`integration/stack.py`](../integration/stack.py): `docker-compose.yaml` plus the test-only `docker-compose.test.yaml` and `docker-compose.e2e.yaml`, project `vocabkasten-e2e`, throwaway credentials from `integration/compose-test.env`, app on `127.0.0.1:18100`.

- Every run starts on a fresh stack and an empty database. The stack is always removed with `down -v` afterwards, also after failures and Ctrl-C.
- It never touches your `.env`, your compose stack, its volume or your `vocabkasten` image, so it can run next to `make run`, `make compose-up` and `make test-integration`.
- `VOCABKASTEN_E2E_PORT` picks another port (8000 is refused). `VOCABKASTEN_E2E_KEEP=1` keeps the stack for debugging; the run then prints how to remove it.
- **Guard:** every test deletes all entries, so the suite only runs against this throwaway stack. Before the first test it checks that the base URL is the port the `vocabkasten-e2e` app publishes.
- **Clock:** the backend's time is moved forward through a test-only clock offset file in a new folder that is bind-mounted read-only into the app (`VOCABKASTEN_CLOCK_OFFSET_FILE`, see [`backend/README.md`](../backend/README.md)).

## README screenshots

`make screenshots` (or `npm run screenshots` here) uses the same stack, setup and guard with a separate config, [`playwright.screenshots.config.ts`](playwright.screenshots.config.ts). It fills the database with demo data, places the reviews on several days of next week through the clock file, and writes `vocabulary.png`, `review.png` and `dashboard.png` to [`screenshots/`](../screenshots). Run it after a UI change and commit the new images. It is not run in CI.
