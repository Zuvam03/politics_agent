"""Intel API routes: fragility, trends, swing analysis, patterns, demographics, alliance."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.data.store import store
from app.services.intel import (
    compute_ac_profile,
    compute_all_fragility,
    compute_swing_analysis,
    detect_patterns,
    detect_cross_election_patterns,
    compute_party_intelligence,
)
from app.services.alliance import (
    PRESET_ALLIANCES,
    simulate_alliance,
    find_opportunities,
    candidate_recommendation,
)

router = APIRouter()


@router.get("/api/intel/ac/{ac_id}")
def get_ac_profile(ac_id: str):
    """Full AC intelligence profile with fragility, trends, demographics."""
    if ac_id not in store.geo_units:
        raise HTTPException(404, f"AC {ac_id} not found")
    return compute_ac_profile(ac_id, store.geo_units, store.election_records, store.elections)


@router.get("/api/intel/fragility")
def get_fragility(
    min_score: int = Query(0, ge=0, le=100),
    district: str | None = Query(None),
    party: str | None = Query(None),
):
    """All ACs with fragility scores, sorted highest-first."""
    results = compute_all_fragility(store.geo_units, store.election_records, store.elections)
    if min_score > 0:
        results = [r for r in results if r["fragility_score"] >= min_score]
    if district:
        results = [r for r in results if r["district"] == district]
    if party:
        results = [r for r in results if r["winner"] == party]
    return {"count": len(results), "acs": results}


@router.get("/api/intel/swing")
def get_swing_analysis(party: str | None = Query(None)):
    """Swing analysis between the two most recent elections."""
    results = compute_swing_analysis(store.geo_units, store.election_records, store.elections, party)
    return {"count": len(results), "acs": results}


@router.get("/api/intel/patterns")
def get_patterns():
    """Auto-detected political patterns and insights."""
    basic = detect_patterns(store.geo_units, store.election_records, store.elections)
    cross = detect_cross_election_patterns(store.geo_units, store.election_records, store.elections)
    combined = basic + cross
    combined.sort(key=lambda x: x.get("ac_count", 0), reverse=True)
    return {"count": len(combined), "patterns": combined}


@router.get("/api/intel/demographics")
def get_demographics_summary(
    metric: str = Query("muslim_pct"),
    min_value: float | None = Query(None),
    max_value: float | None = Query(None),
):
    """Filter ACs by demographic metric. Returns AC list with that metric and latest winner."""
    sorted_elecs = sorted(store.elections.values(), key=lambda e: e.year, reverse=True)
    latest_id = sorted_elecs[0].id if sorted_elecs else None

    results = []
    for ac_id, unit in store.geo_units.items():
        value = unit.demographics.get(metric)
        if value is None:
            continue
        if min_value is not None and value < min_value:
            continue
        if max_value is not None and value > max_value:
            continue

        winner = "N/A"
        if latest_id:
            rec = next((r for r in store.election_records
                       if r.geo_unit_id == ac_id and r.election_id == latest_id), None)
            if rec:
                sorted_p = sorted(rec.votes_by_party.items(), key=lambda x: -x[1])
                winner = sorted_p[0][0] if sorted_p else "N/A"

        results.append({
            "ac_id": ac_id,
            "name": unit.name,
            "district": unit.district,
            "metric_value": round(value, 2),
            "winner": winner,
        })

    results.sort(key=lambda x: x["metric_value"], reverse=True)
    return {"metric": metric, "count": len(results), "acs": results}


@router.get("/api/intel/correlation")
def get_demographic_correlation(
    metric: str = Query("muslim_pct"),
    party: str = Query("AITC"),
):
    """Correlation between a demographic metric and a party's vote share."""
    sorted_elecs = sorted(store.elections.values(), key=lambda e: e.year, reverse=True)
    latest_id = sorted_elecs[0].id if sorted_elecs else None
    if not latest_id:
        return {"metric": metric, "party": party, "points": [], "correlation": 0}

    points = []
    for ac_id, unit in store.geo_units.items():
        value = unit.demographics.get(metric)
        if value is None:
            continue
        rec = next((r for r in store.election_records
                   if r.geo_unit_id == ac_id and r.election_id == latest_id), None)
        if not rec:
            continue
        total = rec.total_votes or sum(rec.votes_by_party.values())
        if total == 0:
            continue
        party_share = rec.votes_by_party.get(party, 0) / total
        points.append({
            "ac_id": ac_id,
            "name": unit.name,
            "demographic_value": round(value, 2),
            "party_share": round(party_share * 100, 2),
        })

    # Pearson correlation
    correlation = 0.0
    if len(points) >= 3:
        xs = [p["demographic_value"] for p in points]
        ys = [p["party_share"] for p in points]
        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        den_x = sum((x - mean_x) ** 2 for x in xs) ** 0.5
        den_y = sum((y - mean_y) ** 2 for y in ys) ** 0.5
        if den_x > 0 and den_y > 0:
            correlation = round(num / (den_x * den_y), 4)

    return {
        "metric": metric,
        "party": party,
        "correlation": correlation,
        "point_count": len(points),
        "points": points,
    }


@router.get("/api/intel/party/{party}")
def get_party_intelligence(party: str):
    """Full party intelligence: SWOT, demographics, regions, voter recovery."""
    return compute_party_intelligence(
        party, store.geo_units, store.election_records, store.elections
    )


# --- Alliance endpoints ---

class AllianceSimRequest(BaseModel):
    parties: list[str]
    transfer_rate: float = Field(0.80, ge=0.0, le=1.0)


@router.get("/api/intel/alliance/presets")
def get_alliance_presets():
    """Return preset alliance templates."""
    return {"presets": PRESET_ALLIANCES}


@router.post("/api/intel/alliance/simulate")
def simulate_alliance_endpoint(req: AllianceSimRequest):
    """Simulate alliance seat projections."""
    if not req.parties:
        raise HTTPException(400, "At least one party required")
    return simulate_alliance(
        req.parties, req.transfer_rate,
        store.election_records, store.elections, store.geo_units,
    )


@router.post("/api/intel/alliance/opportunities")
def get_alliance_opportunities(req: AllianceSimRequest):
    """Find ACs where the alliance flips the seat."""
    return {
        "opportunities": find_opportunities(
            req.parties, req.transfer_rate,
            store.election_records, store.elections, store.geo_units,
        )
    }


@router.post("/api/intel/alliance/recommend")
def get_candidate_recommendations(req: AllianceSimRequest):
    """Recommend which alliance party should field the candidate per AC."""
    recs = candidate_recommendation(
        req.parties, store.election_records, store.elections, store.geo_units,
    )
    return {"recommendations": recs}
