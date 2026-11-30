import unittest

from insurance_evidence.application.answer_question import AnswerQuestion
from insurance_evidence.domain.models import (
    AnswerDraft,
    AnswerStatus,
    Chunk,
    RetrievedPassage,
    SourceMetadata,
)


def passage(chunk_id: str = "chunk-1", score: float = 0.9) -> RetrievedPassage:
    return RetrievedPassage(
        chunk=Chunk(
            chunk_id=chunk_id,
            document_id="bag-2027",
            ordinal=0,
            text="The deductible is the amount paid before cost sharing.",
            source=SourceMetadata(
                title="Guide",
                publisher="BAG",
                canonical_url="https://example.test/guide",
                language="en",
                document_type="html",
                fetched_at="2026-11-06",
                reuse_status="permitted",
                checksum="b" * 64,
            ),
        ),
        score=score,
    )


class FakeRetriever:
    def __init__(self, passages: list[RetrievedPassage]) -> None:
        self.passages = passages
        self.calls = 0

    def retrieve(self, question: str, limit: int) -> list[RetrievedPassage]:
        self.calls += 1
        return self.passages


class FakeAnswerGenerator:
    def __init__(self, draft: AnswerDraft) -> None:
        self.draft = draft
        self.calls = 0

    def generate(
        self, question: str, evidence: list[RetrievedPassage]
    ) -> AnswerDraft:
        self.calls += 1
        return self.draft


class AnswerQuestionTests(unittest.TestCase):
    def test_greeting_gets_a_local_reply_without_retrieval_or_model_calls(self) -> None:
        retriever = FakeRetriever([])
        generator = FakeAnswerGenerator(AnswerDraft("", ()))

        result = AnswerQuestion(
            retriever=retriever,
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("Hi there!!!")

        self.assertEqual(result.status, AnswerStatus.CONVERSATIONAL)
        self.assertIn("Swiss compulsory basic health insurance", result.answer)
        self.assertEqual(result.citation_ids, ())
        self.assertEqual(result.evidence, ())
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(generator.calls, 0)

    def test_generates_answer_with_valid_retrieved_citation(self) -> None:
        retriever = FakeRetriever([passage()])
        generator = FakeAnswerGenerator(
            AnswerDraft("The deductible is paid first.", ("chunk-1",))
        )

        result = AnswerQuestion(
            retriever=retriever,
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("What is a deductible?")

        self.assertEqual(result.status, AnswerStatus.ANSWERED)
        self.assertEqual(result.answer, "The deductible is paid first.")
        self.assertEqual(result.citation_ids, ("chunk-1",))
        self.assertEqual(generator.calls, 1)

    def test_abstains_without_calling_model_when_no_evidence(self) -> None:
        retriever = FakeRetriever([])
        generator = FakeAnswerGenerator(AnswerDraft("Unsupported", ()))

        result = AnswerQuestion(
            retriever=retriever,
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("What is the insurer's unpublished policy?")

        self.assertEqual(result.status, AnswerStatus.ABSTAINED)
        self.assertEqual(result.reason, "no_evidence")
        self.assertEqual(generator.calls, 0)

    def test_abstains_when_best_retrieval_score_is_below_threshold(self) -> None:
        generator = FakeAnswerGenerator(AnswerDraft("Unsupported", ()))
        result = AnswerQuestion(
            retriever=FakeRetriever([passage(score=0.2)]),
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("Question with weak evidence")

        self.assertEqual(result.status, AnswerStatus.ABSTAINED)
        self.assertEqual(result.reason, "insufficient_evidence")
        self.assertEqual(generator.calls, 0)

    def test_abstains_if_model_cites_a_passage_not_retrieved(self) -> None:
        generator = FakeAnswerGenerator(
            AnswerDraft("An answer with an invented source.", ("other-chunk",))
        )
        result = AnswerQuestion(
            retriever=FakeRetriever([passage()]),
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("Question")

        self.assertEqual(result.status, AnswerStatus.ABSTAINED)
        self.assertEqual(result.reason, "invalid_citations")
        self.assertEqual(result.citation_ids, ())

    def test_reports_empty_answer_separately_from_invalid_citations(self) -> None:
        generator = FakeAnswerGenerator(AnswerDraft("", ("chunk-1",)))
        result = AnswerQuestion(
            retriever=FakeRetriever([passage()]),
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("Question")

        self.assertEqual(result.status, AnswerStatus.ABSTAINED)
        self.assertEqual(result.reason, "empty_answer")

    def test_reports_missing_citations_separately_from_invalid_citations(self) -> None:
        generator = FakeAnswerGenerator(AnswerDraft("A supported answer.", ()))
        result = AnswerQuestion(
            retriever=FakeRetriever([passage()]),
            answer_generator=generator,
            minimum_score=0.5,
            result_limit=5,
        ).execute("Question")

        self.assertEqual(result.status, AnswerStatus.ABSTAINED)
        self.assertEqual(result.reason, "missing_citations")

    def test_rejects_empty_question(self) -> None:
        with self.assertRaises(ValueError):
            AnswerQuestion(
                retriever=FakeRetriever([]),
                answer_generator=FakeAnswerGenerator(AnswerDraft("", ())),
                minimum_score=0.5,
                result_limit=5,
            ).execute(" ")


if __name__ == "__main__":
    unittest.main()
