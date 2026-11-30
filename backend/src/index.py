"""Vercel Python-runtime entry point."""

import os

from fastapi import APIRouter

from compare_insurance_api.api.dependencies import get_compare_premiums, get_list_premium_offers
from compare_insurance_api.api.routes import router
from compare_insurance_api.application.use_cases import ComparePremiums, ListPremiumOffers
from compare_insurance_api.infrastructure.snapshot_repository import SnapshotPremiumRepository
from insurance_agent.adapters.assignment_tools import AssignmentTools
from insurance_agent.adapters.react_model import ChatToolSelector
from insurance_agent.api import create_app as create_agent_app
from insurance_agent.application.workflow import InsuranceDecisionWorkflow
from insurance_evidence.api import _create_answer_use_case, app


catalogue = SnapshotPremiumRepository()
comparison = ComparePremiums(catalogue)
offer_pages = ListPremiumOffers(catalogue)
app.dependency_overrides[get_compare_premiums] = lambda: comparison
app.dependency_overrides[get_list_premium_offers] = lambda: offer_pages
comparison_routes = APIRouter()
comparison_routes.routes.extend(
    route for route in router.routes
    if route.path in {"/v1/locations", "/v1/premiums/search", "/v1/premiums/offers"}
)
app.include_router(comparison_routes)

questions, _, _ = _create_answer_use_case(force_local=True)
tools = AssignmentTools(comparison, questions)
workflow = InsuranceDecisionWorkflow(location_resolver=tools, comparator=tools, guidance_retriever=tools)
app.mount("/agent", create_agent_app(
    workflow, ChatToolSelector.from_environment(),
    example_only=os.getenv("WEEK3_REACT_EXAMPLE_ONLY") == "1",
))

__all__ = ["app"]
