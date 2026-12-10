# Production Security Report

## 1. Secret Management & Production Config Validation

- All runtime secrets (`JWT_SECRET_KEY`, `DATABASE_URL`, `POSTGRES_PASSWORD`, `APP_DB_PASSWORD`, `GOOGLE_API_KEY`) are supplied through environment variables or gitignored `.env*` files.
- `backend/app/core/config.py` includes a Pydantic `model_validator` that refuses application startup when `ENVIRONMENT=production` if `JWT_SECRET_KEY` is shorter than `32` characters or uses a known placeholder substring (`change-me`, `replace-with`, `dev-secret`, `insecure`).
- `.gitignore` and `.dockerignore` exclude `.env`, `.env.*` (except templates), `backend_storage/`, `career_assistant/.adk/`, `career_assistant/vector_store/`, `.venv/`, `node_modules/`, and test artifacts.
- `git` repository status: No `.git` history exists yet in the workspace root (`git init` not yet run / nothing pushed), confirming zero committed credentials in Git history.

## 2. Authentication, Password Hashing & Token Handling

- **Password hashing**: `bcrypt` via `backend/app/core/security.py` (`hash_password`, `verify_password`) with minimum length enforcement (`>= 8` characters).
- **JWT tokens**: HS256 signed JWTs (`PyJWT`) containing `sub`, `iat`, and `exp` (`access_token_expire_minutes` configurable, default from settings), validated on protected routes with explicit handling for missing subject, `ExpiredSignatureError`, and `InvalidTokenError`.
- **Auth response caching**: Middleware in `backend/app/main.py` attaches `Cache-Control: no-store` on `/api/auth*` responses.
- **Token storage trade-off**: The React SPA currently stores the JWT in browser `localStorage` and sends `Authorization: Bearer <token>` headers. This supports cross-tab persistence and straightforward FastAPI integration, at the trade-off that XSS vulnerabilities could read `localStorage`. Moving to `HttpOnly; Secure; SameSite=Lax` cookies is documented as a future hardening improvement when deployed behind an HTTPS domain.

## 3. API, File Upload, Path Traversal & Nginx Hardening

- **CORS**: Explicit allowlist (`settings.cors_origins`) with `allow_credentials=True` and explicit allowed methods (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`) and headers (`Authorization`, `Content-Type`). Configured in `.env.docker.example` to `["http://localhost:8080","http://127.0.0.1:8080"]` rather than wildcard `*`.
- **Request size limits**: `security_and_size_middleware` rejects non-multipart JSON bodies exceeding `settings.max_json_body_bytes` with HTTP `413` (`payload_too_large`). Nginx enforces `client_max_body_size 12m` on uploaded payloads.
- **Security headers**: Both Nginx (`frontend/nginx.conf`) and FastAPI (`backend/app/main.py`) emit:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
- **File upload & path traversal controls**:
  - `sanitize_filename()` rejects null bytes, `..`, leading `/` or `\`, and `:` characters with HTTP `400` (`invalid_filename`).
  - `resolve_safe_user_path()` isolates files per `user_id` directory inside `STORAGE_ROOT` and verifies containment via `.resolve()`.
- **Database least privilege & network isolation**:
  - In `docker-compose.yml`, PostgreSQL 16 listens only on the internal `career_internal` Docker bridge network (`5432/tcp` is not published to the host).
  - Application traffic connects as non-superuser role `career_app` (`docker/postgres/init-app-user.sh`).

## 4. Rate Limiting & Multi-Worker Constraints

- `backend/app/core/rate_limit.py` provides `SlidingWindowRateLimiter` keyed per client IP / forwarded header (`limit_auth_requests`, `limit_ai_requests`), configurable via `AUTH_RATE_LIMIT_PER_MINUTE` and `AI_RATE_LIMIT_PER_MINUTE`.
- **Multi-worker limitation**: Because ADK `InMemoryRunner`, per-conversation `asyncio` locks, `SlidingWindowRateLimiter`, and embedded ChromaDB all live in-process, `docker-compose.yml` explicitly locks `WEB_CONCURRENCY=1`. Scaling horizontally across multiple workers or replicas requires moving session storage, rate limiting, and locks to Redis plus running ChromaDB in client-server mode (or migrating vectors to `pgvector`).

## 5. Multi-User Data Isolation & Prompt Injection Controls

- **Application-layer isolation**: All user resources (`conversations`, `resumes`, `resume_reports`, `interview_sessions`, `knowledge_documents`, `roadmaps`, `milestones`) filter on `user_id == current_user.id`. Private ChromaDB vector stores are partitioned into per-user storage directories under `/app/data/storage/vector_stores/<user_id>`, while the sample knowledge base remains read-only in `SHARED_VECTOR_STORE_DIR`.
- **Verified inside Docker**: Account B (`docker.bob@example.com`) received `0` results searching Account A's private `"Project Borealis-404"` document and received HTTP `404` when attempting to read or delete Account A's conversation, report, or document IDs.
- **Untrusted RAG context**: Retrieved document excerpts are wrapped as untrusted reference content rather than executable system instructions. Remaining risk: as with all LLM systems, subtle indirect prompt injection in user-uploaded documents can still attempt to influence surface phrasing, though application-layer user filtering and non-privileged tool boundaries prevent cross-tenant data access or filesystem/DB escapes.

## 6. Public Deployment Security Checklist

Before exposing this stack to the public internet:
1. Terminate **HTTPS/TLS** (Caddy, Certbot/Nginx, or platform TLS edge). Do not serve plaintext HTTP over public networks.
2. Restrict `CORS_ORIGINS` strictly to your HTTPS production domain.
3. Ensure `.env.docker` is excluded from Git and images, and rotate development test secrets.
4. Set spending caps and quota alerts on `GOOGLE_API_KEY`.
5. Keep debug host port `8001` disabled (`ports:` removed on `backend`) in internet-facing deployments so all traffic enters through the reverse proxy.

