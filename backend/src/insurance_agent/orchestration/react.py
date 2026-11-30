from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import logging
from time import monotonic
from typing import Protocol

from insurance_agent.application.workflow import CapabilityResult, InsuranceDecisionWorkflow
from insurance_agent.domain.models import ComparisonResult, GuidanceResult, LocationCandidate, Request


logger = logging.getLogger(__name__)


class Action(StrEnum):
    SEARCH_PREFERRED = "search_preferred_prices"
    SEARCH_OTHER_MODELS = "search_other_models"
    RETRIEVE_GUIDANCE = "retrieve_official_guidance"
    FINISH = "finish_review"


class SelectionError(Exception):
    """The model could not select an available action."""


@dataclass(frozen=True)
class Observation:
    action: Action
    facts: dict[str, bool | None]


class ToolSelector(Protocol):
    def choose(
        self, actions: tuple[Action, ...], observations: tuple[Observation, ...], timeout: float,
    ) -> Action: ...


@dataclass
class ToolRun:
    workflow: InsuranceDecisionWorkflow
    request: Request
    location: LocationCandidate
    comparison: CapabilityResult[ComparisonResult] | None = None
    other_models: CapabilityResult[ComparisonResult] | None = None
    guidance: CapabilityResult[GuidanceResult] | None = None

    def can_widen(self) -> bool:
        return (
            self.comparison is not None
            and self.other_models is None
            and self.workflow.should_check_other_models(self.request, self.comparison)
        )

    def available_actions(self) -> tuple[Action, ...]:
        actions: list[Action] = []
        if self.comparison is None:
            actions.append(Action.SEARCH_PREFERRED)
        if self.can_widen():
            actions.append(Action.SEARCH_OTHER_MODELS)
        if self.guidance is None:
            actions.append(Action.RETRIEVE_GUIDANCE)
        if self.comparison is not None and self.guidance is not None and not self.can_widen():
            actions.append(Action.FINISH)
        return tuple(actions)

    def execute(self, action: Action) -> Observation:
        if action is Action.RETRIEVE_GUIDANCE:
            self.guidance = self.workflow.retrieve_guidance(
                self.request, self.comparison, self.other_models,
            )
            return Observation(action, {
                "tool_available": self.guidance.available,
                "cited_guidance_found": bool(self.guidance.value and self.guidance.value.citations),
            })

        if action is Action.SEARCH_PREFERRED:
            result = self.workflow.compare(self.request, self.location)
            self.comparison = result
        elif action is Action.SEARCH_OTHER_MODELS:
            result = self.workflow.compare_other_models(self.request, self.location)
            self.other_models = result
        else:
            raise ValueError("Finish is handled by the tool loop")

        # Guidance may change when a price lookup finds a different model.
        if self.request.monthly_budget_chf is not None and self.request.accident_coverage:
            self.guidance = None

        budget = self.request.monthly_budget_chf
        offers = result.value.options if result.value is not None else ()
        return Observation(action, {
            "tool_available": result.available,
            "offers_found": bool(offers),
            "budget_met": any(offer.monthly_premium <= budget for offer in offers)
            if budget is not None and result.available else None,
            "wider_search_permitted": self.can_widen(),
        })


def run_tool_loop(run: ToolRun, selector: ToolSelector) -> tuple[tuple[Action, ...], bool]:
    observations: list[Observation] = []
    deadline = monotonic() + 10.0
    # Three reads can occur, with guidance refreshed after each changed search.
    for _ in range(6):
        allowed = run.available_actions()
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        try:
            action = selector.choose(allowed, tuple(observations), remaining)
            if action not in allowed:
                raise SelectionError("Action outside the allowed set")
        except SelectionError as exc:
            logger.warning("ReAct switched to the standard workflow: %s", exc)
            break
        if action is Action.FINISH:
            return tuple(item.action for item in observations) + (action,), True
        observations.append(run.execute(action))

    # Resume from verified tool results if inference is unavailable.
    if run.comparison is None:
        run.execute(Action.SEARCH_PREFERRED)
    if run.can_widen():
        run.execute(Action.SEARCH_OTHER_MODELS)
    if run.guidance is None:
        run.execute(Action.RETRIEVE_GUIDANCE)
    return tuple(item.action for item in observations), False
