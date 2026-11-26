# One image for the whole app: the backend serves the API and the built frontend.
# Built in two stages. Only the last stage becomes the image; the first is a
# temporary build environment that's thrown away afterwards.
#
#   docker build -t vocabkasten .

# ---------------------------------------------------------------------------
# Stage 1: build the frontend with Node.
# Produces /app/frontend/dist (index.html, assets/, favicon.ico, robots.txt).
# Node and node_modules stay in this stage and never reach the final image.
# ---------------------------------------------------------------------------
# Node 24, as in CI (.github/workflows/ci.yml). "slim" is Debian without extras.
FROM node:24-slim AS frontend-build

WORKDIR /app/frontend

# Dependencies first, sources later: Docker caches each step, so as long as
# package.json and the lockfile don't change, a rebuild skips `npm ci`.
COPY frontend/package.json frontend/package-lock.json ./
# `npm ci` installs exactly the versions in the lockfile, like CI does.
RUN npm ci

# The sources (.dockerignore keeps node_modules, dist and .env files out).
COPY frontend/ ./
RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2: the image that runs. Python with the backend, plus the frontend's
# dist/ from stage 1. The backend serves both (see backend/README.md,
# "Serving the built frontend").
#
#   docker run --rm -p 8000:8000 -v vocabkasten-data:/data --name vocabkasten vocabkasten
#
# then open http://localhost:8000. The SQLite database lives in the named
# volume vocabkasten-data, so words survive when the container is removed.
# ---------------------------------------------------------------------------
# Python 3.13, as in backend/.python-version.
FROM python:3.13-slim

# UV_COMPILE_BYTECODE: compile .py files at build time, so the app starts faster.
# UV_LINK_MODE=copy: copy packages into the virtual environment (no links into uv's cache).
# UV_PYTHON_DOWNLOADS=never: use this image's Python, never download another.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app/backend

# Dependencies first, code later, for the same caching reason as in stage 1.
# --locked: exactly the versions in uv.lock (fail if it's out of date).
# --no-dev: without the test tools (pytest, httpx).
# The two --mount options lend this one step what it needs, without keeping it
# in the image (that saves about 100 MB):
# - uv itself, from its official image (the same version as the Codespace)
# - uv's download cache, which Docker keeps between builds, so rebuilds are faster
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.7,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

COPY backend/app ./app
# Only the result of stage 1; Node and node_modules stay behind.
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist

# Run as an ordinary user, not root: if someone broke into the app, they
# couldn't change the system files in the container. /data is where the
# database goes, so this user must own it.
RUN useradd --create-home --uid 1000 app \
    && mkdir /data \
    && chown app:app /data
USER app

# Defaults for the settings in backend/app/config.py. Override them with
# `docker run -e NAME=value`, for example a Postgres URL later.
# Four slashes: sqlite:/// plus the absolute path /data/vocabkasten.db.
ENV VOCABKASTEN_DATABASE_URL=sqlite:////data/vocabkasten.db \
    VOCABKASTEN_FRONTEND_DIR=/app/frontend/dist \
    PATH="/app/backend/.venv/bin:$PATH"

# Documents the port; `docker run -p` is what actually opens it.
EXPOSE 8000

# "Healthy" once the app answers a request that also reads the database, so
# `docker compose up --wait`, `docker ps` and tests can tell "started" from
# "ready". Python's own urllib, because the slim image has no curl; it fails
# (exit 1) on errors and non-2xx answers. Every second while starting, then
# every 30 s.
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --start-interval=1s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/dashboard', timeout=2)"]

# --host 0.0.0.0: accept connections from outside the container. uvicorn's
# default, 127.0.0.1, would only accept them from inside it.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
