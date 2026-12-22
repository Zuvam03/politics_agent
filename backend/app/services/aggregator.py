"""Aggregate historical election results with recency weighting."""

from __future__ import annotations

from app.models.types import ElectionRecord, GeoUnit, RecencyWeight


def compute_weighted_votes(
    geo_unit_id: str,
    records: list[ElectionRecord],
    weights: list[RecencyWeight],
) -> dict[str, float]:
    """Compute V(i,p) = Σ_t weight(t) * votes(i,p,t) for one geographic unit."""
    weight_map = {w.election_id: w.weight for w in weights}
    unit_records = [r for r in records if r.geo_unit_id == geo_unit_id]

    party_votes: dict[str, float] = {}
    for rec in unit_records:
        w = weight_map.get(rec.election_id, 0.0)
        if w == 0.0:
            continue
        for party, votes in rec.votes_by_party.items():
            party_votes[party] = party_votes.get(party, 0.0) + w * votes

    return party_votes


def aggregate_constituency(
    geo_unit_ids: list[str],
    all_records: list[ElectionRecord],
    weights: list[RecencyWeight],
) -> dict[str, float]:
    """Compute V(j,p) = Σ_i V(i,p) for a constituency."""
    constituency_votes: dict[str, float] = {}
    for uid in geo_unit_ids:
        unit_votes = compute_weighted_votes(uid, all_records, weights)
        for party, votes in unit_votes.items():
            constituency_votes[party] = constituency_votes.get(party, 0.0) + votes
    return constituency_votes


def compute_vote_shares(votes: dict[str, float]) -> dict[str, float]:
    total = sum(votes.values())
    if total == 0:
        return {p: 0.0 for p in votes}
    return {p: round(v / total, 4) for p, v in votes.items()}


def determine_winner(votes: dict[str, float]) -> tuple[str, float]:
    """Return (winner_party, winning_margin_pct)."""
    if not votes:
        return ("None", 0.0)
    sorted_parties = sorted(votes.items(), key=lambda x: x[1], reverse=True)
    winner = sorted_parties[0]
    runner_up = sorted_parties[1] if len(sorted_parties) > 1 else ("None", 0.0)
    total = sum(votes.values())
    if total == 0:
        return (winner[0], 0.0)
    margin = (winner[1] - runner_up[1]) / total
    return (winner[0], round(margin, 4))


def aggregate_full_map(
    assignment: dict[str, int],
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    weights: list[RecencyWeight],
) -> dict[int, dict]:
    """Aggregate election results for every constituency in a map solution.

    Returns {constituency_id: {votes, shares, winner, margin, population, districts, units}}.
    """
    constituencies: dict[int, list[str]] = {}
    for uid, cid in assignment.items():
        constituencies.setdefault(cid, []).append(uid)

    results = {}
    for cid, unit_ids in constituencies.items():
        votes = aggregate_constituency(unit_ids, records, weights)
        shares = compute_vote_shares(votes)
        winner, margin = determine_winner(votes)
        population = sum(geo_units[uid].population for uid in unit_ids)
        districts = list({geo_units[uid].district for uid in unit_ids})

        results[cid] = {
            "votes": votes,
            "shares": shares,
            "winner": winner,
            "margin": margin,
            "population": population,
            "districts": districts,
            "unit_ids": unit_ids,
        }

    return results
