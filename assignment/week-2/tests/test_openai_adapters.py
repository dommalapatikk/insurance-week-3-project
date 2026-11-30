from __future__ import annotations

import json
import unittest

import httpx

from insurance_evidence.adapters.openai import (
    OpenAIAnswerGenerator,
    OpenAIEmbedder,
)
from insurance_evidence.application.ports import TransientProviderError
from insurance_evidence.domain.models import (
    Chunk,
    RetrievedPassage,
    SourceMetadata,
)


class OpenAIAdapterTests(unittest.TestCase):
    def test_embedder_maps_vectors_and_uses_configured_embedding_model(self) -> None:
        requests = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 1, "embedding": [0.0, 1.0]},
                        {"index": 0, "embedding": [1.0, 0.0]},
                    ]
                },
            )

        client = httpx.Client(transport=httpx.MockTransport(handler))
        embedder = OpenAIEmbedder(
            api_key="test-key",
            model="text-embedding-3-small",
            client=client,
        )

        vectors = embedder.embed_documents(["first", "second"])

        self.assertEqual(vectors, ([1.0, 0.0], [0.0, 1.0]))
        self.assertEqual(requests[0].url.path, "/v1/embeddings")
        self.assertEqual(
            json.loads(requests[0].content)["model"],
            "text-embedding-3-small",
        )

    def test_embedder_classifies_rate_limit_as_transient(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(429, json={"error": "rate limited"})
            )
        )
        embedder = OpenAIEmbedder(api_key="test-key", client=client)

        with self.assertRaises(TransientProviderError):
            embedder.embed_documents(["text"])

    def test_answer_generator_maps_short_citation_labels_to_chunk_ids(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "gpt-4o-mini")
            self.assertEqual(payload["max_completion_tokens"], 256)
            prompt = json.loads(payload["messages"][1]["content"])
            self.assertEqual(
                prompt["evidence"][0]["citation_id"],
                "E1",
            )
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "answer": "The deductible is paid first.",
                                        "citation_ids": ["E1"],
                                    }
                                )
                            }
                        }
                    ]
                },
            )

        client = httpx.Client(transport=httpx.MockTransport(handler))
        generator = OpenAIAnswerGenerator(
            api_key="test-key",
            model="gpt-4o-mini",
            client=client,
        )
        evidence = [
            RetrievedPassage(
                chunk=Chunk(
                    chunk_id="chunk-1",
                    document_id="guide",
                    ordinal=0,
                    text="The deductible is the annual amount paid before cost sharing.",
                    source=SourceMetadata(
                        title="Guide",
                        publisher="BAG",
                        canonical_url="https://example.test/guide",
                        language="en",
                        document_type="html",
                        fetched_at="2026-11-30",
                        reuse_status="permitted",
                        checksum="a" * 64,
                    ),
                ),
                score=0.9,
            )
        ]

        draft = generator.generate("What is a deductible?", evidence)

        self.assertEqual(draft.answer, "The deductible is paid first.")
        self.assertEqual(draft.citation_ids, ("chunk-1",))


if __name__ == "__main__":
    unittest.main()
