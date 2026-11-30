from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TypeVar

from insurance_agent.application.ports import (
    GuidanceRetriever,
    InvalidToolResponse,
    LocationResolver,
    PermanentToolError,
    PremiumComparator,
    TransientToolError,
)
from insurance_agent.domain.models import (
    BudgetReview,
    ComparisonProfile,
    ComparisonResult,
    GuidanceResult,
    LocationCandidate,
    LocationResolution,
    Request,
    TaskOutcome,
    TaskStatus,
)

T = TypeVar("T")

_MODEL_GUIDANCE = {
    "standard": "What is the basic-insurance deductible?",
    "praxis": "How does a PRAXIS insurance model work?",
    "tel_dig": "How does a telemedicine model work?",
    "pharm": "How does a PHARM pharmacy-first insurance model work?",
    "flex": "How do FLEX flexible first-contact insurance models work?",
}


@dataclass(frozen=True)
class CapabilityResult[T]:
    value: T | None
    retry_count: int
    available: bool


@dataclass(frozen=True)
class LocationStepResult:
    location: LocationCandidate | None
    outcome: TaskOutcome | None
    retry_count: int


class InsuranceDecisionWorkflow:
    """Coordinates typed, read-only capabilities for one comparison."""

    def __init__(
        self,
        *,
        location_resolver: LocationResolver,
        comparator: PremiumComparator,
        guidance_retriever: GuidanceRetriever,
    ) -> None:
        self._location_resolver = location_resolver
        self._comparator = comparator
        self._guidance_retriever = guidance_retriever

    def execute(self, request: Request) -> TaskOutcome:
        validation = self.validate(request)
        if validation is not None:
            return validation
        location_step = self.resolve_location(request)
        if location_step.outcome is not None:
            return location_step.outcome
        if location_step.location is None:
            raise ValueError("location step completed without a resolved municipality")
        comparison_step = self.compare(request, location_step.location)
        other_models_step = (
            self.compare_other_models(request, location_step.location)
            if self.should_check_other_models(request, comparison_step) else None
        )
        guidance_step = self.retrieve_guidance(request, comparison_step, other_models_step)
        return self.finalize(
            location_step, comparison_step, guidance_step,
            request=request, other_models_result=other_models_step,
        )

    def validate(self, request: Request) -> TaskOutcome | None:
        missing = _first_missing_field(request)
        if missing is not None:
            field, question = missing
            return TaskOutcome(
                status=TaskStatus.NEEDS_CLARIFICATION,
                clarification_field=field,
                clarification_question=question,
            )
        return None

    def resolve_location(self, request: Request) -> LocationStepResult:
        if request.municipality_query is None:
            raise ValueError("municipality_query is required")
        location_result = _invoke(
            lambda: _validated_location(
                self._location_resolver,
                request.municipality_query,
                request.selected_municipality_id,
            )
        )
        if not location_result.available:
            return LocationStepResult(
                location=None,
                outcome=TaskOutcome(
                    status=TaskStatus.FAILED,
                    unavailable_capabilities=("location",),
                    retry_counts=(("location", location_result.retry_count),),
                ),
                retry_count=location_result.retry_count,
            )

        if not isinstance(location_result.value, LocationResolution):
            return LocationStepResult(
                location=None,
                outcome=TaskOutcome(
                    status=TaskStatus.FAILED,
                    unavailable_capabilities=("location",),
                    retry_counts=(("location", location_result.retry_count),),
                ),
                retry_count=location_result.retry_count,
            )
        candidates = location_result.value.candidates
        if len(candidates) != 1:
            if not candidates:
                return LocationStepResult(
                    location=None,
                    outcome=TaskOutcome(
                        status=TaskStatus.NEEDS_CLARIFICATION,
                        clarification_field="municipality_query",
                        clarification_question=(
                            "I couldn’t find that municipality. Try its name or a four-digit postcode."
                        ),
                        retry_counts=(("location", location_result.retry_count),),
                    ),
                    retry_count=location_result.retry_count,
                )
            return LocationStepResult(
                location=None,
                outcome=TaskOutcome(
                    status=TaskStatus.NEEDS_CLARIFICATION,
                    clarification_field="municipality",
                    clarification_question="Which municipality do you mean?",
                    location_candidates=candidates,
                    retry_counts=(("location", location_result.retry_count),),
                ),
                retry_count=location_result.retry_count,
            )
        if (
            request.selected_municipality_id is not None
            and candidates[0].municipality_id != request.selected_municipality_id
        ):
            return LocationStepResult(
                location=None,
                outcome=TaskOutcome(
                    status=TaskStatus.NEEDS_CLARIFICATION,
                    clarification_field="municipality",
                    clarification_question="Please select one of the returned municipalities.",
                    location_candidates=candidates,
                    retry_counts=(("location", location_result.retry_count),),
                ),
                retry_count=location_result.retry_count,
            )

        return LocationStepResult(
            location=candidates[0],
            outcome=None,
            retry_count=location_result.retry_count,
        )

    def compare(
        self, request: Request, location: LocationCandidate
    ) -> CapabilityResult[ComparisonResult]:
        profile = _comparison_profile(request, location)
        return _invoke(
            lambda: _validated_comparison(self._comparator, profile)
        )

    @staticmethod
    def should_check_other_models(
        request: Request, preferred: CapabilityResult[ComparisonResult]
    ) -> bool:
        limit = request.monthly_budget_chf
        return (
            limit is not None
            and request.allow_other_models
            and bool(request.models)
            and preferred.value is not None
            and all(offer.monthly_premium > limit for offer in preferred.value.options)
        )

    def compare_other_models(
        self, request: Request, location: LocationCandidate
    ) -> CapabilityResult[ComparisonResult]:
        return self.compare(replace(request, models=()), location)

    def retrieve_guidance(
        self, request: Request,
        comparison: CapabilityResult[ComparisonResult] | None = None,
        other_models: CapabilityResult[ComparisonResult] | None = None,
    ) -> CapabilityResult[GuidanceResult]:
        question = request.guidance_question
        if request.monthly_budget_chf is not None and request.accident_coverage:
            pricing = _available_comparison(comparison, other_models)
            if pricing is not None and pricing.options:
                question = _MODEL_GUIDANCE.get(pricing.options[0].model, question)
        if question is None:
            raise ValueError("guidance_question is required")
        return _invoke(
            lambda: _validated_guidance(
                self._guidance_retriever, question,
            )
        )

    def finalize(
        self,
        location_step: LocationStepResult,
        comparison_result: CapabilityResult[ComparisonResult],
        guidance_result: CapabilityResult[GuidanceResult],
        *,
        request: Request | None = None,
        other_models_result: CapabilityResult[ComparisonResult] | None = None,
    ) -> TaskOutcome:
        if location_step.outcome is not None:
            return location_step.outcome

        unavailable: list[str] = []
        retry_counts = [
            ("location", location_step.retry_count),
            ("comparison", comparison_result.retry_count),
            ("guidance", guidance_result.retry_count),
        ]
        if not comparison_result.available:
            unavailable.append("comparison")
        if not guidance_result.available:
            unavailable.append("guidance")
        if other_models_result is not None:
            retry_counts.append(("other_models", other_models_result.retry_count))
            if not other_models_result.available:
                unavailable.append("other_models")

        comparison = _available_comparison(comparison_result, other_models_result)
        budget = None
        if request is not None and request.monthly_budget_chf is not None:
            limit = request.monthly_budget_chf
            checked = comparison.options if comparison is not None else ()
            in_budget = tuple(offer for offer in checked if offer.monthly_premium <= limit)
            complete = comparison is not None and "other_models" not in unavailable
            preferred = comparison_result.value
            preferred_lowest = (
                preferred.options[0].monthly_premium
                if preferred is not None and preferred.options else None
            )
            budget = BudgetReview(
                monthly_limit_chf=limit,
                within_budget=bool(in_budget) if complete else None,
                searched_other_models=other_models_result is not None,
                preferred_lowest_monthly_chf=preferred_lowest,
                monthly_difference_chf=(
                    preferred_lowest - in_budget[0].monthly_premium
                    if other_models_result is not None and in_budget and preferred_lowest is not None else None
                ),
            )
            if comparison is not None:
                comparison = replace(
                    comparison, options=in_budget or checked[:1], total_eligible_offers=None
                )
        guidance = guidance_result.value
        status = TaskStatus.COMPLETED if not unavailable else TaskStatus.PARTIAL
        if unavailable and comparison is None and (guidance is None or guidance.answer is None):
            status = TaskStatus.FAILED
        return TaskOutcome(
            status=status,
            comparison=comparison,
            guidance=guidance,
            unavailable_capabilities=tuple(unavailable),
            retry_counts=tuple(retry_counts),
            budget=budget,
        )


