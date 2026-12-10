# Docker Deployment Guide

This guide documents the production-oriented Docker and Docker Compose configuration for the **AI Research & Career Assistant** while keeping any native Windows PostgreSQL installation untouched.

## Architecture Overview

- **`postgres` (`postgres:16-alpine`)**: Internal-only relational database on `career_internal` network (no host port exposure). Initializes a dedicated non-superuser role (`career_app`) via [init-app-user.sh](../../docker/postgres/init-app-user.sh).
- **`backend` (`backend/Dockerfile`)**: Non-root `python:3.10-slim-bookworm` container (`appuser`, UID 10001) using CPU-only PyTorch wheels, `google-adk==2.11.0`, `chromadb==1.5.9`, `sentence-transformers==6.3.0`, FastAPI, and Alembic. Runs [entrypoint.sh](../../backend/entrypoint.sh) to execute `alembic upgrade head` and launch Uvicorn with `WEB_CONCURRENCY=1`. Exposed locally on `127.0.0.1:8001` for debugging.
- **`frontend` (`frontend/Dockerfile`)**: Multi-stage `node:22-alpine` -> `nginx:1.27-alpine` build serving static Vite assets on `127.0.0.1:8080`, proxying `/api/` internally to `http://backend:8000/api/` with `proxy_buffering off` for Server-Sent Events (SSE).

## Persistent Volumes

Four named Docker volumes ensure all state survives container restarts and `docker compose down` + `up`:

| Volume Name | Container Mount | Contents |
| --- | --- | --- |
| `postgres_data` | `/var/lib/postgresql/data` | PostgreSQL 16 relational database (11 application tables + `alembic_version`) |
| `app_storage` | `/app/data/storage` | Uploaded user resumes, private knowledge files, and private ChromaDB collections |
| `shared_vector_store` | `/app/data/shared_vector_store` | Embedded ChromaDB vector index for shared sample knowledge documents |
| `hf_cache` | `/app/data/hf_cache` | Cached HuggingFace `all-MiniLM-L6-v2` embedding model weights |

## Prerequisites (Windows / Linux)

- Docker Engine & Docker Compose v2/v5 (`docker compose`)
- On Windows with PowerShell, if `docker-credential-desktop.exe` is not on your default shell `PATH`, prepend `C:\Program Files\Docker\Docker\resources\bin` before running `docker compose`.

## First-Time Local Environment Generation

Run the interactive setup script [setup_docker_env.ps1](../../docker/setup_docker_env.ps1) (or copy [`.env.docker.example`](../../.env.docker.example) to `.env.docker` manually):

```powershell
.\docker\setup_docker_env.ps1
```

This prompts securely for passwords, generates a 64-hex-character `JWT_SECRET_KEY`, optionally preserves your local Gemini key without printing it to logs, and writes the gitignored `.env.docker`.

## Build and Startup Commands

```powershell
# Build images and start all 3 services in the background, waiting for healthy status
docker compose --env-file .env.docker up -d --build --wait

# Inspect running container health and resource usage
docker compose --env-file .env.docker ps
docker stats --no-stream
```

- **Application URL (Nginx + API proxy):** `http://localhost:8080`
- **Backend direct debug health endpoint:** `http://127.0.0.1:8001/api/health`
- **Nginx proxy health check:** `http://127.0.0.1:8080/nginx-health`

## Safe Stop & Restart Commands

```powershell
# Restart single service
docker compose --env-file .env.docker restart backend

# Stop and remove containers while preserving all volumes and data
docker compose --env-file .env.docker down

# Start again without data loss
docker compose --env-file .env.docker up -d --wait
```

> [!CAUTION]
> Never run `docker compose down -v` against an environment holding real user data, as `-v` deletes all named volumes (`postgres_data`, `app_storage`, `shared_vector_store`).

## Measured Image Sizes

- `ai-research-career-assistant-backend`: `2.45GB` (CPU PyTorch + Sentence Transformers + FastAPI + ADK)
- `ai-research-career-assistant-frontend`: `74.2MB` (Nginx 1.27 Alpine + production Vite bundle)

