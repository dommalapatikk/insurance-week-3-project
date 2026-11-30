from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from insurance_evidence.domain.models import Chunk, Document


class DocumentChunker(Protocol):
    def split(self, document: Document) -> list[Chunk]: ...


class DocumentEmbedder(Protocol):
    def embed_documents(self, texts: list[str]) -> Sequence[Sequence[float]]: ...


@dataclass(frozen=True)
class VectorRecord:
    chunk: Chunk
    vector: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.vector:
            raise ValueError("embedding vector must not be empty")
        if any(not math.isfinite(value) for value in self.vector):
            raise ValueError("embedding vector values must be finite")


class VectorIndex(Protocol):
    def upsert(self, records: Sequence[VectorRecord]) -> None: ...


@dataclass(frozen=True)
class CorpusBuildResult:
    document_count: int
    chunk_count: int


class BuildCorpus:
    def __init__(
        self,
        *,
        chunker: DocumentChunker,
        embedder: DocumentEmbedder,
        vector_index: VectorIndex,
    ) -> None:
        self._chunker = chunker
        self._embedder = embedder
        self._vector_index = vector_index

    def execute(self, documents: Sequence[Document]) -> CorpusBuildResult:
        if not documents:
            raise ValueError("documents must not be empty")
        document_ids = [document.document_id for document in documents]
        if len(set(document_ids)) != len(document_ids):
            raise ValueError("document IDs must be unique within a corpus build")

        chunks = [
            chunk
            for document in documents
            for chunk in self._chunker.split(document)
        ]
        if not chunks:
            raise ValueError("corpus build produced no chunks")

        vectors = self._embedder.embed_documents(
            [chunk.text for chunk in chunks]
        )
        if len(vectors) != len(chunks):
            raise ValueError("embedding count must match chunk count")

        records = [
            VectorRecord(chunk=chunk, vector=tuple(float(value) for value in vector))
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        dimensions = {len(record.vector) for record in records}
        if len(dimensions) != 1:
            raise ValueError("embedding vectors must have matching dimensions")

        self._vector_index.upsert(records)
        return CorpusBuildResult(
            document_count=len(documents),
            chunk_count=len(chunks),
        )
