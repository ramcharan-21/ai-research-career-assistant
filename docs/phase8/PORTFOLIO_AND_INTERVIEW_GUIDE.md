# Portfolio and Interview Guide

## 1. Professional Project Description

Built a containerized, multi-user **AI Research & Career Assistant** powered by **Google ADK (Gemini 2.5 Flash)**, **FastAPI**, **React/TypeScript/Tailwind CSS**, **PostgreSQL 16**, and a local **hybrid RAG pipeline** (`sentence-transformers` `all-MiniLM-L6-v2` + **ChromaDB** + BM25/keyword fusion). The system coordinates five specialist AI agents (Career Planning, Interview Question Generation, Rubric-Based Answer Evaluation, Resume Intelligence, and Knowledge Retrieval) behind JWT authentication, SSE streaming, strict per-user SQL and vector-store isolation, and reproducible Docker Compose + GitHub Actions CI workflows.

## 2. Concise Resume Bullet Points

1. Architected a full-stack multi-agent AI career and research platform using **Google ADK**, **FastAPI**, **React/TypeScript**, and **PostgreSQL 16** (11 tables via SQLAlchemy + Alembic) featuring real-time SSE chat streaming and JWT-authenticated multi-tenant data isolation.
2. Engineered a local **hybrid RAG pipeline** (`all-MiniLM-L6-v2` embeddings + **ChromaDB** + lexical fusion) with per-user private vector isolation, SHA-256 duplicate prevention, and deterministic evaluation achieving **97.02% Recall@3** and **1.00 MRR** across 32 labeled queries (median retrieval latency **29.23 ms**).
3. Built a generalized **Resume Intelligence** & job matching engine supporting PDF/DOCX extraction and skill-alias normalization (**1.00 F1** on 8 synthetic profiles), packaged the stack with non-root multi-stage **Docker** images, **Nginx** SSE reverse-proxying, and **GitHub Actions** CI/CD workflows.

## 3. GitHub Repository Description (Short About Line)

`Full-stack multi-agent AI Research & Career Assistant built with Google ADK (Gemini 2.5 Flash), FastAPI, React, TypeScript, PostgreSQL, and local hybrid RAG (ChromaDB + Sentence Transformers), containerized with Docker Compose.`

## 4. LinkedIn Project Announcement Draft

I've been building an **AI Research & Career Assistant** to go beyond single-prompt chatbots into a measurable, containerized full-stack AI system.

Key technical components I implemented and evaluated:
- **Multi-Agent Orchestration (Google ADK + Gemini 2.5 Flash):** A root coordinator delegating across five specialists (Career Roadmap, Interview Prep, Rubric-based Answer Evaluation, Resume Intelligence, and Cited Knowledge Retrieval) over FastAPI + SSE streaming.
- **Hybrid Local RAG (ChromaDB + `all-MiniLM-L6-v2`):** Per-user isolated private vector stores alongside a shared read-only knowledge base, achieving 97.02% Recall@3 and 1.00 Citation Integrity on a 32-query evaluation dataset.
- **Generalized Resume & JD Matching:** Alias-aware PDF/DOCX skill extraction (1.00 F1 across 8 synthetic candidate profiles) distinguishing transparent keyword coverage from weighted scoring without fabricating "ATS scores."
- **Production Packaging & Security:** PostgreSQL 16 + Alembic migrations, JWT authentication, rate limiting, Nginx reverse proxy with unbuffered SSE streaming, non-root CPU-only Docker images, and GitHub Actions CI.

Feedback and architecture discussions are always welcome!

## 5. Demonstration Scripts

### Two-Minute Elevator Demo Script
- **0:00–0:25 (Problem & Stack):** Introduce the goal: candidates and researchers juggle resumes, interview prep, study docs, and scattered career notes without grounded memory or privacy isolation. Briefly cite Google ADK, FastAPI, React/TS, PostgreSQL 16, and ChromaDB running inside Docker Compose via Nginx.
- **0:25–0:55 (Dashboard & Resume Intelligence):** Show live PostgreSQL-backed counts on the Dashboard, then upload a resume and job description on Resume Intelligence. Highlight section-aware parsing, keyword match percentage vs. transparent missing-skill recommendations.
- **0:55–1:30 (Knowledge Hub & Grounded SSE Chat):** Upload a Markdown/PDF note in Knowledge Hub (showing SHA-256 duplicate prevention and private vs. shared library separation). Open AI Assistant and stream an SSE response grounded in the knowledge base with inline source citations.
- **1:30–2:00 (Interview Rubric, Roadmap & Wrap-Up):** Briefly show structured interview rubric feedback + Career Roadmap milestone persistence, noting full automated test and evaluation discipline (35/35 offline unit/integration tests + RAG/resume benchmarks).

