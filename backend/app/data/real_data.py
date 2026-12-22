"""Load real West Bengal election and geography data.

Reads:
  - backend/data/west_bengal_ac.geojson      (DataMeet AC boundaries)
  - backend/data/wb_assembly_2026_full.csv   (294 ACs × all candidates)
  - backend/data/wb_assembly_2021_full.csv   (294 ACs × all candidates)
  - backend/data/wb_ls_2024_ac.csv           (294 ACs × top 3 candidates, AC-segment-wise)
  - backend/data/wb_ls_2019_ac.csv           (294 ACs × top 3 candidates, AC-segment-wise)
  - backend/data/wb_ls_2024_full.csv         (42 PCs × all candidates, fallback)
  - backend/data/wb_ls_2019_full.csv         (42 PCs × all candidates, fallback)

AC-level LS data from Wikipedia replaces the old uniform PC-to-AC distribution.
Falls back to PC-level uniform split if AC-level data not found.
"""

from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path

from shapely.geometry import mapping, shape
from shapely.ops import unary_union

from app.models.types import (
    DataConfidence,
    Election,
    ElectionRecord,
    ElectionType,
    GeoUnit,
)
from app.data.demographics import load_demographics, get_ac_demographics


def export_geojson(geo_units: list[GeoUnit]) -> dict:
    """Export geo units as a GeoJSON FeatureCollection."""
    features = []
    for unit in geo_units:
        props = {
            "id": unit.id,
            "name": unit.name,
            "district": unit.district,
            "population": unit.population,
            "area_sq_km": unit.area_sq_km,
            "sc_reserved": unit.sc_reserved,
            "st_reserved": unit.st_reserved,
            "current_pc": unit.current_pc,
        }
        if unit.demographics:
            props["demographics"] = unit.demographics
        features.append({
            "type": "Feature",
            "properties": props,
            "geometry": unit.geometry,
        })
    return {"type": "FeatureCollection", "features": features}

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

PARTY_NAME_MAP = {
    "CPI(M)": "CPIM",
    "CPI(ML)(L)": "CPIML",
    "CPI(ML)": "CPIML",
    "RSP": "RSP",
    "AIFB": "AIFB",
    "JD(U)": "JDU",
    "NCP": "NCP",
    "RJD": "RJD",
    "TMC(S)": "TMCS",
    "SUCI(C)": "SUCI",
    "NOTA": "NOTA",
}


def _standardize_party(party: str) -> str:
    return PARTY_NAME_MAP.get(party, party)

# Census 2011 district populations (approximate, for WB)
# Used to estimate AC-level populations proportional to area within district
DISTRICT_POPULATIONS = {
    "KOCH BIHAR": 2822780,
    "JALPAIGURI": 3872846,
    "DARJILING": 1846823,
    "UTTAR DINAJPUR": 3007134,
    "DAKSHIN DINAJPUR *": 1676276,
    "MALDAH": 3997970,
    "MURSHIDABAD": 7103807,
    "BIRBHUM": 3502404,
    "NADIA": 5168488,
    "NORTH 24 PARGANAS": 10009781,
    "SOUTH 24 PARGANAS": 8153176,
    "HAORA": 4850029,
    "HUGLI": 5520389,
    "PURULIYA": 2930115,
    "BANKURA": 3596674,
    "PASCHIM MEDINAPUR": 5913457,
    "PURBA MEDINAPUR": 5095875,
    "KOLKATA": 4496694,
    "BARDDHAMAN": 7723663,
}

# Normalize names for fuzzy matching
def _normalize(name: str) -> str:
    s = name.upper().strip()
    s = re.sub(r"\s*\(S[CT]\)\s*$", "", s)
    s = re.sub(r"\s*\(SOUTH 24 PARGANAS\)\s*$", "", s)
    s = re.sub(r"\s*\(BANKURA\)\s*$", "", s)
    s = re.sub(r"[\s\-]+", " ", s)
    return s.strip()


# Known spelling differences between shapefile and election data
AC_NAME_MAP = {
    "KASHIPURBELGACHHIA": "KASHIPUR BELGACHIA",
    "SATGACHHIA": "SATGACHIA",
    "TOLLYGANJ": "TOLLYGUNGE",
    "MONTESWAR": "MANTESWAR",
    "INDUS": "INDAS",
    "PANDABESWAR": "PANDAVESWAR",
}

