# Phase 7.4 — Security Testing & Hardening Report

## Implemented Controls

- **Authentication & Authorization:**
  - `bcrypt` salted password hashing (`backend/app/core/security.py`), HS256 JWT signature & expiration validation (`PyJWT`), environment-based `JWT_SECRET_KEY`, and strict `user_id` ownership checks on all database queries and storage paths.
  - **Token Storage Trade-off:** The SPA currently stores the JWT in `localStorage` (`career_assistant_token`) for Bearer header auth. While immune to classic CSRF, `localStorage` is readable by injected JavaScript if an XSS vulnerability existed; we mitigated XSS in Markdown rendering (`skipHtml={true}` + URL scheme allowlist blocking `javascript:`/`data:`), and recommend migrating to `HttpOnly; Secure; SameSite=Lax` cookies in a future deployment behind HTTPS.
- **API Hardening (`backend/app/main.py`, `backend/app/core/rate_limit.py`, `backend/app/core/exceptions.py`):**
  - Sliding-window rate limiting on auth routes (`20/min` default) and expensive AI endpoints (`30/min` default), returning HTTP `429` with `Retry-After`.
  - Non-multipart JSON body size limit (`1 MB` default) and upload size limit (`10 MB` default, HTTP `413`).
  - Restricted CORS methods (`GET, POST, PUT, PATCH, DELETE, OPTIONS`) and headers (`Authorization, Content-Type`).
  - Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Cache-Control: no-store` on `/api/auth/*`).
  - Automatic error redaction (`redact_sensitive_text`, `sanitize_public_error`) scrubbing `AIza...` keys, `postgresql+psycopg://...` DSNs, and local Windows paths.
  - Path traversal rejection (`sanitize_filename`, `resolve_safe_user_path`) and upload extension allowlists.
- **Gemini API Reliability & Prompt Injection Defense:**
  - Permanent errors (quota exhaustion, `401`/`403` auth errors) fail fast without retries; transient network/timeout errors retry up to 2 times with exponential backoff (`0.5s`, `1.0s`) and a `45s` per-call timeout.
  - Failed SSE runs never persist corrupt assistant message rows, and non-AI features remain functional during Gemini outages.
  - User data isolation and cross-user access prevention are enforced in SQL queries, JWT dependencies, and isolated per-user ChromaDB collections—not solely in LLM prompts.

## Remaining Prompt Injection Risks

- No LLM prompt guardrail can mathematically guarantee 100% immunity to indirect prompt injection inside text an authenticated user uploads into their **own** private knowledge base; however, application-layer boundaries ensure an injected document cannot read other users' records, execute OS commands, or extract backend secrets/API keys.

