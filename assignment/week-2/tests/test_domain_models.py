import unittest

from insurance_evidence.domain.models import Document, SourceMetadata


class SourceMetadataTests(unittest.TestCase):
    def metadata(self, **overrides) -> SourceMetadata:
        values = {
            "title": "Official guide",
            "publisher": "BAG",
            "canonical_url": "https://example.test/guide",
            "language": "de",
            "document_type": "html",
            "fetched_at": "2026-11-06",
            "reuse_status": "permitted",
            "checksum": "a" * 64,
        }
        values.update(overrides)
        return SourceMetadata(**values)

    def test_requires_https_and_valid_source_dates(self) -> None:
        with self.assertRaises(ValueError):
            self.metadata(canonical_url="http://example.test/guide")
        with self.assertRaises(ValueError):
            self.metadata(fetched_at="not-a-date")
        with self.assertRaises(ValueError):
            self.metadata(published_at="2026-99-99")

    def test_requires_supported_language_and_sha256_checksum(self) -> None:
        with self.assertRaises(ValueError):
            self.metadata(language="es")
        with self.assertRaises(ValueError):
            self.metadata(checksum="not-a-checksum")

    def test_document_rejects_source_without_reuse_permission(self) -> None:
        with self.assertRaises(ValueError):
            Document(
                document_id="doc-1",
                text="Content",
                source=self.metadata(reuse_status="not_checked"),
            )

    def test_document_allows_authored_summary_with_unchecked_source_terms(self) -> None:
        summary_source = self.metadata(
            document_type="curated_summary",
            reuse_status="not_checked",
        )

        document = Document(
            document_id="summary-1",
            text="An authored summary of official guidance.",
            source=summary_source,
        )

        self.assertEqual(document.source.reuse_status, "not_checked")


if __name__ == "__main__":
    unittest.main()
