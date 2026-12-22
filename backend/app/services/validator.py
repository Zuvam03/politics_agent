"""Validate map solutions against configured constraints."""

from __future__ import annotations

import networkx as nx
import numpy as np

from app.models.types import GeoUnit, ConstraintConfig


def validate_assignment(
    assignment: dict[str, int],
    graph: nx.Graph,
    geo_units: dict[str, GeoUnit],
    config: ConstraintConfig,
) -> list[str]:
    """Return a list of constraint violation descriptions. Empty = valid."""
    errors = []

    all_node_ids = set(graph.nodes)
    assigned_ids = set(assignment.keys())
    if assigned_ids != all_node_ids:
        missing = all_node_ids - assigned_ids
        extra = assigned_ids - all_node_ids
        if missing:
            errors.append(f"{len(missing)} geographic units unassigned")
        if extra:
            errors.append(f"{len(extra)} unknown geographic units in assignment")

    constituencies: dict[int, list[str]] = {}
    for uid, cid in assignment.items():
        constituencies.setdefault(cid, []).append(uid)

    if len(constituencies) != config.target_seats:
        errors.append(
            f"Expected {config.target_seats} constituencies, got {len(constituencies)}"
        )

    if config.require_contiguity:
        for cid, members in constituencies.items():
            sub = graph.subgraph(members)
            if not nx.is_connected(sub):
                components = list(nx.connected_components(sub))
                errors.append(
                    f"Constituency {cid} has {len(components)} disconnected components"
                )

    total_pop = sum(geo_units[uid].population for uid in assignment.keys() if uid in geo_units)
    target_pop = total_pop / max(len(constituencies), 1)
    for cid, members in constituencies.items():
        pop = sum(geo_units[uid].population for uid in members if uid in geo_units)
        deviation = abs(pop - target_pop) / target_pop if target_pop > 0 else 0
        if deviation > config.max_population_deviation:
            errors.append(
                f"Constituency {cid}: population {pop:,} deviates "
                f"{deviation:.1%} from target {target_pop:,.0f} "
                f"(max {config.max_population_deviation:.0%})"
            )

    return errors
