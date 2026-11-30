from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from insurance_evidence.api import create_app
from insurance_evidence.domain.models import (
    AnswerDraft,
    Chunk,
    Document,
    RetrievedPassage,
    SourceMetadata,
)


class FakeOpenAIEmbedder:
    def embed_documents(self, texts: list[str]):
        return [(1.0, 0.0) for _ in texts]

    def close(self) -> None:
        pass


class FakeOpenAIAnswerGenerator:
    def generate(self, question, evidence):
        return AnswerDraft(
            "The deductible is an annual amount.",
            (evidence[0].chunk.chunk_id,),
        )

    def close(self) -> None:
        pass


class FakeVectorStore:
    def __init__(self, passage: RetrievedPassage) -> None:
        self.passage = passage

    def count(self) -> int:
        return 1

    def retrieve(self, question: str, limit: int):
        return [self.passage][:limit]

    def close(self) -> None:
        pass


class Week2ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.backend_patch = patch.dict(
            os.environ,
            {"WEEK2_VECTOR_BACKEND": "local", "VERCEL": ""},
            clear=False,
        )
        cls.backend_patch.start()
        source = SourceMetadata(
            title="Guide",
            publisher="BAG",
            canonical_url="https://example.test/de/versicherungen/grundversicherung",
            language="en",
            document_type="html",
            fetched_at="2026-11-30",
            reuse_status="permitted",
            checksum="a" * 64,
        )
        cls.fetcher_patch = patch(
            "insurance_evidence.api.CuratedGuidanceCorpus.documents",
            return_value=[
                Document(
                    document_id=f"guide-{index}",
                    text=(
                        "A deductible is an annual amount paid before "
                        "insurance contributes."
                    ),
                    source=source,
                )
                for index in range(3)
            ],
        )
        cls.fetcher_patch.start()
        cls.client = TestClient(create_app())
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        cls.fetcher_patch.stop()
        cls.backend_patch.stop()

    def test_health_endpoint(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "provider": "local"},
        )

    def test_ui_is_served(self) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Insurance Evidence Explorer", response.text)

    def test_answer_endpoint_returns_supported_shape(self) -> None:
        response = self.client.post(
            "/v1/questions",
            json={"question": "What is a deductible?"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["status"], {"answered", "abstained"})
        self.assertIn("evidence", payload)
        self.assertIsInstance(payload["evidence"], list)

    def test_local_backend_does_not_call_openai_just_because_key_exists(self) -> None:
        with (
            patch.dict(
                os.environ,
                {
                    "WEEK2_VECTOR_BACKEND": "local",
                    "OPENAI_API_KEY": "test-key",
                    "VERCEL": "",
                },
                clear=False,
            ),
            patch(
                "insurance_evidence.api.OpenAIEmbedder",
                side_effect=AssertionError("unexpected provider request"),
            ),
            TestClient(create_app()) as client,
        ):
            self.assertEqual(
                client.get("/health").json()["provider"],
                "local",
            )

    def test_vercel_refuses_to_fall_back_to_local_backend(self) -> None:
        with patch.dict(
            os.environ,
            {
                "VERCEL": "1",
                "WEEK2_VECTOR_BACKEND": "local",
                "DEMO_ACCESS_CODE": "test-demo-access-code-long-enough-32",
            },
            clear=False,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Vercel deployment requires",
            ):
                with TestClient(create_app()):
                    pass

    def test_vercel_requires_a_long_demo_access_code(self) -> None:
        with patch.dict(os.environ, {"VERCEL": "1"}, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "DEMO_ACCESS_CODE of at least 32 characters",
            ):
                create_app()

    def test_vercel_config_selects_openai_and_pinecone(self) -> None:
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
        passage = RetrievedPassage(
            chunk=Chunk(
                chunk_id="guide-chunk",
                document_id="guide",
                ordinal=0,
                text="A deductible is an annual amount paid by the insured.",
                source=source,
            ),
            score=0.9,
        )
        with (
            patch.dict(
                os.environ,
                {
                    "VERCEL": "1",
                    "WEEK2_VECTOR_BACKEND": "pinecone",
                    "OPENAI_API_KEY": "test-openai-key",
                    "PINECONE_API_KEY": "test-pinecone-key",
                    "PINECONE_INDEX_HOST": "test-index.pinecone.io",
                    "DEMO_ACCESS_CODE": "test-demo-access-code-long-enough-32",
                },
                clear=False,
            ),
            patch(
                "insurance_evidence.api.OpenAIEmbedder",
                return_value=FakeOpenAIEmbedder(),
            ),
            patch(
                "insurance_evidence.api.PineconeVectorStore",
                return_value=FakeVectorStore(passage),
            ),
            patch(
                "insurance_evidence.api.OpenAIAnswerGenerator",
                return_value=FakeOpenAIAnswerGenerator(),
            ),
            TestClient(create_app()) as client,
        ):
            self.assertEqual(
                client.get("/health").json()["provider"],
                "openai+pinecone",
            )
            response = client.post(
                "/v1/questions",
                json={"question": "What is a deductible?"},
            )
            self.assertEqual(response.status_code, 401)
            wrong_code_response = client.post(
                "/v1/questions",
                json={"question": "What is a deductible?"},
                headers={"X-Demo-Access-Code": "incorrect"},
            )
            self.assertEqual(wrong_code_response.status_code, 401)
            response = client.post(
                "/v1/questions",
                json={"question": "What is a deductible?"},
                headers={
                    "X-Demo-Access-Code": "test-demo-access-code-long-enough-32"
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "answered")


if __name__ == "__main__":
    unittest.main()
