# AI Research & Career Assistant

A full-stack, containerized multi-agent AI career engineering and research platform built with **Google ADK (Gemini 2.5 Flash)**, **FastAPI**, **React**, **TypeScript**, **Tailwind CSS**, **PostgreSQL 16**, **ChromaDB**, and **Sentence Transformers**.

> [!NOTE]
> Licensed under the [MIT License](LICENSE). See [`LICENSE_GUIDANCE.md`](LICENSE_GUIDANCE.md) for third-party dependency license compatibility details.

---

## Project Overview

### Problem Statement
Job seekers, engineers, and AI researchers frequently juggle disconnected tools for resume tailoring, technical interview practice, research paper note-taking, and learning roadmaps. Single-prompt chatbots lack persistent progress tracking, multi-user data isolation, verifiable document citations, and transparent skill gap analysis.

### Proposed Solution
This platform integrates a **Google ADK root coordinator and five specialist agents** with a structured **PostgreSQL 16** persistence layer, **SSE streaming**, generalized **PDF/DOCX resume & job-description matching**, rubric-driven **interview preparation**, and an isolated **local hybrid RAG** pipeline (`all-MiniLM-L6-v2` + ChromaDB + lexical keyword fusion) packaged behind an **Nginx + Docker Compose** stack.

---

## Core Features

- **Multi-Agent AI Assistant (SSE Streaming)**: Automatic coordinator delegation or direct selection across five specialists, persistent conversation sessions recovered across backend restarts, Markdown/code rendering, and inline citation chips.
- **Generalized Resume Intelligence**: Section-aware PDF and DOCX extraction with alias normalization and word-boundary skill matching, transparent keyword coverage vs. weighted skill evidence, missing-skill prioritized recommendations, and scanned-PDF detection (explicitly avoiding misleading "ATS score" claims).
- **Interview Preparation & Evaluation**: Role-, difficulty-, and topic-tailored technical/HR questions paired with structured rubric answer feedback (technical correctness, relevance, completeness, clarity, practical understanding) marked as advisory.
- **Research & Knowledge Hub (Private + Shared RAG)**: Per-user isolated private PDF/DOCX/TXT/Markdown indexing with SHA-256 duplicate prevention alongside a shared read-only AI engineering sample knowledge base, hybrid semantic + lexical search, and citation-grounded Q&A treating retrieved chunks as untrusted data.
- **Career Roadmap & Dashboard**: Milestone tracking with saved progress and database-derived analytics (`users`, `resumes`, `conversations`, `interviews`, `knowledge_documents`, `career_roadmaps`, `learning_milestones`).
- **Light & Dark UI**: Responsive sidebar layout across desktop, tablet, and mobile viewports built with React, TypeScript, and Tailwind CSS.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Multi-Agent Orchestration** | Google ADK `2.11.0`, Gemini `2.5 Flash` |
| **RAG & Embeddings** | ChromaDB `1.5.9`, `sentence-transformers==6.3.0` (`all-MiniLM-L6-v2`), CPU PyTorch |
| **Document Parsing** | `pypdf`, `python-docx`, custom regex/alias skill extractor |
| **Backend API & Auth** | Python `3.10`, FastAPI `0.141.1`, Uvicorn, Pydantic v2, `PyJWT`, `bcrypt` |
| **Database & Migrations** | PostgreSQL `16`, SQLAlchemy `2.0.59`, `psycopg[binary]`, Alembic `1.20.1` |
| **Frontend & Reverse Proxy** | React, TypeScript, Vite `6`, Tailwind CSS, Nginx `1.27` Alpine |
| **Containers & CI/CD** | Docker, Docker Compose, GitHub Actions (`backend-ci`, `frontend-ci`, `docker-ci`) |

---

## System & Engineering Diagrams

### 1. Overall System Architecture

```mermaid
flowchart LR
    U["User Browser (React + Vite SPA)"] -->|"HTTP :8080"| NX["Nginx Reverse Proxy (:80)"]
    NX -->|"Static Assets"| SPA["Built React Bundle"]
    NX -->|"/api/* (proxy_buffering off for SSE)"| API["FastAPI Backend (:8000, 1 worker)"]
    API -->|"SQLAlchemy / psycopg"| PG[("PostgreSQL 16 (11 Tables)")]
    API -->|"Per-User Path Isolation"| CH[("ChromaDB + Uploaded Files")]
    API -->|"Local CPU Inference"| ST["all-MiniLM-L6-v2 Embeddings"]
    API -->|"ADK Runner"| ADK["Google ADK Coordinator & 5 Specialists"]
    ADK -->|"HTTPS"| GEM["Gemini 2.5 Flash API"]
```

