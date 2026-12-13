# Coursera Offline Platform — single-container image (API + built React UI + downloader).
# NOTE: no `# syntax=` directive on purpose — it makes BuildKit fetch an external
# frontend image from docker.io before every build, which fails when the NAS DNS
# cannot reach auth.docker.io. All features used here are in the built-in frontend.
# Build context is the REPOSITORY ROOT:
#   docker build -f offline_platform/docker/Dockerfile .
#   docker compose -f offline_platform/docker/docker-compose.yml up -d --build

# ---- Stage 1: build the React frontend --------------------------------------
FROM node:20-slim AS frontend-builder
WORKDIR /build/frontend
COPY offline_platform/frontend/package.json offline_platform/frontend/package-lock.json ./
RUN npm ci
COPY offline_platform/frontend/ ./
RUN npm run build

# ---- Stage 2: runtime --------------------------------------------------------
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    COURSERA_LIBRARY_ROOT=/data/library \
    COURSERA_MEDIA_ROOT=/data/library/Jellyfin \
    COURSERA_COOKIES_PATH=/data/app/CourseraCookies.txt \
    OFFLINE_PLATFORM_DATA=/data/app \
    DL_COURSERA_PYTHON=/usr/local/bin/python

WORKDIR /app
COPY offline_platform/backend/requirements.txt offline_platform/backend/requirements.txt
RUN pip install -r offline_platform/backend/requirements.txt

# Repository root (dl_coursera downloader + offline_platform) — see config.py paths.
COPY . /app
COPY --from=frontend-builder /build/frontend/dist /app/offline_platform/frontend/dist
# Installs the dl_coursera downloader package WITH its dependencies
# (requests, tqdm, Jinja2 are not covered by the backend requirements).
RUN pip install /app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import httpx,sys; sys.exit(0 if httpx.get('http://127.0.0.1:8000/api/health').status_code == 200 else 1)"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "/app/offline_platform/backend"]
