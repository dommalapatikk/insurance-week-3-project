from __future__ import annotations

import unittest
from decimal import Decimal

from insurance_agent.application.ports import (
    GuidanceRetriever,
    InvalidToolResponse,
    LocationResolver,
    PremiumComparator,
    TransientToolError,
)
from insurance_agent.application.workflow import InsuranceDecisionWorkflow
from insurance_agent.domain.models import (
    ComparisonOption,
    ComparisonResult,
    Citation,
    GuidanceResult,
    LocationCandidate,
    LocationResolution,
    Request,
    TaskStatus,
)
from insurance_agent.orchestration.graph import build_graph


class FakeLocationResolver(LocationResolver):
    def __init__(self, result: LocationResolution) -> None:
        self.result = result
        self.calls: list[str] = []

    def resolve(
        self,
        municipality_query: str,
        selected_municipality_id: str | None = None,
    ) -> LocationResolution:
        self.calls.append(municipality_query)
        return self.result


class FakePremiumComparator(PremiumComparator):
    def __init__(self, result: ComparisonResult) -> None:
        self.result = result
        self.requests = []
        self.failures_remaining = 0

    def compare(self, request) -> ComparisonResult:
        self.requests.append(request)
        if self.failures_remaining:
            self.failures_remaining -= 1
            raise TransientToolError("temporary comparison outage")
        return self.result


class FakeGuidanceRetriever(GuidanceRetriever):
    def __init__(self, result: GuidanceResult) -> None:
        self.result = result
        self.questions: list[str] = []

    def retrieve(self, question: str) -> GuidanceResult:
        self.questions.append(question)
        return self.result


def valid_request(**overrides) -> Request:
    values = {
        "municipality_query": "Zürich",
        "birth_year": 1990,
        "age_category": None,
        "accident_coverage": False,
        "premium_year": 2027,
        "deductibles": (2500,),
        "models": ("standard",),
        "guidance_question": "How does the deductible work?",
    }
    values.update(overrides)
    return Request(**values)


def setup_workflow(
    *,
    locations: LocationResolution | None = None,
    comparison: ComparisonResult | None = None,
    guidance: GuidanceResult | None = None,
) -> tuple[
    InsuranceDecisionWorkflow,
    FakeLocationResolver,
    FakePremiumComparator,
    FakeGuidanceRetriever,
]:
    location_resolver = FakeLocationResolver(
        locations
        or LocationResolution(
            candidates=(LocationCandidate("261", "Zürich"),)
        )
    )
    comparator = FakePremiumComparator(
        comparison
        or ComparisonResult(
            options=(
                ComparisonOption(
                    insurer="Example",
                    monthly_premium=Decimal("412.50"),
                    deductible=2500,
                    model="standard",
                    premium_year=2027,
                ),
            ),
            assumptions=("Accident coverage excluded",),
        )
    )
    retriever = FakeGuidanceRetriever(
        guidance
        or GuidanceResult(
            answer="The deductible is the amount paid before cost sharing.",
            citations=(
                Citation(
                    citation_id="bag-guide#deductible",
                    title="Deductibles",
                    url="https://example.test/deductibles",
                    source_date="2026-01-01",
                ),
            ),
        )
    )
    return (
        InsuranceDecisionWorkflow(
            location_resolver=location_resolver,
            comparator=comparator,
            guidance_retriever=retriever,
        ),
        location_resolver,
        comparator,
        retriever,
    )


