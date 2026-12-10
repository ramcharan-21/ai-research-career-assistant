"""Reusable Google ADK agent service with memory reconstruction, locking, and resilience."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncGenerator
from datetime import datetime, timezone

from google.adk.runners import InMemoryRunner
from google.genai import types
from sqlalchemy.orm import Session

from career_assistant.agent import (
    answer_evaluation_agent,
    career_planning_agent,
    interview_question_agent,
    knowledge_retrieval_agent,
    resume_intelligence_agent,
    root_agent,
)
from backend.app.core.exceptions import AppError, ExternalServiceError
from backend.app.core.logging import get_logger
from backend.app.db.models import Conversation, Message

logger = get_logger(__name__)

AGENT_REGISTRY = {
    "root_agent": root_agent,
    "career_planning_agent": career_planning_agent,
    "interview_question_agent": interview_question_agent,
    "answer_evaluation_agent": answer_evaluation_agent,
    "resume_intelligence_agent": resume_intelligence_agent,
    "knowledge_retrieval_agent": knowledge_retrieval_agent,
}

MAX_HISTORY_MESSAGES = 12
MAX_HISTORY_CHARS = 6000
ADK_CALL_TIMEOUT_SECONDS = 45.0
MAX_TRANSIENT_RETRIES = 2
BACKOFF_BASE_SECONDS = 0.5

_RUNNER_CACHE: dict[str, InMemoryRunner] = {}
_CONVERSATION_LOCKS: dict[str, asyncio.Lock] = {}

_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")
_PATH_PATTERN = re.compile(r"[A-Za-z]:\\[^\s\"']+")


def sanitize_public_error(exc: Exception | str) -> str:
    """Redact potential API keys, secrets, or local filesystem paths from error text."""
    raw = str(exc)
    redacted = _API_KEY_PATTERN.sub("[REDACTED_API_KEY]", raw)
    redacted = _PATH_PATTERN.sub("[LOCAL_PATH]", redacted)
    return redacted[:300]


def is_permanent_gemini_error(exc: Exception) -> bool:
    """Return True for quota-exhaustion or auth errors that must not be retried."""
    msg = str(exc).lower()
    permanent_markers = (
        "resource_exhausted",
        "quota",
        "429",
        "rate limit",
        "api_key_invalid",
        "invalid api key",
        "permission_denied",
        "401",
        "403",
        "unauthorized",
    )
    return any(marker in msg for marker in permanent_markers)


def is_transient_gemini_error(exc: Exception) -> bool:
    """Return True for network/timeout/5xx errors eligible for bounded backoff."""
    if is_permanent_gemini_error(exc):
        return False
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError)):
        return True
    msg = str(exc).lower()
    transient_markers = (
        "timeout",
        "timed out",
        "temporarily unavailable",
        "503",
        "502",
        "504",
        "connection reset",
        "service unavailable",
    )
    return any(marker in msg for marker in transient_markers)


def _get_runner(agent_name: str) -> InMemoryRunner:
    """Return a cached InMemoryRunner for the requested ADK agent."""
    selected = AGENT_REGISTRY.get(agent_name, root_agent)
    key = selected.name
    if key not in _RUNNER_CACHE:
        _RUNNER_CACHE[key] = InMemoryRunner(agent=selected, app_name="career_assistant")
    return _RUNNER_CACHE[key]


def _get_conversation_lock(conversation_id: str) -> asyncio.Lock:
    """Return a per-conversation async lock to serialize concurrent turns."""
    lock = _CONVERSATION_LOCKS.get(conversation_id)
    if lock is None:
        lock = asyncio.Lock()
        _CONVERSATION_LOCKS[conversation_id] = lock
    return lock


def reconstruct_conversation_context(
    prior_messages: list[Message],
    current_user_message: str,
    max_messages: int = MAX_HISTORY_MESSAGES,
    max_chars: int = MAX_HISTORY_CHARS,
) -> str:
    """Build a bounded prompt containing recent PostgreSQL messages for recovery."""
    if not prior_messages:
        return current_user_message

    recent = prior_messages[-max_messages:]
    formatted_turns: list[str] = []
    used_chars = 0

    for msg in reversed(recent):
        speaker = "USER" if msg.role == "user" else f"ASSISTANT ({msg.agent_name})"
        body = (msg.content or "").strip()
        if len(body) > 900:
            body = body[:900] + "..."
        line = f"{speaker}: {body}"
        if used_chars + len(line) + 1 > max_chars:
            break
        formatted_turns.append(line)
        used_chars += len(line) + 1

    if not formatted_turns:
        return current_user_message

    formatted_turns.reverse()
    return (
        "Recovered conversation history (most recent turns):\n"
        + "\n".join(formatted_turns)
        + f"\n\nCurrent user message:\n{current_user_message}"
    )


def _extract_citations_from_event(event) -> list[dict]:
    """Extract RAG citations from ADK tool responses when present."""
    citations: list[dict] = []
    if not getattr(event, "content", None) or not getattr(event.content, "parts", None):
        return citations

    for part in event.content.parts:
        fn_resp = getattr(part, "function_response", None)
        if not fn_resp or getattr(fn_resp, "name", "") != "query_knowledge_base":
            continue
        response_data = getattr(fn_resp, "response", None) or {}
        if isinstance(response_data, dict):
            for hit in response_data.get("results", []) or []:
                citations.append({
                    "source": hit.get("source", ""),
                    "citation": hit.get("citation", ""),
                    "similarity_score": hit.get("similarity_score", 0.0),
                    "excerpt": hit.get("excerpt", "")[:280],
                })
    return citations


def _extract_text_from_event(event) -> str:
    """Extract concatenated text parts from an ADK event."""
    if not getattr(event, "content", None) or not getattr(event.content, "parts", None):
        return ""
    texts: list[str] = []
    for part in event.content.parts:
        txt = getattr(part, "text", None)
        if txt:
            texts.append(txt)
    return "".join(texts)


def _format_sse(event_name: str, payload: dict) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"


class AgentService:
    """Coordinates ADK runs, bounded retries, and persistent conversation history."""

    async def _ensure_adk_session(
        self,
        runner: InMemoryRunner,
        user_id: str,
        session_id: str | None,
    ) -> tuple[str, bool]:
        """Ensure a user-isolated ADK session exists. Returns (session_id, was_created)."""
        if session_id:
            existing = await runner.session_service.get_session(
                app_name="career_assistant",
                user_id=user_id,
                session_id=session_id,
            )
            if existing is not None:
                return session_id, False
            created = await runner.session_service.create_session(
                app_name="career_assistant",
                user_id=user_id,
                session_id=session_id,
            )
            return created.id, True

        created = await runner.session_service.create_session(
            app_name="career_assistant",
            user_id=user_id,
        )
        return created.id, True

    async def _execute_runner_once(
        self,
        runner: InMemoryRunner,
        user_id: str,
        session_id: str,
        prompt: str,
        default_agent: str,
    ) -> tuple[str, list[dict], str]:
        """Run one ADK turn inside an explicit timeout."""
        message = types.Content(role="user", parts=[types.Part(text=prompt)])
        final_text = ""
        collected_citations: list[dict] = []
        responding_agent = default_agent

        async def _consume() -> None:
            nonlocal final_text, responding_agent
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=message,
            ):
                if getattr(event, "author", None):
                    responding_agent = event.author
                collected_citations.extend(_extract_citations_from_event(event))
                if event.is_final_response():
                    candidate = _extract_text_from_event(event)
                    if candidate:
                        final_text = candidate

        await asyncio.wait_for(_consume(), timeout=ADK_CALL_TIMEOUT_SECONDS)
        if not final_text.strip():
            raise ExternalServiceError("AI model returned an empty response.")
        return final_text.strip(), collected_citations, responding_agent

    async def run_prompt(
        self,
        agent_name: str,
        user_id: str,
        prompt: str,
        session_id: str | None = None,
    ) -> tuple[str, list[dict], str]:
        """Run a prompt against the chosen ADK agent with bounded transient retries."""
        runner = _get_runner(agent_name)
        adk_session_id, _ = await self._ensure_adk_session(runner, user_id, session_id)

        last_exc: Exception | None = None
        for attempt in range(MAX_TRANSIENT_RETRIES + 1):
            try:
                return await self._execute_runner_once(
                    runner=runner,
                    user_id=user_id,
                    session_id=adk_session_id,
                    prompt=prompt,
                    default_agent=agent_name,
                )
            except Exception as exc:
                last_exc = exc
                if attempt < MAX_TRANSIENT_RETRIES and is_transient_gemini_error(exc):
                    delay = BACKOFF_BASE_SECONDS * (2**attempt)
                    logger.warning(
                        "Transient AI error on attempt %d for agent=%s; retrying in %.1fs",
                        attempt + 1,
                        agent_name,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                break

        assert last_exc is not None
        safe_detail = sanitize_public_error(last_exc)
        logger.error("ADK execution failed for agent=%s: %s", agent_name, safe_detail)
        if is_permanent_gemini_error(last_exc):
            raise AppError(
                "AI service quota or authentication limit reached. Please retry later.",
                status_code=503,
                code="ai_quota_or_auth_unavailable",
            ) from last_exc
        raise ExternalServiceError(
            f"AI agent execution failed: {safe_detail}"
        ) from last_exc

    async def stream_conversation_turn(
        self,
        db: Session,
        conversation: Conversation,
        user_id: str,
        user_message: str,
        override_agent_mode: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Persist a user message, stream ADK execution over SSE, and save response."""
        if conversation.user_id != user_id:
            yield _format_sse("error", {"message": "Conversation access denied."})
            return

        lock = _get_conversation_lock(conversation.id)
        async with lock:
            selected_agent = override_agent_mode or conversation.agent_mode or "root_agent"
            prior_messages = list(conversation.messages)

            # Prevent accidental duplicate submission if the exact same unanswered
            # prompt was just recorded seconds ago.
            last_msg = prior_messages[-1] if prior_messages else None
            if (
                last_msg is not None
                and last_msg.role == "user"
                and last_msg.content.strip() == user_message.strip()
            ):
                user_msg = last_msg
                prior_messages = prior_messages[:-1]
            else:
                user_msg = Message(
                    conversation_id=conversation.id,
                    role="user",
                    agent_name="user",
                    content=user_message,
                    citations=[],
                )
                db.add(user_msg)
                if conversation.title == "New Conversation":
                    conversation.title = user_message.strip()[:80] or "New Conversation"
                conversation.updated_at = datetime.now(timezone.utc)
                db.commit()
                db.refresh(user_msg)

            yield _format_sse(
                "start",
                {
                    "conversation_id": conversation.id,
                    "user_message_id": user_msg.id,
                    "agent_mode": selected_agent,
                },
            )

            runner = _get_runner(selected_agent)
            adk_session_id, was_created = await self._ensure_adk_session(
                runner, user_id, conversation.adk_session_id
            )
            prompt_to_send = (
                reconstruct_conversation_context(prior_messages, user_message)
                if was_created and prior_messages
                else user_message
            )

            try:
                adk_content = types.Content(
                    role="user", parts=[types.Part(text=prompt_to_send)]
                )
                active_agent = selected_agent
                collected_citations: list[dict] = []
                emitted_text = ""

                async def _run_stream() -> list[str]:
                    nonlocal active_agent, emitted_text
                    buffered_events: list[str] = []
                    async for event in runner.run_async(
                        user_id=user_id,
                        session_id=adk_session_id,
                        new_message=adk_content,
                    ):
                        author = getattr(event, "author", None)
                        if author and author != active_agent:
                            active_agent = author
                            buffered_events.append(
                                _format_sse("agent", {"agent_name": active_agent})
                            )

                        new_citations = _extract_citations_from_event(event)
                        if new_citations:
                            collected_citations.extend(new_citations)
                            buffered_events.append(
                                _format_sse("citations", {"citations": new_citations})
                            )

                        chunk_text = _extract_text_from_event(event)
                        if chunk_text:
                            if event.is_final_response():
                                remaining = (
                                    chunk_text[len(emitted_text) :]
                                    if chunk_text.startswith(emitted_text)
                                    else chunk_text
                                )
                                for idx in range(0, len(remaining), 64):
                                    buffered_events.append(
                                        _format_sse(
                                            "delta", {"text": remaining[idx : idx + 64]}
                                        )
                                    )
                                emitted_text = chunk_text
                            elif getattr(event, "partial", False):
                                delta = (
                                    chunk_text[len(emitted_text) :]
                                    if chunk_text.startswith(emitted_text)
                                    else chunk_text
                                )
                                emitted_text = (
                                    chunk_text
                                    if chunk_text.startswith(emitted_text)
                                    else emitted_text + chunk_text
                                )
                                if delta:
                                    buffered_events.append(
                                        _format_sse("delta", {"text": delta})
                                    )
                    return buffered_events

                sse_chunks = await asyncio.wait_for(
                    _run_stream(), timeout=ADK_CALL_TIMEOUT_SECONDS
                )
                for chunk in sse_chunks:
                    yield chunk

                if not emitted_text.strip():
                    raise ExternalServiceError("AI model returned an empty response.")

                assistant_msg = Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    agent_name=active_agent,
                    content=emitted_text.strip(),
                    citations=collected_citations,
                )
                db.add(assistant_msg)
                conversation.updated_at = datetime.now(timezone.utc)
                db.commit()
                db.refresh(assistant_msg)

                yield _format_sse(
                    "done",
                    {
                        "message_id": assistant_msg.id,
                        "agent_name": assistant_msg.agent_name,
                        "content": assistant_msg.content,
                        "citations": assistant_msg.citations,
                    },
                )
            except Exception as exc:
                safe_msg = sanitize_public_error(exc)
                logger.error(
                    "SSE stream failed for conversation=%s: %s",
                    conversation.id,
                    safe_msg,
                )
                if is_permanent_gemini_error(exc):
                    yield _format_sse(
                        "error",
                        {
                            "message": (
                                "AI service quota or authentication error. "
                                "Non-AI features remain available."
                            )
                        },
                    )
                else:
                    yield _format_sse(
                        "error",
                        {"message": f"AI response generation failed: {safe_msg}"},
                    )


agent_service = AgentService()