def _available_comparison(
    preferred: CapabilityResult[ComparisonResult] | None,
    other_models: CapabilityResult[ComparisonResult] | None,
) -> ComparisonResult | None:
    if other_models is not None and other_models.value is not None:
        return other_models.value
    return preferred.value if preferred is not None else None


def _first_missing_field(request: Request) -> tuple[str, str] | None:
    required = (
        (
            "municipality_query",
            request.municipality_query,
            "Which municipality should I use?",
        ),
        (
            "birth_year_or_age_category",
            request.birth_year if request.birth_year is not None else request.age_category,
            "What is the birth year or age category for the comparison?",
        ),
        (
            "accident_coverage",
            request.accident_coverage,
            "Should accident coverage be included?",
        ),
        (
            "premium_year",
            request.premium_year,
            "Which premium year should I compare?",
        ),
        (
            "guidance_question",
            request.guidance_question,
            "What insurance question should I explain with sources?",
        ),
    )
    for field, value, question in required:
        if value is None:
            return field, question
    return None


def _comparison_profile(
    request: Request, location: LocationCandidate
) -> ComparisonProfile:
    if (
        request.accident_coverage is None
        or request.premium_year is None
        or (request.birth_year is None and request.age_category is None)
    ):
        raise ValueError("comparison request is missing validated profile values")
    return ComparisonProfile(
        municipality_id=location.municipality_id,
        birth_year=request.birth_year,
        age_category=request.age_category,
        accident_coverage=request.accident_coverage,
        premium_year=request.premium_year,
        deductibles=request.deductibles,
        models=request.models,
        canton=location.canton,
        premium_region=location.premium_region,
    )