class InsuranceDecisionWorkflowTests(unittest.TestCase):
    def test_missing_inputs_ask_one_question_before_calling_tools(self) -> None:
        workflow, locations, comparator, guidance = setup_workflow()

        outcome = workflow.execute(valid_request(accident_coverage=None))

        self.assertEqual(outcome.status, TaskStatus.NEEDS_CLARIFICATION)
        self.assertEqual(outcome.clarification_field, "accident_coverage")
        self.assertEqual(len(locations.calls), 0)
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_ambiguous_location_requires_selection_before_other_tools(self) -> None:
        candidates = (
            LocationCandidate("1", "Example North"),
            LocationCandidate("2", "Example South"),
        )
        workflow, locations, comparator, guidance = setup_workflow(
            locations=LocationResolution(candidates=candidates)
        )

        outcome = workflow.execute(valid_request(municipality_query="Example"))

        self.assertEqual(outcome.status, TaskStatus.NEEDS_CLARIFICATION)
        self.assertEqual(outcome.location_candidates, candidates)
        self.assertEqual(locations.calls, ["Example"])
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_success_preserves_comparison_values_and_citations(self) -> None:
        result = ComparisonResult(
            options=(
                ComparisonOption(
                    insurer="Insurer A",
                    monthly_premium=Decimal("300.10"),
                    deductible=2500,
                    model="family-doctor",
                    premium_year=2027,
                ),
            ),
            assumptions=("Official source result",),
        )
        cited_guidance = GuidanceResult(
            answer="Use the cited guidance.",
            citations=(
                Citation(
                    citation_id="bag-guide#deductible",
                    title="Deductibles",
                    url="https://example.test/deductibles",
                    source_date="2026-01-01",
                ),
            ),
        )
        workflow, locations, comparator, guidance = setup_workflow(
            comparison=result,
            guidance=cited_guidance,
        )

        outcome = workflow.execute(
            valid_request(deductibles=(300, 2500), models=("family-doctor",))
        )

        self.assertEqual(outcome.status, TaskStatus.COMPLETED)
        self.assertEqual(outcome.comparison, result)
        self.assertEqual(outcome.guidance, cited_guidance)
        self.assertEqual(len(comparator.requests), 1)
        self.assertEqual(comparator.requests[0].municipality_id, "261")
        self.assertEqual(comparator.requests[0].birth_year, 1990)
        self.assertEqual(comparator.requests[0].deductibles, (300, 2500))
        self.assertEqual(comparator.requests[0].models, ("family-doctor",))
        self.assertEqual(locations.calls, ["Zürich"])
        self.assertEqual(guidance.questions, ["How does the deductible work?"])

    def test_transient_comparison_failure_retries_exactly_once(self) -> None:
        workflow, _, comparator, _ = setup_workflow()
        comparator.failures_remaining = 1

        outcome = workflow.execute(valid_request())

        self.assertEqual(outcome.status, TaskStatus.COMPLETED)
        self.assertEqual(len(comparator.requests), 2)

    def test_persistent_comparison_failure_is_explicit_and_never_fabricates_prices(
        self,
    ) -> None:
        workflow, _, comparator, _ = setup_workflow()
        comparator.failures_remaining = 2

        outcome = workflow.execute(valid_request())

        self.assertEqual(outcome.status, TaskStatus.PARTIAL)
        self.assertIsNone(outcome.comparison)
        self.assertIn("comparison", outcome.unavailable_capabilities)
        self.assertEqual(len(comparator.requests), 2)

    def test_valid_empty_comparison_is_not_retried(self) -> None:
        workflow, _, comparator, _ = setup_workflow(
            comparison=ComparisonResult(options=())
        )

        outcome = workflow.execute(valid_request())

        self.assertEqual(outcome.status, TaskStatus.COMPLETED)
        self.assertEqual(outcome.comparison, ComparisonResult(options=()))
        self.assertEqual(len(comparator.requests), 1)

    def test_selected_location_must_match_resolver_output(self) -> None:
        workflow, _, comparator, guidance = setup_workflow()

        outcome = workflow.execute(
            valid_request(selected_municipality_id="not-the-resolved-id")
        )

        self.assertEqual(outcome.status, TaskStatus.NEEDS_CLARIFICATION)
        self.assertEqual(outcome.clarification_field, "municipality")
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_invalid_location_response_is_reported_without_invoking_other_tools(
        self,
    ) -> None:
        workflow, locations, comparator, guidance = setup_workflow()
        locations.result = object()

        outcome = workflow.execute(valid_request())

        self.assertEqual(outcome.status, TaskStatus.FAILED)
        self.assertIn("location", outcome.unavailable_capabilities)
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_invalid_comparison_output_is_not_returned_or_retried(self) -> None:
        result = ComparisonResult(
            options=(
                ComparisonOption(
                    insurer="Insurer A",
                    monthly_premium=Decimal("300.10"),
                    deductible=2500,
                    model="standard",
                    premium_year=2026,
                ),
            )
        )
        workflow, _, comparator, _ = setup_workflow(comparison=result)

        outcome = workflow.execute(valid_request())

        self.assertEqual(outcome.status, TaskStatus.PARTIAL)
        self.assertIsNone(outcome.comparison)
        self.assertIn("comparison", outcome.unavailable_capabilities)
        self.assertEqual(len(comparator.requests), 1)

    def test_rejects_non_boolean_accident_input(self) -> None:
        with self.assertRaises(ValueError):
            valid_request(accident_coverage="no")

    def test_rejects_answer_without_citations(self) -> None:
        with self.assertRaises(ValueError):
            GuidanceResult(answer="Unsupported answer.")

    def test_comparison_option_requires_a_finite_decimal_premium(self) -> None:
        with self.assertRaises(ValueError):
            ComparisonOption(
                insurer="Insurer A",
                monthly_premium=Decimal("Infinity"),
                deductible=2500,
                model="standard",
                premium_year=2027,
            )

    def test_comparison_result_rejects_untyped_options(self) -> None:
        with self.assertRaises(ValueError):
            ComparisonResult(options=("not a comparison option",))

    def test_graph_asks_for_missing_input_without_invoking_tools(self) -> None:
        workflow, locations, comparator, guidance = setup_workflow()

        state = build_graph(workflow).invoke(
            {"request": valid_request(accident_coverage=None)}
        )

        self.assertEqual(
            state["outcome"].status,
            TaskStatus.NEEDS_CLARIFICATION,
        )
        self.assertEqual(locations.calls, [])
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_graph_returns_location_clarification_without_other_tool_calls(
        self,
    ) -> None:
        candidates = (
            LocationCandidate("1", "Example North"),
            LocationCandidate("2", "Example South"),
        )
        workflow, locations, comparator, guidance = setup_workflow(
            locations=LocationResolution(candidates=candidates)
        )

        state = build_graph(workflow).invoke(
            {"request": valid_request(municipality_query="Example")}
        )

        self.assertEqual(
            state["outcome"].status,
            TaskStatus.NEEDS_CLARIFICATION,
        )
        self.assertEqual(state["outcome"].location_candidates, candidates)
        self.assertEqual(comparator.requests, [])
        self.assertEqual(guidance.questions, [])

    def test_graph_routes_valid_task_through_read_only_workflow(self) -> None:
        workflow, locations, comparator, guidance = setup_workflow()

        state = build_graph(workflow).invoke({"request": valid_request()})

        self.assertEqual(state["outcome"].status, TaskStatus.COMPLETED)
        self.assertEqual(locations.calls, ["Zürich"])
        self.assertEqual(len(comparator.requests), 1)
        self.assertEqual(guidance.questions, ["How does the deductible work?"])


if __name__ == "__main__":
    unittest.main()
