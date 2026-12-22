"""Generate synthetic but geographically plausible West Bengal data.

Uses Voronoi tessellation within an approximate state boundary to create
294 Assembly constituency polygons with realistic election patterns.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import MultiPolygon, Point, Polygon, mapping
from shapely.ops import unary_union

from app.models.types import (
    DataConfidence,
    Election,
    ElectionRecord,
    ElectionType,
    GeoUnit,
)

WB_BOUNDARY_COORDS = [
    (86.30, 21.75), (86.50, 21.60), (87.00, 21.55), (87.50, 21.65),
    (87.80, 21.70), (88.10, 21.80), (88.40, 21.90), (88.60, 21.55),
    (88.80, 21.60), (89.00, 21.85), (88.90, 22.20), (88.70, 22.40),
    (88.80, 22.70), (89.00, 23.00), (88.90, 23.40), (88.80, 23.80),
    (89.00, 24.20), (88.90, 24.50), (88.70, 24.80), (88.80, 25.10),
    (88.60, 25.30), (88.40, 25.50), (88.50, 25.80), (88.60, 26.00),
    (88.50, 26.30), (88.40, 26.50), (88.60, 26.70), (88.70, 26.90),
    (88.50, 27.00), (88.30, 27.10), (88.10, 27.00), (87.80, 26.80),
    (87.60, 26.60), (87.40, 26.50), (87.20, 26.40), (87.00, 26.30),
    (86.80, 26.20), (86.60, 25.80), (86.50, 25.50), (86.40, 25.20),
    (86.60, 24.90), (86.80, 24.60), (87.00, 24.30), (87.10, 24.00),
    (87.00, 23.70), (86.90, 23.40), (86.80, 23.10), (86.60, 22.80),
    (86.50, 22.50), (86.40, 22.20), (86.30, 21.95),
]

DISTRICTS = [
    ("Alipurduar",      88.45, 26.55,  7),
    ("Cooch Behar",     89.00, 26.30,  9),
    ("Jalpaiguri",      88.70, 26.60,  9),
    ("Darjeeling",      88.30, 27.00,  7),
    ("Kalimpong",       88.50, 27.05,  2),
    ("Uttar Dinajpur",  88.00, 25.80,  9),
    ("Dakshin Dinajpur",88.60, 25.40,  6),
    ("Malda",           88.10, 25.00, 12),
    ("Murshidabad",     88.30, 24.20, 19),
    ("Birbhum",         87.60, 23.90, 11),
    ("Nadia",           88.60, 23.50, 18),
    ("North 24 Parganas", 88.50, 22.80, 29),
    ("South 24 Parganas", 88.40, 22.00, 27),
    ("Howrah",          88.20, 22.50, 17),
    ("Hooghly",         88.00, 22.80, 16),
    ("Purulia",         86.40, 23.30,  9),
    ("Bankura",         87.10, 23.20, 12),
    ("Paschim Medinipur", 87.30, 22.40, 16),
    ("Jhargram",        86.90, 22.40,  5),
    ("Purba Medinipur", 87.80, 22.00, 17),
    ("Kolkata",         88.35, 22.55, 12),
    ("Paschim Bardhaman", 87.30, 23.60, 11),
    ("Purba Bardhaman", 87.90, 23.30, 14),
]

PARTIES = ["AITC", "BJP", "INC", "CPIM", "Others"]

ELECTION_PROFILES: dict[str, dict[str, dict[str, float]]] = {
    "wb_ls_2019": {
        "north":   {"AITC": 0.35, "BJP": 0.45, "INC": 0.06, "CPIM": 0.07, "Others": 0.07},
        "central": {"AITC": 0.42, "BJP": 0.38, "INC": 0.08, "CPIM": 0.06, "Others": 0.06},
        "south":   {"AITC": 0.48, "BJP": 0.32, "INC": 0.07, "CPIM": 0.07, "Others": 0.06},
        "kolkata": {"AITC": 0.44, "BJP": 0.36, "INC": 0.09, "CPIM": 0.05, "Others": 0.06},
        "west":    {"AITC": 0.38, "BJP": 0.40, "INC": 0.05, "CPIM": 0.10, "Others": 0.07},
    },
    "wb_assembly_2021": {
        "north":   {"AITC": 0.42, "BJP": 0.42, "INC": 0.03, "CPIM": 0.06, "Others": 0.07},
        "central": {"AITC": 0.50, "BJP": 0.35, "INC": 0.03, "CPIM": 0.05, "Others": 0.07},
        "south":   {"AITC": 0.55, "BJP": 0.28, "INC": 0.04, "CPIM": 0.06, "Others": 0.07},
        "kolkata": {"AITC": 0.52, "BJP": 0.32, "INC": 0.05, "CPIM": 0.04, "Others": 0.07},
        "west":    {"AITC": 0.44, "BJP": 0.38, "INC": 0.03, "CPIM": 0.08, "Others": 0.07},
    },
    "wb_ls_2024": {
        "north":   {"AITC": 0.40, "BJP": 0.40, "INC": 0.07, "CPIM": 0.06, "Others": 0.07},
        "central": {"AITC": 0.48, "BJP": 0.32, "INC": 0.08, "CPIM": 0.05, "Others": 0.07},
        "south":   {"AITC": 0.52, "BJP": 0.26, "INC": 0.08, "CPIM": 0.07, "Others": 0.07},
        "kolkata": {"AITC": 0.48, "BJP": 0.30, "INC": 0.10, "CPIM": 0.05, "Others": 0.07},
        "west":    {"AITC": 0.42, "BJP": 0.35, "INC": 0.06, "CPIM": 0.10, "Others": 0.07},
    },
}

REGION_MAP = {
    "Darjeeling": "north", "Kalimpong": "north", "Jalpaiguri": "north",
    "Alipurduar": "north", "Cooch Behar": "north", "Uttar Dinajpur": "north",
    "Dakshin Dinajpur": "north",
    "Malda": "central", "Murshidabad": "central", "Birbhum": "central",
    "Nadia": "central", "Purba Bardhaman": "central", "Paschim Bardhaman": "central",
    "Hooghly": "central",
    "North 24 Parganas": "south", "South 24 Parganas": "south",
    "Howrah": "south", "Purba Medinipur": "south",
    "Kolkata": "kolkata",
    "Purulia": "west", "Bankura": "west", "Paschim Medinipur": "west",
    "Jhargram": "west",
}


def _deterministic_rng(seed: int = 42) -> np.random.Generator:
    return np.random.default_rng(seed)


def _stable_id(district: str, index: int) -> str:
    raw = f"{district}_{index}"
    return hashlib.md5(raw.encode()).hexdigest()[:8]


def _get_state_boundary() -> Polygon:
    return Polygon(WB_BOUNDARY_COORDS)


def _generate_seed_points(state_poly: Polygon, rng: np.random.Generator) -> tuple[list[np.ndarray], list[str]]:
    """Place seed points for each AC, clustered around district centres."""
    points = []
    district_names = []
    minx, miny, maxx, maxy = state_poly.bounds

    for dist_name, cx, cy, n_acs in DISTRICTS:
        placed = 0
        attempts = 0
        while placed < n_acs and attempts < n_acs * 200:
            spread = 0.3 if n_acs > 15 else 0.2
            px = rng.normal(cx, spread)
            py = rng.normal(cy, spread)
            if minx <= px <= maxx and miny <= py <= maxy and state_poly.contains(Point(px, py)):
                points.append(np.array([px, py]))
                district_names.append(dist_name)
                placed += 1
            attempts += 1
        while placed < n_acs:
            px = cx + rng.uniform(-0.1, 0.1)
            py = cy + rng.uniform(-0.1, 0.1)
            points.append(np.array([px, py]))
            district_names.append(dist_name)
            placed += 1

    return points, district_names


def _voronoi_polygons(points: list[np.ndarray], boundary: Polygon) -> list[Polygon]:
    """Clip Voronoi cells to the state boundary."""
    pts = np.array(points)
    minx, miny, maxx, maxy = boundary.bounds
    padding = 2.0
    mirror_points = np.vstack([
        pts,
        np.column_stack([2 * minx - padding - pts[:, 0], pts[:, 1]]),
        np.column_stack([2 * maxx + padding - pts[:, 0], pts[:, 1]]),
        np.column_stack([pts[:, 0], 2 * miny - padding - pts[:, 1]]),
        np.column_stack([pts[:, 0], 2 * maxy + padding - pts[:, 1]]),
    ])

    vor = Voronoi(mirror_points)
    n_original = len(pts)
    polys = []

    for i in range(n_original):
        region_idx = vor.point_region[i]
        region = vor.regions[region_idx]
        if -1 in region or len(region) == 0:
            polys.append(Point(pts[i]).buffer(0.05))
            continue
        verts = [vor.vertices[v] for v in region]
        cell = Polygon(verts)
        clipped = cell.intersection(boundary)
        if clipped.is_empty:
            polys.append(Point(pts[i]).buffer(0.05))
        elif isinstance(clipped, MultiPolygon):
            polys.append(max(clipped.geoms, key=lambda g: g.area))
        else:
            polys.append(clipped)

    return polys


def _assign_populations(n_units: int, districts: list[str], rng: np.random.Generator) -> list[int]:
    """Distribute ~91M population across ACs with district-level variation."""
    total_pop = 91_300_000
    base = total_pop / n_units
    urban_districts = {"Kolkata", "North 24 Parganas", "Howrah", "Hooghly"}
    pops = []
    for d in districts:
        factor = rng.uniform(1.1, 1.5) if d in urban_districts else rng.uniform(0.6, 1.1)
        pops.append(int(base * factor))
    scale = total_pop / sum(pops)
    return [int(p * scale) for p in pops]


def _generate_election_votes(
    geo_units: list[GeoUnit],
    election_id: str,
    profiles: dict[str, dict[str, float]],
    rng: np.random.Generator,
) -> list[ElectionRecord]:
    records = []
    for unit in geo_units:
        region = REGION_MAP.get(unit.district, "central")
        base_shares = profiles[region]
        turnout = rng.uniform(0.65, 0.85)
        total_voters = int(unit.population * 0.65)
        total_votes = int(total_voters * turnout)
        noise_shares = {}
        for party, share in base_shares.items():
            noisy = max(0.01, share + rng.normal(0, 0.05))
            noise_shares[party] = noisy
        total_share = sum(noise_shares.values())
        votes_by_party = {}
        remaining = total_votes
        party_list = list(noise_shares.keys())
        for party in party_list[:-1]:
            v = int(total_votes * noise_shares[party] / total_share)
            votes_by_party[party] = v
            remaining -= v
        votes_by_party[party_list[-1]] = max(0, remaining)

        records.append(ElectionRecord(
            election_id=election_id,
            election_type=ElectionType.LOK_SABHA if "ls" in election_id else ElectionType.ASSEMBLY,
            year=int(election_id.split("_")[-1]),
            geo_unit_id=unit.id,
            votes_by_party=votes_by_party,
            total_votes=total_votes,
            turnout_pct=round(turnout * 100, 1),
        ))
    return records


def generate_west_bengal(seed: int = 42) -> dict:
    """Return the full synthetic dataset for West Bengal.

    Returns dict with keys: geo_units, elections, election_records, state_boundary
    """
    rng = _deterministic_rng(seed)
    state_poly = _get_state_boundary()
    points, district_names = _generate_seed_points(state_poly, rng)
    polygons = _voronoi_polygons(points, state_poly)

    geo_units = []
    populations = _assign_populations(len(points), district_names, rng)

    district_counters: dict[str, int] = {}
    for i, (poly, dist, pop) in enumerate(zip(polygons, district_names, populations)):
        district_counters.setdefault(dist, 0)
        district_counters[dist] += 1
        idx = district_counters[dist]
        uid = _stable_id(dist, idx)
        short_dist = dist.replace(" ", "_")[:12]
        name = f"{short_dist}_{idx:03d}"

        sc_reserved = rng.random() < 0.18
        st_reserved = (not sc_reserved) and rng.random() < 0.05

        geo_units.append(GeoUnit(
            id=uid,
            name=name,
            district=dist,
            population=pop,
            area_sq_km=round(poly.area * 111 * 111, 1),
            geometry=mapping(poly),
            sc_reserved=sc_reserved,
            st_reserved=st_reserved,
        ))

    elections = [
        Election(id="wb_ls_2019", name="2019 Lok Sabha", election_type=ElectionType.LOK_SABHA, year=2019),
        Election(id="wb_assembly_2021", name="2021 Assembly", election_type=ElectionType.ASSEMBLY, year=2021),
        Election(id="wb_ls_2024", name="2024 Lok Sabha", election_type=ElectionType.LOK_SABHA, year=2024),
    ]

    election_records = []
    for elec in elections:
        profile = ELECTION_PROFILES[elec.id]
        records = _generate_election_votes(geo_units, elec.id, profile, rng)
        election_records.extend(records)

    return {
        "geo_units": geo_units,
        "elections": elections,
        "election_records": election_records,
        "state_boundary": mapping(state_poly),
    }


def export_geojson(geo_units: list[GeoUnit]) -> dict:
    """Export geo units as a GeoJSON FeatureCollection."""
    features = []
    for unit in geo_units:
        features.append({
            "type": "Feature",
            "properties": {
                "id": unit.id,
                "name": unit.name,
                "district": unit.district,
                "population": unit.population,
                "area_sq_km": unit.area_sq_km,
                "sc_reserved": unit.sc_reserved,
                "st_reserved": unit.st_reserved,
            },
            "geometry": unit.geometry,
        })
    return {"type": "FeatureCollection", "features": features}
