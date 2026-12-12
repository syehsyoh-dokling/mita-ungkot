# syntax=docker/dockerfile:1

# ---- 1. Build the web app ---------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# ---- 2. Runtime: API + built web app + data pack ----------------------------
FROM python:3.12-slim AS app

COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/api/.venv/bin:$PATH"

WORKDIR /app/api

# Dependencies first, so source edits do not invalidate this layer.
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY api/src ./src
RUN uv sync --frozen --no-dev

WORKDIR /app
COPY data/packs ./data/packs
COPY --from=web /web/dist ./web/dist

# Writable state (database, offline packages) lives outside the code tree.
RUN useradd --uid 1000 --create-home mita \
    && mkdir -p /app/state/packages \
    && chown -R mita:mita /app/state
USER mita

ENV MITA_HOST=0.0.0.0 \
    MITA_PORT=8000 \
    MITA_DATABASE_URL=sqlite:////app/state/mitaungkot.sqlite \
    MITA_PACKAGES_DIR=/app/state/packages \
    MITA_PACKS_DIR=/app/state/packs \
    MITA_EPHEMERIS_DIR=/app/state/ephemeris \
    MITA_REFRESH_INTERVAL_SEC=21600

VOLUME ["/app/state"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/v1/health' % os.environ['MITA_PORT'], timeout=4)"

# A random signing key is generated when MITA_SECRET_KEY is not provided
# (sessions then end on restart; set the variable for stable logins).
CMD ["sh", "-c", "export MITA_SECRET_KEY=${MITA_SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(48))')}; exec mita-api"]
