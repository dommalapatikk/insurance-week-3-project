from __future__ import annotations

import json
import math
import sqlite3
import threading
from collections.abc import Sequence
from pathlib import Path

from insurance_evidence.application.build_corpus import (
    DocumentEmbedder,
    VectorRecord,
)
from insurance_evidence.domain.models import (
    Chunk,
    RetrievedPassage,
    SourceMetadata,
)


class SQLiteVectorStore:
    """Local persistent vector index using SQLite and cosine similarity."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        embedder: DocumentEmbedder,
    ) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._embedder = embedder
        self._connection = sqlite3.connect(
            self.database_path,
            check_same_thread=False,
        )
        self._lock = threading.RLock()
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS vector_chunks (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                text TEXT NOT NULL,
                source_json TEXT NOT NULL,
                vector_json TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    def upsert(self, records: Sequence[VectorRecord]) -> None:
        if not records:
            raise ValueError("records must not be empty")
        dimensions = {len(record.vector) for record in records}
        if len(dimensions) != 1:
            raise ValueError("all embedding vectors must have the same dimension")
        payload = []
        for record in records:
            source = record.chunk.source
            source_json = json.dumps(
                {
                    "title": source.title,
                    "publisher": source.publisher,
                    "canonical_url": source.canonical_url,
                    "language": source.language,
                    "document_type": source.document_type,
                    "fetched_at": source.fetched_at,
                    "reuse_status": source.reuse_status,
                    "checksum": source.checksum,
                    "published_at": source.published_at,
                },
                ensure_ascii=False,
            )
            payload.append(
                (
                    record.chunk.chunk_id,
                    record.chunk.document_id,
                    record.chunk.ordinal,
                    record.chunk.text,
                    source_json,
                    json.dumps(record.vector),
                )
            )
        with self._lock:
            existing = self._connection.execute(
                "SELECT vector_json FROM vector_chunks LIMIT 1"
            ).fetchone()
            if (
                existing is not None
                and len(json.loads(existing[0])) not in dimensions
            ):
                raise ValueError(
                    "embedding dimensions do not match the existing vector index"
                )
            with self._connection:
                self._connection.executemany(
                    """
                    INSERT INTO vector_chunks
                        (chunk_id, document_id, ordinal, text, source_json, vector_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chunk_id) DO UPDATE SET
                        document_id = excluded.document_id,
                        ordinal = excluded.ordinal,
                        text = excluded.text,
                        source_json = excluded.source_json,
                        vector_json = excluded.vector_json
                    """,
                    payload,
                )

    def retrieve(self, question: str, limit: int) -> list[RetrievedPassage]:
        if not question.strip():
            raise ValueError("question must not be empty")
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        query_vectors = self._embedder.embed_documents([question])
        if len(query_vectors) != 1:
            raise ValueError("query embedding count must equal one")
        query_vector = tuple(float(value) for value in query_vectors[0])
        query_norm = _norm(query_vector)
        if not query_norm:
            return []

        with self._lock:
            rows = self._connection.execute(
                """
                SELECT chunk_id, document_id, ordinal, text, source_json, vector_json
                FROM vector_chunks
                """
            ).fetchall()
        scored: list[tuple[float, RetrievedPassage]] = []
        for chunk_id, document_id, ordinal, text, source_json, vector_json in rows:
            vector = tuple(json.loads(vector_json))
            if len(vector) != len(query_vector):
                raise ValueError(
                    "query embedding dimension does not match stored vectors"
                )
            similarity = _cosine(query_vector, vector, query_norm)
            score = max(0.0, min(1.0, similarity))
            source = SourceMetadata(**json.loads(source_json))
            chunk = Chunk(
                chunk_id=chunk_id,
                document_id=document_id,
                ordinal=ordinal,
                text=text,
                source=source,
            )
            scored.append((similarity, RetrievedPassage(chunk=chunk, score=score)))
        return [
            passage
            for similarity, passage in sorted(
                scored,
                key=lambda item: (-item[0], item[1].chunk.chunk_id),
            )[:limit]
            if similarity > 0
        ]

    def count(self) -> int:
        with self._lock:
            row = self._connection.execute(
                "SELECT COUNT(*) FROM vector_chunks"
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def close(self) -> None:
        with self._lock:
            self._connection.close()


def _norm(vector: Sequence[float]) -> float:
    return math.sqrt(sum(value * value for value in vector))


def _cosine(
    left: Sequence[float],
    right: Sequence[float],
    left_norm: float,
) -> float:
    right_norm = _norm(right)
    if not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (
        left_norm * right_norm
    )
