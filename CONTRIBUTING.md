# Contributing to AI Research & Career Assistant

Thank you for your interest in contributing to this project.

## Local Development Setup

### Prerequisites
- Python 3.10+
- Node.js 22+ and npm
- PostgreSQL 16 (or Docker Desktop + Docker Compose)
- A Google Gemini API key (only required for live LLM inference; automated tests mock LLM calls)

### Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```
Copy `backend/.env.example` to `backend/.env` and set your local PostgreSQL `DATABASE_URL`, a strong random `JWT_SECRET_KEY`, and `GEMINI_API_KEY`. Never commit `.env` files.

Run database migrations:
```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
```

### Frontend Setup
```powershell
cd frontend
npm ci
npm run dev
```

### Running Tests Before Opening a Pull Request
All test suites run offline using mocked Gemini responses and disposable SQLite/in-memory fixtures where appropriate:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pytest backend/tests -v
.\.venv\Scripts\pip.exe check
cd frontend; npm test; npm run typecheck; npm run build
```

## Security and Privacy Rules for Contributors
- Never commit `.env`, `.env.docker`, API keys, JWT secrets, or database passwords.
- Never commit personal resumes, private knowledge documents, `backend_storage/`, or populated vector-store user directories.
- Maintain user-level isolation across all database queries and ChromaDB filters.
- Treat uploaded documents and RAG context strictly as untrusted data.

