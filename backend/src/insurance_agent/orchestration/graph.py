from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from insurance_agent.application.workflow import (
    CapabilityResult,
    InsuranceDecisionWorkflow,
    LocationStepResult,
)
from insurance_agent.domain.models import (
    ComparisonResult,
    GuidanceResult,
    Request,
    TaskOutcome,
    TaskStatus,
)


class AgentState(TypedDict, total=False):
    request: Request
    workflow_step: str
    outcome: TaskOutcome | None
    location_step: LocationStepResult
    comparison_step: CapabilityResult[ComparisonResult]
    other_models_step: CapabilityResult[ComparisonResult]
    guidance_step: CapabilityResult[GuidanceResult]


class WorkflowStep(TypedDict):
    step: str
    status: str
    retries: int


def summarize_steps(state: AgentState, outcome: TaskOutcome) -> list[WorkflowStep]:
    location = state.get("location_step")
    comparison = state.get("comparison_step")
    guidance = state.get("guidance_step")
    steps: list[WorkflowStep] = [{
        "step": "validate_request",
        "status": "completed" if location is not None else "needs_clarification",
        "retries": 0,
    }]

    if location is not None:
        status = "completed"
        if location.outcome is not None:
            status = "unavailable" if location.outcome.status is TaskStatus.FAILED else "needs_clarification"
        steps.append({"step": "resolve_location", "status": status, "retries": location.retry_count})

    for name, result in (
        ("run_comparison", comparison),
        ("compare_other_models", state.get("other_models_step")),
    ):
        if result is not None:
            status = "unavailable"
            if result.value is not None:
                status = "completed" if result.value.options else "no_offers"
            steps.append({"step": name, "status": status, "retries": result.retry_count})

    if guidance is not None:
        status = "unavailable"
        if guidance.value is not None:
            status = "completed" if guidance.value.answer else "no_evidence"
        steps.append({"step": "retrieve_guidance", "status": status, "retries": guidance.retry_count})

    if state.get("workflow_step") == "prepare_review":
        steps.append({"step": "prepare_review", "status": outcome.status.value, "retries": 0})

    return steps


def build_graph(workflow: InsuranceDecisionWorkflow):
    graph = StateGraph(AgentState)

    def validate_request(state: AgentState) -> AgentState:
        return {
            "workflow_step": "validate_request",
            "outcome": workflow.validate(state["request"]),
        }

    def route_after_validation(state: AgentState) -> str:
        return "continue" if state.get("outcome") is None else "stop"

    def resolve_location(state: AgentState) -> AgentState:
        location_step = workflow.resolve_location(state["request"])
        return {
            "workflow_step": "resolve_location",
            "location_step": location_step,
            "outcome": location_step.outcome,
        }

    def route_after_location(state: AgentState) -> str:
        step = state["location_step"]
        return "continue" if step.outcome is None else "stop"

    def run_comparison(state: AgentState) -> AgentState:
        location_step = state["location_step"]
        if location_step.location is None:
            raise ValueError("comparison step requires a resolved municipality")
        if "comparison_step" in state:
            return {
                "workflow_step": "compare_other_models",
                "other_models_step": workflow.compare_other_models(
                    state["request"], location_step.location,
                ),
            }
        return {
            "workflow_step": "run_comparison",
            "comparison_step": workflow.compare(
                state["request"], location_step.location
            ),
        }

    def route_after_comparison(state: AgentState) -> str:
        if "other_models_step" not in state and workflow.should_check_other_models(
            state["request"], state["comparison_step"],
        ):
            return "search_again"
        return "guidance"

    def retrieve_guidance(state: AgentState) -> AgentState:
        return {
            "workflow_step": "retrieve_guidance",
            "guidance_step": workflow.retrieve_guidance(
                state["request"], state["comparison_step"], state.get("other_models_step"),
            ),
        }

    def prepare_review(state: AgentState) -> AgentState:
        return {
            "workflow_step": "prepare_review",
            "outcome": workflow.finalize(
                state["location_step"],
                state["comparison_step"],
                state["guidance_step"],
                request=state["request"],
                other_models_result=state.get("other_models_step"),
            ),
        }

    graph.add_node("validate_request", validate_request)
    graph.add_node("resolve_location", resolve_location)
    graph.add_node("run_comparison", run_comparison)
    graph.add_node("retrieve_guidance", retrieve_guidance)
    graph.add_node("prepare_review", prepare_review)

    graph.add_edge(START, "validate_request")
    graph.add_conditional_edges(
        "validate_request",
        route_after_validation,
        {"continue": "resolve_location", "stop": END},
    )
    graph.add_conditional_edges(
        "resolve_location",
        route_after_location,
        {"continue": "run_comparison", "stop": END},
    )
    graph.add_conditional_edges(
        "run_comparison",
        route_after_comparison,
        {"search_again": "run_comparison", "guidance": "retrieve_guidance"},
    )
    graph.add_edge("retrieve_guidance", "prepare_review")
    graph.add_edge("prepare_review", END)

    return graph.compile()
