from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from insurance_agent.application.ports import (
    InvalidToolResponse,
    PermanentToolError,
    TransientToolError,
)
from insurance_agent.domain.models import (
    Citation,
    ComparisonOption,
    ComparisonProfile,
    ComparisonResult,
    GuidanceResult,
    LocationCandidate,
    LocationResolution,
)


DEFAULT_BASE_URL = "https://compare-insurance.vercel.app"


class CompareInsuranceHttpAdapter:
    """Read-only HTTP adapter for the existing Compare Insurance service."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.base_url = (
            base_url
            or os.getenv("COMPARE_INSURANCE_BASE_URL")
            or DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout_seconds = timeout_seconds

    def resolve(
        self,
        municipality_query: str,
        selected_municipality_id: str | None = None,
    ) -> LocationResolution:
        payload = self._get(
            "/api/locations",
            {"q": municipality_query, "limit": "20"},
        )
        raw_locations = payload.get("locations")
        if not isinstance(raw_locations, list):
            raise InvalidToolResponse("location response has no locations list")

        candidates: list[LocationCandidate] = []
        for item in raw_locations:
            if not isinstance(item, dict):
                continue
            municipality_id = item.get("municipality_id")
            name = item.get("municipality_name") or item.get("locality")
            if isinstance(municipality_id, str) and isinstance(name, str):
                candidate = LocationCandidate(
                    municipality_id=municipality_id,
                    name=name,
                    canton=item.get("canton")
                    if isinstance(item.get("canton"), str)
                    else "",
                    premium_region=str(item.get("premium_region"))
                    if item.get("premium_region") is not None
                    else "",
                )
                if candidate not in candidates:
                    candidates.append(candidate)

        if selected_municipality_id is not None:
            candidates = [
                candidate
                for candidate in candidates
                if candidate.municipality_id == selected_municipality_id
            ]
        return LocationResolution(tuple(candidates))

    def compare(self, profile: ComparisonProfile) -> ComparisonResult:
        if not profile.canton or not profile.premium_region:
            raise PermanentToolError(
                "comparison adapter requires resolved canton and premium region"
            )

        params: dict[str, str] = {
            "canton": profile.canton,
            "region": profile.premium_region,
            "accident_coverage": str(profile.accident_coverage).lower(),
            "year": str(profile.premium_year),
            "top_n": "10",
        }
        if profile.birth_year is not None:
            params["birth_year"] = str(profile.birth_year)
        elif profile.age_category is not None:
            params["age_category"] = profile.age_category
        else:
            raise InvalidToolResponse(
                "comparison profile requires birth year or age category"
            )

        query_items: list[tuple[str, str]] = [
            (key, value) for key, value in params.items()
        ]
        for deductible in profile.deductibles:
            query_items.append(("deductible", str(deductible)))
        for model in profile.models:
            query_items.append(("insurance_model", model))

        url = (
            f"{self.base_url}/api/premiums?"
            f"{urlencode(query_items, doseq=True)}"
        )
        payload = self._request(Request(url, method="GET"))
        raw_offers = payload.get("offers")
        if not isinstance(raw_offers, list):
            raise InvalidToolResponse(
                "premium response has no offers list"
            )

        options: list[ComparisonOption] = []
        for item in raw_offers:
            if not isinstance(item, dict):
                continue
            insurer = item.get("insurer_name") or item.get("insurer")
            monthly = item.get("monthly_premium_chf")
            deductible = item.get("deductible_chf")
            model = item.get("insurance_model")
            premium_year = payload.get("source_year")
            if (
                isinstance(insurer, str)
                and isinstance(monthly, (int, float, str))
                and isinstance(deductible, int)
                and isinstance(model, str)
                and isinstance(premium_year, int)
            ):
                try:
                    monthly_premium = Decimal(str(monthly))
                except Exception as exc:
                    raise InvalidToolResponse(
                        "premium response contains an invalid monthly premium"
                    ) from exc
                options.append(
                    ComparisonOption(
                        insurer=insurer,
                        monthly_premium=monthly_premium,
                        deductible=deductible,
                        model=model,
                        premium_year=premium_year,
                    )
                )

        assumptions = (
            "Gross monthly premiums from the Swiss BAG catalogue.",
            "Plan benefits under compulsory basic insurance are standardised.",
        )
        return ComparisonResult(tuple(options), assumptions)

    def retrieve(self, question: str) -> GuidanceResult:
        payload = self._post(
            "/api/chat",
            {
                "message": question,
                "thread_id": "week3-assignment",
                "history": [],
            },
        )
        answer = payload.get("message")
        raw_citations = payload.get("citations") or []
        citations: list[Citation] = []
        if isinstance(raw_citations, list):
            for item in raw_citations:
                if not isinstance(item, dict):
                    continue
                title = item.get("title")
                url = item.get("url")
                if isinstance(title, str) and isinstance(url, str):
                    citations.append(
                        Citation(
                            citation_id=f"{len(citations) + 1}",
                            title=title,
                            url=url,
                        )
                    )
        if isinstance(answer, str) and answer.strip() and citations:
            return GuidanceResult(answer=answer.strip(), citations=tuple(citations))
        if isinstance(answer, str) and "I can explain" in answer:
            return GuidanceResult(
                answer=None,
                abstention_reason="insufficient_evidence",
            )
        raise InvalidToolResponse("guidance response omitted citations")

    def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        url = f"{self.base_url}{path}?{urlencode(params)}"
        return self._request(url, method="GET")

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._request_url(request)

    def _request(self, url: str, *, method: str) -> dict[str, Any]:
        return self._request_url(Request(url, method=method))

    def _request_url(self, request: Request) -> dict[str, Any]:
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                status = response.status
                raw = response.read()
        except HTTPError as exc:
            if exc.code in {408, 429, 500, 502, 503, 504}:
                raise TransientToolError(
                    f"Compare Insurance returned HTTP {exc.code}"
                ) from exc
            raise PermanentToolError(
                f"Compare Insurance returned HTTP {exc.code}"
            ) from exc
        except TimeoutError as exc:
            raise TransientToolError("Compare Insurance request timed out") from exc
        except URLError as exc:
            raise TransientToolError("Compare Insurance is unreachable") from exc

        if status != 200:
            raise PermanentToolError(
                f"Compare Insurance returned HTTP {status}"
            )
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidToolResponse(
                "Compare Insurance returned invalid JSON"
            ) from exc
        if not isinstance(payload, dict):
            raise InvalidToolResponse(
                "Compare Insurance returned a non-object JSON response"
            )
        return payload
