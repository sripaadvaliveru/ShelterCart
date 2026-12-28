FROM python:3.11-slim AS api
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir --only-binary=:all: -r backend/requirements.txt \
    && useradd --create-home --uid 10001 sheltercart \
    && install -d -o sheltercart /data
COPY backend/ backend/
COPY benchmarks/ benchmarks/
ENV SHELTERCART_DB=/data/sheltercart.sqlite3 OPENBLAS_NUM_THREADS=1
USER sheltercart
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]

FROM node:24-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY design-system/ ../design-system/
RUN npm run build

FROM caddy:2-alpine AS web
COPY --from=build /app/frontend/dist /srv
COPY deploy/Caddyfile /etc/caddy/Caddyfile
