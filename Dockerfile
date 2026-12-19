# syntax=docker/dockerfile:1

# 1. Build the Vue SPA.
FROM node:26-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
# The public demo's frontend (src/demo/), with --build-arg SONGELIER_DEMO=true.
ARG SONGELIER_DEMO=false
RUN VITE_SONGELIER_DEMO=$SONGELIER_DEMO npm run build

# 2. Install the Python app and its dependencies into a virtualenv.
FROM python:3.15-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project --no-editable
COPY backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

# 3. Runtime: Python, ffmpeg, the virtualenv and the built SPA.
FROM python:3.15-slim
# CI gives the week here. A new one runs the next step again instead of taking
# it from the cache, so that Debian's security fixes get in.
ARG PACKAGES_OF=""
# The app has no use for pip.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends ffmpeg tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall --yes --root-user-action=ignore pip
# An ordinary user, with a fixed id that volumes can be set up for. New Docker
# volumes take over the owner of these folders.
RUN groupadd --gid 10001 songelier \
    && useradd --uid 10001 --gid songelier --no-create-home --shell /usr/sbin/nologin songelier \
    && install -d -o songelier -g songelier /music /data /inbox /transcode-cache /backups
COPY --from=backend /app/.venv /app/.venv
COPY --from=frontend /frontend/dist /app/static
COPY LICENSE NOTICE /app/
ENV PATH="/app/.venv/bin:$PATH" \
    SONGELIER_MUSIC_ROOT=/music \
    SONGELIER_DATABASE_PATH=/data/songelier.db \
    SONGELIER_INBOX_DIR=/inbox \
    SONGELIER_TRANSCODE_CACHE=/transcode-cache \
    SONGELIER_BACKUP_DIR=/backups \
    SONGELIER_STATIC_DIR=/app/static
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=1m --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["songelier", "serve", "--host", "0.0.0.0", "--port", "8000"]
# Last, so that a new number doesn't rebuild the rest. CI sets it for a release.
ARG VERSION=""
LABEL org.opencontainers.image.source="https://github.com/songelier/songelier" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.version="$VERSION"
