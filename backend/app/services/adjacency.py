"""Build the geographic adjacency graph from Assembly constituency geometries."""

from __future__ import annotations

import networkx as nx
from shapely.geometry import shape
from shapely import STRtree

from app.models.types import GeoUnit


def build_adjacency_graph(geo_units: dict[str, GeoUnit], buffer_dist: float = 0.002) -> nx.Graph:
    """Construct an undirected graph where edges connect geographically adjacent ACs.

    Uses an R-tree spatial index for fast neighbor detection.
    """
    G = nx.Graph()
    units = list(geo_units.values())

    for unit in units:
        G.add_node(unit.id, district=unit.district, population=unit.population)

    geometries = []
    ids = []
    for unit in units:
        geom = shape(unit.geometry)
        if not geom.is_valid:
            geom = geom.buffer(0)
        geometries.append(geom)
        ids.append(unit.id)

    buffered = [g.buffer(buffer_dist) for g in geometries]
    tree = STRtree(buffered)

    for i in range(len(units)):
        candidates = tree.query(buffered[i])
        for j in candidates:
            if j <= i:
                continue
            if geometries[i].distance(geometries[j]) < buffer_dist * 3:
                G.add_edge(ids[i], ids[j])

    return G


def validate_contiguity(graph: nx.Graph, assignment: dict[str, int]) -> list[int]:
    """Return constituency IDs whose assigned nodes do NOT form a connected subgraph."""
    invalid = []
    constituencies: dict[int, list[str]] = {}
    for uid, cid in assignment.items():
        constituencies.setdefault(cid, []).append(uid)

    for cid, members in constituencies.items():
        subgraph = graph.subgraph(members)
        if not nx.is_connected(subgraph):
            invalid.append(cid)

    return invalid


def get_boundary_nodes(graph: nx.Graph, assignment: dict[str, int]) -> list[str]:
    """Return node IDs that are on the boundary between two constituencies."""
    boundary = []
    for node in graph.nodes:
        node_cid = assignment.get(node)
        for neighbor in graph.neighbors(node):
            if assignment.get(neighbor) != node_cid:
                boundary.append(node)
                break
    return boundary
