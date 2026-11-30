"""Build the assignment's read-only catalogue from checksummed BAG files."""

import argparse
import hashlib
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from compare_insurance_api.infrastructure.bag_ingestion import (
    iter_normalized_rows,
    load_insurer_names,
    load_model_names,
)

FILES = {
    "praemien_ch_2027.csv": "957fef82f47eb8d8243e01be17699d864b98a741c466f5d07015c6e91fecfdaa",
    "tarife_2027.csv": "7a1eb22bd9ac96fea83b6d0a383c4779c8a5a6ac681d5f30c0991a26e64160a7",
    "zugelassene_krankenversicherer_2026-10-01.xlsx": "b5c2e33a27453c744c4f2d949660f111f59d471707390b6a3184d6b9250adc69",
}


def build(data_root: Path, output: Path) -> None:
    for filename, expected in FILES.items():
        with (data_root / filename).open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"Unexpected BAG snapshot checksum for {filename}")

    rows = iter_normalized_rows(
        data_root / "praemien_ch_2027.csv",
        insurer_names=load_insurer_names(data_root / "zugelassene_krankenversicherer_2026-10-01.xlsx"),
        model_names=load_model_names(data_root / "tarife_2027.csv"),
    )
    with output.open("xb"), closing(sqlite3.connect(output)) as db, db:
        db.execute("""CREATE TABLE published_premiums (
            premium_year INTEGER NOT NULL, canton TEXT NOT NULL, region TEXT NOT NULL,
            age TEXT NOT NULL, subgroup TEXT NOT NULL, accident INTEGER NOT NULL,
            deductible INTEGER NOT NULL, model TEXT NOT NULL,
            insurer_id TEXT NOT NULL, insurer_name TEXT NOT NULL,
            plan_id TEXT NOT NULL, product_name TEXT NOT NULL,
            monthly_cents INTEGER NOT NULL CHECK (monthly_cents >= 0)
        )""")
        db.executemany(
            "INSERT INTO published_premiums VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                (row["premium_year"], row["canton"], row["premium_region"], row["age_category"],
                 row["age_subgroup"], row["accident_coverage"], row["deductible_chf"],
                 row["source_tariff_type"], row["insurer_id"], row["insurer_name"],
                 row["plan_id"], row["product_name"],
                 int(Decimal(str(row["monthly_premium_chf"])).scaleb(2)))
                for row in rows
                if row["age_subgroup"] in {"E1", "J1", "K1"}
            ),
        )
        db.execute("""CREATE INDEX premium_scope ON published_premiums
            (premium_year, canton, region, age, subgroup, accident, deductible, model)""")
        count = db.execute("SELECT count(*) FROM published_premiums").fetchone()[0]
        if not count:
            raise ValueError("The official comparison catalogue is empty.")
        print(f"Packaged {count:,} eligible 2027 premium records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    build(arguments.data_root, arguments.output)