def _validated_comparison(
    comparator: PremiumComparator, profile: ComparisonProfile
) -> ComparisonResult:
    result = comparator.compare(profile)
    if not isinstance(result, ComparisonResult):
        raise InvalidToolResponse("comparison capability returned an invalid result")
    for option in result.options:
        if option.premium_year != profile.premium_year:
            raise InvalidToolResponse("comparison result has an unexpected premium year")
        if profile.deductibles and option.deductible not in profile.deductibles:
            raise InvalidToolResponse("comparison result has an unexpected deductible")
        if profile.models and option.model not in profile.models:
            raise InvalidToolResponse("comparison result has an unexpected model")
    return result


def _validated_location(
    resolver: LocationResolver,
    municipality_query: str,
    selected_municipality_id: str | None,
) -> LocationResolution:
    result = resolver.resolve(municipality_query, selected_municipality_id)
    if not isinstance(result, LocationResolution):
        raise InvalidToolResponse("location resolver returned an invalid result")
    return result


def _validated_guidance(
    retriever: GuidanceRetriever, question: str
) -> GuidanceResult:
    result = retriever.retrieve(question)
    if not isinstance(result, GuidanceResult):
        raise InvalidToolResponse("guidance capability returned an invalid result")
    return result


def _invoke[T](operation: Callable[[], T]) -> CapabilityResult[T]:
    try:
        return CapabilityResult(operation(), retry_count=0, available=True)
    except TransientToolError:
        try:
            return CapabilityResult(operation(), retry_count=1, available=True)
        except (TransientToolError, PermanentToolError):
            return CapabilityResult(None, retry_count=1, available=False)
    except PermanentToolError:
        return CapabilityResult(None, retry_count=0, available=False)