### Five-Minute Technical Deep Dive Script
1. **System Architecture (1 min):** Walk through Nginx `:8080` -> FastAPI `:8000` -> PostgreSQL 16 (`career_app` non-superuser role) + `/app/data` persistent volumes (`storage`, `shared_vector_store`, `hf_cache`). Explain `WEB_CONCURRENCY=1` due to ADK `InMemoryRunner`, per-conversation asyncio locks, in-memory rate limiter, and embedded ChromaDB.
2. **Google ADK Multi-Agent Design (1 min):** Explain root coordinator vs. 5 specialists, avoiding incompatible Gemini tool mixing (Google Search grounding isolation), and reconstructing context from PostgreSQL after backend restarts.
3. **Hybrid RAG & Isolation (1 min):** Walk through chunking, SHA-256 hash dedup, semantic + lexical fusion, `<untrusted_document_content>` boundary, and 32-query offline benchmark (`Recall@3 97.02%`, `MRR 1.0`).
4. **Generalized Resume Intelligence (1 min):** Explain moving away from candidate-specific extraction to alias-normalized, word-boundary skill matching evaluated across 8 synthetic profiles (`F1 1.0`).
5. **Security, CI/CD & Trade-offs (1 min):** Cover `bcrypt`, JWT validation, `JWT_SECRET_KEY` production length validator, path traversal sanitization, `pg_dump`/`pg_restore` non-superuser backup test, GitHub Actions CI without real Gemini keys, and honest scaling path (Redis + client-server vector DB).

---

## 6. Architecture Explanation for Interviews

"The frontend is a React + TypeScript + Tailwind SPA served by Nginx on port 80/8080. Nginx terminates `/api/` requests, enforces size and security headers, disables proxy buffering (`proxy_buffering off`) so FastAPI SSE token streams flush immediately, and forwards requests over an internal Docker network to FastAPI. FastAPI authenticates requests using HS256 JWTs and scopes every PostgreSQL query (11 SQLAlchemy/Alembic tables) and ChromaDB collection directory strictly to `current_user.id`. When a user sends a chat message, FastAPI acquires a per-conversation lock, reconstructs recent PostgreSQL history into an ADK session if the in-memory runner restarted, invokes the Google ADK root coordinator (or a user-selected specialist), persists the assistant turn, and streams events via SSE. Documents uploaded to the Knowledge Hub are checked for SHA-256 duplication, parsed locally (PDF/DOCX/TXT/MD), chunked, embedded on CPU using `all-MiniLM-L6-v2` (zero Gemini embedding spend), and stored inside the user's isolated ChromaDB directory."

---

## 7. 32 Project-Specific Technical Interview Questions & Answers

1. **Why use Google ADK with a root coordinator and five specialist agents instead of one giant system prompt?**
   Modularizing responsibilities keeps prompts focused, prevents rubric formatting from polluting RAG synthesis, lets users manually target a specialist or rely on automatic routing, and simplifies isolated unit testing of tool functions.
2. **How do you prevent ADK `InMemoryRunner` from losing context when the backend container restarts?**
   All conversations and messages are persisted in PostgreSQL (`conversations` and `messages` tables). On cache miss after restart, the agent service reconstructs recent bounded history from PostgreSQL before invoking the ADK runner.
3. **Why did you enforce `WEB_CONCURRENCY=1` in the initial Docker deployment?**
   Four stateful components currently run in-process: ADK `InMemoryRunner`, per-conversation `asyncio` locks, `SlidingWindowRateLimiter`, and embedded file-backed ChromaDB. Multiple OS worker processes would fragment sessions/rate limits and risk SQLite/HNSW lock contention on Chroma files.
4. **How would you scale this backend horizontally beyond one worker?**
   Move rate limiting and per-conversation locks to Redis, migrate ADK session state to a persistent DB-backed session service, and move ChromaDB to client-server mode (or migrate vectors into PostgreSQL with `pgvector`).
5. **Why run `all-MiniLM-L6-v2` locally on CPU instead of calling a Gemini embedding API?**
   Local embeddings eliminate recurring embedding API quota/cost, lower warm semantic search latency (~27–29 ms median locally), and allow offline/CI RAG indexing and retrieval testing without network access or live keys.
