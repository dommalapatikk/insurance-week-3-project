from __future__ import annotations

import unittest
from decimal import Decimal

from insurance_agent.adapters.compare_insurance_http import (
    CompareInsuranceHttpAdapter,
)
from insurance_agent.application.ports import PermanentToolError
from insurance_agent.domain.models import ComparisonProfile, LocationCandidate


class FakeHttpAdapter(CompareInsuranceHttpAdapter):
    def __init__(self, get_payload=None, post_payload=None) -> None:
        super().__init__(base_url="https://example.test")
        self.get_payload = get_payload or {}
        self.post_payload = post_payload or {}
        self.get_calls = []
        self.post_calls = []

    def _get(self, path: str, params: dict[str, str]) -> dict:
        self.get_calls.append((path, params))
        return self.get_payload

    def _post(self, path: str, payload: dict) -> dict:
        self.post_calls.append((path, payload))
        return self.post_payload


class CompareInsuranceHttpAdapterTests(unittest.TestCase):
    def test_resolve_maps_canton_and_premium_region(self) -> None:
        adapter = FakeHttpAdapter(
            get_payload={
                "locations": [
                    {
                        "municipality_id": "261",
                        "municipality_name": "Zürich",
                        "canton": "ZH",
                        "premium_region": "1",
                    }
                ]
            }
        )

        result = adapter.resolve("Zürich")

        self.assertEqual(result.candidates[0].municipality_id, "261")
        self.assertEqual(result.candidates[0].canton, "ZH")
        self.assertEqual(result.candidates[0].premium_region, "1")
        self.assertEqual(
            adapter.get_calls,
            [("/api/locations", {"q": "Zürich", "limit": "20"})],
        )

    def test_resolve_ambiguous_locations_are_preserved(self) -> None:
        adapter = FakeHttpAdapter(
            get_payload={
                "locations": [
                    {
                        "municipality_id": "1",
                        "municipality_name": "Example North",
                        "canton": "ZH",
                        "premium_region": "1",
                    },
                    {
                        "municipality_id": "2",
                        "municipality_name": "Example South",
                        "canton": "ZH",
                        "premium_region": "2",
                    },
                ]
            }
        )

        result = adapter.resolve("Example")

        self.assertEqual(len(result.candidates), 2)

    def test_retrieve_maps_cited_guidance(self) -> None:
        adapter = FakeHttpAdapter(
            post_payload={
                "message": "The deductible is paid first.",
                "citations": [
                    {
                        "title": "CH.CH: health insurance costs",
                        "url": "https://www.ch.ch/en/health/health-insurance/health-insurance-costs/",
                    }
                ],
            }
        )

        result = adapter.retrieve("What is a deductible?")

        self.assertEqual(result.answer, "The deductible is paid first.")
        self.assertEqual(len(result.citations), 1)
        self.assertEqual(
            adapter.post_calls[0][1]["message"],
            "What is a deductible?",
        )

    def test_compare_requires_resolved_location_fields(self) -> None:
        adapter = CompareInsuranceHttpAdapter()
        profile = ComparisonProfile(
            municipality_id="261",
            birth_year=1990,
            age_category=None,
            accident_coverage=True,
            premium_year=2027,
            deductibles=(2500,),
            models=("standard",),
        )

        with self.assertRaises(PermanentToolError):
            adapter.compare(profile)

    def test_compare_maps_public_premium_response(self) -> None:
        adapter = FakeHttpAdapter()
        adapter._request = lambda request: {
            "source_year": 2027,
            "offers": [
                {
                    "insurer_name": "Example Insurer",
                    "monthly_premium_chf": "412.50",
                    "deductible_chf": 2500,
                    "insurance_model": "standard",
                }
            ],
        }
        profile = ComparisonProfile(
            municipality_id="261",
            birth_year=1990,
            age_category=None,
            accident_coverage=True,
            premium_year=2027,
            deductibles=(2500,),
            models=("standard",),
            canton="ZH",
            premium_region="1",
        )

        result = adapter.compare(profile)

        self.assertEqual(len(result.options), 1)
        self.assertEqual(result.options[0].insurer, "Example Insurer")
        self.assertEqual(result.options[0].monthly_premium, Decimal("412.50"))


if __name__ == "__main__":
    unittest.main()
