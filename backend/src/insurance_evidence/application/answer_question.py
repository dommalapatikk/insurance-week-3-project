from __future__ import annotations

import re
from collections.abc import Sequence

from insurance_evidence.application.ports import AnswerGenerator, EvidenceRetriever
from insurance_evidence.domain.models import (
    AnswerResult,
    AnswerStatus,
    RetrievedPassage,
)

_GREETINGS = {
    "good afternoon",
    "good evening",
    "good morning",
    "hello",
    "hello there",
    "hey",
    "hey there",
    "hi",
    "hi there",
}


class AnswerQuestion:
    def __init__(
        self,
        *,
        retriever: EvidenceRetriever,
        answer_generator: AnswerGenerator,
        minimum_score: float,
        result_limit: int,
    ) -> None:
        if not 0.0 <= minimum_score <= 1.0:
            raise ValueError("minimum_score must be between 0 and 1")
        if result_limit <= 0:
            raise ValueError("result_limit must be greater than zero")
        self._retriever = retriever
        self._answer_generator = answer_generator
        self._minimum_score = minimum_score
        self._result_limit = result_limit

    def execute(self, question: str) -> AnswerResult:
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("question must not be empty")
        if _is_greeting(normalized_question):
            return AnswerResult(
                status=AnswerStatus.CONVERSATIONAL,
                answer=(
                    "Hi! I can answer questions about Swiss compulsory basic "
                    "health insurance and cite official sources. Ask me about "
                    "premiums, deductibles, insurance models, or switching insurers."
                ),
                citation_ids=(),
            )

        evidence = self._retriever.retrieve(
            normalized_question, self._result_limit
        )[: self._result_limit]
        if not evidence:
            return _abstain("no_evidence")
        if max(passage.score for passage in evidence) < self._minimum_score:
            return _abstain("insufficient_evidence", evidence)

        draft = self._answer_generator.generate(normalized_question, evidence)
        retrieved_ids = {passage.chunk.chunk_id for passage in evidence}
        citations = tuple(dict.fromkeys(draft.citation_ids))
        if not draft.answer.strip():
            return _abstain("empty_answer", evidence)
        if not citations:
            return _abstain("missing_citations", evidence)
        if not set(citations).issubset(retrieved_ids):
            return _abstain("invalid_citations", evidence)

        return AnswerResult(
            status=AnswerStatus.ANSWERED,
            answer=draft.answer.strip(),
            citation_ids=citations,
            evidence=tuple(
                passage
                for passage in evidence
                if passage.chunk.chunk_id in citations
            ),
        )


def _is_greeting(question: str) -> bool:
    normalized = re.sub(r"[^\w\s]", "", question.casefold())
    return " ".join(normalized.split()) in _GREETINGS


def _abstain(
    reason: str, evidence: Sequence[RetrievedPassage] = ()
) -> AnswerResult:
    return AnswerResult(
        status=AnswerStatus.ABSTAINED,
        answer=None,
        citation_ids=(),
        reason=reason,
        evidence=tuple(evidence),
    )
