# Needs GNU make and a POSIX shell. Run every target from the repo root, or
# from anywhere with `make -C /path/to/repo <target>`.
# Tools: uv (backend) and npm (frontend). `make install` checks that both exist.

.DEFAULT_GOAL := help
.PHONY: help install run-backend run-frontend run test lint build

ROOT := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
BACKEND := $(ROOT)backend
FRONTEND := $(ROOT)frontend

help: ## Show this list of targets
	@grep -E '^[a-z-]+:.*## ' $(firstword $(MAKEFILE_LIST)) | \
		awk -F ':.*## ' '{ printf "  make %-14s %s\n", $$1, $$2 }'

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

# Each server is a background job in its own process group (set -m), so one
# kill of the group also stops uv/npm wrappers and the real server below them.
run: ## Start backend and frontend together; Ctrl-C stops both
	@set -m; \
	alive() { s=$$(ps -o stat= -p "$$1" 2>/dev/null); [ -n "$$s" ] && [ "$${s#Z}" = "$$s" ]; }; \
	stop() { trap '' INT TERM EXIT; \
		for p in $$bpid $$fpid; do kill -TERM -- -$$p 2>/dev/null; done; \
		wait 2>/dev/null; }; \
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

lint: ## Run frontend lint (eslint), then the type check (tsc); fail if either fails
	@rc=0; \
	(cd "$(FRONTEND)" && npm run lint) || rc=1; \
	(cd "$(FRONTEND)" && npx tsc --noEmit) || rc=1; \
	exit $$rc

build: ## Build the frontend
	cd "$(FRONTEND)" && npm run build
