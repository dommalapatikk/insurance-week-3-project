from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from insurance_evidence.domain.models import Chunk, Document


@dataclass(frozen=True)
class FixedSizeChunker:
    chunk_size: int
    overlap: int

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero")
        if self.overlap < 0 or self.overlap >= self.chunk_size:
            raise ValueError("overlap must be non-negative and smaller than chunk_size")

    def split(self, document: Document) -> list[Chunk]:
        chunks: list[Chunk] = []
        start = 0
        while start < len(document.text):
            end = min(start + self.chunk_size, len(document.text))
            text = document.text[start:end].strip()
            if text:
                chunks.append(_make_chunk(document, len(chunks), text, "fixed"))
            if end == len(document.text):
                break
            start = end - self.overlap
        return chunks


@dataclass(frozen=True)
class SemanticChunker:
    """Groups heading-led paragraphs without splitting semantic sections."""

    target_size: int

    def __post_init__(self) -> None:
        if self.target_size <= 0:
            raise ValueError("target_size must be greater than zero")

    def split(self, document: Document) -> list[Chunk]:
        blocks = [
            re.sub(r"\s+", " ", block).strip()
            for block in re.split(r"\n\s*\n", document.text)
            if block.strip()
        ]
        sections: list[str] = []
        current: list[str] = []

        for block in blocks:
            is_heading = bool(re.match(r"^#{1,6}\s+", block))
            if is_heading and current:
                sections.append("\n".join(current))
                current = []

            candidate = "\n".join([*current, block])
            if current and len(candidate) > self.target_size:
                sections.append("\n".join(current))
                current = [block]
            else:
                current.append(block)

        if current:
            sections.append("\n".join(current))

        return [
            _make_chunk(document, ordinal, text, "semantic")
            for ordinal, text in enumerate(sections)
            if text.strip()
        ]


def _make_chunk(
    document: Document, ordinal: int, text: str, strategy: str
) -> Chunk:
    identity = f"{document.document_id}:{strategy}:{ordinal}:{text}"
    chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
    return Chunk(
        chunk_id=chunk_id,
        document_id=document.document_id,
        ordinal=ordinal,
        text=text,
        source=document.source,
    )
