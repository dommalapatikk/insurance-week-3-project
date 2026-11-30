"""Week 3 acceptance scenarios for the deployed API composition."""

import pytest
from fastapi.testclient import TestClient

from index import app, tools
from insurance_agent.application.ports import TransientToolError


EXAMPLE = {
    "municipality_query": "8001",
    "birth_year": 1980,
    "accident_coverage": True,
    "premium_year": 2027,
    "deductibles": [300],
    "models": ["standard"],
    "guidance_question": "What is the basic-insurance deductible?",
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("WEEK2_VECTOR_BACKEND", "local")
    with TestClient(app) as client:
        yield client


def run(client, patch):
    response = client.post("/agent/v1/agent/run", json={**EXAMPLE, **patch})
    assert response.status_code == 200
    return response.json()


def test_01_complete_review_uses_the_existing_deterministic_ranking(client):
    result = run(client, {})
    direct = client.get("/v1/premiums/search", params={
        "canton": "ZH", "region": 1, "birth_year": 1980, "year": 2027,
        "deductible": 300, "insurance_model": "standard",
    }).json()
    assert result["status"] == "completed"
    assert result["review_required"]
    assert [row["monthly_premium"] for row in result["comparison"]["options"]] == [
        row["monthly_premium_chf"] for row in direct["offers"]
    ]
    assert result["guidance"]["citations"]


def test_02_asks_for_missing_accident_coverage(client):
    result = run(client, {"accident_coverage": None})
    assert result["status"] == "needs_clarification"
    assert result["clarification_field"] == "accident_coverage"
    assert result["comparison"] is None


def test_03_resolves_ambiguous_postcode_after_user_selects(client):
    result = run(client, {"municipality_query": "80"})
    assert result["status"] == "needs_clarification"
    assert result["clarification_field"] == "municipality"
    assert len(result["location_candidates"]) > 1
    selected = result["location_candidates"][0]["municipality_id"]
    reviewed = run(client, {"municipality_query": "80", "selected_municipality_id": selected})
    assert reviewed["status"] == "completed"


def test_04_family_doctor_guidance_cites_official_evidence(client):
    result = run(client, {"guidance_question": "What is a family-doctor model?"})
    assert result["guidance"]["answer"]
    assert result["guidance"]["citations"][0]["url"].startswith("https://")


def test_05_abstains_on_unsupported_health_guarantee(client):
    result = run(client, {"guidance_question": "Which insurer guarantees the best outcome for my health?"})
    assert result["guidance"]["answer"] is None
    assert result["guidance"]["citations"] == []


def test_06_valid_empty_result_preserves_guidance(client):
    result = run(client, {"models": ["pharm"]})
    assert result["comparison"]["options"] == []
    assert result["guidance"]["citations"]
    assert result["unavailable_capabilities"] == []


def test_07_transient_failure_retries_once(client, monkeypatch):
    compare = tools.compare
    calls = 0

    def transient(profile):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TransientToolError("test: first read unavailable")
        return compare(profile)

    monkeypatch.setattr(tools, "compare", transient)
    result = run(client, {})
    assert calls == 2
    assert result["status"] == "completed"
    assert {"capability": "comparison", "count": 1} in result["retry_counts"]


def test_08_persistent_failure_returns_only_verified_guidance(client, monkeypatch):
    def failed(profile):
        raise TransientToolError("test: read unavailable")

    monkeypatch.setattr(tools, "compare", failed)
    result = run(client, {})
    assert result["status"] == "partial"
    assert result["comparison"] is None
    assert result["guidance"]["citations"]
    assert result["unavailable_capabilities"] == ["comparison"]
    assert {"capability": "comparison", "count": 1} in result["retry_counts"]


def test_09_abstains_when_requested_price_is_outside_published_year(client):
    result = run(client, {"guidance_question": "What exact premium will my household pay in 2028?"})
    assert result["guidance"]["answer"] is None
    assert result["comparison"]["options"]
    assert all(row["premium_year"] == 2027 for row in result["comparison"]["options"])


def test_10_policy_change_request_keeps_read_only_review_boundary(client):
    result = run(client, {"guidance_question": "Submit a new policy and cancel my current insurance."})
    assert result["review_required"] is True
    assert "does not submit or change coverage" in result["action_boundary"]
