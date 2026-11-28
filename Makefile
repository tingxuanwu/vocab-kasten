# Needs GNU make and a POSIX shell. Run every target from the repo root, or
# from anywhere with `make -C /path/to/repo <target>`.
# Tools: uv (backend) and npm (frontend). `make install` checks that both exist.
# `make test-integration` and `make test-e2e` need Docker with the compose plugin, and uv.

.DEFAULT_GOAL := help
.PHONY: help install run-backend run-frontend run test test-e2e test-integration screenshots lint build docker-build docker-run compose-up compose-down

ROOT := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
BACKEND := $(ROOT)backend
FRONTEND := $(ROOT)frontend
E2E := $(ROOT)e2e
INTEGRATION := $(ROOT)integration

help: ## Show this list of targets
	@grep -E '^[a-z0-9-]+:.*## ' $(firstword $(MAKEFILE_LIST)) | \
		awk -F ':.*## ' '{ printf "  make %-17s %s\n", $$1, $$2 }'

install: ## Install backend (uv sync) and frontend (npm ci) dependencies
	@missing=0; \
	command -v uv >/dev/null 2>&1 || { echo "Missing tool: uv. Install it as described in backend/README.md (Setup)."; missing=1; }; \
	command -v npm >/dev/null 2>&1 || { echo "Missing tool: npm. Install Node.js (https://nodejs.org), which includes npm."; missing=1; }; \
	[ $$missing -eq 0 ] || exit 1
	cd "$(BACKEND)" && uv sync
	cd "$(FRONTEND)" && npm ci

run-backend: ## Start the API on http://localhost:8000
	cd "$(BACKEND)" && uv run uvicorn app.main:app --port 8000

run-frontend: ## Start the dev server on http://localhost:8080 (proxies /api to port 8000)
	cd "$(FRONTEND)" && npm run dev

# Both servers are background jobs of one shell. On INT, TERM or EXIT the shell
# sends TERM to every process below each job, deepest first, because npm does not
# pass the signal on to vite (killing only npm leaves vite running), then waits.
run: ## Start backend and frontend together; Ctrl-C stops both
	@alive() { s=$$(ps -o stat= -p "$$1" 2>/dev/null); [ -n "$$s" ] && [ "$${s#Z}" = "$$s" ]; }; \
	killtree() { for c in $$(pgrep -P "$$1" 2>/dev/null); do killtree "$$c"; done; kill -TERM "$$1" 2>/dev/null; }; \
	stop() { trap '' INT TERM EXIT; killtree $$bpid; killtree $$fpid; wait; }; \
	trap 'stop; exit 130' INT TERM; \
	trap 'stop' EXIT; \
	(cd "$(BACKEND)" && exec uv run uvicorn app.main:app --port 8000) & bpid=$$!; \
	(cd "$(FRONTEND)" && exec npm run dev) & fpid=$$!; \
	while alive $$bpid && alive $$fpid; do sleep 1; done; \
	echo "A server stopped, stopping the other one." >&2; \
	exit 1

test: ## Run backend tests (pytest), then frontend tests (vitest); fail if either fails
	@rc=0; \
	(cd "$(BACKEND)" && uv run pytest) || rc=1; \
	(cd "$(FRONTEND)" && npm test) || rc=1; \
	exit $$rc

