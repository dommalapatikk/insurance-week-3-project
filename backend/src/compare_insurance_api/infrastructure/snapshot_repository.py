"""Read-only adapter for the pinned official BAG 2027 premium catalogue."""

import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from compare_insurance_api.domain.models import Deductible, PremiumOffer, SearchCriteria
from compare_insurance_api.infrastructure.supabase_repository import (
    MODEL_BY_SOURCE_TARIFF_TYPE,
    SOURCE_TARIFF_TYPE_BY_MODEL,
)


class SnapshotPremiumRepository:
    """Supply official offers to the existing comparison use cases."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).with_name("data") / "premiums_2027.sqlite3"

    async def find_matching(self, criteria: SearchCriteria) -> list[PremiumOffer]:
        models = tuple(SOURCE_TARIFF_TYPE_BY_MODEL[model] for model in criteria.insurance_models)
        deductibles = tuple(int(item) for item in criteria.deductibles)
        model_slots = ",".join("?" for _ in models)
        deductible_slots = ",".join("?" for _ in deductibles)
        with closing(sqlite3.connect(f"{self._path.resolve().as_uri()}?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                f"""SELECT insurer_id, insurer_name, plan_id, product_name,
                           deductible, model, monthly_cents
                    FROM published_premiums
                    WHERE premium_year = ? AND canton = ? AND region = ?
                      AND age = ? AND subgroup = ? AND accident = ?
                      AND deductible IN ({deductible_slots})
                      AND model IN ({model_slots})""",
                (criteria.premium_year, criteria.canton, criteria.region,
                 criteria.age_category.value, criteria.age_category.ordinary_source_subgroup,
                 int(criteria.accident_coverage), *deductibles, *models),
            ).fetchall()
        return [
            PremiumOffer(
                insurer_id=row["insurer_id"], insurer_name=row["insurer_name"],
                plan_id=row["plan_id"], product_name=row["product_name"],
                municipality_id=criteria.municipality_id, canton=criteria.canton,
                region=criteria.region, age_category=criteria.age_category,
                deductible=Deductible(row["deductible"]),
                accident_coverage=criteria.accident_coverage,
                insurance_model=MODEL_BY_SOURCE_TARIFF_TYPE[row["model"]],
                premium_year=criteria.premium_year,
                monthly_premium_chf=Decimal(row["monthly_cents"]).scaleb(-2),
            )
            for row in rows
        ]
