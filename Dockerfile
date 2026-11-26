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
