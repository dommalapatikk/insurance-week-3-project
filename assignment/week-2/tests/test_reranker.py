from __future__ import annotations

import unittest

from insurance_evidence.adapters.reranker import LexicalReranker
from insurance_evidence.domain.models import (
    Chunk,
    RetrievedPassage,
    SourceMetadata,
)


class LexicalRerankerTests(unittest.TestCase):
    def test_reranker_prioritizes_query_overlap(self) -> None:
        source = SourceMetadata(
            title="Guide",
            publisher="BAG",
            canonical_url="https://example.test/guide",
            language="en",
            document_type="html",
            fetched_at="2026-11-30",
            reuse_status="permitted",
            checksum="a" * 64,
        )
        passages = [
            RetrievedPassage(
                Chunk("c1", "d1", 0, "Switching insurers", source),
                0.8,
            ),
            RetrievedPassage(
                Chunk("c2", "d2", 0, "Deductible and accident cover", source),
                0.7,
            ),
        ]

        result = LexicalReranker().rerank(
            "What is accident deductible coverage?",
            passages,
            2,
        )

        self.assertEqual(result[0].chunk.chunk_id, "c2")


if __name__ == "__main__":
    unittest.main()
