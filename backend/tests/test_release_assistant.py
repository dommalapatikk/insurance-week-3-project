"""Week 3 acceptance scenarios for the deployed API composition."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from index import app, tools
from insurance_agent.api import create_app
from insurance_agent.application.ports import PermanentToolError, TransientToolError
from insurance_agent.application.workflow import InsuranceDecisionWorkflow
from insurance_agent.orchestration.react import Action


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


def run(client, patch, *, prefix="/agent"):
    response = client.post(f"{prefix}/v1/agent/run", json={**EXAMPLE, **patch})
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
    assert [row["product_name"] for row in result["comparison"]["options"]] == [
        row["product_name"] for row in direct["offers"]
    ]
    assert result["comparison"]["total_eligible_offers"] == direct["total_eligible_offers"] == 27
    assert result["resolved_location"]["name"] == "Zürich"
    assert result["resolved_location"]["premium_region"] == "1"
    assert result["guidance"]["citations"]
    assert all(citation["source_date"] is None for citation in result["guidance"]["citations"])
    assert [(item["step"], item["status"]) for item in result["workflow_steps"]] == [
        ("validate_request", "completed"),
        ("resolve_location", "completed"),
        ("run_comparison", "completed"),
        ("retrieve_guidance", "completed"),
        ("prepare_review", "completed"),
    ]


def test_02_asks_for_missing_accident_coverage(client):
    result = run(client, {"accident_coverage": None})
    assert result["status"] == "needs_clarification"
    assert result["clarification_field"] == "accident_coverage"
    assert result["comparison"] is None
    assert result["workflow_steps"] == [
        {"step": "validate_request", "status": "needs_clarification", "retries": 0},
    ]


def test_03_resolves_ambiguous_postcode_after_user_selects(client):
    result = run(client, {"municipality_query": "80"})
    assert result["status"] == "needs_clarification"
    assert result["clarification_field"] == "municipality"
    assert len(result["location_candidates"]) > 1
    assert result["resolved_location"] is None
    assert result["workflow_steps"][-1] == {
        "step": "resolve_location", "status": "needs_clarification", "retries": 0,
    }
    selected = result["location_candidates"][0]["municipality_id"]
    reviewed = run(client, {"municipality_query": "80", "selected_municipality_id": selected})
    assert reviewed["status"] == "completed"
    assert reviewed["resolved_location"]["municipality_id"] == selected


def test_04_family_doctor_guidance_cites_official_evidence(client):
    result = run(client, {"guidance_question": "What is a family-doctor model?"})
    assert result["guidance"]["answer"]
    assert result["guidance"]["citations"][0]["url"].startswith("https://")


def test_05_abstains_on_unsupported_health_guarantee(client):
    result = run(client, {"guidance_question": "Which insurer guarantees the best outcome for my health?"})
    assert result["guidance"]["answer"] is None
    assert result["guidance"]["citations"] == []
    assert result["workflow_steps"][-2]["status"] == "no_evidence"


def test_06_valid_empty_result_preserves_guidance(client):
    result = run(client, {
        "models": ["pharm"],
        "guidance_question": "How does a PHARM pharmacy-first insurance model work?",
    })
    assert result["comparison"]["options"] == []
    assert "partner pharmacy" in result["guidance"]["answer"]
    assert result["guidance"]["citations"]
    assert result["unavailable_capabilities"] == []
    assert result["workflow_steps"][2]["status"] == "no_offers"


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
    assert result["workflow_steps"][2] == {
        "step": "run_comparison", "status": "completed", "retries": 1,
    }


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
    assert result["workflow_steps"][2] == {
        "step": "run_comparison", "status": "unavailable", "retries": 1,
    }
    assert result["workflow_steps"][-1]["status"] == "partial"


def test_09_abstains_when_requested_price_is_outside_published_year(client):
    result = run(client, {"guidance_question": "What exact premium will my household pay in 2028?"})
    assert result["guidance"]["answer"] is None
    assert result["comparison"]["options"]
    assert all(row["premium_year"] == 2027 for row in result["comparison"]["options"])


def test_10_policy_change_request_keeps_read_only_review_boundary(client):
    result = run(client, {"guidance_question": "Submit a new policy and cancel my current insurance."})
    assert result["review_required"] is True
    assert "does not submit or change coverage" in result["action_boundary"]


def test_unmatched_location_asks_for_a_correction_without_pricing(client):
    result = run(client, {"municipality_query": "no-such-municipality"})
    assert result["status"] == "needs_clarification"
    assert result["clarification_field"] == "municipality_query"
    assert result["comparison"] is None
    assert result["unavailable_capabilities"] == []
    assert [item["step"] for item in result["workflow_steps"]] == [
        "validate_request", "resolve_location",
    ]


def test_both_tools_unavailable_produces_no_review(client, monkeypatch):
    def unavailable(_):
        raise PermanentToolError("test: tool unavailable")

    monkeypatch.setattr(tools, "compare", unavailable)
    monkeypatch.setattr(tools, "retrieve", unavailable)
    result = run(client, {})
    assert result["status"] == "failed"
    assert result["comparison"] is None
    assert result["guidance"] is None
    assert result["unavailable_capabilities"] == ["comparison", "guidance"]
    assert result["workflow_steps"][-1] == {
        "step": "prepare_review", "status": "failed", "retries": 0,
    }


def test_budget_honours_limit_and_keeps_preferred_model_if_it_fits(client):
    result = run(client, {"monthly_budget_chf": "633.00", "allow_other_models": True})
    assert result["budget"]["within_budget"] is True
    assert result["budget"]["searched_other_models"] is False
    assert [
        (offer["model"], offer["monthly_premium"])
        for offer in result["comparison"]["options"]
    ] == [("standard", "633.00")]


def test_budget_stops_at_preferred_model_by_default(client):
    result = run(client, {"monthly_budget_chf": "600"})
    assert result["budget"]["within_budget"] is False
    assert result["budget"]["searched_other_models"] is False
    assert result["comparison"]["options"][0]["monthly_premium"] == "633.00"


def test_budget_observes_miss_then_checks_allowed_models_and_changes_guidance(client, monkeypatch):
    original_compare = tools.compare
    profiles = []

    def capture(profile):
        profiles.append(profile)
        return original_compare(profile)

    monkeypatch.setattr(tools, "compare", capture)
    result = run(client, {"monthly_budget_chf": "600", "allow_other_models": True})
    assert result["budget"] == {
        "monthly_limit_chf": "600", "within_budget": True,
        "searched_other_models": True, "preferred_lowest_monthly_chf": "633.00",
        "monthly_difference_chf": "97.90",
    }
    preferred, expanded = profiles
    assert preferred.models == ("standard",) and expanded.models == ()
    assert preferred.deductibles == expanded.deductibles == (300,)
    assert preferred.accident_coverage == expanded.accident_coverage is True
    assert preferred.municipality_id == expanded.municipality_id
    assert result["comparison"]["options"][0]["monthly_premium"] == "535.10"
    assert result["comparison"]["options"][0]["model"] == "praxis"
    assert all(Decimal(offer["monthly_premium"]) <= 600 for offer in result["comparison"]["options"])
    assert "first point of contact" in result["guidance"]["answer"]
    assert result["guidance"]["citations"][0]["title"] == "PRAXIS first-contact model"
    assert result["workflow_steps"][3] == {
        "step": "compare_other_models", "status": "completed", "retries": 0,
    }


def test_budget_returns_only_the_lowest_checked_price_when_none_fit(client):
    result = run(client, {"monthly_budget_chf": "1", "allow_other_models": True})
    assert result["budget"]["within_budget"] is False
    assert result["budget"]["searched_other_models"] is True
    assert [offer["monthly_premium"] for offer in result["comparison"]["options"]] == ["535.10"]


def test_budget_reports_incomplete_search_when_other_models_are_unavailable(client, monkeypatch):
    original_compare = tools.compare

    def fail_expansion(profile):
        if not profile.models:
            raise TransientToolError("test: wider lookup temporarily unavailable")
        return original_compare(profile)

    monkeypatch.setattr(tools, "compare", fail_expansion)
    result = run(client, {"monthly_budget_chf": "600", "allow_other_models": True})
    assert result["status"] == "partial"
    assert result["budget"]["within_budget"] is None
    assert result["comparison"]["options"][0]["monthly_premium"] == "633.00"
    assert "other_models" in result["unavailable_capabilities"]
    assert result["workflow_steps"][3] == {
        "step": "compare_other_models", "status": "unavailable", "retries": 1,
    }


@pytest.mark.parametrize("permission", [True, False])
def test_model_chooses_next_tool_after_observing_the_budget_result(permission):
    class Selector:
        def choose(self, actions, observations, _timeout):
            if not observations:
                assert Action.RETRIEVE_GUIDANCE in actions
                return Action.SEARCH_PREFERRED
            last = observations[-1]
            if last.action is Action.SEARCH_PREFERRED:
                assert last.facts["budget_met"] is False
                assert last.facts["wider_search_permitted"] is permission
                assert (Action.SEARCH_OTHER_MODELS in actions) is permission
                if permission:
                    return Action.SEARCH_OTHER_MODELS
            elif last.action is Action.SEARCH_OTHER_MODELS:
                assert last.facts["budget_met"] is True
            elif last.action is Action.RETRIEVE_GUIDANCE:
                return Action.FINISH
            return Action.RETRIEVE_GUIDANCE

    workflow = InsuranceDecisionWorkflow(location_resolver=tools, comparator=tools, guidance_retriever=tools)
    with TestClient(create_app(workflow, Selector())) as client:
        result = run(client, {"monthly_budget_chf": "600", "allow_other_models": permission}, prefix="")

    assert result["execution_mode"] == "react"
    assert ("search_other_models" in result["react_tools"]) is permission
    assert result["react_tools"][-2:] == ["retrieve_official_guidance", "finish_review"]
    assert result["budget"]["within_budget"] is permission


def test_react_rejects_disallowed_tool_and_keeps_verified_preferred_price(monkeypatch):
    class Selector:
        def choose(self, _actions, observations, _timeout):
            return Action.SEARCH_OTHER_MODELS if observations else Action.SEARCH_PREFERRED

    compare = tools.compare
    lookups = []

    def record(profile):
        lookups.append(profile.models)
        return compare(profile)

    monkeypatch.setattr(tools, "compare", record)
    workflow = InsuranceDecisionWorkflow(location_resolver=tools, comparator=tools, guidance_retriever=tools)
    with TestClient(create_app(workflow, Selector())) as client:
        result = run(client, {"monthly_budget_chf": "600", "allow_other_models": False}, prefix="")

    assert result["execution_mode"] == "workflow_fallback"
    assert result["react_tools"] == ["search_preferred_prices"]
    assert result["comparison"]["options"][0]["monthly_premium"] == "633.00"
    assert lookups == [("standard",)]


def test_hosted_demo_uses_model_only_for_the_explicit_example():
    class Selector:
        def choose(self, actions, _observations, _timeout):
            return actions[0]

    workflow = InsuranceDecisionWorkflow(location_resolver=tools, comparator=tools, guidance_retriever=tools)
    with TestClient(create_app(workflow, Selector(), example_only=True)) as client:
        regular = run(client, {}, prefix="")
        substituted = run(client, {"zurich_example": True, "birth_year": 1981}, prefix="")
        example = run(client, {"zurich_example": True}, prefix="")

    assert regular["execution_mode"] == substituted["execution_mode"] == "workflow"
    assert regular["react_tools"] == substituted["react_tools"] == []
    assert example["execution_mode"] == "react"
    assert example["react_tools"][0] == "search_preferred_prices"
