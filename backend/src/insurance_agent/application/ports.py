from __future__ import annotations

from typing import Protocol

from insurance_agent.domain.models import (
    ComparisonProfile,
    ComparisonResult,
    GuidanceResult,
    LocationResolution,
)


class TransientToolError(Exception):
    """A read-only capability failed for a retryable technical reason."""


class PermanentToolError(Exception):
    """A read-only capability failed for a non-retryable reason."""


class InvalidToolResponse(PermanentToolError):
    """A read-only capability returned data that failed contract validation."""


class LocationResolver(Protocol):
    def resolve(
        self,
        municipality_query: str,
        selected_municipality_id: str | None = None,
    ) -> LocationResolution: ...


class PremiumComparator(Protocol):
    def compare(self, request: ComparisonProfile) -> ComparisonResult: ...


class GuidanceRetriever(Protocol):
    def retrieve(self, question: str) -> GuidanceResult: ...
