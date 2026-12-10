# CI/CD Guide (GitHub Actions)

Three GitHub Actions workflows are included under [`.github/workflows/`](../../.github/workflows/) to automatically validate backend logic, PostgreSQL migrations, frontend builds, and Docker container orchestration on pushes and pull requests.

> [!IMPORTANT]
> Because this repository has not yet been pushed to a remote GitHub repository (per Phase 8 safety instructions requiring explicit owner approval before public publication), these workflows have **not yet executed on GitHub Actions runners**. Local equivalents of every backend, frontend, migration, and Docker smoke check were executed locally on Windows + Docker Desktop.

## Workflows Created

### 1. Backend CI ([`backend-ci.yml`](../../.github/workflows/backend-ci.yml))
- **Trigger paths:** `career_assistant/**`, `backend/**`, `tests/**`, `requirements*.txt`
- **Service container:** Disposable `postgres:16-alpine` with `pg_isready` health check
- **Steps:**
  1. Set up Python `3.10` with pip caching
  2. Install CPU-only PyTorch + `requirements-dev.txt`
  3. Run `pip check`
  4. Run `alembic upgrade head` & `alembic current` against the disposable PostgreSQL 16 database
  5. Run `python -m unittest discover -s tests -v`
  6. Run `python -m pytest backend/tests -v`
- **Gemini API requirement:** None (uses dummy `GEMINI_API_KEY`; all automated tests mock LLM calls).

### 2. Frontend CI ([`frontend-ci.yml`](../../.github/workflows/frontend-ci.yml))
- **Trigger paths:** `frontend/**`
- **Steps:**
  1. Set up Node.js `22` with `npm` lockfile cache
  2. Run `npm ci`
  3. Run `npm test` (Vitest)
  4. Run `npm run typecheck` (`tsc --noEmit`)
  5. Run `npm run build` (Vite production bundle)

### 3. Docker CI ([`docker-ci.yml`](../../.github/workflows/docker-ci.yml))
- **Trigger paths:** `docker-compose.yml`, `backend/Dockerfile`, `backend/entrypoint.sh`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker/**`, `requirements.txt`
- **Steps:**
  1. Generate a disposable `.env.ci` from [`.env.docker.example`](../../.env.docker.example) with CI-only test secrets
  2. Validate `docker compose --env-file .env.ci config -q`
  3. Build `backend` and `frontend` images
  4. Start the Compose stack with `--wait`
  5. Verify `/nginx-health`, `/api/health`, and `alembic current` inside the running `backend` container
  6. Clean up disposable containers and CI volumes via `docker compose --env-file .env.ci down -v`

## Local Validation Status vs. Remote CI Status

| Check | Local Equivalent Executed | Remote GitHub Actions Execution |
| --- | --- | --- |
| Python `unittest` + `pytest` + `pip check` | Verified locally | Pending repository push |
| `alembic upgrade head` on PostgreSQL 16 | Verified on Docker PostgreSQL 16 & native Postgres | Pending repository push |
| Frontend `vitest`, `tsc`, `vite build` | Verified locally | Pending repository push |
| `docker compose config -q` & Docker E2E health | Verified on Docker Compose v5.8.1 | Pending repository push |

