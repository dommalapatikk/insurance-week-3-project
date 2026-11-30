from __future__ import annotations

import unittest

from insurance_evidence.adapters.source_corpus import CuratedGuidanceCorpus


class CuratedGuidanceCorpusTests(unittest.TestCase):
    def test_documents_are_authored_summaries_with_truthful_source_status(self) -> None:
        documents = CuratedGuidanceCorpus().documents()

        self.assertEqual(len(documents), 11)
        self.assertEqual(
            len({document.document_id for document in documents}),
            len(documents),
        )
        for document in documents:
            self.assertEqual(
                document.source.document_type,
                "curated_summary",
            )
            self.assertEqual(document.source.reuse_status, "not_checked")
            self.assertTrue(document.source.canonical_url.startswith("https://"))

    def test_corpus_uses_current_sources_not_the_dead_chch_page(self) -> None:
        documents = CuratedGuidanceCorpus().documents()

        self.assertTrue(
            all(
                "priminfo.admin.ch" in document.source.canonical_url
                or "bag.admin.ch" in document.source.canonical_url
                for document in documents
            )
        )


if __name__ == "__main__":
    unittest.main()
