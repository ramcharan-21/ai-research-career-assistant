"""Comprehensive backend API, security, isolation, and workflow tests."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from backend.app.core.config import Settings
from backend.app.db.base import Base
from backend.app.db.models import Message, User
from backend.app.services.agent_service import agent_service


def _build_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _register_and_headers(
    client: TestClient,
    email: str,
    password: str = "StrongPass123!",
    full_name: str = "Test Engineer",
) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data


def test_postgresql_config_validation_and_ddl_compilation() -> None:
    with pytest.raises(ValueError):
        Settings(DATABASE_URL="sqlite:///./illegal_fallback.db")

    dialect = postgresql.dialect()
    ddl_statements = [
        str(CreateTable(table).compile(dialect=dialect))
        for table in Base.metadata.sorted_tables
    ]
    assert len(ddl_statements) == 12
    assert any("CREATE TABLE users" in stmt for stmt in ddl_statements)
    assert any("CREATE TABLE learning_milestones" in stmt for stmt in ddl_statements)
    assert any("CREATE TABLE usage_quota_events" in stmt for stmt in ddl_statements)


def test_health_and_auth_security(client: TestClient, db_session: Session) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"

    # Unauthenticated access rejected
    assert client.get("/api/dashboard/summary").status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    headers, reg_data = _register_and_headers(client, "alice@example.com", "SecurePass99!")
    user_row = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user_row is not None
    assert user_row.password_hash != "SecurePass99!"
    assert user_row.password_hash.startswith("$2")

    # Duplicate email conflict
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "SecurePass99!", "full_name": "Alice"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login & profile update
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "SecurePass99!"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["id"] == reg_data["user"]["id"]

    profile_upd = client.put(
        "/api/profile",
        headers=headers,
        json={
            "target_role": "AI Systems Engineer",
            "preferred_theme": "dark",
            "skills": ["Python", "FastAPI", "PostgreSQL"],
        },
    )
    assert profile_upd.status_code == 200
    assert profile_upd.json()["profile"]["target_role"] == "AI Systems Engineer"
    assert profile_upd.json()["profile"]["preferred_theme"] == "dark"


def test_upload_validation_and_path_traversal_blocked(client: TestClient) -> None:
    headers, _ = _register_and_headers(client, "sec@example.com")

    # Path traversal attempt in filename
    traversal = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("../../etc/passwd.pdf", b"%PDF-1.4\nhello", "application/pdf")},
    )
    assert traversal.status_code == 400

    # Unsupported file extension for resume
    bad_ext = client.post(
        "/api/resumes/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Oversized upload rejected (413)
    too_big = b"a" * (10 * 1024 * 1024 + 64)
    big_resp = client.post(
        "/api/knowledge/documents/upload",
        headers=headers,
        files={"file": ("huge.txt", too_big, "text/plain")},
    )
    assert big_resp.status_code == 413


def test_resume_intelligence_workflow_and_isolation(client: TestClient) -> None:
    headers_a, _ = _register_and_headers(client, "usera@example.com")
    headers_b, _ = _register_and_headers(client, "userb@example.com")

    resume_bytes = _build_docx_bytes([
        "Jordan Lee",
        "jordan@example.com",
        "Skills",
        "Python, FastAPI, SQL, Scikit-learn, Pandas",
        "Projects",
        "Demand IQ",
        "Built forecasting pipeline in Python and Scikit-learn with FastAPI.",
    ])
    up = client.post(
        "/api/resumes/upload",
        headers=headers_a,
        files={
            "file": (
                "jordan_resume.docx",
                resume_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up.status_code == 201, up.text
    resume_id = up.json()["id"]
    assert "Python" in up.json()["extracted_skills"]

    # User B cannot analyze or delete User A's resume
    forbidden_analyze = client.post(
        "/api/resumes/analyze",
        headers=headers_b,
        json={
            "resume_id": resume_id,
            "job_title": "AI Engineer",
            "job_description": "Need Python, FastAPI, Docker, and Machine Learning.",
        },
    )
    assert forbidden_analyze.status_code == 404
    assert client.delete(f"/api/resumes/{resume_id}", headers=headers_b).status_code == 404

    analysis = client.post(
        "/api/resumes/analyze",
        headers=headers_a,
        json={
            "resume_id": resume_id,
            "job_title": "AI Engineer",
            "job_description": "Looking for Python, FastAPI, SQL, Docker, and Machine Learning.",
        },
    )
    assert analysis.status_code == 201, analysis.text
    rep = analysis.json()
    assert "Python" in rep["matched_skills"]
    assert "Docker" in rep["missing_skills"]
    assert "not a complete ats score" in rep["score_note"].lower()
    assert len(client.get("/api/resumes/reports", headers=headers_a).json()) == 1


def test_knowledge_hub_user_isolation_dedup_and_mocked_qa(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers_a, _ = _register_and_headers(client, "kba@example.com")
    headers_b, _ = _register_and_headers(client, "kbb@example.com")

    doc_content = (
        b"# Secret Architecture Notes\n\n"
        b"Project Zephyr uses quantized FAISS and custom Redis caching.\n"
    )
    up1 = client.post(
        "/api/knowledge/documents/upload",
        headers=headers_a,
        files={"file": ("zephyr_notes.md", doc_content, "text/markdown")},
    )
    assert up1.status_code == 201, up1.text
    assert up1.json()["status"] == "indexed"
    doc_id = up1.json()["document"]["id"]

    # Duplicate prevention for same user + same content
    up2 = client.post(
        "/api/knowledge/documents/upload",
        headers=headers_a,
        files={"file": ("zephyr_copy.md", doc_content, "text/markdown")},
    )
    assert up2.status_code == 201
    assert up2.json()["status"] == "skipped_duplicate"

    # Private search for User A finds Project Zephyr
    search_a = client.post(
        "/api/knowledge/search",
        headers=headers_a,
        json={"query": "Project Zephyr Redis caching", "top_k": 3, "scope": "private"},
    )
    assert search_a.status_code == 200
    assert len(search_a.json()["results"]) == 1
    assert search_a.json()["results"][0]["scope"] == "private"
    assert "UNTRUSTED_RETRIEVED_DATA" in search_a.json()["content_trust_policy"]

    # Strict isolation: User B's private search must NOT see User A's document
    search_b = client.post(
        "/api/knowledge/search",
        headers=headers_b,
        json={"query": "Project Zephyr Redis caching", "top_k": 3, "scope": "private"},
    )
    assert search_b.status_code == 200
    assert search_b.json()["empty_knowledge_base"] is True
    assert search_b.json()["results"] == []

    # Mock LLM call for /api/knowledge/ask
    async def fake_run_prompt(agent_name: str, user_id: str, prompt: str, session_id=None):
        assert "BEGIN UNTRUSTED EXCERPT" in prompt
        return (
            "Project Zephyr uses quantized FAISS and Redis caching (`zephyr_notes.md (chunk 1/1)`).",
            [],
            "knowledge_retrieval_agent",
        )

    monkeypatch.setattr(agent_service, "run_prompt", fake_run_prompt)
    ask_resp = client.post(
        "/api/knowledge/ask",
        headers=headers_a,
        json={"question": "What does Project Zephyr use?", "top_k": 3, "scope": "private"},
    )
    assert ask_resp.status_code == 200
    assert "zephyr_notes.md" in ask_resp.json()["answer"]
    assert len(ask_resp.json()["citations"]) == 1

    # User B cannot delete User A's document; User A can
    assert client.delete(f"/api/knowledge/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/knowledge/documents/{doc_id}", headers=headers_a).status_code == 204


def test_chat_sse_interview_roadmap_and_dashboard_with_mocked_llm(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, _ = _register_and_headers(client, "fullflow@example.com")

    async def fake_stream(db, conversation, user_id, user_message, override_agent_mode=None):
        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            agent_name="user",
            content=user_message,
            citations=[],
        )
        asst_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            agent_name="knowledge_retrieval_agent",
            content="Grounded reply with `ai_engineer_career_guide.md (chunk 2/5)`.",
            citations=[{"source": "ai_engineer_career_guide.md", "citation": "ai_engineer_career_guide.md (chunk 2/5)"}],
        )
        db.add(user_msg)
        db.add(asst_msg)
        conversation.title = user_message[:60]
        conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        yield f"event: agent\ndata: {json.dumps({'agent_name': 'knowledge_retrieval_agent'})}\n\n"
        yield f"event: delta\ndata: {json.dumps({'text': asst_msg.content})}\n\n"
        yield f"event: done\ndata: {json.dumps({'message_id': asst_msg.id})}\n\n"

    async def fake_run_prompt(agent_name: str, user_id: str, prompt: str, session_id=None):
        if agent_name == "interview_question_agent":
            payload = {
                "questions": [
                    {"question": "Explain HNSW trade-offs.", "topic": "RAG", "difficulty": "intermediate", "type": "technical"}
                ]
            }
            return json.dumps(payload), [], agent_name
        if agent_name == "answer_evaluation_agent":
            payload = {
                "score": 8,
                "feedback": "Solid explanation of graph-based ANN search.",
                "strengths": ["Clear memory vs recall trade-off"],
                "missing_points": ["Mention efSearch parameter"],
                "improvements": ["Give concrete latency numbers"],
                "suggested_answer": "HNSW builds a multi-layer proximity graph...",
            }
            return json.dumps(payload), [], agent_name
        if agent_name == "career_planning_agent":
            payload = {
                "title": "Applied AI Engineer Plan",
                "summary": "Step-by-step plan from FastAPI to production RAG.",
                "recommended_skills": ["Python", "FastAPI", "ChromaDB"],
                "milestones": [
                    {
                        "title": "Build FastAPI RAG API",
                        "description": "Implement SSE streaming and ChromaDB retrieval.",
                        "skills": ["FastAPI", "ChromaDB"],
                        "estimated_hours": 12,
                    }
                ],
            }
            return json.dumps(payload), [], agent_name
        return "ok", [], agent_name

    monkeypatch.setattr(agent_service, "stream_conversation_turn", fake_stream)
    monkeypatch.setattr(agent_service, "run_prompt", fake_run_prompt)

    # 1. Chat conversation & SSE
    conv = client.post(
        "/api/conversations",
        headers=headers,
        json={"title": "New Conversation", "agent_mode": "root_agent"},
    )
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    sse = client.post(
        f"/api/conversations/{conv_id}/messages/stream",
        headers=headers,
        json={"message": "What embedding model is recommended?"},
    )
    assert sse.status_code == 200
    assert "event: done" in sse.text
    detail = client.get(f"/api/conversations/{conv_id}", headers=headers).json()
    assert len(detail["messages"]) == 2

    # 2. Interview prep + evaluation
    sess = client.post(
        "/api/interviews",
        headers=headers,
        json={
            "target_role": "AI Engineer",
            "interview_type": "technical",
            "difficulty": "intermediate",
            "topic": "RAG",
            "question_count": 1,
        },
    )
    assert sess.status_code == 201
    sess_id = sess.json()["id"]
    eval_resp = client.post(
        f"/api/interviews/{sess_id}/answers",
        headers=headers,
        json={
            "question_index": 0,
            "answer_text": "HNSW uses hierarchical navigable small world graphs for fast ANN search.",
        },
    )
    assert eval_resp.status_code == 201
    assert eval_resp.json()["score"] == 8

    # 3. Career roadmap + milestone completion
    rm = client.post(
        "/api/roadmaps/generate",
        headers=headers,
        json={
            "target_role": "Applied AI Engineer",
            "experience_level": "intermediate",
            "current_skills": ["Python"],
            "focus_areas": "RAG",
        },
    )
    assert rm.status_code == 201
    milestone_id = rm.json()["milestones"][0]["id"]
    toggle = client.patch(
        f"/api/roadmaps/milestones/{milestone_id}",
        headers=headers,
        json={"is_completed": True},
    )
    assert toggle.status_code == 200
    assert toggle.json()["is_completed"] is True

    # 4. Dashboard summary reflects real DB records
    summary = client.get("/api/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_conversations"] == 1
    assert s["total_messages"] == 2
    assert s["total_interview_sessions"] == 1
    assert s["average_interview_score"] == 8.0
    assert s["total_roadmaps"] == 1
    assert s["completed_milestones"] == 1
    assert s["roadmap_completion_percentage"] == 100.0

