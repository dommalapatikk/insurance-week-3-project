from __future__ import annotations

from typing import Protocol

from insurance_evidence.domain.models import AnswerDraft, RetrievedPassage


class TransientProviderError(RuntimeError):
    """A provider error that may succeed on a later attempt."""


class PermanentProviderError(RuntimeError):
    """A provider error that should not be retried automatically."""


class InvalidProviderResponse(PermanentProviderError):
    """A provider response that violates the adapter contract."""


class EvidenceRetriever(Protocol):
    def retrieve(self, question: str, limit: int) -> list[RetrievedPassage]: ...


class AnswerGenerator(Protocol):
    def generate(
        self, question: str, evidence: list[RetrievedPassage]
    ) -> AnswerDraft: ...
