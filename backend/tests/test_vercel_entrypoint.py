"""Deployment boundary checks for Vercel's Python runtime."""

import pytest
from fastapi.testclient import TestClient


def test_release_serves_the_verified_catalogue_and_cited_guidance(monkeypatch) -> None:
    from index import app

    monkeypatch.setenv("WEEK2_VECTOR_BACKEND", "local")
    with TestClient(app) as client:
        location = client.get("/v1/locations", params={"q": "Zürich", "limit": 1})
        assert location.json()["locations"][0]["municipality_id"] == "261"
        response = client.get("/v1/premiums/search", params={
            "canton": "ZH", "region": "1", "birth_year": 1980,
            "deductible": 300, "insurance_model": "standard", "year": 2027,
        })
        assert response.status_code == 200
        assert response.json()["total_eligible_offers"] == 27
        assert response.json()["source_year"] == 2027

        evidence = client.post("/v1/questions", json={"question": "What is the basic-insurance deductible?"})
        assert evidence.status_code == 200
        answer = evidence.json()
        assert answer["status"] == "answered"
        assert answer["citation_ids"]
        assert any("priminfo.admin.ch" in item["source"]["url"] for item in answer["evidence"])


@pytest.mark.parametrize("question", [
    "what is insurance?",
    "What is Swiss basic health insurance?",
    "What does Swiss basic insurance cover?",
    "How does basic health insurance work in Switzerland?",
])
def test_public_ask_explains_basic_insurance_with_the_retrieved_source(monkeypatch, question):
    from index import app

    monkeypatch.setenv("ASSIGNMENT_PUBLIC_DEMO", "1")
    with TestClient(app) as client:
        response = client.post("/v1/questions", json={"question": question})
    assert response.status_code == 200
    reply = response.json()
    assert reply["status"] == "answered"
    assert "doctor visits" in reply["answer"]
    assert any(
        passage["source"]["title"] == "Benefits under compulsory basic insurance"
        and passage["chunk_id"] in reply["citation_ids"] for passage in reply["evidence"]
    )


def test_public_ask_abstains_on_unrelated_insurance(monkeypatch):
    from index import app

    monkeypatch.setenv("ASSIGNMENT_PUBLIC_DEMO", "1")
    with TestClient(app) as client:
        reply = client.post("/v1/questions", json={"question": "What is car insurance?"}).json()
    assert reply["status"] == "abstained"
    assert reply["citation_ids"] == []


def test_public_evaluator_mode_forces_provider_free_retrieval(monkeypatch) -> None:
    from insurance_evidence.api import create_app

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("ASSIGNMENT_PUBLIC_DEMO", "1")
    monkeypatch.setenv("WEEK2_VECTOR_BACKEND", "pinecone")
    with TestClient(create_app()) as client:
        assert client.get("/health").json()["provider"] == "local"
        assert client.post("/v1/questions", json={"question": "hi"}).json()["status"] == "conversational"