### 2. Google ADK Multi-Agent Orchestration

```mermaid
flowchart TD
    REQ["Authenticated User Turn / API Request"] --> SVC["AgentService (Locks & PG History Recovery)"]
    SVC -->|"Auto Mode or Manual Selection"| ROOT["root_agent (Coordinator)"]
    ROOT --> A1["career_planning_agent"]
    ROOT --> A2["interview_question_agent"]
    ROOT --> A3["answer_evaluation_agent"]
    ROOT --> A4["resume_intelligence_agent"]
    ROOT --> A5["knowledge_retrieval_agent"]
    A5 -->|"Hybrid Search Tool"| RAG["Local ChromaDB + Lexical Fusion"]
    A4 -->|"Resume Tools"| RES["Parser & JD Matcher"]
```

### 3. Hybrid RAG Pipeline

```mermaid
flowchart TD
    UP["Uploaded PDF / DOCX / TXT / MD"] --> VAL["Extension, Size & Path Sanitization"]
    VAL --> HASH["SHA-256 Deduplication Check in PostgreSQL"]
    HASH -->|"Duplicate"| SKIP["Return skipped_duplicate"]
    HASH -->|"New Document"| PARSE["Text Extraction & Metadata Chunking"]
    PARSE --> EMB["CPU Embeddings (all-MiniLM-L6-v2)"]
    EMB --> STORE["Per-User ChromaDB Collection or Shared Store"]
    Q["User Search Query"] --> SEM["Semantic Vector Top-K + Threshold (>= 0.15)"]
    Q --> LEX["Lexical Keyword Scoring"]
    SEM --> FUSE["Hybrid Score Fusion & De-duplication"]
    LEX --> FUSE
    FUSE --> GUARD["Wrap inside Untrusted Document Delimiters + Cite Sources"]
```

### 4. Resume Analysis Workflow

```mermaid
flowchart LR
    F["Resume Upload (PDF / DOCX)"] --> SEC["Safe User Directory + Scanned-PDF Check"]
    SEC --> EXT["Section-Aware Text & Contact/Project Extraction"]
    EXT --> SK["Alias-Normalized, Word-Boundary Skill Detector"]
    JD["Target Job Title & Description"] --> MATCH["Required / Preferred Skill Matcher"]
    SK --> MATCH
    MATCH --> OUT["Keyword Coverage % + Skill Evidence + Missing Skill Priorities (Non-ATS Advisory)"]
```

### 5. Authentication & Multi-User Authorization

```mermaid
sequenceDiagram
    participant C as Client (React SPA)
    participant N as Nginx Proxy
    participant F as FastAPI Auth / Deps
    participant DB as PostgreSQL 16

    C->>N: POST /api/auth/register or /login
    N->>F: Forward request (rate-limited per client IP)
    F->>DB: Lookup user & verify bcrypt password hash
    DB-->>F: User record
    F-->>C: HS256 JWT Access Token (Cache-Control: no-store)
    C->>N: Protected API Request + Authorization: Bearer <JWT>
    N->>F: Forward request
    F->>F: Verify JWT signature, exp, and sub
    F->>DB: Filter every query by user_id == current_user.id
    DB-->>C: Isolated user resources (404 on cross-user IDs)
```

### 6. Docker Compose Deployment Architecture

```mermaid
flowchart TD
    HOST["Host Loopback (127.0.0.1)"] -->|":8080"| FE["frontend (nginx:1.27-alpine)"]
    HOST -->|":8001 (Debug Only)"| BE["backend (python:3.10-slim, non-root appuser)"]
    FE -->|"career_internal:8000"| BE
    BE -->|"career_internal:5432 (career_app non-superuser)"| DB["postgres (postgres:16-alpine)"]
    DB --> V1[("postgres_data")]
    BE --> V2[("app_storage")]
    BE --> V3[("shared_vector_store")]
    BE --> V4[("hf_cache")]
```

### 7. Database Entity Relationships

```mermaid
erDiagram
    users ||--o| user_profiles : "has"
    users ||--o{ conversations : "owns"
    conversations ||--o{ messages : "contains"
    users ||--o{ resumes : "uploads"
    resumes ||--o{ resume_analysis_reports : "analyzed_by"
    users ||--o{ interview_sessions : "starts"
    interview_sessions ||--o{ interview_answers : "evaluates"
    users ||--o{ knowledge_documents : "indexes"
    users ||--o{ career_roadmaps : "creates"
    career_roadmaps ||--o{ learning_milestones : "tracks"
```

