from __future__ import annotations

import json
import math
from collections.abc import Sequence
from urllib.parse import urlparse

import httpx

from insurance_evidence.application.build_corpus import (
    DocumentEmbedder,
    VectorRecord,
)
from insurance_evidence.application.ports import (
    InvalidProviderResponse,
    PermanentProviderError,
    TransientProviderError,
)
from insurance_evidence.domain.models import (
    Chunk,
    RetrievedPassage,
    SourceMetadata,
)


class PineconeVectorStore:
    def __init__(
        self,
        *,
        api_key: str,
        index_host: str,
        namespace: str,
        embedder: DocumentEmbedder,
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("PINECONE_API_KEY is not configured")
        if not namespace.strip():
            raise ValueError("PINECONE_NAMESPACE must not be empty")
        normalized_host = index_host.strip()
        if not normalized_host.startswith("https://"):
            normalized_host = f"https://{normalized_host}"
        parsed_host = urlparse(normalized_host)
        if parsed_host.scheme != "https" or not parsed_host.netloc:
            raise ValueError("PINECONE_INDEX_HOST must be an HTTPS host")
        if parsed_host.path not in {"", "/"} or parsed_host.query:
            raise ValueError("PINECONE_INDEX_HOST must not include a path or query")

        self._api_key = api_key
        self._base_url = normalized_host.rstrip("/")
        self._namespace = namespace
        self._embedder = embedder
        self._timeout_seconds = timeout_seconds
        self._client = client or httpx.Client()
        self._owns_client = client is None

    def upsert(self, records: Sequence[VectorRecord]) -> None:
        if not records:
            raise ValueError("records must not be empty")
        dimensions = {len(record.vector) for record in records}
        if len(dimensions) != 1:
            raise ValueError("all embedding vectors must have the same dimension")

        vectors = [
            {
                "id": record.chunk.chunk_id,
                "values": list(record.vector),
                "metadata": _chunk_metadata(record.chunk),
            }
            for record in records
        ]
        for start in range(0, len(vectors), 100):
            self._post(
                "/vectors/upsert",
                {
                    "namespace": self._namespace,
                    "vectors": vectors[start : start + 100],
                },
            )

    def retrieve(self, question: str, limit: int) -> list[RetrievedPassage]:
        if not question.strip():
            raise ValueError("question must not be empty")
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        embeddings = self._embedder.embed_documents([question])
        if len(embeddings) != 1:
            raise ValueError("query embedding count must equal one")
        query_vector = [float(value) for value in embeddings[0]]
        if not query_vector or any(not math.isfinite(value) for value in query_vector):
            raise ValueError("query embedding must contain finite values")

        result = self._post(
            "/query",
            {
                "namespace": self._namespace,
                "vector": query_vector,
                "topK": limit,
                "includeMetadata": True,
            },
        )
        matches = result.get("matches")
        if not isinstance(matches, list):
            raise InvalidProviderResponse("Pinecone query response has no matches")

        passages = []
        for match in matches:
            if not isinstance(match, dict):
                raise InvalidProviderResponse("Pinecone match is invalid")
            chunk_id = match.get("id")
            score = match.get("score")
            metadata = match.get("metadata")
            if (
                not isinstance(chunk_id, str)
                or not isinstance(score, (int, float))
                or isinstance(score, bool)
                or not math.isfinite(score)
                or not isinstance(metadata, dict)
            ):
                raise InvalidProviderResponse("Pinecone match fields are invalid")
            try:
                source_value = metadata["source"]
                source_data = (
                    json.loads(source_value)
                    if isinstance(source_value, str)
                    else source_value
                )
                if not isinstance(source_data, dict):
                    raise ValueError("source metadata must be an object")
                source = SourceMetadata(**source_data)
                chunk = Chunk(
                    chunk_id=chunk_id,
                    document_id=_required_string(metadata, "document_id"),
                    ordinal=_required_int(metadata, "ordinal"),
                    text=_required_string(metadata, "text"),
                    source=source,
                )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise InvalidProviderResponse(
                    "Pinecone match metadata is invalid"
                ) from exc
            passages.append(
                RetrievedPassage(
                    chunk=chunk,
                    score=max(0.0, min(1.0, float(score))),
                )
            )
        return passages

    def count(self) -> int:
        result = self._post("/describe_index_stats", {})
        namespaces = result.get("namespaces")
        if not isinstance(namespaces, dict):
            raise InvalidProviderResponse(
                "Pinecone index stats response has no namespaces"
            )
        namespace_stats = namespaces.get(self._namespace, {})
        if not isinstance(namespace_stats, dict):
            raise InvalidProviderResponse("Pinecone namespace stats are invalid")
        count = namespace_stats.get("vectorCount", 0)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise InvalidProviderResponse("Pinecone vector count is invalid")
        return count

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _post(self, path: str, payload: dict[str, object]) -> dict[str, object]:
        try:
            response = self._client.post(
                f"{self._base_url}{path}",
                headers={
                    "Api-Key": self._api_key,
                    "Content-Type": "application/json",
                    "X-Pinecone-Api-Version": "2025-01",
                },
                json=payload,
                timeout=self._timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise TransientProviderError("Pinecone request timed out") from exc
        except httpx.TransportError as exc:
            raise TransientProviderError("Pinecone service is unreachable") from exc

        if response.status_code in {408, 409, 429} or response.status_code >= 500:
            raise TransientProviderError(
                f"Pinecone returned HTTP {response.status_code}"
            )
        if response.status_code in {401, 403}:
            raise PermanentProviderError(
                "Pinecone rejected the configured API key"
            )
        if response.status_code >= 400:
            raise PermanentProviderError(
                f"Pinecone returned HTTP {response.status_code}"
            )
        try:
            result = response.json()
        except ValueError as exc:
            raise InvalidProviderResponse("Pinecone returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise InvalidProviderResponse("Pinecone returned a non-object response")
        return result


def _chunk_metadata(chunk: Chunk) -> dict[str, object]:
    source = chunk.source
    source_data = {
        "title": source.title,
        "publisher": source.publisher,
        "canonical_url": source.canonical_url,
        "language": source.language,
        "document_type": source.document_type,
        "fetched_at": source.fetched_at,
        "reuse_status": source.reuse_status,
        "checksum": source.checksum,
    }
    if source.published_at is not None:
        source_data["published_at"] = source.published_at
    return {
        "document_id": chunk.document_id,
        "ordinal": chunk.ordinal,
        "text": chunk.text,
        "source": json.dumps(source_data, ensure_ascii=False),
    }


def _required_string(metadata: dict[str, object], key: str) -> str:
    value = metadata.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _required_int(metadata: dict[str, object], key: str) -> int:
    value = metadata.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{key} must be an integer")
    return value
