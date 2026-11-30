from __future__ import annotations

import json
import unittest

import httpx

from insurance_evidence.adapters.pinecone_vector_store import PineconeVectorStore
from insurance_evidence.application.build_corpus import VectorRecord
from insurance_evidence.application.ports import TransientProviderError
from insurance_evidence.domain.models import Chunk, SourceMetadata


class FakeEmbedder:
    def embed_documents(self, texts: list[str]):
        return [(0.6, 0.8) for _ in texts]


def source_metadata() -> SourceMetadata:
    return SourceMetadata(
        title="Guide",
        publisher="BAG",
        canonical_url="https://example.test/guide",
        language="en",
        document_type="html",
        fetched_at="2026-11-30",
        reuse_status="permitted",
        checksum="a" * 64,
    )


class PineconeVectorStoreTests(unittest.TestCase):
    def test_upsert_and_query_map_vectors_and_source_metadata(self) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if request.url.path.endswith("/vectors/upsert"):
                return httpx.Response(200, json={"upsertedCount": 1})
            if request.url.path.endswith("/query"):
                return httpx.Response(
                    200,
                    json={
                        "matches": [
                            {
                                "id": "chunk-1",
                                "score": 0.83,
                                "metadata": {
                                    "document_id": "guide",
                                    "ordinal": 0,
                                    "text": "Deductible guidance",
                                    "source": json.dumps(
                                        {
                                            "title": "Guide",
                                            "publisher": "BAG",
                                            "canonical_url": (
                                                "https://example.test/guide"
                                            ),
                                            "language": "en",
                                            "document_type": "html",
                                            "fetched_at": "2026-11-30",
                                            "reuse_status": "permitted",
                                            "checksum": "a" * 64,
                                        }
                                    ),
                                },
                            }
                        ]
                    },
                )
            raise AssertionError(f"Unexpected URL: {request.url}")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        store = PineconeVectorStore(
            api_key="test-key",
            index_host="example-index.svc.pinecone.io",
            namespace="week2-test",
            embedder=FakeEmbedder(),
            client=client,
        )
        store.upsert(
            [
                VectorRecord(
                    chunk=Chunk(
                        "chunk-1",
                        "guide",
                        0,
                        "Deductible guidance",
                        source_metadata(),
                    ),
                    vector=(0.6, 0.8),
                )
            ]
        )
        results = store.retrieve("What is a deductible?", limit=3)

        upsert_payload = json.loads(requests[0].content)
        self.assertEqual(requests[0].url, "https://example-index.svc.pinecone.io/vectors/upsert")
        self.assertEqual(requests[0].headers["Api-Key"], "test-key")
        self.assertEqual(upsert_payload["namespace"], "week2-test")
        self.assertEqual(upsert_payload["vectors"][0]["id"], "chunk-1")
        self.assertEqual(upsert_payload["vectors"][0]["values"], [0.6, 0.8])
        self.assertEqual(requests[1].url.path, "/query")
        query_payload = json.loads(requests[1].content)
        self.assertEqual(query_payload["vector"], [0.6, 0.8])
        self.assertEqual(query_payload["topK"], 3)
        self.assertEqual(results[0].chunk.chunk_id, "chunk-1")
        self.assertEqual(results[0].chunk.source.title, "Guide")
        self.assertEqual(results[0].score, 0.83)

    def test_count_reads_namespace_vector_count(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={
                        "namespaces": {
                            "week2-test": {"vectorCount": 12}
                        }
                    },
                )
            )
        )
        store = PineconeVectorStore(
            api_key="test-key",
            index_host="https://example-index.svc.pinecone.io",
            namespace="week2-test",
            embedder=FakeEmbedder(),
            client=client,
        )

        self.assertEqual(store.count(), 12)

    def test_rate_limit_is_classified_as_transient(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(429, json={"error": "limited"})
            )
        )
        store = PineconeVectorStore(
            api_key="test-key",
            index_host="example-index.svc.pinecone.io",
            namespace="week2-test",
            embedder=FakeEmbedder(),
            client=client,
        )

        with self.assertRaises(TransientProviderError):
            store.count()


if __name__ == "__main__":
    unittest.main()