---

## Containerized Application Screenshots

All screenshots below were captured directly from the running Docker Compose + Nginx deployment at `http://localhost:8080` using a synthetic verification account:

| Dashboard | AI Assistant (Cited SSE) |
| --- | --- |
| ![Dashboard](docs/phase8/screenshots/docker_dashboard.png) | ![AI Assistant](docs/phase8/screenshots/docker_assistant.png) |

| Resume Intelligence | Knowledge Hub (Private + Shared RAG) | Dark Theme & Profile |
| --- | --- | --- |
| ![Resume Intelligence](docs/phase8/screenshots/docker_resume.png) | ![Knowledge Hub](docs/phase8/screenshots/docker_knowledge.png) | ![Dark Theme](docs/phase8/screenshots/docker_dark_theme.png) |

---

## Quick Start (Docker Compose — Recommended)

### 1. Generate Local Environment Secrets

```powershell
# PowerShell helper (creates gitignored .env.docker with strong random JWT & DB secrets)
.\docker\setup_docker_env.ps1
```
*(Or copy [`.env.docker.example`](.env.docker.example) to `.env.docker` and populate all `replace-with-*` secrets manually.)*

### 2. Build & Start Containers

On Windows PowerShell, ensure Docker binaries are on `PATH` if `docker-credential-desktop` is in `C:\Program Files\Docker\Docker\resources\bin`:

```powershell
$env:PATH = "C:\Program Files\Docker\Docker\resources\bin;$env:PATH"
docker compose --env-file .env.docker up -d --build --wait
```

- **Web Application (Nginx):** `http://localhost:8080`
- **Backend Health Endpoint (Direct Debug):** `http://127.0.0.1:8001/api/health`
- **Nginx Proxy Health Check:** `http://127.0.0.1:8080/nginx-health`

### 3. Safe Stop & Shutdown (Preserves Data Volumes)

```powershell
docker compose --env-file .env.docker down
```

---

## Local Development Setup (Without Docker)

