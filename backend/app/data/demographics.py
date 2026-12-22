"""Load Census 2011 demographic data and map to Assembly Constituencies.

District-level data is applied to all ACs within each district.
This is an approximation — sub-district variation exists but requires
finer-grained census data (CD Block / Municipality level).
"""

from __future__ import annotations

import csv
from pathlib import Path

DEMOGRAPHICS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "demographics"


def _load_census_2011() -> dict[str, dict[str, float]]:
    """Load district-level Census 2011 data.
    Returns: {district_name: {metric: value, ...}}
    """
    path = DEMOGRAPHICS_DIR / "census_2011.csv"
    if not path.exists():
        print(f"  WARNING: Census 2011 data not found at {path}")
        return {}

    result: dict[str, dict[str, float]] = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            district = row["district"].strip()
            result[district] = {
                "population": int(row["population"]),
                "hindu_pct": float(row["hindu_pct"]),
                "muslim_pct": float(row["muslim_pct"]),
                "christian_pct": float(row["christian_pct"]),
                "other_religion_pct": float(row["other_religion_pct"]),
                "sc_pct": float(row["sc_pct"]),
                "st_pct": float(row["st_pct"]),
                "literacy_pct": float(row["literacy_pct"]),
                "male_literacy_pct": float(row["male_literacy_pct"]),
                "female_literacy_pct": float(row["female_literacy_pct"]),
                "urban_pct": float(row["urban_pct"]),
                "sex_ratio": int(row["sex_ratio"]),
                "pop_density": int(row["pop_density"]),
            }
    return result


def load_demographics() -> dict[str, dict[str, float]]:
    """Load all demographic data sources.
    Returns: {district_name: {metric: value, ...}}
    """
    demographics = _load_census_2011()
    if demographics:
        print(f"  Loaded Census 2011 demographics for {len(demographics)} districts")
    return demographics


def get_ac_demographics(district: str, demographics: dict[str, dict[str, float]]) -> dict[str, float]:
    """Get demographic data for an AC based on its district."""
    return demographics.get(district, {})