# Explicit slug overrides for duplicate AC names (ac_no -> IV slug)
DUPLICATE_AC_SLUGS: dict[int, str] = {
    146: "bishnupur",    # Bishnupur in South 24 Parganas
    255: "bishnupur-2",  # Bishnupur in Bankura
}

PC_NAME_MAP = {
    "COOCHBEHAR": "COOCH BEHAR",
    "ALIPURDUARS": "ALIPURDUARS",
    "JALPAIGURI": "JALPAIGURI",
    "DARJEELING": "DARJEELING",
    "RAIGANJ": "RAIGANJ",
    "BALURGHAT": "BALURGHAT",
    "MALDAHA UTTAR": "MALDAHA UTTAR",
    "MALDAHA DAKSHIN": "MALDAHA DAKSHIN",
    "JANGIPUR": "JANGIPUR",
    "MURSHIDABAD": "MURSHIDABAD",
    "BAHARAMPUR": "BAHARAMPUR",
    "KRISHNANAGAR": "KRISHNANAGAR",
    "RANAGHAT": "RANAGHAT",
    "BANGAON": "BANGAON",
    "BARRACKPUR": "BARRACKPUR",
    "DUM DUM": "DUM DUM",
    "BARASAT": "BARASAT",
    "BASIRHAT": "BASIRHAT",
    "DIAMOND HARBOUR": "DIAMOND HARBOUR",
    "JADAVPUR": "JADAVPUR",
    "KOLKATA DAKSHIN": "KOLKATA DAKSHIN",
    "KOLKATA UTTAR": "KOLKATA UTTAR",
    "HOWRAH": "HOWRAH",
    "ULUBERIA": "ULUBERIA",
    "SREERAMPUR": "SREERAMPUR",
    "HOOGHLY": "HOOGHLY",
    "ARAMBAG": "ARAMBAGH",
    "BARDHAMAN PURBA": "BARDHAMAN PURBA",
    "BARDHAMAN-DURGAPUR": "BARDHAMAN-DURGAPUR",
    "TAMLUK": "TAMLUK",
    "KANTHI": "KANTHI",
    "GHATAL": "GHATAL",
    "MEDINIPUR": "MEDINIPUR",
    "JHARGRAM": "JHARGRAM",
    "PURULIA": "PURULIA",
    "BANKURA": "BANKURA",
    "BISHNUPUR": "BISHNUPUR",
    "BOLPUR": "BOLPUR",
    "BIRBHUM": "BIRBHUM",
    "ASANSOL": "ASANSOL",
    "JAYNAGAR": "JOYNAGAR",
    "MATHURAPUR": "MATHURAPUR",
}


def _load_geojson() -> list[dict]:
    path = DATA_DIR / "west_bengal_ac.geojson"
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data["features"]


def _load_assembly_full_csv(filename: str) -> dict[str, dict[str, int]]:
    """Load full candidate-wise assembly results.
    Returns: {key: {party: total_votes, ...}}
    Key is slug (unique per AC). Also builds a name->slug mapping.
    """
    path = DATA_DIR / filename
    results: dict[str, dict[str, int]] = {}
    slug_to_name: dict[str, str] = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            slug = row["slug"].strip()
            ac_name = _normalize(row["ac_name"])
            party = _standardize_party(row["party"].strip())
            votes = int(row["votes"])
            if slug not in results:
                results[slug] = {}
                slug_to_name[slug] = ac_name
            results[slug][party] = results[slug].get(party, 0) + votes
    # Build name->slug mapping (for non-duplicate names, use the name as an alias)
    name_to_slugs: dict[str, list[str]] = {}
    for slug, name in slug_to_name.items():
        name_to_slugs.setdefault(name, []).append(slug)
    # Add name as alias key only when it's unique
    for name, slugs in name_to_slugs.items():
        if len(slugs) == 1 and name not in results:
            results[name] = results[slugs[0]]
    return results



def _load_ls_full_csv(filename: str) -> dict[str, dict[str, int]]:
    """Load full candidate-wise LS results (PC level).
    Returns: {normalized_pc_name: {party: total_votes, ...}}
    """
    path = DATA_DIR / filename
    results: dict[str, dict[str, int]] = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pc_name = _normalize(row["pc_name"])
            party = _standardize_party(row["party"].strip())
            votes = int(row["votes"])
            if pc_name not in results:
                results[pc_name] = {}
            results[pc_name][party] = results[pc_name].get(party, 0) + votes
    return results


