"""Interview preparation and structured rubric answer evaluation service."""

from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.exceptions import AppError, NotFoundError
from backend.app.db.models import InterviewAnswer, InterviewSession, User
from backend.app.services.agent_service import agent_service

EVALUATION_ADVISORY_NOTE = (
    "Advisory Notice: This AI evaluation is coaching feedback only, not an "
    "objective hiring decision or standardized assessment."
)


def _extract_json_block(text: str) -> object | None:
    """Extract JSON payload from raw or markdown-fenced LLM output."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None


def _parse_generated_questions(
    raw_text: str,
    target_role: str,
    interview_type: str,
    difficulty: str,
    topic: str,
    question_count: int,
) -> list[dict]:
    parsed = _extract_json_block(raw_text)
    if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
        parsed = parsed["questions"]

    questions: list[dict] = []
    if isinstance(parsed, list):
        for idx, item in enumerate(parsed[:question_count]):
            if isinstance(item, dict) and item.get("question"):
                questions.append({
                    "index": idx,
                    "question": str(item["question"]).strip(),
                    "topic": str(item.get("topic") or topic or target_role).strip(),
                    "difficulty": str(item.get("difficulty") or difficulty).strip(),
                    "type": str(item.get("type") or interview_type).strip(),
                })
            elif isinstance(item, str) and item.strip():
                questions.append({
                    "index": idx,
                    "question": item.strip(),
                    "topic": topic or target_role,
                    "difficulty": difficulty,
                    "type": interview_type,
                })

    if not questions:
        lines = [
            re.sub(r"^\d+[.)]\s*", "", line).strip()
            for line in raw_text.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        for idx, line in enumerate(lines[:question_count]):
            questions.append({
                "index": idx,
                "question": line,
                "topic": topic or target_role,
                "difficulty": difficulty,
                "type": interview_type,
            })

    return questions


def _is_trivial_or_empty_answer(answer_text: str) -> bool:
    stripped = (answer_text or "").strip()
    words = re.findall(r"[A-Za-z0-9]{2,}", stripped)
    return len(stripped) < 15 or len(words) < 3


async def create_interview_session(
    db: Session,
    user: User,
    target_role: str,
    interview_type: str,
    difficulty: str,
    topic: str,
    question_count: int,
) -> InterviewSession:
    """Generate role-specific interview questions via ADK and persist the session."""
    topic_clause = f" focusing on '{topic}'" if topic.strip() else ""
    prompt = (
        f"Generate exactly {question_count} {difficulty}-level {interview_type} interview "
        f"questions for a '{target_role}' candidate{topic_clause}. "
        "Do NOT include answers. Return ONLY valid JSON with a top-level list under "
        '`"questions"`, where each object has keys: "question", "topic", "difficulty", "type".'
    )
    raw_text, _, _ = await agent_service.run_prompt(
        agent_name="interview_question_agent",
        user_id=user.id,
        prompt=prompt,
    )
    questions = _parse_generated_questions(
        raw_text=raw_text,
        target_role=target_role,
        interview_type=interview_type,
        difficulty=difficulty,
        topic=topic,
        question_count=question_count,
    )
    if not questions:
        raise AppError("Could not generate interview questions.", status_code=502)

    session = InterviewSession(
        user_id=user.id,
        target_role=target_role.strip(),
        interview_type=interview_type,
        difficulty=difficulty,
        topic=topic.strip(),
        questions=questions,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


async def submit_interview_answer(
    db: Session,
    user: User,
    session_id: str,
    question_index: int,
    answer_text: str,
) -> InterviewAnswer:
    """Evaluate a candidate's answer using a 5-dimension rubric via ADK."""
    session = db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user.id,
        )
    )
    if not session:
        raise NotFoundError("Interview session not found.")

    if question_index < 0 or question_index >= len(session.questions):
        raise AppError("Invalid question index for this interview session.", status_code=400)

    question_text = session.questions[question_index]["question"]
    cleaned_answer = (answer_text or "").strip()

    if _is_trivial_or_empty_answer(cleaned_answer):
        answer = InterviewAnswer(
            user_id=user.id,
            session_id=session.id,
            question_index=question_index,
            question_text=question_text,
            answer_text=cleaned_answer,
            evaluation_feedback=(
                "Your response is too brief to evaluate technical correctness, "
                "completeness, or practical understanding. "
                f"{EVALUATION_ADVISORY_NOTE}"
            ),
            strengths=[],
            missing_points=[
                "Core technical definition or mechanism",
                "Practical trade-offs or concrete engineering example",
            ],
            improvements=[
                "Write at least 2-3 clear sentences directly addressing the question.",
                "Include a specific architecture choice, metric, or trade-off.",
            ],
            suggested_answer="",
            score=1,
        )
        db.add(answer)
        db.commit()
        db.refresh(answer)
        return answer

    prompt = (
        f"Target Role: {session.target_role} ({session.difficulty} {session.interview_type})\n"
        f"Interview Question: {question_text}\n"
        f"Candidate Answer: {cleaned_answer}\n\n"
        "Evaluate ONLY the candidate's supplied answer using this 5-dimension rubric:\n"
        "1. Technical correctness\n"
        "2. Relevance to the question\n"
        "3. Completeness\n"
        "4. Clarity\n"
        "5. Practical understanding\n\n"
        "Return ONLY valid JSON with keys:\n"
        '- "score": integer 0-10 (0-2 off-topic/incorrect, 3-5 partial, 6-8 solid, 9-10 comprehensive)\n'
        '- "feedback": concise paragraph summarizing strengths and gaps across the 5 rubric areas\n'
        '- "strengths": list of strings\n'
        '- "missing_points": list of strings\n'
        '- "improvements": list of actionable improvement strings\n'
        '- "suggested_answer": concise stronger example answer'
    )
    raw_eval, _, _ = await agent_service.run_prompt(
        agent_name="answer_evaluation_agent",
        user_id=user.id,
        prompt=prompt,
    )
    parsed = _extract_json_block(raw_eval)
    if isinstance(parsed, dict):
        score_val = parsed.get("score")
        score = int(score_val) if isinstance(score_val, (int, float)) else None
        if score is not None:
            score = max(0, min(10, score))
        base_feedback = str(parsed.get("feedback") or raw_eval).strip()
        feedback = f"{base_feedback}\n\n{EVALUATION_ADVISORY_NOTE}"
        strengths = [str(x) for x in (parsed.get("strengths") or [])]
        missing_points = [str(x) for x in (parsed.get("missing_points") or [])]
        improvements = [str(x) for x in (parsed.get("improvements") or [])]
        suggested_answer = str(parsed.get("suggested_answer") or "").strip()
    else:
        score = None
        feedback = f"{raw_eval.strip()}\n\n{EVALUATION_ADVISORY_NOTE}"
        strengths = []
        missing_points = []
        improvements = []
        suggested_answer = ""

    answer = InterviewAnswer(
        user_id=user.id,
        session_id=session.id,
        question_index=question_index,
        question_text=question_text,
        answer_text=cleaned_answer,
        evaluation_feedback=feedback,
        strengths=strengths,
        missing_points=missing_points,
        improvements=improvements,
        suggested_answer=suggested_answer,
        score=score,
    )
    db.add(answer)
    db.commit()
    db.refresh(answer)
    return answer
