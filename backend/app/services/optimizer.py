"""NSGA-II multi-objective optimizer for redistricting.

Objectives (all minimized internally; seat maximization is negated):
  0: -seats_for_target_party (maximize seats → minimize negative)
  1: population_imbalance (std dev / mean of constituency populations)
  2: admin_fragmentation (total district splits across constituencies)
  3: -compactness (maximize average Polsby-Popper → minimize negative)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import networkx as nx
from shapely.geometry import shape

from app.models.types import (
    ConstituencyResult,
    GeoUnit,
    ElectionRecord,
    MapSolution,
    PartyObjective,
    RecencyWeight,
    ScenarioConfig,
)
from app.services.aggregator import aggregate_constituency, compute_vote_shares, determine_winner
from app.services.generator import grow_regions, perturb_boundary


N_OBJECTIVES = 4


@dataclass
class Individual:
    assignment: dict[str, int]
    fitness: np.ndarray = field(default_factory=lambda: np.full(N_OBJECTIVES, np.inf))
    rank: int = 0
    crowding_distance: float = 0.0


def _precompute_unit_votes(
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    config: ScenarioConfig,
) -> dict[str, dict[str, float]]:
    """Pre-compute weighted votes for each geo unit, applying any vote overrides."""
    from app.services.aggregator import compute_weighted_votes, compute_vote_shares
    result = {}
    for uid in geo_units:
        votes = compute_weighted_votes(uid, records, config.election_weights)
        override = config.vote_overrides.get(uid)
        if override:
            if override.mode == "absolute" and override.absolute_shares:
                total = sum(votes.values()) if votes else 100000
                votes = {p: total * (s / 100.0) for p, s in override.absolute_shares.items()}
            elif override.mode == "delta" and override.delta_shares:
                total = sum(votes.values()) if votes else 0
                if total > 0:
                    for party, delta_pct in override.delta_shares.items():
                        shift = total * (delta_pct / 100.0)
                        votes[party] = max(0, votes.get(party, 0.0) + shift)
        result[uid] = votes
    return result


def _build_frozen_assignment(
    geo_units: dict[str, GeoUnit],
    config: ScenarioConfig,
) -> dict[str, int]:
    """Resolve frozen constraints to a {unit_id: constituency_id} map.

    Frozen ACs keep their existing PC grouping. Each frozen PC gets a
    unique constituency ID (starting from 0). ACs can be frozen by:
    - frozen_ac_ids: specific AC IDs
    - frozen_districts: all ACs in those districts
    - frozen_pc_names: all ACs in those PCs
    """
    constraints = config.constraints
    frozen_ac_set: set[str] = set(constraints.frozen_ac_ids)

    for dist in constraints.frozen_districts:
        dist_upper = dist.upper()
        for uid, unit in geo_units.items():
            if unit.district.upper() == dist_upper:
                frozen_ac_set.add(uid)

    for pc_name in constraints.frozen_pc_names:
        pc_upper = pc_name.upper()
        for uid, unit in geo_units.items():
            if unit.current_pc.upper() == pc_upper:
                frozen_ac_set.add(uid)

    if not frozen_ac_set:
        return {}

    # Group frozen ACs by their current PC
    pc_groups: dict[str, list[str]] = {}
    for uid in frozen_ac_set:
        unit = geo_units.get(uid)
        if unit and unit.current_pc:
            pc_groups.setdefault(unit.current_pc, []).append(uid)

    # Assign constituency IDs to frozen PC groups
    frozen: dict[str, int] = {}
    for cid, (pc, uids) in enumerate(sorted(pc_groups.items())):
        for uid in uids:
            frozen[uid] = cid

    return frozen


def run_optimization(
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    config: ScenarioConfig,
    pop_size: int = 60,
    n_generations: int = 100,
    seed: int = 42,
) -> list[MapSolution]:
    """Run NSGA-II and return Pareto-optimal MapSolutions."""
    rng = np.random.default_rng(seed)
    target_party = _get_target_party(config.party_objectives)
    n_seats = config.constraints.target_seats
    max_dev = config.constraints.max_population_deviation

    frozen = _build_frozen_assignment(geo_units, config)
    frozen_ids = set(frozen.keys())

    unit_votes = _precompute_unit_votes(geo_units, records, config) if config.election_weights else {}

    population = _initialize_population(
        graph, geo_units, n_seats, max_dev, pop_size, rng, frozen
    )

    for ind in population:
        ind.fitness = _evaluate(ind.assignment, graph, geo_units, config, target_party, unit_votes)

    for gen in range(n_generations):
        offspring = []
        while len(offspring) < pop_size:
            p1 = _tournament_select(population, rng)
            p2 = _tournament_select(population, rng)
            child_assignment = _crossover(p1, p2, graph, geo_units, n_seats, max_dev, rng, frozen)
            if child_assignment is None:
                child_assignment = dict(p1.assignment)
            if rng.random() < 0.8:
                n_moves = rng.integers(1, max(2, len(geo_units) // 50))
                child_assignment = perturb_boundary(child_assignment, graph, geo_units, n_moves, rng, frozen_ids)
            child = Individual(assignment=child_assignment)
            child.fitness = _evaluate(child.assignment, graph, geo_units, config, target_party, unit_votes)
            offspring.append(child)

        combined = population + offspring
        fronts = _fast_nondominated_sort(combined)
        new_pop: list[Individual] = []
        for front in fronts:
            if len(new_pop) + len(front) <= pop_size:
                _assign_crowding_distance(front)
                new_pop.extend(front)
            else:
                _assign_crowding_distance(front)
                front.sort(key=lambda x: x.crowding_distance, reverse=True)
                new_pop.extend(front[:pop_size - len(new_pop)])
                break
        population = new_pop

    fronts = _fast_nondominated_sort(population)
    pareto_front = fronts[0] if fronts else population[:5]

    return [_to_solution(ind, graph, geo_units, records, config, target_party) for ind in pareto_front]


def _get_target_party(objectives: list[PartyObjective]) -> str:
    if not objectives:
        return "AITC"
    max_obj = max(objectives, key=lambda o: o.weight if o.maximize else 0)
    return max_obj.party


def _initialize_population(
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    n_seats: int,
    max_dev: float,
    pop_size: int,
    rng: np.random.Generator,
    frozen: dict[str, int] | None = None,
) -> list[Individual]:
    frozen_ids = set(frozen.keys()) if frozen else set()
    population = []
    attempts = 0
    while len(population) < pop_size and attempts < pop_size * 10:
        assignment = grow_regions(graph, geo_units, n_seats, max_dev, rng, frozen)
        if assignment is not None:
            population.append(Individual(assignment=assignment))
        attempts += 1
    if not population:
        raise RuntimeError("Could not generate any feasible initial solutions")
    while len(population) < pop_size:
        base = population[rng.integers(len(population))]
        mutated = perturb_boundary(dict(base.assignment), graph, geo_units, 5, rng, frozen_ids)
        population.append(Individual(assignment=mutated))
    return population


def _evaluate(
    assignment: dict[str, int],
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    config: ScenarioConfig,
    target_party: str,
    unit_votes: dict[str, dict[str, float]],
) -> np.ndarray:
    constituencies: dict[int, list[str]] = {}
    for uid, cid in assignment.items():
        constituencies.setdefault(cid, []).append(uid)

    pops = []
    districts_split = 0
    compactness_scores = []
    seats_won = 0

    for cid, unit_ids in constituencies.items():
        pop = sum(geo_units[uid].population for uid in unit_ids)
        pops.append(pop)
        districts = {geo_units[uid].district for uid in unit_ids}
        districts_split += len(districts) - 1

        member_set = set(unit_ids)
        internal_edges = sum(
            1 for u in unit_ids for v in graph.neighbors(u)
            if v in member_set and u < v
        )
        boundary_edges = sum(
            1 for u in unit_ids for v in graph.neighbors(u)
            if v not in member_set
        )
        total_edges = internal_edges + boundary_edges
        compactness = internal_edges / total_edges if total_edges > 0 else 0
        compactness_scores.append(compactness)

        if unit_votes:
            constituency_votes: dict[str, float] = {}
            for uid in unit_ids:
                for party, v in unit_votes.get(uid, {}).items():
                    constituency_votes[party] = constituency_votes.get(party, 0.0) + v
            winner, _ = determine_winner(constituency_votes)
            if winner == target_party:
                seats_won += 1

    mean_pop = np.mean(pops) if pops else 1
    pop_imbalance = float(np.std(pops) / mean_pop) if mean_pop > 0 else 1.0
    avg_compactness = float(np.mean(compactness_scores)) if compactness_scores else 0.0

    return np.array([
        -seats_won,
        pop_imbalance,
        districts_split,
        -avg_compactness,
    ])


def _fast_nondominated_sort(population: list[Individual]) -> list[list[Individual]]:
    n = len(population)
    domination_count = [0] * n
    dominated_set: list[list[int]] = [[] for _ in range(n)]
    fronts: list[list[Individual]] = []

    for i in range(n):
        for j in range(i + 1, n):
            if _dominates(population[i].fitness, population[j].fitness):
                dominated_set[i].append(j)
                domination_count[j] += 1
            elif _dominates(population[j].fitness, population[i].fitness):
                dominated_set[j].append(i)
                domination_count[i] += 1

    front_indices = [i for i in range(n) if domination_count[i] == 0]
    rank = 0
    while front_indices:
        front = [population[i] for i in front_indices]
        for ind in front:
            ind.rank = rank
        fronts.append(front)
        next_front = []
        for i in front_indices:
            for j in dominated_set[i]:
                domination_count[j] -= 1
                if domination_count[j] == 0:
                    next_front.append(j)
        front_indices = next_front
        rank += 1

    return fronts


def _dominates(a: np.ndarray, b: np.ndarray) -> bool:
    return bool(np.all(a <= b) and np.any(a < b))


def _assign_crowding_distance(front: list[Individual]):
    n = len(front)
    if n <= 2:
        for ind in front:
            ind.crowding_distance = float("inf")
        return

    for ind in front:
        ind.crowding_distance = 0.0

    for m in range(N_OBJECTIVES):
        front.sort(key=lambda x: x.fitness[m])
        front[0].crowding_distance = float("inf")
        front[-1].crowding_distance = float("inf")
        f_range = front[-1].fitness[m] - front[0].fitness[m]
        if f_range == 0:
            continue
        for i in range(1, n - 1):
            front[i].crowding_distance += (front[i + 1].fitness[m] - front[i - 1].fitness[m]) / f_range


def _tournament_select(population: list[Individual], rng: np.random.Generator) -> Individual:
    i, j = rng.integers(len(population), size=2)
    a, b = population[i], population[j]
    if a.rank < b.rank:
        return a
    if b.rank < a.rank:
        return b
    return a if a.crowding_distance > b.crowding_distance else b


def _crossover(
    p1: Individual,
    p2: Individual,
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    n_seats: int,
    max_dev: float,
    rng: np.random.Generator,
    frozen: dict[str, int] | None = None,
) -> dict[str, int] | None:
    """Seed-based crossover: take constituency centres from both parents, re-grow."""
    if frozen is None:
        frozen = {}
    frozen_set = set(frozen.keys())
    n_frozen_cids = len(set(frozen.values())) if frozen else 0
    n_free_seats = n_seats - n_frozen_cids

    if n_free_seats <= 0:
        return dict(p1.assignment)

    centres1 = _get_constituency_centres(p1.assignment, graph)
    centres2 = _get_constituency_centres(p2.assignment, graph)
    # Exclude frozen nodes from centre candidates
    all_centres = list(set(c for c in centres1 + centres2 if c not in frozen_set))
    if len(all_centres) < n_free_seats:
        return None
    selected = list(rng.choice(all_centres, size=n_free_seats, replace=False))
    return _grow_from_seeds(selected, graph, geo_units, n_seats, max_dev, rng, frozen)


def _get_constituency_centres(assignment: dict[str, int], graph: nx.Graph) -> list[str]:
    """Find the most interior node of each constituency (highest degree within its group)."""
    constituencies: dict[int, list[str]] = {}
    for uid, cid in assignment.items():
        constituencies.setdefault(cid, []).append(uid)

    centres = []
    for members in constituencies.values():
        member_set = set(members)
        best_node = members[0]
        best_internal_degree = 0
        for node in members:
            internal_deg = sum(1 for nb in graph.neighbors(node) if nb in member_set)
            if internal_deg > best_internal_degree:
                best_internal_degree = internal_deg
                best_node = node
        centres.append(best_node)
    return centres


def _grow_from_seeds(
    seeds: list[str],
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    n_seats: int,
    max_dev: float,
    rng: np.random.Generator,
    frozen: dict[str, int] | None = None,
) -> dict[str, int] | None:
    if frozen is None:
        frozen = {}

    total_pop = sum(geo_units[n].population for n in graph.nodes)
    target_pop = total_pop / n_seats

    assignment: dict[str, int] = {}
    constituency_pop: dict[int, int] = {}
    frontiers: dict[int, set[str]] = {}

    # Pre-assign frozen ACs
    for uid, cid in frozen.items():
        assignment[uid] = cid
        constituency_pop[cid] = constituency_pop.get(cid, 0) + geo_units[uid].population

    for cid in set(frozen.values()):
        frontiers[cid] = set()
        for uid in [u for u, c in frozen.items() if c == cid]:
            for nb in graph.neighbors(uid):
                if nb not in assignment:
                    frontiers[cid].add(nb)

    # Assign free seeds with IDs after frozen ones
    next_cid = max(set(frozen.values()), default=-1) + 1
    for seed in seeds:
        if seed in assignment:
            continue
        cid = next_cid
        next_cid += 1
        assignment[seed] = cid
        constituency_pop[cid] = geo_units[seed].population
        frontiers[cid] = set()
        for nb in graph.neighbors(seed):
            if nb not in assignment:
                frontiers[cid].add(nb)

    all_cids = list(frontiers.keys())
    unassigned = set(graph.nodes) - set(assignment.keys())
    for _ in range(len(graph.nodes) * 3):
        if not unassigned:
            break
        active = [c for c in all_cids if frontiers.get(c, set()) & unassigned]
        if not active:
            break
        smallest = min(active, key=lambda c: constituency_pop.get(c, 0))
        candidates = list(frontiers[smallest] & unassigned)
        if not candidates:
            continue
        chosen = candidates[rng.integers(len(candidates))]
        assignment[chosen] = smallest
        constituency_pop[smallest] = constituency_pop.get(smallest, 0) + geo_units[chosen].population
        unassigned.discard(chosen)
        frontiers[smallest].discard(chosen)
        for nb in graph.neighbors(chosen):
            if nb not in assignment:
                frontiers[smallest].add(nb)

    if unassigned:
        for uid in list(unassigned):
            for nb in graph.neighbors(uid):
                if nb in assignment:
                    assignment[uid] = assignment[nb]
                    unassigned.discard(uid)
                    break
    return assignment if not unassigned else None


def _to_solution(
    ind: Individual,
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    config: ScenarioConfig,
    target_party: str,
) -> MapSolution:
    constituencies_map: dict[int, list[str]] = {}
    for uid, cid in ind.assignment.items():
        constituencies_map.setdefault(cid, []).append(uid)

    constituency_results = []
    seats_by_party: dict[str, int] = {}

    for cid, unit_ids in sorted(constituencies_map.items()):
        pop = sum(geo_units[uid].population for uid in unit_ids)
        area = sum(geo_units[uid].area_sq_km for uid in unit_ids)
        districts = list({geo_units[uid].district for uid in unit_ids})

        votes = aggregate_constituency(unit_ids, records, config.election_weights) if config.election_weights else {}
        shares = compute_vote_shares(votes)
        winner, margin = determine_winner(votes)
        seats_by_party[winner] = seats_by_party.get(winner, 0) + 1

        geoms = []
        for uid in unit_ids:
            g = shape(geo_units[uid].geometry)
            if g.is_valid:
                geoms.append(g)
        compactness = 0.0
        if geoms:
            from shapely.ops import unary_union
            merged = unary_union(geoms)
            if merged.length > 0:
                compactness = round(4 * 3.14159 * merged.area / (merged.length ** 2), 4)

        constituency_results.append(ConstituencyResult(
            constituency_id=cid,
            geo_unit_ids=unit_ids,
            population=pop,
            area_sq_km=round(area, 1),
            districts_spanned=districts,
            votes_by_party={k: round(v, 1) for k, v in votes.items()},
            vote_shares=shares,
            winner=winner,
            winning_margin=margin,
            compactness=compactness,
        ))

    pops = [c.population for c in constituency_results]
    pop_std = float(np.std(pops)) if pops else 0.0
    avg_compact = float(np.mean([c.compactness for c in constituency_results])) if constituency_results else 0.0
    admin_frag = sum(len(c.districts_spanned) - 1 for c in constituency_results)

    return MapSolution(
        scenario_id=config.id,
        assignment=ind.assignment,
        constituencies=constituency_results,
        total_seats_by_party=seats_by_party,
        population_std=round(pop_std, 0),
        population_range=(min(pops) if pops else 0, max(pops) if pops else 0),
        avg_compactness=round(avg_compact, 4),
        admin_fragmentation=admin_frag,
        fitness_values={
            "target_party_seats": -float(ind.fitness[0]),
            "population_imbalance": float(ind.fitness[1]),
            "admin_fragmentation": float(ind.fitness[2]),
            "avg_compactness": -float(ind.fitness[3]),
        },
        is_pareto_optimal=ind.rank == 0,
    )
