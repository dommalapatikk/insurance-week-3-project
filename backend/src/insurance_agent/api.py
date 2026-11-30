from __future__ import annotations

import os
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from insurance_agent.adapters.compare_insurance_http import (
    CompareInsuranceHttpAdapter,
)
from insurance_agent.adapters.react_model import use_vercel_identity
from insurance_agent.application.workflow import InsuranceDecisionWorkflow
from insurance_agent.domain.models import Request
from insurance_agent.orchestration.graph import build_graph, summarize_steps
from insurance_agent.orchestration.react import ToolSelector


class AgentRequest(BaseModel):
    municipality_query: str | None = Field(default=None, max_length=100)
    selected_municipality_id: str | None = Field(default=None, max_length=20)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    age_category: str | None = Field(default=None, max_length=20)
    accident_coverage: bool | None = None
    premium_year: int | None = Field(default=None, ge=2020, le=2100)
    deductibles: tuple[int, ...] = ()
    models: tuple[str, ...] = ()
    guidance_question: str | None = Field(default=None, max_length=500)
    monthly_budget_chf: Decimal | None = Field(default=None, gt=0, max_digits=9, decimal_places=2)
    allow_other_models: bool = Field(default=False, strict=True)
    zurich_example: bool = Field(default=False, strict=True)

    def matches_example(self) -> bool:
        return (
            self.zurich_example
            and self.municipality_query == "8001"
            and self.birth_year == 1980
            and self.premium_year == 2027
            and self.deductibles == (300,)
        )


def create_app(
    workflow: InsuranceDecisionWorkflow | None = None, selector: ToolSelector | None = None,
    *, example_only: bool = False,
) -> FastAPI:
    app = FastAPI(
        title="Insurance Decision Assistant",
        version="0.3.0",
        description="Separate Week 3 read-only insurance decision agent.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in os.getenv(
                "ASSIGNMENT_FRONTEND_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000",
            ).split(",")
            if origin.strip()
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    if workflow is None:
        adapter = CompareInsuranceHttpAdapter()
        workflow = InsuranceDecisionWorkflow(
            location_resolver=adapter,
            comparator=adapter,
            guidance_retriever=adapter,
        )
    graph = build_graph(workflow)
    react_graph = build_graph(workflow, selector) if selector is not None else None

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/agent/run")
    def run_agent(payload: AgentRequest, http_request: HTTPRequest) -> dict[str, Any]:
        if (
            payload.birth_year is not None
            and payload.age_category is not None
        ):
            raise HTTPException(
                status_code=422,
                detail="Provide birth_year or age_category, not both.",
            )

        try:
            request = Request(
                municipality_query=payload.municipality_query,
                selected_municipality_id=payload.selected_municipality_id,
                birth_year=payload.birth_year,
                age_category=payload.age_category,
                accident_coverage=payload.accident_coverage,
                premium_year=payload.premium_year,
                deductibles=payload.deductibles,
                models=payload.models,
                guidance_question=payload.guidance_question,
                monthly_budget_chf=payload.monthly_budget_chf,
                allow_other_models=payload.allow_other_models,
            )
            if react_graph is not None and (not example_only or payload.matches_example()):
                with use_vercel_identity(http_request.headers.get("x-vercel-oidc-token")):
                    state = react_graph.invoke({"request": request})
            else:
                state = graph.invoke({"request": request})
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        outcome = state["outcome"]
        if outcome is None:
            raise HTTPException(
                status_code=500,
                detail="Agent graph completed without an outcome.",
            )

        comparison = None
        if outcome.comparison is not None:
            comparison = {
                "options": [
                    {
                        "insurer": option.insurer,
                        "product_name": option.product_name,
                        "monthly_premium": str(option.monthly_premium),
                        "deductible": option.deductible,
                        "model": option.model,
                        "premium_year": option.premium_year,
                    }
                    for option in outcome.comparison.options
                ],
                "assumptions": list(outcome.comparison.assumptions),
                "total_eligible_offers": outcome.comparison.total_eligible_offers,
            }

        guidance = None
        if outcome.guidance is not None:
            guidance = {
                "answer": outcome.guidance.answer,
                "abstention_reason": outcome.guidance.abstention_reason,
                "citations": [
                    {
                        "citation_id": citation.citation_id,
                        "title": citation.title,
                        "url": citation.url,
                        "source_date": citation.source_date,
                    }
                    for citation in outcome.guidance.citations
                ],
            }

        location = state.get("location_step")
        resolved_location = location.location if location else None
        budget = outcome.budget
        return {
            "status": outcome.status.value,
            "workflow_step": state.get("workflow_step"),
            "workflow_steps": summarize_steps(state, outcome),
            "execution_mode": state.get("execution_mode", "workflow"),
            "react_tools": state.get("react_tools", ()),
            "clarification_field": outcome.clarification_field,
            "clarification_question": outcome.clarification_question,
            "resolved_location": asdict(resolved_location) if resolved_location else None,
            "location_candidates": [
                {
                    "municipality_id": candidate.municipality_id,
                    "name": candidate.name,
                    "canton": candidate.canton,
                    "premium_region": candidate.premium_region,
                }
                for candidate in outcome.location_candidates
            ],
            "comparison": comparison,
            "budget": {
                "monthly_limit_chf": str(budget.monthly_limit_chf),
                "within_budget": budget.within_budget,
                "searched_other_models": budget.searched_other_models,
                "preferred_lowest_monthly_chf": (
                    str(budget.preferred_lowest_monthly_chf)
                    if budget.preferred_lowest_monthly_chf is not None else None
                ),
                "monthly_difference_chf": (
                    str(budget.monthly_difference_chf)
                    if budget.monthly_difference_chf is not None else None
                ),
            } if budget else None,
            "guidance": guidance,
            "unavailable_capabilities": list(outcome.unavailable_capabilities),
            "retry_counts": [
                {"capability": name, "count": count}
                for name, count in outcome.retry_counts
            ],
            "review_required": outcome.review_required,
            "action_boundary": outcome.action_boundary,
        }

    return app


app = create_app()
