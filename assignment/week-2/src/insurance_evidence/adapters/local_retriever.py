from __future__ import annotations

import math
import re
from collections import Counter

from insurance_evidence.domain.models import RetrievedPassage


class BM25Retriever:
    """Small local hybrid-free fallback retriever for no-provider demos."""

    def __init__(
        self,
        passages: list[RetrievedPassage],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.passages = tuple(passages)
        self.k1 = k1
        self.b = b
        self.document_terms = [
            Counter(_tokens(passage.chunk.text)) for passage in passages
        ]
        self.document_lengths = [
            sum(terms.values()) for terms in self.document_terms
        ]
        self.average_document_length = (
            sum(self.document_lengths) / len(self.document_lengths)
            if self.document_lengths
            else 0.0
        )
        document_frequency: Counter[str] = Counter()
        for terms in self.document_terms:
            document_frequency.update(terms.keys())
        self.document_frequency = document_frequency

    def retrieve(
        self, question: str, limit: int
    ) -> list[RetrievedPassage]:
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        query_terms = set(_tokens(question))
        scores: list[tuple[float, RetrievedPassage]] = []
        passage_count = len(self.passages)
        for passage, terms, length in zip(
            self.passages,
            self.document_terms,
            self.document_lengths,
        ):
            score = 0.0
            for term in query_terms:
                frequency = terms.get(term, 0)
                if not frequency:
                    continue
                document_frequency = self.document_frequency[term]
                inverse_document_frequency = math.log(
                    1.0
                    + (
                        (passage_count - document_frequency + 0.5)
                        / (document_frequency + 0.5)
                    )
                )
                normalization = (
                    frequency
                    * (self.k1 + 1.0)
                    / (
                        frequency
                        + self.k1
                        * (
                            1.0
                            - self.b
                            + self.b
                            * (
                                length / self.average_document_length
                                if self.average_document_length
                                else 0.0
                            )
                        )
                    )
                )
                score += inverse_document_frequency * normalization
            if score > 0:
                scores.append((score, passage))
        if not scores:
            return []
        maximum = max(score for score, _ in scores)
        normalized = [
            RetrievedPassage(
                chunk=passage.chunk,
                score=score / maximum if maximum else 0.0,
            )
            for score, passage in sorted(
                scores,
                key=lambda item: (-item[0], item[1].chunk.chunk_id),
            )[:limit]
        ]
        return normalized


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())
