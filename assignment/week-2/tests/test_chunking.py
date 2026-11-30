import unittest

from insurance_evidence.domain.chunking import (
    FixedSizeChunker,
    SemanticChunker,
)
from insurance_evidence.domain.models import Document, SourceMetadata


def document(text: str) -> Document:
    return Document(
        document_id="bag-2027",
        text=text,
        source=SourceMetadata(
            title="Premium guide",
            publisher="BAG",
            canonical_url="https://example.test/guide",
            language="de",
            document_type="html",
            fetched_at="2026-11-06",
            reuse_status="permitted",
            checksum="a" * 64,
        ),
    )


class FixedSizeChunkerTests(unittest.TestCase):
    def test_chunks_cover_text_and_preserve_source_identity(self) -> None:
        chunks = FixedSizeChunker(chunk_size=8, overlap=2).split(
            document("0123456789ABCDEFGH")
        )

        self.assertEqual([chunk.text for chunk in chunks], [
            "01234567",
            "6789ABCD",
            "CDEFGH",
        ])
        self.assertEqual([chunk.ordinal for chunk in chunks], [0, 1, 2])
        self.assertTrue(all(chunk.document_id == "bag-2027" for chunk in chunks))
        self.assertTrue(all(chunk.source.publisher == "BAG" for chunk in chunks))

    def test_rejects_invalid_size_and_overlap(self) -> None:
        with self.assertRaises(ValueError):
            FixedSizeChunker(chunk_size=0, overlap=0)
        with self.assertRaises(ValueError):
            FixedSizeChunker(chunk_size=8, overlap=8)


class SemanticChunkerTests(unittest.TestCase):
    def test_keeps_headings_with_their_paragraphs_and_respects_target_size(self) -> None:
        chunks = SemanticChunker(target_size=60).split(document(
            "## Franchise\nAdults can choose a deductible.\n\n"
            "## Accident cover\nSome workers may have separate cover."
        ))

        self.assertEqual(len(chunks), 2)
        self.assertIn("## Franchise", chunks[0].text)
        self.assertIn("Adults can choose", chunks[0].text)
        self.assertIn("## Accident cover", chunks[1].text)
        self.assertIn("Some workers may", chunks[1].text)
        self.assertEqual([chunk.ordinal for chunk in chunks], [0, 1])

    def test_empty_document_produces_no_chunks(self) -> None:
        with self.assertRaises(ValueError):
            document("  ")


if __name__ == "__main__":
    unittest.main()
