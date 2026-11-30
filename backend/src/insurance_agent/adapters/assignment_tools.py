"""Week 3 ports backed by the same three read-only capabilities as Week 2."""

import sqlite3
from asyncio import run

from compare_insurance_api.api.dependencies import get_search_locations
from compare_insurance_api.application.use_cases import ComparePremiums
from compare_insurance_api.domain.models import (
    AgeCategory, Deductible, InsuranceModel, SearchCriteria,
    age_category_for_birth_year, valid_deductibles,
)
from insurance_agent.application.ports import TransientToolError
from insurance_agent.domain.models import (
    Citation, ComparisonOption, ComparisonProfile, ComparisonResult,
    GuidanceResult, LocationCandidate, LocationResolution,
)
from insurance_evidence.application.answer_question import AnswerQuestion


class AssignmentTools:
    def __init__(self, comparison: ComparePremiums, questions: AnswerQuestion) -> None:
        self._comparison = comparison
        self._questions = questions

    def resolve(self, municipality_query: str, selected_municipality_id: str | None = None) -> LocationResolution:
        locations = run(get_search_locations().execute(municipality_query, limit=20))
        unique = {
            item.municipality_id: LocationCandidate(
                item.municipality_id, item.municipality_name, item.canton, item.premium_region,
            ) for item in locations
        }
        if selected_municipality_id in unique:
            return LocationResolution((unique[selected_municipality_id],))
        return LocationResolution(tuple(unique.values()))

    def compare(self, profile: ComparisonProfile) -> ComparisonResult:
        age = (
            age_category_for_birth_year(profile.birth_year, premium_year=profile.premium_year)
            if profile.birth_year is not None else AgeCategory(profile.age_category)
        )
        criteria = SearchCriteria(
            canton=profile.canton,
            region=profile.premium_region,
            age_category=age,
            accident_coverage=profile.accident_coverage,
            deductibles=tuple(Deductible(item) for item in profile.deductibles)
            or tuple(sorted(valid_deductibles(age))),
            insurance_models=tuple(InsuranceModel(item) for item in profile.models)
            or tuple(InsuranceModel),
            premium_year=profile.premium_year,
            municipality_id=profile.municipality_id,
        )
        try:
            result = run(self._comparison.execute(criteria))
        except sqlite3.OperationalError as exc:
            raise TransientToolError("The official premium catalogue is temporarily unavailable.") from exc

        return ComparisonResult(
            options=tuple(
                ComparisonOption(
                    ranked.offer.insurer_name, ranked.offer.monthly_premium_chf,
                    int(ranked.offer.deductible), ranked.offer.insurance_model.value,
                    ranked.offer.premium_year,
                    product_name=ranked.offer.product_name,
                )
                for ranked in result.offers
            ),
            assumptions=(
                f"BAG {criteria.premium_year} gross monthly premiums for {criteria.canton}, region {criteria.region}.",
                "Accident coverage included." if criteria.accident_coverage else "Accident coverage excluded.",
                "Premiums do not include subsidies or future out-of-pocket costs.",
            ),
            total_eligible_offers=result.total_eligible_offers,
        )

    def retrieve(self, question: str) -> GuidanceResult:
        result = self._questions.execute(question)
        if result.status.value != "answered":
            return GuidanceResult(
                answer=None,
                abstention_reason=(
                    "I couldn’t answer that from my sources. Try a question about "
                    "Swiss basic insurance, deductibles, accident cover or switching insurers."
                ),
            )
        citations = tuple(
            Citation(
                item.chunk.chunk_id, item.chunk.source.title, item.chunk.source.canonical_url,
                item.chunk.source.published_at,
            ) for item in result.evidence if item.chunk.chunk_id in result.citation_ids
        )
        return GuidanceResult(answer=result.answer, citations=citations)
