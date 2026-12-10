"""Phase 7.3 deterministic and mocked ADK coordinator routing evaluation."""

from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from career_assistant.agent import classify_routing_intent, root_agent
from backend.app.services.agent_service import (
    AgentService,
    reconstruct_conversation_context,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
ROUTING_DATASET_PATH = ROOT_DIR / "docs" / "phase7" / "agent_routing_dataset.json"
ROUTING_REPORT_PATH = ROOT_DIR / "docs" / "phase7" / "agent_routing_results.json"


class TestPhase7AgentEvaluation(unittest.TestCase):
    def test_deterministic_routing_dataset_accuracy(self) -> None:
        dataset = json.loads(ROUTING_DATASET_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(dataset), 30)

        passed = 0
        per_category: dict[str, dict[str, int]] = {}
        failures = []

        for item in dataset:
            pred = classify_routing_intent(item["query"])["target"]
            cat = item["category"]
            bucket = per_category.setdefault(cat, {"total": 0, "correct": 0})
            bucket["total"] += 1
            if pred == item["expected"]:
                passed += 1
                bucket["correct"] += 1
            else:
                failures.append({"id": item["id"], "expected": item["expected"], "predicted": pred})

        accuracy = round(passed / len(dataset), 4)
        self.assertEqual(failures, [])
        self.assertEqual(accuracy, 1.0)

        # Also test mocked ADK runner delegation across all 5 specialists
        service = AgentService()
        mocked_checked = []
        for specialist_name in [a.name for a in root_agent.sub_agents]:
            fake_event = SimpleNamespace(
                author=specialist_name,
                content=SimpleNamespace(parts=[SimpleNamespace(text=f"Mocked response from {specialist_name}", function_response=None)]),
                is_final_response=lambda: True,
            )

            class _FakeSessionService:
                async def get_session(self, **_kwargs):
                    return None

                async def create_session(self, **_kwargs):
                    return SimpleNamespace(id="mock_sess_1")

            class _FakeRunner:
                session_service = _FakeSessionService()

                async def run_async(self, **_kwargs):
                    yield fake_event

            with patch("backend.app.services.agent_service._get_runner", return_value=_FakeRunner()):
                text, _, author = asyncio.run(
                    service.run_prompt("root_agent", "user_1", f"Test routing to {specialist_name}")
                )
            self.assertEqual(author, specialist_name)
            self.assertIn(specialist_name, text)
            mocked_checked.append(specialist_name)

        ROUTING_REPORT_PATH.write_text(
            json.dumps(
                {
                    "note": (
                        "Deterministic baseline routing checks and mocked Runner delegation checks "
                        "do NOT represent live LLM routing accuracy; live Gemini delegation is "
                        "tracked separately."
                    ),
                    "deterministic_routing_eval": {
                        "total_cases": len(dataset),
                        "passed": passed,
                        "accuracy": accuracy,
                        "per_category": per_category,
                    },
                    "mocked_adk_delegation_verified_agents": mocked_checked,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def test_conversation_context_reconstruction_limits(self) -> None:
        fake_messages = [
            SimpleNamespace(role="user", agent_name="user", content=f"Turn {i} " + ("x" * 700))
            for i in range(15)
        ]
        reconstructed = reconstruct_conversation_context(
            prior_messages=fake_messages,
            current_user_message="Final question",
            max_messages=6,
            max_chars=2000,
        )
        self.assertLessEqual(len(reconstructed), 2200)
        self.assertIn("Turn 14", reconstructed)
        self.assertNotIn("Turn 0 ", reconstructed)
        self.assertIn("Final question", reconstructed)


if __name__ == "__main__":
    unittest.main()