6. **Why did you install CPU-only PyTorch in `backend/Dockerfile`?**
   Default PyTorch wheels bundle large CUDA runtime libraries that inflate Docker images by multiple gigabytes even on CPU-only hosts. Installing from `--index-url https://download.pytorch.org/whl/cpu` keeps the full Python + ML + FastAPI backend image at `2.45 GB`.
7. **How does your hybrid RAG retrieval differ from baseline semantic search, and what did benchmarks show?**
   Adding lexical keyword matching + a minimum similarity threshold (`0.15`) to semantic ChromaDB search improved `Precision@3` from `0.6786` to `0.7024`, `Recall@3` from `0.9583` to `0.9702`, and `MRR` from `0.9821` to `1.00` on our 32-query local benchmark, adding <2 ms median latency (`27.41 ms` -> `29.23 ms`).
8. **What are the caveats on those RAG and Resume evaluation numbers?**
   They were measured on manually constructed local evaluation datasets (32 queries for RAG; 8 synthetic profiles for resumes), not real-world enterprise traffic, and deterministic routing checks (`32/32`) test our routing intent logic rather than live Gemini delegation variability.
9. **How do you guarantee User B cannot retrieve User A's private knowledge documents via RAG?**
   Isolation is enforced in application code, never via LLM prompts alone: each user's files and ChromaDB SQLite/HNSW vector store live under `/app/data/storage/vector_stores/<user_id>`, and shared sample documents live in a separate read-only directory. Cross-user access checks return `404`.
10. **How do you defend against indirect prompt injection hidden inside an uploaded PDF?**
    Retrieved chunks are wrapped inside untrusted data delimiters (`<untrusted_document_content>`), tool execution never exposes arbitrary shell/filesystem/DB access to the LLM, and authorization/isolation happens in FastAPI + SQLAlchemy before and after retrieval.
11. **How do you prevent duplicate document uploads from creating duplicate embeddings in ChromaDB?**
    Each uploaded document is hashed (SHA-256) per user (`user_id` + hash check in PostgreSQL); re-uploading identical bytes under another filename returns `status: skipped_duplicate` without re-chunking or adding duplicate Chroma vectors.
12. **How do you prevent false skill matches like matching `Java` inside `JavaScript` or `C` inside ordinary English words?**
    `resume_parser` / skill matching uses alias normalization alongside regex word-boundary checks (handling symbols like `C++`, `C#`, `.NET`) rather than naive substring `in` matching.
13. **Why explicitly avoid calling the resume match score an "ATS Score"?**
    Real Applicant Tracking Systems vary wildly across vendors and evaluate formatting, recruiter filters, and job history context. Presenting transparent keyword coverage (matched/missing explicit skills) plus clearly labeled weighted matching avoids misleading candidates.
14. **How do you handle scanned image-only PDFs uploaded to Resume Intelligence or Knowledge Hub?**
    Instead of silently producing empty 0-skill reports or empty vectors, the PDF extractor detects zero extractable text and returns an explicit, informative validation error telling the user text extraction failed (e.g., scanned PDF).
15. **Why does Nginx set `proxy_buffering off` on `/api/`?**
    By default Nginx buffers upstream HTTP responses before flushing bytes to clients, which breaks real-time Server-Sent Events (SSE) token streaming and stalls `event: token` delivery until stream completion.
16. **Why did you set `client_max_body_size 12m` in Nginx alongside FastAPI's JSON body limit?**
    Uploads (PDF/DOCX up to 10 MB plus multipart overhead) go through Nginx before reaching FastAPI; Nginx's default `1m` cap would reject valid resume uploads with HTTP `413` before FastAPI sees them, while JSON routes keep FastAPI's tighter middleware size cap.
17. **What happens during container startup to avoid race conditions between PostgreSQL and FastAPI?**
    `docker-compose.yml` uses `depends_on: postgres: condition: service_healthy` (running `pg_isready -U career_app -d career_assistant`), and `backend/entrypoint.sh` runs `alembic upgrade head` automatically before starting Uvicorn.
18. **Why does PostgreSQL use a dedicated non-superuser role `career_app` inside Docker?**
    Principle of least privilege: if the backend application process were ever compromised or suffered SQL logic flaws, a non-superuser role cannot modify cluster-level configs, read arbitrary host files via `COPY PROGRAM`, or bypass database ownership boundaries.
19. **What nuance did you discover when testing `pg_dump` / `pg_restore` as non-superuser `career_app`?**
    Database initialization scripts executed by `postgres` (`ALTER DEFAULT PRIVILEGES FOR ROLE postgres ...`) cause standard `pg_dump` archives to include ACL/ownership statements that fail under non-superuser `pg_restore`. Adding `--no-owner --no-acl` allows clean, zero-error restores under `career_app`.
