"""Deployment boundary checks for Vercel's Python runtime."""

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


def test_public_evaluator_mode_forces_provider_free_retrieval(monkeypatch) -> None:
    from insurance_evidence.api import create_app

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("ASSIGNMENT_PUBLIC_DEMO", "1")
    monkeypatch.setenv("WEEK2_VECTOR_BACKEND", "pinecone")
    with TestClient(create_app()) as client:
        assert client.get("/health").json()["provider"] == "local"
        assert client.post("/v1/questions", json={"question": "hi"}).json()["status"] == "conversational"
