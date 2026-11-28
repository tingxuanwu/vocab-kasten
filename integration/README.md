# VocabKasten integration tests

Tests of the Docker image on PostgreSQL with docker compose, over HTTP. A uv project of its own with pytest and httpx.

```sh
make test-integration                  # from the repo root
cd integration && uv run pytest        # the same
```

Needs only Docker (with the compose plugin) and uv; no `.env`.

## What is tested

A healthy start, the built frontend and its cache headers, the page URL fallback, the API, that the data is in Postgres and survives an app restart, that Postgres has no port on your machine, that the app runs as a non-root user, and that the app recovers when Postgres restarts.

## The test stack

`make test-integration` builds the image and starts the app on PostgreSQL with `docker-compose.yaml` plus the test-only `docker-compose.test.yaml`. The stack lifecycle is in [`stack.py`](stack.py), which the E2E tests use too.

- Its own project name (`vocabkasten-it`), throwaway credentials ([`compose-test.env`](compose-test.env)), image tag `vocabkasten-it` and volume, on `127.0.0.1:18000`. It never touches your `.env`, your compose stack, its volume or your `vocabkasten` image, so it can run next to `make compose-up`.
- Always removed with `down -v` afterwards.
- `VOCABKASTEN_IT_PORT` picks another port. `VOCABKASTEN_IT_KEEP=1` keeps the stack for debugging; the run then prints how to remove it.