1. **Backend virtual environment (`Python 3.10`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   cd backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   cd ..
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Frontend dev server (`Node 22`):**
   ```powershell
   cd frontend
   npm ci
   npm run dev -- --port 5173
   ```

---

## API Overview

Interactive OpenAPI/Swagger docs are served at `/docs` on the backend debug port (`http://127.0.0.1:8001/docs`):
- **Health**: `GET /api/health`
- **Auth & Profile**: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `GET/PUT /api/profile`
- **AI Assistant & History**: `GET/POST /api/conversations`, `GET/DELETE /api/conversations/{conversation_id}`, `POST /api/conversations/{conversation_id}/messages/stream` (SSE)
- **Resume Intelligence**: `GET /api/resumes`, `POST /api/resumes/upload`, `POST /api/resumes/analyze`, `GET /api/resumes/reports`, `DELETE /api/resumes/{resume_id}`
- **Interview Prep**: `GET/POST /api/interviews`, `GET/DELETE /api/interviews/{session_id}`, `POST /api/interviews/{session_id}/answers`
- **Knowledge Hub (RAG)**: `GET /api/knowledge/documents`, `GET /api/knowledge/shared`, `POST /api/knowledge/documents/upload`, `POST /api/knowledge/search`, `POST /api/knowledge/ask`, `POST /api/knowledge/reindex`, `DELETE /api/knowledge/documents/{document_id}`
- **Career Roadmap & Dashboard**: `GET/POST /api/roadmaps`, `POST /api/roadmaps/generate`, `POST /api/roadmaps/{roadmap_id}/milestones`, `PATCH /api/roadmaps/milestones/{milestone_id}`, `DELETE /api/roadmaps/{roadmap_id}`, `GET /api/dashboard/summary`

---

## Testing & Evaluation Results

### Automated Regression Suite (Offline / Mocked LLMs)
- **Core + Phase 5 RAG + Phase 7 Resume/Agent Eval (`unittest`)**: `21 / 21` passed
- **FastAPI Backend + Security Suite (`pytest`)**: `10 / 10` passed
- **Python Dependencies (`pip check`)**: `No broken requirements found.`
- **Frontend Tests (`vitest`)**: `4 / 4` passed (`35 / 35` automated tests total)
- **TypeScript (`tsc --noEmit`) & Vite Production Build**: Passed (`dist/assets/index-*.js 435.35 kB`, `gzip: 128.67 kB`)

### Phase 7 Evaluation Metrics & Scope Disclaimers

All benchmarks are preserved under [`docs/phase7/`](docs/phase7/PHASE7_IMPLEMENTATION_REPORT.md):
- **Resume Skill Extraction**: Micro Precision `1.0`, Recall `1.0`, F1 `1.0` (`TP=63, FP=0, FN=0`) — **Caveat:** measured on eight manually constructed synthetic candidate profiles, not an external real-world corpus.
- **Hybrid RAG Retrieval (K=3)**: Improved Precision@3 from `0.6786` to `0.7024`, Recall@3 from `0.9583` to `0.9702`, MRR from `0.9821` to `1.0`, and Hit Rate@3 `1.0` with `1.0` Citation Integrity and `29.23 ms` median latency (`33.86 ms` p95) — **Caveat:** measured across 32 manually labeled queries against the local knowledge corpus.
- **Deterministic Routing Evaluation**: `32 / 32` (`1.0`) — **Caveat:** evaluates deterministic routing helper logic (`classify_routing_intent`), which is distinct from non-deterministic live Gemini delegation accuracy.
- **Important Testing Limitation**: Automated unit/integration suites mock Gemini LLM responses and do not guarantee bug-free behavior across arbitrary edge-case prompts or upstream model changes.

---

## Security Mechanisms & Known Limitations

- **Implemented Controls**: `bcrypt` password hashing, HS256 JWT validation, production secret length guard (`JWT_SECRET_KEY >= 32` chars), rate limiting on auth/AI routes, upload filename & path traversal sanitization, SQL/vector per-user isolation, non-superuser PostgreSQL role (`career_app`) hidden on an internal Docker network, and untrusted document content delimiters. See [`docs/phase8/PRODUCTION_SECURITY_REPORT.md`](docs/phase8/PRODUCTION_SECURITY_REPORT.md).
- **Known Limitations & Future Improvements**:
  - `WEB_CONCURRENCY=1` is required while ADK `InMemoryRunner`, sliding-window rate limiting, conversation locks, and embedded ChromaDB run in-process (horizontal scaling requires Redis + client-server vector DB or `pgvector`).
  - Access tokens are currently stored in `localStorage` rather than `HttpOnly` cookies.
  - Public deployments require an external TLS/HTTPS proxy (e.g., Caddy or cloud load balancer) in front of Nginx.
  - GitHub Actions CI workflows ([`.github/workflows/`](.github/workflows)) have been authored and locally mirrored, but have not yet executed on GitHub Actions runners pending repository push.

---

## Documentation Index

- [`docs/phase7/PHASE7_IMPLEMENTATION_REPORT.md`](docs/phase7/PHASE7_IMPLEMENTATION_REPORT.md) — Resume, RAG, Routing, Security & Latency Evaluations
- [`docs/phase8/PHASE8_IMPLEMENTATION_REPORT.md`](docs/phase8/PHASE8_IMPLEMENTATION_REPORT.md) — Phase 8 Master Report, File Inventory & Gemini Usage Summary
- [`docs/phase8/DOCKER_DEPLOYMENT_GUIDE.md`](docs/phase8/DOCKER_DEPLOYMENT_GUIDE.md) — Container Architecture, Volumes & Commands
- [`docs/phase8/CONTAINER_VERIFICATION_REPORT.md`](docs/phase8/CONTAINER_VERIFICATION_REPORT.md) — Docker E2E, Persistence & Browser Verification
- [`docs/phase8/PRODUCTION_SECURITY_REPORT.md`](docs/phase8/PRODUCTION_SECURITY_REPORT.md) — Security Controls & Public Deployment Checklist
- [`docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md`](docs/phase8/BACKUP_AND_RECOVERY_GUIDE.md) — Coordinated PostgreSQL + ChromaDB Backup/Restore
- [`docs/phase8/CI_CD_GUIDE.md`](docs/phase8/CI_CD_GUIDE.md) — GitHub Actions Workflows (`backend-ci`, `frontend-ci`, `docker-ci`)
- [`docs/phase8/CLOUD_DEPLOYMENT_COMPARISON.md`](docs/phase8/CLOUD_DEPLOYMENT_COMPARISON.md) — Cloud Provider Cost, RAM & Persistent Storage Analysis
- [`docs/phase8/PORTFOLIO_AND_INTERVIEW_GUIDE.md`](docs/phase8/PORTFOLIO_AND_INTERVIEW_GUIDE.md) — Portfolio Pitch, Demo Scripts & 32 Technical Q&As

