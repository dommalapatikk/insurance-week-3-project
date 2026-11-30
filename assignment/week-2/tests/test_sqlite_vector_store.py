from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from insurance_evidence.application.build_corpus import VectorRecord
from insurance_evidence.domain.models import Chunk, SourceMetadata


class FakeEmbedder:
    def embed_documents(self, texts: list[str]):
        return [
            (1.0, 0.0) if "deductible" in text else (0.0, 1.0)
            for text in texts
        ]


class SQLiteVectorStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        from insurance_evidence.adapters.sqlite_vector_store import (
            SQLiteVectorStore,
        )

        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = SQLiteVectorStore(
            Path(self.temp_dir.name) / "index.sqlite3",
            embedder=FakeEmbedder(),
        )
        self.source = SourceMetadata(
            title="Guide",
            publisher="BAG",
            canonical_url="https://example.test/guide",
            language="en",
            document_type="html",
            fetched_at="2026-11-30",
            reuse_status="permitted",
            checksum="a" * 64,
        )

    def tearDown(self) -> None:
        self.store.close()
        self.temp_dir.cleanup()

    def test_upsert_and_semantic_retrieve(self) -> None:
        self.store.upsert(
            [
                VectorRecord(
                    chunk=Chunk("deductible", "guide", 0, "Deductible details", self.source),
                    vector=(1.0, 0.0),
                ),
                VectorRecord(
                    chunk=Chunk("switch", "guide", 1, "Switching insurers", self.source),
                    vector=(0.0, 1.0),
                ),
            ]
        )

        results = self.store.retrieve("deductible amount", limit=2)

        self.assertEqual(results[0].chunk.chunk_id, "deductible")
        self.assertEqual(results[0].score, 1.0)
        self.assertEqual(len(results), 1)

    def test_empty_query_results_when_index_is_empty(self) -> None:
        self.assertEqual(self.store.retrieve("question", limit=3), [])

    def test_upsert_rejects_dimensions_that_differ_from_existing_index(self) -> None:
        self.store.upsert(
            [
                VectorRecord(
                    chunk=Chunk("one", "guide", 0, "One", self.source),
                    vector=(1.0, 0.0),
                )
            ]
        )

        with self.assertRaisesRegex(ValueError, "existing vector index"):
            self.store.upsert(
                [
                    VectorRecord(
                        chunk=Chunk("two", "guide", 1, "Two", self.source),
                        vector=(1.0, 0.0, 0.0),
                    )
                ]
            )

    def test_index_persists_across_store_instances(self) -> None:
        database_path = Path(self.temp_dir.name) / "index.sqlite3"
        self.store.upsert(
            [
                VectorRecord(
                    chunk=Chunk("deductible", "guide", 0, "Deductible", self.source),
                    vector=(1.0, 0.0),
                )
            ]
        )
        self.store.close()

        from insurance_evidence.adapters.sqlite_vector_store import (
            SQLiteVectorStore,
        )

        reopened = SQLiteVectorStore(database_path, embedder=FakeEmbedder())
        try:
            self.assertEqual(reopened.count(), 1)
            self.assertEqual(
                reopened.retrieve("deductible", limit=1)[0].chunk.chunk_id,
                "deductible",
            )
        finally:
            reopened.close()


if __name__ == "__main__":
    unittest.main()
