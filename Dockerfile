# One image that serves the API and the web app together.
# Stage 1: build the React app.
FROM node:20-slim AS web
WORKDIR /src/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY apps/web/ ./
RUN npm run build

# Stage 2: Python API + the built web files.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/api/app apps/api/app
RUN pip install -e ./apps/api
COPY data data
COPY --from=web /src/apps/web/dist apps/web/dist
ENV WEB_DIST=/srv/apps/web/dist
WORKDIR /srv/apps/api
# On every start: apply new migrations and reload the ledger, then serve.
CMD python -m app.db.migrate && python -m app.ledger.ingest && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
