import unittest

from insurance_evidence.application.build_corpus import BuildCorpus
from insurance_evidence.domain.chunking import FixedSizeChunker
from insurance_evidence.domain.models import Document, SourceMetadata


def source() -> SourceMetadata:
    return SourceMetadata(
        title="Guide",
        publisher="BAG",
        canonical_url="https://example.test/guide",
        language="en",
        document_type="html",
        fetched_at="2026-11-06",
        reuse_status="permitted",
        checksum="c" * 64,
    )


class FakeEmbedder:
    def __init__(self, vectors: list[list[float]]) -> None:
        self.vectors = vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.vectors


class FakeVectorIndex:
    def __init__(self) -> None:
        self.records = []

    def upsert(self, records) -> None:
        self.records.extend(records)


class BuildCorpusTests(unittest.TestCase):
    def test_chunks_embeds_and_indexes_with_source_metadata(self) -> None:
        index = FakeVectorIndex()
        use_case = BuildCorpus(
            chunker=FixedSizeChunker(chunk_size=8, overlap=0),
            embedder=FakeEmbedder([[0.1, 0.2], [0.3, 0.4]]),
            vector_index=index,
        )

        result = use_case.execute([
            Document("doc-1", "abcdefgh12345678", source())
        ])

        self.assertEqual(result.document_count, 1)
        self.assertEqual(result.chunk_count, 2)
        self.assertEqual(len(index.records), 2)
        self.assertEqual(index.records[0].chunk.source.publisher, "BAG")
        self.assertEqual(index.records[0].vector, (0.1, 0.2))

    def test_rejects_embedding_count_mismatch_before_index_write(self) -> None:
        index = FakeVectorIndex()
        use_case = BuildCorpus(
            chunker=FixedSizeChunker(chunk_size=8, overlap=0),
            embedder=FakeEmbedder([[0.1, 0.2]]),
            vector_index=index,
        )

        with self.assertRaises(ValueError):
            use_case.execute([
                Document("doc-1", "abcdefgh12345678", source())
            ])
        self.assertEqual(index.records, [])

    def test_rejects_mixed_vector_dimensions_before_index_write(self) -> None:
        index = FakeVectorIndex()
        use_case = BuildCorpus(
            chunker=FixedSizeChunker(chunk_size=8, overlap=0),
            embedder=FakeEmbedder([[0.1, 0.2], [0.3]]),
            vector_index=index,
        )

        with self.assertRaises(ValueError):
            use_case.execute([
                Document("doc-1", "abcdefgh12345678", source())
            ])
        self.assertEqual(index.records, [])

    def test_rejects_empty_batch(self) -> None:
        use_case = BuildCorpus(
            chunker=FixedSizeChunker(chunk_size=8, overlap=0),
            embedder=FakeEmbedder([]),
            vector_index=FakeVectorIndex(),
        )

        with self.assertRaises(ValueError):
            use_case.execute([])


if __name__ == "__main__":
    unittest.main()
