"""Generate feasible constituency maps using region-growing algorithms."""

from __future__ import annotations

import numpy as np
import networkx as nx

from app.models.types import GeoUnit


def grow_regions(
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    n_constituencies: int,
    max_deviation: float = 0.10,
    rng: np.random.Generator | None = None,
    frozen: dict[str, int] | None = None,
) -> dict[str, int] | None:
    """Grow n_constituencies contiguous regions from random seeds.

    frozen: pre-assigned {unit_id: constituency_id} for frozen ACs.
    These are placed first and never moved during growth.
    """
    if rng is None:
        rng = np.random.default_rng()
    if frozen is None:
        frozen = {}

    nodes = list(graph.nodes)
    if len(nodes) < n_constituencies:
        return None

    total_pop = sum(geo_units[n].population for n in nodes)
    target_pop = total_pop / n_constituencies

    assignment: dict[str, int] = {}
    constituency_pop: dict[int, int] = {}
    frontiers: dict[int, set[str]] = {}
    frozen_set = set(frozen.keys())

    # Pre-assign frozen ACs
    for uid, cid in frozen.items():
        assignment[uid] = cid
        constituency_pop[cid] = constituency_pop.get(cid, 0) + geo_units[uid].population

    # Initialize frontiers for frozen constituencies
    for cid in set(frozen.values()):
        frontiers[cid] = set()
        for uid in [u for u, c in frozen.items() if c == cid]:
            for nb in graph.neighbors(uid):
                if nb not in assignment:
                    frontiers[cid].add(nb)

    # Count how many frozen constituencies exist
    frozen_cids = set(frozen.values())
    n_free_seats = n_constituencies - len(frozen_cids)
    free_nodes = [n for n in nodes if n not in frozen_set]

    if n_free_seats > 0 and free_nodes:
        # Select seeds for non-frozen constituencies, avoiding frozen nodes
        free_subgraph = graph.subgraph(free_nodes)
        seeds = _select_spread_seeds(free_subgraph, free_nodes, n_free_seats, rng)
        if seeds is None:
            return None

        next_cid = max(frozen_cids, default=-1) + 1
        for seed in seeds:
            cid = next_cid
            next_cid += 1
            assignment[seed] = cid
            constituency_pop[cid] = geo_units[seed].population
            frontiers[cid] = set()
            for nb in graph.neighbors(seed):
                if nb not in assignment:
                    frontiers[cid].add(nb)
    elif n_free_seats == 0:
        pass
    else:
        return None

    all_cids = list(frontiers.keys())
    unassigned = set(nodes) - set(assignment.keys())

    for _ in range(len(nodes) * 3):
        if not unassigned:
            break
        active_cids = [cid for cid in all_cids if frontiers.get(cid, set()) & unassigned]
        if not active_cids:
            break
        smallest_cid = min(active_cids, key=lambda c: constituency_pop.get(c, 0))
        candidates = list(frontiers[smallest_cid] & unassigned)
        if not candidates:
            continue

        chosen = min(candidates, key=lambda n: geo_units[n].population) \
            if constituency_pop.get(smallest_cid, 0) < target_pop \
            else candidates[rng.integers(len(candidates))]

        assignment[chosen] = smallest_cid
        constituency_pop[smallest_cid] = constituency_pop.get(smallest_cid, 0) + geo_units[chosen].population
        unassigned.discard(chosen)
        frontiers[smallest_cid].discard(chosen)
        for nb in graph.neighbors(chosen):
            if nb not in assignment:
                frontiers[smallest_cid].add(nb)

    if unassigned:
        for uid in list(unassigned):
            for nb in graph.neighbors(uid):
                if nb in assignment:
                    assignment[uid] = assignment[nb]
                    constituency_pop[assignment[uid]] = constituency_pop.get(assignment[uid], 0) + geo_units[uid].population
                    unassigned.discard(uid)
                    break
    if unassigned:
        return None

    return assignment


def _select_spread_seeds(
    graph: nx.Graph,
    nodes: list[str],
    k: int,
    rng: np.random.Generator,
) -> list[str] | None:
    """Select k spread-out seeds using BFS distance caching."""
    first = nodes[rng.integers(len(nodes))]
    seeds = [first]
    min_dist_to_seed = dict(nx.single_source_shortest_path_length(graph, first))

    for _ in range(k - 1):
        best_node = None
        best_dist = -1
        sample_size = min(50, len(nodes))
        candidates = rng.choice(nodes, size=sample_size, replace=False)
        for node in candidates:
            if node in seeds:
                continue
            d = min_dist_to_seed.get(node, 0)
            if d > best_dist:
                best_dist = d
                best_node = node
        if best_node is None:
            remaining = [n for n in nodes if n not in seeds]
            if not remaining:
                return None
            best_node = remaining[rng.integers(len(remaining))]
        seeds.append(best_node)
        new_dists = nx.single_source_shortest_path_length(graph, best_node)
        for node, d in new_dists.items():
            if node not in min_dist_to_seed or d < min_dist_to_seed[node]:
                min_dist_to_seed[node] = d

    return seeds


def perturb_boundary(
    assignment: dict[str, int],
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    n_moves: int = 1,
    rng: np.random.Generator | None = None,
    frozen_ids: set[str] | None = None,
) -> dict[str, int]:
    """Mutate a map by moving boundary nodes between constituencies.

    frozen_ids: set of unit IDs that cannot be moved.
    """
    if rng is None:
        rng = np.random.default_rng()
    if frozen_ids is None:
        frozen_ids = set()

    new_assignment = dict(assignment)
    constituency_members: dict[int, set[str]] = {}
    for uid, cid in new_assignment.items():
        constituency_members.setdefault(cid, set()).add(uid)

    boundary = [n for n in _get_boundary_nodes(graph, new_assignment) if n not in frozen_ids]
    moves_done = 0

    for _ in range(n_moves * 5):
        if not boundary or moves_done >= n_moves:
            break
        node = boundary[rng.integers(len(boundary))]
        current_cid = new_assignment[node]
        neighbor_cids = {
            new_assignment[nb] for nb in graph.neighbors(node)
            if new_assignment[nb] != current_cid
        }
        if not neighbor_cids:
            continue

        target_cid = list(neighbor_cids)[rng.integers(len(neighbor_cids))]

        constituency_members[current_cid].discard(node)
        remaining = constituency_members[current_cid]
        if remaining:
            sub = graph.subgraph(remaining)
            if not nx.is_connected(sub):
                constituency_members[current_cid].add(node)
                continue

        new_assignment[node] = target_cid
        constituency_members[target_cid].add(node)
        moves_done += 1

    return new_assignment


def _get_boundary_nodes(graph: nx.Graph, assignment: dict[str, int]) -> list[str]:
    boundary = []
    for node in graph.nodes:
        cid = assignment[node]
        for nb in graph.neighbors(node):
            if assignment[nb] != cid:
                boundary.append(node)
                break
    return boundary
