# Container Verification Report

All verification steps ran against the live 3-container Docker Compose stack serving via Nginx at `http://localhost:8080` (with internal PostgreSQL 16 on `career_internal` and debug backend bound strictly to `127.0.0.1:8001`).

## 1. Image & Container Footprint

- `ai-research-career-assistant-backend`: `2.45GB` (Python 3.10 slim, CPU-only PyTorch, Sentence Transformers, ChromaDB, FastAPI, Google ADK 2.11.0, non-root `appuser` UID 10001)
- `ai-research-career-assistant-frontend`: `74.2MB` (Node 22 Alpine build -> Nginx 1.27 Alpine runtime)
- Cold Compose build time (`backend` + `frontend` initial build): `238.47s`
- Full stack startup (`docker compose --env-file .env.docker up -d --wait`): `41.51s` until all 3 health checks reported `healthy`
- Observed post-workload runtime memory (`docker stats --no-stream`):
  - `postgres-1` (`postgres:16-alpine`): `22.13–29.13 MiB`
  - `backend-1`: `403.9–425.9 MiB`
  - `frontend-1`: `11.03–11.09 MiB`

## 2. Database Initialization & Schema Verification

- Dedicated non-superuser role `career_app` initialized in PostgreSQL 16 via `docker/postgres/init-app-user.sh`.
- Alembic ran automatically on backend boot (`backend/entrypoint.sh`) reaching `0002_add_composite_indexes (head)`.
- Confirmed `11` application tables (`users`, `user_profiles`, `conversations`, `messages`, `resumes`, `resume_analysis_reports`, `interview_sessions`, `interview_answers`, `knowledge_documents`, `career_roadmaps`, `learning_milestones`) plus `alembic_version`.

## 3. End-to-End API & Multi-User Isolation Verification (`http://127.0.0.1:8080/api`)

| Check | Outcome | Observed Measurements / Evidence |
| --- | --- | --- |
| Nginx -> FastAPI health check (`GET /api/health`) | PASS | `database: connected`, 10-call median latency `4.98 ms` |
| Two-account registration & JWT auth | PASS | Registered `docker.alice@example.com` and `docker.bob@example.com` |
| Profile update (`PUT /api/profile`) | PASS | Saved target role `Production AI Engineer` & skill list |
| Resume parsing & JD matching (`POST /api/resumes/upload`, `/analyze`) | PASS | `docker_alice_resume.docx` -> `80.0%` keyword match (`4/5` required skills, `0` LLM calls) |
| Private KB upload & SHA-256 deduplication | PASS | First upload `status: indexed`; identical re-upload `status: skipped_duplicate` |
| Shared sample knowledge auto-indexing | PASS | Auto-indexed on fresh boot (`4` shared sample docs returned via `/api/knowledge/shared`) |
| Two-account ChromaDB & SQL isolation | PASS | Alice private search returned `1` hit (`Borealis-404`); Bob received `0` hits (`[]`) and HTTP `404` on Alice's conversation, knowledge doc, interview session, and roadmap milestone IDs |
| Live SSE Chat streaming via Nginx (`POST /api/conversations/{id}/messages/stream`) | PASS | **Live Gemini Request #1**: `event: done`, cited `ai_engineer_career_guide.md (chunk 3/5)` via `knowledge_retrieval_agent` |
| Live Interview session generation (`POST /api/interviews`) | PASS | **Live Gemini Request #2**: Generated 2 intermediate technical questions on Docker & FastAPI |
| Roadmap creation & milestone completion | PASS | Created roadmap `"Containerized AI Roadmap"` and marked milestone completed (`100%`) |
| Warm dashboard summary latency (`GET /api/dashboard/summary`) | PASS | 10-call median latency through Nginx proxy: `53.15 ms` |

## 4. Persistence Across Restarts & Container Recreation

Executed `verify_docker_persistence.py` (0 LLM calls) across three disruption tests:
1. **Container recreation** (`docker compose down` without `-v`, followed by `up -d --wait`): **PASS** (`DOCKER_PERSISTENCE_OK` verified all counts, SQL rows, private/shared Chroma hits, and cross-user isolation).
2. **Backend container restart** (`docker compose restart backend`): **PASS** (recovered PostgreSQL conversation history, uploaded files, and vector stores cleanly).
3. **PostgreSQL container restart** (`docker compose restart postgres`): **PASS**.

## 5. Browser UI Verification Through Nginx (`http://localhost:8080`)

Verified via Chromium DevTools against persisted data with **0 new Gemini API calls**, **0 console errors/warnings**, and **29/29 network requests returning `200`/`304`**:
- **Login (`/login`)**: PASS
- **Dashboard (`/`)**: PASS — confirmed live PostgreSQL-derived counts (`1` conversation / `2` messages, `1` resume report at `80%`, `1` interview `0/2`, `1` private knowledge doc + `4` shared docs, `100%` roadmap completion)
- **AI Assistant (`/assistant`)**: PASS — verified persisted SSE stream `"Docker SSE Test"`, `knowledge_retrieval_agent` attribution, and citation chips
- **Resume Intelligence (`/resumes`)**: PASS — verified `80%` Keyword Coverage (`Matched Skills (4)`, `Missing Skills (1)`)
- **Interview Preparation (`/interviews`)**: PASS — verified persisted 2-question session
- **Research & Knowledge Hub (`/knowledge`)**: PASS — verified 1 private + 4 shared documents and executed live semantic search (`"Borealis-404"` -> `cadd6bf6901b_borealis.md (chunk 1/1)`, similarity `0.6058`)
- **Career Roadmap (`/roadmap`)**: PASS — verified `Containerized AI Roadmap` and completed milestone
- **Profile (`/profile`) & Light/Dark Themes**: PASS — verified sidebar toggle between Light (`rgb(248, 250, 252)`) and Dark (`html.dark`, `rgb(2, 6, 23)`)

Screenshots saved in [`docs/phase8/screenshots/`](screenshots).

