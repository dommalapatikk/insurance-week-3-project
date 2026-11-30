from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from urllib.parse import urlparse


@dataclass(frozen=True)
class Request:
    municipality_query: str | None
    birth_year: int | None
    age_category: str | None
    accident_coverage: bool | None
    premium_year: int | None
    deductibles: tuple[int, ...] = ()
    models: tuple[str, ...] = ()
    guidance_question: str | None = None
    selected_municipality_id: str | None = None
    monthly_budget_chf: Decimal | None = None
    allow_other_models: bool = False

    def __post_init__(self) -> None:
        if self.monthly_budget_chf is not None and (
            not isinstance(self.monthly_budget_chf, Decimal)
            or not self.monthly_budget_chf.is_finite()
            or self.monthly_budget_chf <= 0
        ):
            raise ValueError("monthly_budget_chf must be a positive amount")
        if type(self.allow_other_models) is not bool:
            raise ValueError("allow_other_models must be a boolean")
        if self.accident_coverage is not None and type(self.accident_coverage) is not bool:
            raise ValueError("accident_coverage must be a boolean")
        if self.birth_year is not None and type(self.birth_year) is not int:
            raise ValueError("birth_year must be an integer")
        if self.birth_year is not None and self.age_category is not None:
            raise ValueError("provide birth_year or age_category, not both")
        if self.birth_year is not None and not 1900 <= self.birth_year <= date.today().year:
            raise ValueError("birth_year must be a valid year")
        if self.age_category is not None and not isinstance(self.age_category, str):
            raise ValueError("age_category must be a string")
        if self.age_category is not None and not self.age_category.strip():
            raise ValueError("age_category must not be empty")
        if self.premium_year is not None and type(self.premium_year) is not int:
            raise ValueError("premium_year must be an integer")
        if self.premium_year is not None and self.premium_year <= 0:
            raise ValueError("premium_year must be positive")
        if type(self.deductibles) is not tuple:
            raise ValueError("deductibles must be a tuple")
        if any(type(deductible) is not int for deductible in self.deductibles):
            raise ValueError("deductibles must be integers")
        if any(deductible < 0 for deductible in self.deductibles):
            raise ValueError("deductibles must be non-negative")
        if type(self.models) is not tuple:
            raise ValueError("models must be a tuple")
        if any(not isinstance(model, str) for model in self.models):
            raise ValueError("models must contain strings")
        if any(not model.strip() for model in self.models):
            raise ValueError("models must not contain empty values")
        if self.municipality_query is not None and not isinstance(self.municipality_query, str):
            raise ValueError("municipality_query must be a string")
        if self.municipality_query is not None and not self.municipality_query.strip():
            raise ValueError("municipality_query must not be empty")
        if (
            self.selected_municipality_id is not None
            and not isinstance(self.selected_municipality_id, str)
        ):
            raise ValueError("selected_municipality_id must be a string")
        if (
            self.selected_municipality_id is not None
            and not self.selected_municipality_id.strip()
        ):
            raise ValueError("selected_municipality_id must not be empty")
        if self.guidance_question is not None and not isinstance(self.guidance_question, str):
            raise ValueError("guidance_question must be a string")
        if self.guidance_question is not None and not self.guidance_question.strip():
            raise ValueError("guidance_question must not be empty")


@dataclass(frozen=True)
class LocationCandidate:
    municipality_id: str
    name: str
    canton: str = ""
    premium_region: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.municipality_id, str) or not isinstance(self.name, str):
            raise ValueError("municipality ID and name must be strings")
        if not self.municipality_id.strip() or not self.name.strip():
            raise ValueError("municipality ID and name must not be empty")
        if not isinstance(self.canton, str) or not isinstance(self.premium_region, str):
            raise ValueError("location canton and premium region must be strings")
        if self.canton and len(self.canton) != 2:
            raise ValueError("location canton must use a two-letter code")
        if self.premium_region and not self.premium_region.isdigit():
            raise ValueError("premium_region must be numeric")


