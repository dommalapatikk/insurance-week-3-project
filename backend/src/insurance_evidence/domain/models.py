from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
import re
from urllib.parse import urlparse


_REUSE_STATUSES = {"permitted", "not_checked", "not_permitted"}


@dataclass(frozen=True)
class SourceMetadata:
    title: str
    publisher: str
    canonical_url: str
    language: str
    document_type: str
    fetched_at: str
    reuse_status: str
    checksum: str
    published_at: str | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "title",
            "publisher",
            "canonical_url",
            "language",
            "document_type",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be empty")

        parsed_url = urlparse(self.canonical_url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError("canonical_url must be an absolute HTTPS URL")
        if self.language not in {"en", "de", "fr", "it"}:
            raise ValueError("language must be one of en, de, fr, or it")
        if self.reuse_status not in _REUSE_STATUSES:
            raise ValueError("reuse_status is not supported")
        if not re.fullmatch(r"[a-fA-F0-9]{64}", self.checksum):
            raise ValueError("checksum must be a SHA-256 hex digest")
        _parse_date(self.fetched_at, "fetched_at")
        if self.published_at is not None:
            _parse_date(self.published_at, "published_at")


@dataclass(frozen=True)
class Document:
    document_id: str
    text: str
    source: SourceMetadata

    def __post_init__(self) -> None:
        if not self.document_id.strip():
            raise ValueError("document_id must not be empty")
        if not self.text.strip():
            raise ValueError("document text must not be empty")
        if self.source.reuse_status == "not_permitted":
            raise ValueError("document source reuse is not permitted")
        if (
            self.source.reuse_status == "not_checked"
            and self.source.document_type != "curated_summary"
        ):
            raise ValueError(
                "unchecked source material must be an authored curated summary"
            )


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    ordinal: int
    text: str
    source: SourceMetadata

    def __post_init__(self) -> None:
        if not self.chunk_id.strip() or not self.document_id.strip():
            raise ValueError("chunk and document IDs must not be empty")
        if self.ordinal < 0:
            raise ValueError("chunk ordinal must be non-negative")
        if not self.text.strip():
            raise ValueError("chunk text must not be empty")


@dataclass(frozen=True)
class RetrievedPassage:
    chunk: Chunk
    score: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("retrieval score must be between 0 and 1")


@dataclass(frozen=True)
class AnswerDraft:
    answer: str
    citation_ids: tuple[str, ...]


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    ABSTAINED = "abstained"
    CONVERSATIONAL = "conversational"


@dataclass(frozen=True)
class AnswerResult:
    status: AnswerStatus
    answer: str | None
    citation_ids: tuple[str, ...]
    reason: str | None = None
    evidence: tuple[RetrievedPassage, ...] = ()

    def __post_init__(self) -> None:
        if self.status is AnswerStatus.ANSWERED:
            if not self.answer or not self.citation_ids or self.reason is not None:
                raise ValueError("answered results require an answer and citations")
        elif self.status is AnswerStatus.CONVERSATIONAL:
            if (
                not self.answer
                or self.citation_ids
                or self.reason is not None
                or self.evidence
            ):
                raise ValueError(
                    "conversational results require an uncited answer without evidence"
                )
        elif self.answer is not None or self.citation_ids or not self.reason:
            raise ValueError("abstained results require a reason and no answer")


def _parse_date(value: str, field_name: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO-8601 date") from exc
