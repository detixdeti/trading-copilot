# ── Stage 1: build frontend ──────────────────────────────────────────────────
FROM node:22-alpine AS frontend-build
WORKDIR /build
COPY app/frontend/package.json app/frontend/package-lock.json* ./
RUN npm ci --ignore-scripts
COPY app/frontend/ ./
RUN npm run build

# ── Stage 2: Python + app ────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install uv for fast dependency install
COPY --from=ghcr.io/astral-sh/uv:0.5.1 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock* ./
RUN uv sync --no-dev --frozen

COPY app/ ./app/

# Frontend dist built in stage 1 → served by FastAPI StaticFiles
COPY --from=frontend-build /build/dist ./app/frontend/dist

# Data and trader dirs are mounted at runtime; create empty placeholders
RUN mkdir -p app/data trader

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