@dataclass(frozen=True)
class LocationResolution:
    candidates: tuple[LocationCandidate, ...]

    def __post_init__(self) -> None:
        if type(self.candidates) is not tuple or any(
            not isinstance(candidate, LocationCandidate)
            for candidate in self.candidates
        ):
            raise ValueError("candidates must be a tuple of location candidates")
        ids = [candidate.municipality_id for candidate in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("location candidates must have unique IDs")


@dataclass(frozen=True)
class ComparisonProfile:
    municipality_id: str
    birth_year: int | None
    age_category: str | None
    accident_coverage: bool
    premium_year: int
    deductibles: tuple[int, ...]
    models: tuple[str, ...]
    canton: str = ""
    premium_region: str = ""


@dataclass(frozen=True)
class ComparisonOption:
    insurer: str
    monthly_premium: Decimal
    deductible: int
    model: str
    premium_year: int
    product_name: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.insurer, str) or not isinstance(self.model, str):
            raise ValueError("insurer and model must be strings")
        if not self.insurer.strip() or not self.model.strip():
            raise ValueError("insurer and model must not be empty")
        if self.product_name is not None and not isinstance(self.product_name, str):
            raise ValueError("product_name must be a string")
        if (
            not isinstance(self.monthly_premium, Decimal)
            or not self.monthly_premium.is_finite()
            or self.monthly_premium < 0
        ):
            raise ValueError("monthly_premium must be non-negative")
        if (
            type(self.deductible) is not int
            or type(self.premium_year) is not int
            or self.deductible < 0
            or self.premium_year <= 0
        ):
            raise ValueError("deductible and premium_year are invalid")


@dataclass(frozen=True)
class ComparisonResult:
    options: tuple[ComparisonOption, ...]
    assumptions: tuple[str, ...] = ()
    total_eligible_offers: int | None = None

    def __post_init__(self) -> None:
        if type(self.options) is not tuple or any(
            not isinstance(option, ComparisonOption) for option in self.options
        ):
            raise ValueError("options must be a tuple of comparison options")
        if type(self.assumptions) is not tuple or any(
            not isinstance(assumption, str) or not assumption.strip()
            for assumption in self.assumptions
        ):
            raise ValueError("assumptions must be a tuple of non-empty strings")
        if self.total_eligible_offers is not None and (
            type(self.total_eligible_offers) is not int
            or self.total_eligible_offers < len(self.options)
        ):
            raise ValueError("the eligible offer count must cover all returned options")


@dataclass(frozen=True)
class Citation:
    citation_id: str
    title: str
    url: str
    source_date: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.citation_id, str) or not isinstance(self.title, str):
            raise ValueError("citation ID and title must be strings")
        if not isinstance(self.url, str):
            raise ValueError("citation URL must be a string")
        if not self.citation_id.strip() or not self.title.strip():
            raise ValueError("citation ID and title must not be empty")
        parsed_url = urlparse(self.url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError("citation URL must be an absolute HTTPS URL")
        if self.source_date is not None:
            if not isinstance(self.source_date, str):
                raise ValueError("source_date must be a string")
            try:
                date.fromisoformat(self.source_date)
            except ValueError as exc:
                raise ValueError("source_date must be an ISO-8601 date") from exc


@dataclass(frozen=True)
class GuidanceResult:
    answer: str | None
    citations: tuple[Citation, ...] = ()
    abstention_reason: str | None = None

    def __post_init__(self) -> None:
        if self.answer is not None and not isinstance(self.answer, str):
            raise ValueError("answer must be a string")
        if type(self.citations) is not tuple:
            raise ValueError("citations must be a tuple")
        if self.answer is not None:
            if not self.answer.strip() or not self.citations:
                raise ValueError("answered guidance requires text and citations")
            if any(not isinstance(citation, Citation) for citation in self.citations):
                raise ValueError("citations must contain citation values")
            if self.abstention_reason is not None:
                raise ValueError("answered guidance cannot have an abstention reason")
        else:
            if not self.abstention_reason:
                raise ValueError("abstained guidance requires a reason")
            if self.citations:
                raise ValueError("abstained guidance cannot contain citations")


class TaskStatus(StrEnum):
    NEEDS_CLARIFICATION = "needs_clarification"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


@dataclass(frozen=True)
class BudgetReview:
    monthly_limit_chf: Decimal
    within_budget: bool | None
    searched_other_models: bool
    preferred_lowest_monthly_chf: Decimal | None
    monthly_difference_chf: Decimal | None


@dataclass(frozen=True)
class TaskOutcome:
    status: TaskStatus
    comparison: ComparisonResult | None = None
    guidance: GuidanceResult | None = None
    clarification_field: str | None = None
    clarification_question: str | None = None
    location_candidates: tuple[LocationCandidate, ...] = ()
    unavailable_capabilities: tuple[str, ...] = ()
    retry_counts: tuple[tuple[str, int], ...] = ()
    review_required: bool = True
    action_boundary: str = (
        "Informational only. This assistant does not submit or change coverage."
    )
    budget: BudgetReview | None = None

    def __post_init__(self) -> None:
        if self.status is TaskStatus.NEEDS_CLARIFICATION:
            if not self.clarification_field or not self.clarification_question:
                raise ValueError("clarification outcomes require a question")
        elif self.clarification_field is not None or self.clarification_question is not None:
            raise ValueError("only clarification outcomes may include a question")