20. **How do you keep PostgreSQL data consistent with uploaded files and ChromaDB during backups?**
    Capture `pg_dump` and a compressed tar archive of `/app/data/storage` and `/app/data/shared_vector_store` together—ideally with `backend` briefly stopped—so SQL metadata IDs and filesystem/Chroma paths never drift apart.
21. **How does production config validation prevent deploying insecure defaults?**
    `backend/app/core/config.py` includes a `model_validator` that raises a startup `ValueError` when `ENVIRONMENT=production` if `JWT_SECRET_KEY` is under 32 characters or matches placeholder strings like `replace-with` or `dev-secret`.
22. **Why store JWT in `localStorage` right now, and what is the security trade-off?**
    `localStorage` is simple for SPA + bearer API separation across ports in local dev, but is readable by JavaScript if XSS ever occurred. Although Markdown output is sanitized cleanly on the frontend, switching to `HttpOnly; Secure; SameSite=Lax` cookies is recommended for hardened public production.
23. **How do you prevent breaking non-AI application modules when Gemini API quota runs out or returns 429/5xx?**
    Transient errors use bounded exponential backoff retries while permanent quota/auth errors fail fast without infinite retries or partial/duplicate message writes in PostgreSQL; meanwhile Resume Parsing/Matching, RAG search, Dashboards, Roadmaps, and History remain 100% functional without Gemini.
24. **Why avoid Google Search tool mixing with function tools in a single ADK request?**
   The installed Gemini / Google ADK toolchain enforces compatibility constraints when combining built-in grounding/search tools with custom Python function tools in one agent call; keeping specialist scopes cleanly separated avoids runtime tool-schema errors.
25. **How did you prevent Windows PostgreSQL (`5432`) and Docker PostgreSQL from colliding?**
   Inside Docker Compose, PostgreSQL listens only on the internal `career_internal` bridge network with no host `ports:` binding, while Nginx exposes `:8080` and backend debug exposes `127.0.0.1:8001`. This keeps native Windows PostgreSQL completely untouched and prevents public DB exposure.
26. **Why does the backend Dockerfile run `pip install --upgrade pip` before installing dependencies?**
   `python:3.10-slim-bookworm` includes `pip 23.0.1`, which fails parsing modern PEP 625 wheel metadata (such as `typing_extensions` pulled by PyTorch). Upgrading `pip` first makes CPU wheel installation reproducible.
27. **How does the app share sample knowledge documents automatically in a fresh container?**
   When the `shared_vector_store` volume starts empty, `RAGService.list_shared_sample_documents()` automatically triggers first-boot indexing from `SHARED_KNOWLEDGE_BASE_DIR` into `SHARED_VECTOR_STORE_DIR` using the same SHA-256 duplicate-safe pipeline.
28. **Why does GitHub Actions CI run completely offline without needing a `GEMINI_API_KEY`?**
   We treat LLM generation as an external boundary: backend `pytest`, core `unittest`, Alembic migrations against a `postgres:16-alpine` service container, Vitest/TSC/Vite build, and Docker Compose health checks all use mocked ADK responses and deterministic fixtures.
29. **Why were Render Free and Railway Free disqualified as cloud hosting targets in Phase 8.7?**
   Loading CPU PyTorch, `all-MiniLM-L6-v2`, FastAPI, and ChromaDB already uses ~400–426 MiB idle and spikes past 512 MiB during PDF ingestion/embedding—exceeding 512 MB free RAM limits—while free tiers either lack persistent volumes for ChromaDB (`Render Free`) or delete/sleep DBs (`Render` 30-day Postgres expiry, `Railway Free` 5–10 min sleep).
30. **What happens if a user deletes a Knowledge Document—could stale chunks linger in semantic search?**
    Deletion removes chunks matching that document ID from the user's ChromaDB collection alongside deleting the PostgreSQL row and file on disk, keeping search results consistent with active documents.
31. **How did you resolve Windows line-ending (`CRLF`) bugs in Linux Docker containers?**
    Shell scripts mounted or copied into Alpine/Debian containers (`backend/entrypoint.sh`, `docker/postgres/init-app-user.sh`) are stripped of `\r` in `setup_docker_env.ps1` and via `sed -i 's/\r$//'` inside `backend/Dockerfile`, preventing `/bin/sh^M: bad interpreter` boot failures.
32. **What security headers did you configure in both Nginx and FastAPI?**
    `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, plus `Cache-Control: no-store` on `/api/auth*` endpoints.

