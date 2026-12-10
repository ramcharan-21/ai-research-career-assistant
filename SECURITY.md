# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in this repository (for example, broken authentication, cross-user data leakage, path traversal, XSS, or prompt injection leading to unauthorized data access), please report it privately rather than opening a public GitHub issue with exploit details.

Include:
1. A description of the vulnerability and affected endpoint or module.
2. Minimal steps to reproduce locally.
3. Any suggested mitigation or patch.

## Security Boundaries & Design Principles

- **Secrets Management**: API keys (`GEMINI_API_KEY`), JWT signing keys (`JWT_SECRET_KEY`), and database credentials (`DATABASE_URL`, `POSTGRES_PASSWORD`) must only be supplied via environment variables or gitignored local `.env` files. Production config enforces `len(JWT_SECRET_KEY) >= 32` and rejects placeholder strings.
- **Authentication & Isolation**: Passwords are hashed using `bcrypt` with per-user salts (`backend/app/core/security.py`). Protected routes require valid HS256 Bearer JWTs and scope every SQLAlchemy query and ChromaDB metadata filter (`owner_id` / per-user collection path) to `current_user.id`.
- **Untrusted Document Handling**: Uploaded PDFs, DOCX, TXT, and Markdown files are validated by extension, magic-byte/archive checks where applicable, size cap (`10 MB`), sanitized filenames, and strict upload directory containment. Retrieved RAG excerpts are isolated inside prompt-delimited `<untrusted_document_content>` blocks.
- **Database & Network Exposure**: In the Docker Compose deployment, PostgreSQL listens only on the internal `career_internal` Docker network with a dedicated non-superuser application role (`career_app`). Nginx enforces security headers and routes `/api/` internally to FastAPI.
- **Credential Rotation**: If a secret is ever accidentally committed or exposed in terminal logs, rotate the credential immediately (`GEMINI_API_KEY`, `JWT_SECRET_KEY`, and PostgreSQL passwords).