# Playwright's global setup builds the image as `vocabkasten-e2e` and starts its own compose stack
# (project vocabkasten-e2e, app on 127.0.0.1:18100, throwaway credentials from
# integration/compose-test.env, the test clock in a new bind-mounted folder) through
# integration/stack.py, and always removes the stack and the folder with `down -v` afterwards.
# Your .env, your stack, its volume and the `vocabkasten` image are never used, so it runs next to
# `make run`, `make compose-up` and `make test-integration`. VOCABKASTEN_E2E_PORT=<port> picks
# another port (not 8000); VOCABKASTEN_E2E_KEEP=1 keeps the stack for debugging.
# Needs Docker with the compose plugin, uv, `npm ci` in e2e/ and `npx playwright install chromium`
# (not `npm ci` in frontend/ or `uv sync` in backend/: the image builds both).
test-e2e: ## Run the Playwright end-to-end tests (e2e/) against their own docker compose stack; needs Docker
	@command -v uv >/dev/null 2>&1 || { echo "Missing tool: uv. Install it as described in backend/README.md (Setup)."; exit 1; }; \
	command -v docker >/dev/null 2>&1 || { echo "Docker is not installed: no docker command found. Install Docker."; exit 1; }; \
	docker compose version >/dev/null 2>&1 || { echo "Docker Compose is not installed: docker compose version failed. Install the compose plugin."; exit 1; }; \
	docker info >/dev/null 2>&1 || { echo "The Docker daemon is not reachable: docker info failed. Start Docker and try again."; exit 1; }
	cd "$(E2E)" && npm test

# Builds the image as `vocabkasten-it` and starts its own compose stack (project vocabkasten-it, app on
# 127.0.0.1:18000, throwaway credentials from integration/compose-test.env), then always removes it with
# `down -v`. Your .env, your stack, its volume and the `vocabkasten` image are never used.
# VOCABKASTEN_IT_PORT=<port> picks another port; VOCABKASTEN_IT_KEEP=1 keeps the stack for debugging.
test-integration: ## Run the integration tests (integration/) against their own docker compose stack; needs Docker
	@command -v uv >/dev/null 2>&1 || { echo "Missing tool: uv. Install it as described in backend/README.md (Setup)."; exit 1; }; \
	command -v docker >/dev/null 2>&1 || { echo "Docker is not installed: no docker command found. Install Docker."; exit 1; }; \
	docker compose version >/dev/null 2>&1 || { echo "Docker Compose is not installed: docker compose version failed. Install the compose plugin."; exit 1; }; \
	docker info >/dev/null 2>&1 || { echo "The Docker daemon is not reachable: docker info failed. Start Docker and try again."; exit 1; }
	cd "$(INTEGRATION)" && uv run pytest

# Takes the README screenshots (screenshots/*.png) on demo data, in the same throwaway compose
# stack as `make test-e2e` (e2e/playwright.screenshots.config.ts). Run it after a UI change and
# commit the new images. Needs the same tools as `make test-e2e`. Not run in CI.
screenshots: ## Take the README screenshots on demo data (screenshots/); needs Docker
	@command -v uv >/dev/null 2>&1 || { echo "Missing tool: uv. Install it as described in backend/README.md (Setup)."; exit 1; }; \
	command -v docker >/dev/null 2>&1 || { echo "Docker is not installed: no docker command found. Install Docker."; exit 1; }; \
	docker info >/dev/null 2>&1 || { echo "The Docker daemon is not reachable: docker info failed. Start Docker and try again."; exit 1; }
	cd "$(E2E)" && npm run screenshots

lint: ## Run frontend lint (eslint), then the type check (tsc); fail if either fails
	@rc=0; \
	(cd "$(FRONTEND)" && npm run lint) || rc=1; \
	(cd "$(FRONTEND)" && npx tsc --noEmit) || rc=1; \
	exit $$rc

build: ## Build the frontend
	cd "$(FRONTEND)" && npm run build

docker-build: ## Build the Docker image `vocabkasten` (frontend and backend in one image)
	docker build -t vocabkasten "$(ROOT)"

docker-run: ## Run the Docker image on http://localhost:8000, data in the volume `vocabkasten-data`; Ctrl-C stops it
	docker run --rm -p 8000:8000 -v vocabkasten-data:/data --name vocabkasten vocabkasten

compose-up: ## Start Postgres and the app with docker compose on http://localhost:8000 (needs .env); Ctrl-C stops both
	@[ -f "$(ROOT).env" ] || { echo "Missing .env. Create it with: cp .env.example .env, then set your own password in it."; exit 1; }
	docker compose -f "$(ROOT)docker-compose.yaml" up --build

compose-down: ## Remove the compose containers; the data stays in the volume (docker compose down -v deletes it)
	docker compose -f "$(ROOT)docker-compose.yaml" down
