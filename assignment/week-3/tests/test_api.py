from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from insurance_agent.api import create_app


class Week3ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(create_app())

    def test_health_is_available(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_missing_accident_field_returns_clarification(self) -> None:
        response = self.client.post(
            "/v1/agent/run",
            json={
                "municipality_query": "Zürich",
                "birth_year": 1990,
                "accident_coverage": None,
                "premium_year": 2027,
                "deductibles": [2500],
                "models": ["standard"],
                "guidance_question": "What is a deductible?",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "needs_clarification")
        self.assertEqual(payload["clarification_field"], "accident_coverage")
        self.assertTrue(payload["review_required"])

    def test_action_boundary_is_always_informational(self) -> None:
        response = self.client.post(
            "/v1/agent/run",
            json={
                "municipality_query": "Zürich",
                "birth_year": 1990,
                "accident_coverage": True,
                "premium_year": 2027,
                "deductibles": [2500],
                "models": ["standard"],
                "guidance_question": "What is a deductible?",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("does not submit or change coverage", payload["action_boundary"])


if __name__ == "__main__":
    unittest.main()
