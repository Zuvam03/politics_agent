"""FastAPI routes for the BoundaryLab application."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.data.store import store
from app.data.real_data import export_geojson
from app.models.types import (
    ConstraintConfig,
    MapSolution,
    PartyObjective,
    RecencyWeight,
    ScenarioConfig,
    VoteOverride,
)
from app.services.adjacency import build_adjacency_graph, validate_contiguity
from app.services.aggregator import aggregate_full_map
from app.services.optimizer import run_optimization
from app.services.validator import validate_assignment

router = APIRouter()

_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_adjacency_graph(store.geo_units)
    return _graph


class StateInfoResponse(BaseModel):
    state: str
    total_assembly_constituencies: int
    existing_lok_sabha_seats: int
    districts: list[str]
    elections: list[dict]
    parties: list[str]
    total_population: int


@router.get("/api/state")
def get_state_info() -> StateInfoResponse:
    districts = sorted({u.district for u in store.geo_units.values()})
    parties = set()
    for rec in store.election_records:
        parties.update(rec.votes_by_party.keys())
    total_pop = sum(u.population for u in store.geo_units.values())

    return StateInfoResponse(
        state="West Bengal",
        total_assembly_constituencies=len(store.geo_units),
        existing_lok_sabha_seats=42,
        districts=districts,
        elections=[
            {"id": e.id, "name": e.name, "year": e.year, "type": e.election_type.value}
            for e in store.elections.values()
        ],
        parties=sorted(parties),
        total_population=total_pop,
    )


@router.get("/api/geography")
def get_geography():
    return export_geojson(list(store.geo_units.values()))


@router.get("/api/pcs")
def get_pcs():
    """List existing parliamentary constituencies with their AC members."""
    pc_map: dict[str, list[dict]] = {}
    for unit in store.geo_units.values():
        if unit.current_pc:
            pc_map.setdefault(unit.current_pc, []).append({
                "id": unit.id,
                "name": unit.name,
                "district": unit.district,
            })
    return [
        {"pc_name": pc, "ac_count": len(acs), "acs": acs}
        for pc, acs in sorted(pc_map.items())
    ]


@router.get("/api/boundary")
def get_state_boundary():
    return {
        "type": "Feature",
        "properties": {"state": "West Bengal"},
        "geometry": store.state_boundary,
    }


class CreateScenarioRequest(BaseModel):
    name: str = "Untitled Scenario"
    target_seats: int = 55
    max_population_deviation: float = 0.10
    require_contiguity: bool = True
    preserve_districts: bool = False
    frozen_ac_ids: list[str] = []
    frozen_districts: list[str] = []
    frozen_pc_names: list[str] = []
    election_weights: list[RecencyWeight] = []
    party_objectives: list[PartyObjective] = []
    vote_overrides: dict[str, VoteOverride] = {}


@router.post("/api/scenarios")
def create_scenario(req: CreateScenarioRequest) -> ScenarioConfig:
    if not req.election_weights:
        elections = sorted(store.elections.values(), key=lambda e: e.year, reverse=True)
        default_weights = [0.45, 0.25, 0.20, 0.10]
        req.election_weights = [
            RecencyWeight(election_id=e.id, weight=w)
            for e, w in zip(elections, default_weights)
        ]

    total_weight = sum(w.weight for w in req.election_weights)
    if total_weight > 0:
        for w in req.election_weights:
            w.weight = round(w.weight / total_weight, 4)

    config = ScenarioConfig(
        name=req.name,
        constraints=ConstraintConfig(
            target_seats=req.target_seats,
            max_population_deviation=req.max_population_deviation,
            require_contiguity=req.require_contiguity,
            preserve_districts=req.preserve_districts,
            frozen_ac_ids=req.frozen_ac_ids,
            frozen_districts=req.frozen_districts,
            frozen_pc_names=req.frozen_pc_names,
        ),
        election_weights=req.election_weights,
        party_objectives=req.party_objectives,
        vote_overrides=req.vote_overrides,
    )
    store.scenarios[config.id] = config
    return config


@router.get("/api/scenarios")
def list_scenarios() -> list[ScenarioConfig]:
    return list(store.scenarios.values())


@router.get("/api/scenarios/{scenario_id}")
def get_scenario(scenario_id: str) -> ScenarioConfig:
    if scenario_id not in store.scenarios:
        raise HTTPException(404, "Scenario not found")
    return store.scenarios[scenario_id]


class RunOptimizationRequest(BaseModel):
    population_size: int = 40
    generations: int = 60


@router.post("/api/scenarios/{scenario_id}/optimize")
def optimize_scenario(scenario_id: str, req: RunOptimizationRequest) -> list[dict]:
    if scenario_id not in store.scenarios:
        raise HTTPException(404, "Scenario not found")

    config = store.scenarios[scenario_id]
    graph = _get_graph()

    solutions = run_optimization(
        graph=graph,
        geo_units=store.geo_units,
        records=store.election_records,
        config=config,
        pop_size=req.population_size,
        n_generations=req.generations,
    )

    store.solutions[scenario_id] = solutions

    return [
        {
            "id": s.id,
            "seats_by_party": s.total_seats_by_party,
            "population_std": s.population_std,
            "population_range": s.population_range,
            "avg_compactness": s.avg_compactness,
            "admin_fragmentation": s.admin_fragmentation,
            "fitness": s.fitness_values,
            "is_pareto_optimal": s.is_pareto_optimal,
            "n_constituencies": len(s.constituencies),
        }
        for s in solutions
    ]


@router.get("/api/scenarios/{scenario_id}/solutions")
def list_solutions(scenario_id: str) -> list[dict]:
    solutions = store.solutions.get(scenario_id, [])
    return [
        {
            "id": s.id,
            "seats_by_party": s.total_seats_by_party,
            "population_std": s.population_std,
            "avg_compactness": s.avg_compactness,
            "admin_fragmentation": s.admin_fragmentation,
            "fitness": s.fitness_values,
            "is_pareto_optimal": s.is_pareto_optimal,
        }
        for s in solutions
    ]


@router.get("/api/scenarios/{scenario_id}/solutions/{solution_id}")
def get_solution(scenario_id: str, solution_id: str) -> MapSolution:
    solutions = store.solutions.get(scenario_id, [])
    for s in solutions:
        if s.id == solution_id:
            return s
    raise HTTPException(404, "Solution not found")


@router.get("/api/scenarios/{scenario_id}/solutions/{solution_id}/geojson")
def get_solution_geojson(scenario_id: str, solution_id: str):
    solutions = store.solutions.get(scenario_id, [])
    solution = None
    for s in solutions:
        if s.id == solution_id:
            solution = s
            break
    if solution is None:
        raise HTTPException(404, "Solution not found")

    features = []
    for const in solution.constituencies:
        from shapely.geometry import shape, mapping
        from shapely.ops import unary_union
        geoms = []
        for uid in const.geo_unit_ids:
            unit = store.geo_units.get(uid)
            if unit:
                g = shape(unit.geometry)
                if g.is_valid:
                    geoms.append(g)
        if geoms:
            merged = unary_union(geoms)
            geometry = mapping(merged)
        else:
            geometry = None

        features.append({
            "type": "Feature",
            "properties": {
                "constituency_id": const.constituency_id,
                "population": const.population,
                "winner": const.winner,
                "winning_margin": const.winning_margin,
                "vote_shares": const.vote_shares,
                "districts_spanned": const.districts_spanned,
                "compactness": const.compactness,
            },
            "geometry": geometry,
        })

    return {"type": "FeatureCollection", "features": features}


@router.get("/api/scenarios/{scenario_id}/solutions/{solution_id}/ac-changes")
def get_solution_ac_changes(scenario_id: str, solution_id: str):
    """Per-AC GeoJSON with constituency assignment and changed flag."""
    solutions = store.solutions.get(scenario_id, [])
    solution = None
    for s in solutions:
        if s.id == solution_id:
            solution = s
            break
    if solution is None:
        raise HTTPException(404, "Solution not found")

    ac_to_const: dict[str, int] = {}
    const_winners: dict[int, str] = {}
    for const in solution.constituencies:
        for uid in const.geo_unit_ids:
            ac_to_const[uid] = const.constituency_id
        const_winners[const.constituency_id] = const.winner

    ac_to_new_pc: dict[str, set[str]] = {}
    for const in solution.constituencies:
        members = frozenset(const.geo_unit_ids)
        for uid in const.geo_unit_ids:
            ac_to_new_pc[uid] = members

    ac_to_old_pc: dict[str, set[str]] = {}
    for unit in store.geo_units.values():
        if unit.current_pc:
            ac_to_old_pc.setdefault(unit.current_pc, set()).add(unit.id)

    old_groups: dict[str, frozenset[str]] = {}
    for pc, members in ac_to_old_pc.items():
        fs = frozenset(members)
        for uid in members:
            old_groups[uid] = fs

    features = []
    for uid, unit in store.geo_units.items():
        cid = ac_to_const.get(uid)
        if cid is None:
            continue
        new_group = ac_to_new_pc.get(uid, set())
        old_group = old_groups.get(uid, frozenset())
        changed = new_group != old_group

        features.append({
            "type": "Feature",
            "properties": {
                "id": uid,
                "name": unit.name,
                "district": unit.district,
                "constituency_id": cid,
                "winner": const_winners.get(cid, ""),
                "current_pc": unit.current_pc,
                "changed": changed,
            },
            "geometry": unit.geometry,
        })

    total = len(features)
    changed_count = sum(1 for f in features if f["properties"]["changed"])
    return {
        "type": "FeatureCollection",
        "features": features,
        "summary": {"total_acs": total, "changed_acs": changed_count},
    }


@router.get("/api/scenarios/{scenario_id}/compare")
def compare_solutions(scenario_id: str):
    solutions = store.solutions.get(scenario_id, [])
    if not solutions:
        raise HTTPException(404, "No solutions found")

    return {
        "scenario_id": scenario_id,
        "n_solutions": len(solutions),
        "solutions": [
            {
                "id": s.id,
                "seats_by_party": s.total_seats_by_party,
                "population_std": s.population_std,
                "population_range": s.population_range,
                "avg_compactness": s.avg_compactness,
                "admin_fragmentation": s.admin_fragmentation,
                "fitness": s.fitness_values,
                "is_pareto_optimal": s.is_pareto_optimal,
            }
            for s in solutions
        ],
        "pareto_front": [
            {"id": s.id, "fitness": s.fitness_values}
            for s in solutions
            if s.is_pareto_optimal
        ],
    }


class VoteOverridePreviewRequest(BaseModel):
    ac_id: str
    override: VoteOverride
    election_weights: list[RecencyWeight] = []


@router.post("/api/vote-override/preview")
def preview_vote_override(req: VoteOverridePreviewRequest):
    """Preview the effect of a vote override on an AC's vote breakdown."""
    from app.services.aggregator import compute_weighted_votes, compute_vote_shares

    if req.ac_id not in store.geo_units:
        raise HTTPException(404, f"AC {req.ac_id} not found")

    weights = req.election_weights
    if not weights:
        elections = sorted(store.elections.values(), key=lambda e: e.year, reverse=True)
        default_w = [0.45, 0.25, 0.20, 0.10]
        weights = [
            RecencyWeight(election_id=e.id, weight=w)
            for e, w in zip(elections, default_w)
        ]

    historical = compute_weighted_votes(req.ac_id, store.election_records, weights)
    historical_shares = compute_vote_shares(historical)
    total = sum(historical.values()) if historical else 0

    if req.override.mode == "absolute" and req.override.absolute_shares:
        projected = {p: total * (s / 100.0) for p, s in req.override.absolute_shares.items()}
    elif req.override.mode == "delta" and req.override.delta_shares:
        projected = dict(historical)
        for party, delta_pct in req.override.delta_shares.items():
            shift = total * (delta_pct / 100.0)
            projected[party] = max(0, projected.get(party, 0.0) + shift)
    else:
        projected = dict(historical)

    projected_shares = compute_vote_shares(projected)

    return {
        "ac_id": req.ac_id,
        "ac_name": store.geo_units[req.ac_id].name,
        "historical_shares": historical_shares,
        "projected_shares": projected_shares,
        "delta_applied": req.override.delta_shares if req.override.mode == "delta" else {},
    }