def _load_ls_ac_csv(filename: str) -> dict[int, dict[str, int]]:
    """Load AC-segment-wise LS results (Wikipedia data).
    Returns: {ac_no: {party: votes, ...}}
    Keyed by AC number (int) for direct shapefile matching.
    """
    path = DATA_DIR / filename
    results: dict[int, dict[str, int]] = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ac_no = int(row["ac_no"])
            party = _standardize_party(row["party"].strip())
            votes = int(row["votes"])
            if ac_no not in results:
                results[ac_no] = {}
            results[ac_no][party] = results[ac_no].get(party, 0) + votes
    return results


def _load_ls_legacy_csv(filename: str) -> dict[str, dict]:
    """Fallback: load old 2-candidate LS CSV."""
    path = DATA_DIR / filename
    results = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pc = _normalize(row["pc_name"])
            results[pc] = {
                "winner_party": row["winner_party"].strip(),
                "winner_votes": int(row["winner_votes"]),
                "runner_up_party": row["runner_up_party"].strip(),
                "runner_up_votes": int(row["runner_up_votes"]),
            }
    return results


def _map_pc_name(shapefile_pc: str) -> str:
    norm = _normalize(shapefile_pc)
    return PC_NAME_MAP.get(norm, norm)


def _load_assembly_data(year: int) -> dict[str, dict[str, int]]:
    """Load assembly data: try full CSV first, fall back to legacy.
    Returns dict keyed by normalized AC name.
    """
    full_path = DATA_DIR / f"wb_assembly_{year}_full.csv"
    if full_path.exists():
        print(f"  Loading full assembly {year} data...")
        return _load_assembly_full_csv(f"wb_assembly_{year}_full.csv")
    legacy_path = DATA_DIR / f"wb_assembly_{year}.csv"
    if legacy_path.exists():
        print(f"  Loading legacy assembly {year} data (winner+runner-up only)...")
        # Legacy CSV has ac_no + ac_name; re-key by normalized ac_name
        result: dict[str, dict[str, int]] = {}
        with open(legacy_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ac_name = _normalize(row["ac_name"])
                votes: dict[str, int] = {
                    row["winner_party"].strip(): int(row["winner_votes"]),
                    row["runner_up_party"].strip(): int(row["runner_up_votes"]),
                }
                total = sum(votes.values())
                votes["Others"] = int(total * 0.07)
                result[ac_name] = votes
        return result
    return {}


def _load_ls_ac_data(year: int) -> dict[int, dict[str, int]] | None:
    """Try loading AC-level LS data. Returns {ac_no: {party: votes}} or None."""
    ac_path = DATA_DIR / f"wb_ls_{year}_ac.csv"
    if ac_path.exists():
        print(f"  Loading AC-level LS {year} data...")
        return _load_ls_ac_csv(f"wb_ls_{year}_ac.csv")
    return None


def _load_ls_data(year: int) -> dict[str, dict[str, int]]:
    """Load LS data at PC level: try full CSV first, fall back to legacy."""
    full_path = DATA_DIR / f"wb_ls_{year}_full.csv"
    if full_path.exists():
        print(f"  Loading full LS {year} PC-level data...")
        return _load_ls_full_csv(f"wb_ls_{year}_full.csv")
    legacy_path = DATA_DIR / f"wb_ls_{year}.csv"
    if legacy_path.exists():
        print(f"  Loading legacy LS {year} data (winner+runner-up only)...")
        legacy = _load_ls_legacy_csv(f"wb_ls_{year}.csv")
        result: dict[str, dict[str, int]] = {}
        for pc, data in legacy.items():
            votes: dict[str, int] = {
                data["winner_party"]: data["winner_votes"],
                data["runner_up_party"]: data["runner_up_votes"],
            }
            total = sum(votes.values())
            votes["Others"] = int(total * 0.07)
            result[pc] = votes
        return result
    return {}


# Map IndiaVotes AC names to shapefile AC names for cases where they differ
IV_TO_SHAPEFILE_AC = {
    "ARAMBAGH": "ARAMBAG",
    "ASHOKENAGAR": "ASHOKNAGAR",
    "BAGDAHA": "BAGDA",
    "BAISNAB NAGAR": "BAISNABNAGAR",
    "BAISHNAB NAGAR": "BAISNABNAGAR",
    "BELIAGHATA": "BELEGHATA",
    "BIDHAN NAGAR": "BIDHANNAGAR",
    "CHANDERNAGORE": "CHANDANNAGAR",
    "DHANIAKHALI": "DHANEKHALI",
    "HAORA": "HAROA",
    "INDAS": "INDUS",
    "JAIPUR": "JOYPUR",
    "KANTHI DAKSHN": "KANTHI DAKSHIN",
    "KASHIPUR BELGACHHIA": "KASHIPURBELGACHHIA",
    "KESHIARI": "KESHIARY",
    "KRISHNA NAGAR UTTAR": "KRISHNANAGAR UTTAR",
    "KUSHMUNDI": "KUSHMANDI",
    "MAHISHADAL": "MAHISADAL",
    "MANGALKOTE": "MANGALKOT",
    "MATIABURZ": "METIABURUZ",
    "RASHBEHARI AVENUE": "RASHBEHARI",
    "TOLLYGUNGE": "TOLLYGANJ",
    "BHANGORE": "BHANGAR",
    "MANICKCHAK": "MANIKCHAK",
    "LABHPUR": "LABPUR",
    "MONTESWAR": "MANTESWAR",
    "PANDABESWAR": "PANDAVESWAR",
    "SATGACHHIA": "SATGACHIA",
}


# Map shapefile PC names to IndiaVotes PC names
SHAPEFILE_TO_IV_PC = {
    "ARAMBAG": "ARAMBAGH",
    "BARDHAMAN DURGAPUR": "BURDWAN DURG",
    "BARRACKPUR": "BARRACKPORE",
    "COOCHBEHAR": "COOCH BEHAR",
    "JAYNAGAR": "JOYNAGAR",
    "SREERAMPUR": "SRERAMPUR",
}


def generate_west_bengal() -> dict:
    features = _load_geojson()

    assembly_2021 = _load_assembly_data(2021)
    assembly_2026 = _load_assembly_data(2026)
    ls_2024_ac = _load_ls_ac_data(2024)
    ls_2019_ac = _load_ls_ac_data(2019)
    ls_2024 = _load_ls_data(2024)
    ls_2019 = _load_ls_data(2019)
    demographics = load_demographics()

    # Build lookup from shapefile AC (by ac_no) to IV data key
    # Uses ac_no as the primary key since AC names can be duplicated (e.g. Bishnupur)
    def _build_ac_lookup(iv_data: dict[str, dict[str, int]]) -> dict[int, str]:
        """Map shapefile AC number to IV data key (slug or name)."""
        lookup: dict[int, str] = {}
        iv_keys = set(iv_data.keys())
        for feat in features:
            ac_no = int(feat["properties"]["AC_NO"])
            sf_name = _normalize(feat["properties"]["AC_NAME_CLEAN"])
            district = feat["properties"]["DIST_NAME"]
            # Check explicit duplicate mappings first
            if ac_no in DUPLICATE_AC_SLUGS:
                slug = DUPLICATE_AC_SLUGS[ac_no]
                if slug in iv_keys:
                    lookup[ac_no] = slug
                    continue
            # Direct name match
            if sf_name in iv_keys:
                lookup[ac_no] = sf_name
                continue
            # Try known mappings (IV name -> shapefile name)
            for iv_nm, sf_nm in IV_TO_SHAPEFILE_AC.items():
                if _normalize(sf_nm) == sf_name and iv_nm in iv_keys:
                    lookup[ac_no] = iv_nm
                    break
            if ac_no in lookup:
                continue
            # Try AC_NAME_MAP (old shapefile -> election data)
            mapped = AC_NAME_MAP.get(sf_name)
            if mapped and _normalize(mapped) in iv_keys:
                lookup[ac_no] = _normalize(mapped)
                continue
            # Try reverse of IV_TO_SHAPEFILE_AC
            for iv_nm in IV_TO_SHAPEFILE_AC:
                if _normalize(iv_nm) in iv_keys and _normalize(IV_TO_SHAPEFILE_AC[iv_nm]) == sf_name:
                    lookup[ac_no] = _normalize(iv_nm)
                    break
            if ac_no in lookup:
                continue
            # Fuzzy: strip spaces
            sf_stripped = sf_name.replace(" ", "")
            for key in iv_keys:
                if key.replace(" ", "") == sf_stripped:
                    lookup[ac_no] = key
                    break
            if ac_no in lookup:
                continue
            # Try matching by slug (lowercase, hyphenated version of shapefile name)
            sf_slug = sf_name.lower().replace(" ", "-")
            if sf_slug in iv_keys:
                lookup[ac_no] = sf_slug
                continue
            # Try lowercase stripped match
            sf_lower = sf_name.lower().replace(" ", "")
            for key in iv_keys:
                if key.lower().replace(" ", "").replace("-", "") == sf_lower:
                    lookup[ac_no] = key
                    break
        return lookup

    asm21_lookup = _build_ac_lookup(assembly_2021)
    asm26_lookup = _build_ac_lookup(assembly_2026)

    # Group features by district for population estimation
    district_features: dict[str, list] = {}
    for feat in features:
        dist = feat["properties"]["DIST_NAME"]
        district_features.setdefault(dist, [])
        district_features[dist].append(feat)

    # Build AC-to-PC mapping from shapefile
    ac_to_pc: dict[int, str] = {}
    pc_to_acs: dict[str, list[int]] = {}
    for feat in features:
        ac_no = int(feat["properties"]["AC_NO"])
        pc_mapped = _map_pc_name(feat["properties"]["PC_NAME"])
        ac_to_pc[ac_no] = pc_mapped
        pc_to_acs.setdefault(pc_mapped, []).append(ac_no)

    geo_units: list[GeoUnit] = []
    election_records: list[ElectionRecord] = []
    unmatched_asm21 = set()
    unmatched_asm26 = set()
    unmatched_ls24 = set()
    unmatched_ls19 = set()

    for feat in features:
        props = feat["properties"]
        ac_no = int(props["AC_NO"])
        ac_name_clean = props["AC_NAME_CLEAN"]
        district = props["DIST_NAME"]
        is_sc = props.get("IS_SC", False)
        is_st = props.get("IS_ST", False)
        ac_norm = _normalize(ac_name_clean)

        geom = shape(feat["geometry"])
        if not geom.is_valid:
            geom = geom.buffer(0)
        area_sq_km = geom.area * 12321

        dist_pop = DISTRICT_POPULATIONS.get(district, 3000000)
        dist_feats = district_features[district]
        dist_total_area = sum(
            shape(f["geometry"]).area for f in dist_feats
        )
        pop_fraction = geom.area / dist_total_area if dist_total_area > 0 else 1 / len(dist_feats)
        population = int(dist_pop * pop_fraction)

        unit_id = f"ac_{ac_no}"
        pc_name = ac_to_pc.get(ac_no, "")
        ac_demographics = get_ac_demographics(district, demographics)
        geo_units.append(GeoUnit(
            id=unit_id,
            name=ac_name_clean,
            district=district,
            population=population,
            area_sq_km=round(area_sq_km, 2),
            geometry=feat["geometry"],
            sc_reserved=is_sc,
            st_reserved=is_st,
            confidence=DataConfidence.EXACT,
            demographics=ac_demographics,
            current_pc=pc_name,
        ))

        # --- Assembly 2021 results ---
        asm_key = asm21_lookup.get(ac_no)
        if asm_key and asm_key in assembly_2021:
            votes_21 = assembly_2021[asm_key]
            total_21 = sum(votes_21.values())
            election_records.append(ElectionRecord(
                election_id="wb_assembly_2021",
                election_type=ElectionType.ASSEMBLY,
                year=2021,
                geo_unit_id=unit_id,
                votes_by_party=dict(votes_21),
                total_votes=total_21,
                turnout_pct=78.0,
                confidence=DataConfidence.EXACT,
            ))
        else:
            unmatched_asm21.add(ac_norm)

        # --- Assembly 2026 results ---
        asm26_key = asm26_lookup.get(ac_no)
        if asm26_key and asm26_key in assembly_2026:
            votes_26 = assembly_2026[asm26_key]
            total_26 = sum(votes_26.values())
            election_records.append(ElectionRecord(
                election_id="wb_assembly_2026",
                election_type=ElectionType.ASSEMBLY,
                year=2026,
                geo_unit_id=unit_id,
                votes_by_party=dict(votes_26),
                total_votes=total_26,
                turnout_pct=93.7,
                confidence=DataConfidence.EXACT,
            ))
        else:
            unmatched_asm26.add(ac_norm)

        # --- LS 2024 results ---
        pc_name = ac_to_pc.get(ac_no, "")
        acs_in_pc = pc_to_acs.get(pc_name, [])
        if ls_2024_ac and ac_no in ls_2024_ac:
            # AC-level data available (top 3 candidates per AC from Wikipedia)
            votes_ls24 = dict(ls_2024_ac[ac_no])
            total_ls24 = sum(votes_ls24.values())
            election_records.append(ElectionRecord(
                election_id="wb_ls_2024",
                election_type=ElectionType.LOK_SABHA,
                year=2024,
                geo_unit_id=unit_id,
                votes_by_party=votes_ls24,
                total_votes=total_ls24,
                turnout_pct=75.0,
                confidence=DataConfidence.EXACT,
            ))
        else:
            # Fallback: uniform distribution from PC-level data
            ls24_data = _find_ls_data(ls_2024, pc_name)
            if ls24_data and acs_in_pc:
                share = 1.0 / len(acs_in_pc)
                votes_ls24 = {p: int(v * share) for p, v in ls24_data.items()}
                total_ls24 = sum(votes_ls24.values())
                election_records.append(ElectionRecord(
                    election_id="wb_ls_2024",
                    election_type=ElectionType.LOK_SABHA,
                    year=2024,
                    geo_unit_id=unit_id,
                    votes_by_party=votes_ls24,
                    total_votes=total_ls24,
                    turnout_pct=75.0,
                    confidence=DataConfidence.ESTIMATED,
                ))
            elif pc_name:
                unmatched_ls24.add(pc_name)

        # --- LS 2019 results ---
        if ls_2019_ac and ac_no in ls_2019_ac:
            votes_ls19 = dict(ls_2019_ac[ac_no])
            total_ls19 = sum(votes_ls19.values())
            election_records.append(ElectionRecord(
                election_id="wb_ls_2019",
                election_type=ElectionType.LOK_SABHA,
                year=2019,
                geo_unit_id=unit_id,
                votes_by_party=votes_ls19,
                total_votes=total_ls19,
                turnout_pct=81.0,
                confidence=DataConfidence.EXACT,
            ))
        else:
            ls19_data = _find_ls_data(ls_2019, pc_name)
            if ls19_data and acs_in_pc:
                share = 1.0 / len(acs_in_pc)
                votes_ls19 = {p: int(v * share) for p, v in ls19_data.items()}
                total_ls19 = sum(votes_ls19.values())
                election_records.append(ElectionRecord(
                    election_id="wb_ls_2019",
                    election_type=ElectionType.LOK_SABHA,
                    year=2019,
                    geo_unit_id=unit_id,
                    votes_by_party=votes_ls19,
                    total_votes=total_ls19,
                    turnout_pct=81.0,
                    confidence=DataConfidence.ESTIMATED,
                ))
            elif pc_name:
                unmatched_ls19.add(pc_name)

    if unmatched_asm21:
        print(f"  WARNING: {len(unmatched_asm21)} ACs unmatched for 2021: {sorted(unmatched_asm21)[:5]}...")
    if unmatched_asm26:
        print(f"  WARNING: {len(unmatched_asm26)} ACs unmatched for 2026: {sorted(unmatched_asm26)[:5]}...")
    if unmatched_ls24:
        print(f"  WARNING: {len(unmatched_ls24)} PCs unmatched for LS 2024: {sorted(unmatched_ls24)[:5]}...")
    if unmatched_ls19:
        print(f"  WARNING: {len(unmatched_ls19)} PCs unmatched for LS 2019: {sorted(unmatched_ls19)[:5]}...")

    print(f"  Total election records: {len(election_records)} "
          f"(expected ~{len(features) * 4})")

    elections = [
        Election(id="wb_ls_2019", name="2019 Lok Sabha", election_type=ElectionType.LOK_SABHA, year=2019),
        Election(id="wb_assembly_2021", name="2021 Assembly", election_type=ElectionType.ASSEMBLY, year=2021),
        Election(id="wb_ls_2024", name="2024 Lok Sabha", election_type=ElectionType.LOK_SABHA, year=2024),
        Election(id="wb_assembly_2026", name="2026 Assembly", election_type=ElectionType.ASSEMBLY, year=2026),
    ]

    all_geoms = []
    for feat in features:
        g = shape(feat["geometry"])
        if g.is_valid:
            all_geoms.append(g)
        else:
            all_geoms.append(g.buffer(0))
    state_boundary = mapping(unary_union(all_geoms))

    return {
        "geo_units": geo_units,
        "elections": elections,
        "election_records": election_records,
        "state_boundary": state_boundary,
    }


def _find_ls_data(ls_data: dict[str, dict[str, int]], pc_name: str) -> dict[str, int] | None:
    """Find LS data for a PC, trying various name mappings."""
    if pc_name in ls_data:
        return ls_data[pc_name]
    iv_name = SHAPEFILE_TO_IV_PC.get(pc_name)
    if iv_name and iv_name in ls_data:
        return ls_data[iv_name]
    pc_stripped = pc_name.replace(" ", "")
    for key in ls_data:
        if key.replace(" ", "") == pc_stripped:
            return ls_data[key]
    return None
