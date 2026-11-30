from __future__ import annotations

import re

from insurance_evidence.domain.models import RetrievedPassage


class LexicalReranker:
    """Deterministic reranker used to improve and evaluate BM25 locally."""

    def rerank(
        self,
        query: str,
        passages: list[RetrievedPassage],
        limit: int,
    ) -> list[RetrievedPassage]:
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        query_terms = set(_terms(query))
        ranked: list[RetrievedPassage] = []
        for passage in passages:
            terms = set(_terms(passage.chunk.text))
            overlap = len(query_terms & terms)
            rerank_score = (
                0.7 * passage.score
                + 0.3 * (overlap / len(query_terms) if query_terms else 0.0)
            )
            ranked.append(
                RetrievedPassage(
                    chunk=passage.chunk,
                    score=min(rerank_score, 1.0),
                )
            )
        return sorted(
            ranked,
            key=lambda passage: (
                -passage.score,
                passage.chunk.document_id,
                passage.chunk.ordinal,
            ),
        )[:limit]


def _terms(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[a-z0-9]+", text.casefold()))
