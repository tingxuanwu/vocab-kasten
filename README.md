# VocabKasten

[![CI](https://github.com/tingxuanwu/vocab-kasten/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tingxuanwu/vocab-kasten/actions/workflows/ci.yml)

A personal vocabulary notebook for people learning German: save a word the moment you meet it, add the meaning later, and review it with simple spaced repetition.

This project is built by following the [AI Dev Tools Zoomcamp](https://github.com/DataTalksClub/ai-dev-tools-zoomcamp) by DataTalks.Club, with a team of AI agents in Claude Code (see [How it's built](#how-its-built)).

## Features

### Capture now, complete later

Save a German word or phrase by typing or pasting it, even without adding the meaning yet. Entries without a meaning are marked **No meaning yet**, and you add the English meaning, an explanation and an example sentence whenever you're ready. Browse, search, edit and delete everything you've collected.

<img src="screenshots/vocabulary.png" alt="The Vocabulary page: a quick-capture box, a search field, and word cards, two of them marked No meaning yet" width="800">

### Review with spaced repetition

Flashcards for every word that has a meaning. Reveal the answer, then choose **Again** or **Remembered**. A rule-based schedule (1, 3, 7, 14, then 30 days) decides when each word comes back.

<img src="screenshots/review.png" alt="A review card for der Feierabend with its meaning, explanation and example sentence, and the buttons Again and Remembered" width="800">

### See your progress

A dashboard with the words you've collected, the words reviewed this week, and your reviews per day.

<img src="screenshots/dashboard.png" alt="The dashboard: 14 words collected, 9 reviewed this week, and a bar chart of reviews per day from Monday to Friday" width="800">


## Tech stack

| Area | Tools |
| --- | --- |
| Frontend | React, TypeScript, TanStack Router and Query, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, managed with [uv](https://docs.astral.sh/uv/) |
| Database | PostgreSQL (with Docker Compose) or SQLite (local development) |
| Testing | pytest, Vitest, httpx, Playwright, axe |
| Infrastructure | Docker (multi-stage image), Docker Compose, GitHub Actions |

## How it's built

The specification came first ([`_docs/spec.md`](_docs/spec.md)) and was split into a prioritized backlog of GitHub issues ([`_docs/tasks.md`](_docs/tasks.md)). Each issue is groomed with acceptance criteria before any code is written, then built on its own branch and pull request.

Three roles, run as AI agents with Claude Code, do the work, and a human owner makes the decisions. The process is described in [`_docs/process.md`](_docs/process.md).

| Role | What it does | Instructions |
| --- | --- | --- |
| PM | Grooms and prioritizes issues, writing the acceptance criteria | [`_docs/team/pm.md`](_docs/team/pm.md) |
| Engineer | Implements one issue on its own branch | [`_docs/team/software-engineer.md`](_docs/team/software-engineer.md) |
| QA | Checks the result against the acceptance criteria and only answers PASS or FAIL | [`_docs/team/qa-engineer.md`](_docs/team/qa-engineer.md) |
| Owner (human) | Approves the grooming and key decisions, reviews and merges every pull request | |

The first frontend prototype was generated with Lovable. Development then moved to Claude Code, where the workflow above applies.

## Run it

You need Docker with the compose plugin.

```sh
cp .env.example .env        # once; then set your own password in .env
docker compose up --build   # or: make compose-up
```

Open http://localhost:8000. Ctrl-C stops the app. Your words are kept in the Docker volume `pgdata`; `docker compose down -v` deletes them.

**Local development** without Docker needs uv and Node.js: `make install && make run`, then open http://localhost:8080. `make help` lists every command. Setup, the Docker details, the API and configuration are in the [development guide](_docs/development.md).

## Architecture

```
browser ──▶ app container :8000 ──────────────▶ db container (PostgreSQL)
            FastAPI: /api + the built React app   on a private network, data in a volume
```

- **One image, one origin.** A two-stage [`Dockerfile`](Dockerfile) builds the frontend with Node and copies only the static files into the Python image, which serves the API and the app as a non-root user.
- **A contract between frontend and backend.** [`openapi.yaml`](openapi.yaml) defines the API, and a test checks it against what FastAPI generates. The frontend reaches all data through one service interface ([`frontend/src/services`](frontend/src/services)).
- **The rules live in the backend.** Spaced-repetition scheduling and the weekly statistics are pure functions with an injected clock ([`backend/app/services`](backend/app/services)), so they are tested without waiting for real days to pass.
- **Postgres stays private.** Only the app's port is published, and the app waits for the database's health check before it starts.

## Testing

| Layer | Tools | What it covers | Command |
| --- | --- | --- | --- |
| Backend | pytest | Scheduling rules, API endpoints, the `openapi.yaml` contract, on SQLite and PostgreSQL | `make test` |
| Frontend | Vitest | HTTP client, components, error pages | `make test` |
| Integration | pytest, httpx | The Docker image on PostgreSQL: health, restarts, recovery, non-root user, private database | `make test-integration` |
| End-to-end | Playwright, axe | Four user journeys in the browser, accessibility, routing | `make test-e2e` |

Integration and end-to-end tests each start their own throwaway compose stack and remove it afterwards, so they never touch your data. GitHub Actions runs all four layers on every pull request and every push to `main`. Details are in the [development guide](_docs/development.md#testing-in-detail) and the [testing standards](_docs/testing-standards.md).

## Known limits

- **No accounts or authentication:** there is one learner, and anyone who can reach the app can read and change all data. Don't expose it to the internet.
- **No database migrations:** tables are created at startup, so a schema change means starting with an empty database.

## Roadmap

- [ ] Deploy to a server, with continuous deployment from GitHub Actions
- [ ] Enable database migrations supporting future changes to the data model 
- [ ] Add user accounts and authentication
- [ ] Explore AI features, such as suggested word connections, meanings, and example sentences.

The full backlog is in [`_docs/tasks.md`](_docs/tasks.md), and the scope decisions in [`_docs/spec.md`](_docs/spec.md).
