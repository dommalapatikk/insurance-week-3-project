from __future__ import annotations

import unittest

from insurance_evidence.adapters.local_answer import ExtractiveAnswerGenerator
from insurance_evidence.adapters.source_corpus import CuratedGuidanceCorpus
from insurance_evidence.domain.chunking import FixedSizeChunker
from insurance_evidence.domain.models import RetrievedPassage


class ExtractiveAnswerGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.documents = {
            document.document_id: document
            for document in CuratedGuidanceCorpus().documents()
        }

    def assert_cited_answer(self, document_id: str, question: str) -> None:
        chunk = FixedSizeChunker(chunk_size=700, overlap=0).split(
            self.documents[document_id]
        )[0]
        draft = ExtractiveAnswerGenerator().generate(
            question,
            [RetrievedPassage(chunk=chunk, score=1.0)],
        )

        self.assertTrue(draft.answer)
        self.assertEqual(draft.citation_ids, (chunk.chunk_id,))

    def test_handles_hyphenated_family_doctor_question(self) -> None:
        self.assert_cited_answer(
            "bag-praxis-model",
            "What is a family-doctor model?",
        )

    def test_handles_question_about_changing_basic_insurer(self) -> None:
        self.assert_cited_answer(
            "priminfo-switch-deadline",
            "What deadlines apply to changing Swiss basic insurer?",
        )


if __name__ == "__main__":
    unittest.main()
