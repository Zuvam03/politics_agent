"""Alliance simulation engine: combine party votes, project seat outcomes, find opportunities."""

from __future__ import annotations

from app.models.types import ElectionRecord, GeoUnit, Election


PRESET_ALLIANCES = {
    "INDIA Bloc": {
        "parties": ["INC", "CPIM", "AIFB", "RSP", "CPI"],
        "description": "Indian National Developmental Inclusive Alliance",
    },
    "NDA": {
        "parties": ["BJP"],
        "description": "National Democratic Alliance",
    },
    "Left Front": {
        "parties": ["CPIM", "AIFB", "RSP", "CPI"],
        "description": "Left Front coalition",
    },
}


def _latest_election_records(
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict[str, ElectionRecord]:
    """Return the latest election record per AC."""
    latest: dict[str, tuple[int, ElectionRecord]] = {}
    for r in records:
        e = elections.get(r.election_id)
        if not e:
            continue
        cur = latest.get(r.geo_unit_id)
        if cur is None or e.year > cur[0]:
            latest[r.geo_unit_id] = (e.year, r)
    return {ac_id: pair[1] for ac_id, pair in latest.items()}


def _vote_shares(rec: ElectionRecord) -> dict[str, float]:
    total = rec.total_votes or sum(rec.votes_by_party.values())
    if total == 0:
        return {}
    return {p: round(v / total * 100, 2) for p, v in rec.votes_by_party.items()}


def _winner(shares: dict[str, float]) -> tuple[str, float]:
    if not shares:
        return ("None", 0.0)
    sorted_p = sorted(shares.items(), key=lambda x: x[1], reverse=True)
    winner_share = sorted_p[0][1]
    runner_up_share = sorted_p[1][1] if len(sorted_p) > 1 else 0.0
    return (sorted_p[0][0], round(winner_share - runner_up_share, 2))


def simulate_alliance(
    alliance_parties: list[str],
    transfer_rate: float,
    records: list[ElectionRecord],
    elections: dict[str, Election],
    geo_units: dict[str, GeoUnit],
) -> dict:
    """Simulate an alliance across all ACs.

    For each AC, the alliance's combined vote = strongest party's full vote
    + other allied parties' votes * transfer_rate.
    """
    latest_recs = _latest_election_records(records, elections)

    results = []
    seats_without = {}
    seats_with_alliance = {}

    for ac_id, rec in latest_recs.items():
        unit = geo_units.get(ac_id)
        if not unit:
            continue

        shares = _vote_shares(rec)
        original_winner, original_margin = _winner(shares)

        # Find alliance parties present in this AC
        allied_shares = {p: shares.get(p, 0.0) for p in alliance_parties}
        non_allied_shares = {p: s for p, s in shares.items() if p not in alliance_parties}

        # Alliance vote: strongest allied party gets full share, others transfer
        if any(s > 0 for s in allied_shares.values()):
            strongest_ally = max(allied_shares, key=lambda p: allied_shares[p])
            strongest_share = allied_shares[strongest_ally]
            transferred = sum(
                s * transfer_rate for p, s in allied_shares.items() if p != strongest_ally
            )
            alliance_combined = round(strongest_share + transferred, 2)
        else:
            strongest_ally = ""
            alliance_combined = 0.0

        # Build projected shares: alliance candidate + non-allied parties
        projected = dict(non_allied_shares)
        if strongest_ally:
            projected[f"Alliance ({strongest_ally})"] = alliance_combined

        proj_winner, proj_margin = _winner(projected)

        # Did the alliance flip this seat?
        flipped = (original_winner not in alliance_parties) and proj_winner.startswith("Alliance")
        lost = (original_winner in alliance_parties) and not proj_winner.startswith("Alliance")

        # Track original seats
        seats_without[original_winner] = seats_without.get(original_winner, 0) + 1

        # Track projected seats
        if proj_winner.startswith("Alliance"):
            alliance_winner_key = "Alliance"
        else:
            alliance_winner_key = proj_winner
        seats_with_alliance[alliance_winner_key] = seats_with_alliance.get(alliance_winner_key, 0) + 1

        results.append({
            "ac_id": ac_id,
            "name": unit.name,
            "district": unit.district,
            "original_winner": original_winner,
            "original_margin": original_margin,
            "alliance_candidate": strongest_ally,
            "alliance_combined_share": alliance_combined,
            "projected_winner": proj_winner,
            "projected_margin": proj_margin,
            "flipped": flipped,
            "lost": lost,
        })

    results.sort(key=lambda r: (-int(r["flipped"]), -r["alliance_combined_share"]))

    # Count alliance seats
    alliance_party_set = set(alliance_parties)
    original_alliance_seats = sum(
        1 for r in results if r["original_winner"] in alliance_party_set
    )
    projected_alliance_seats = seats_with_alliance.get("Alliance", 0)

    return {
        "alliance_parties": alliance_parties,
        "transfer_rate": transfer_rate,
        "total_acs": len(results),
        "summary": {
            "original_alliance_seats": original_alliance_seats,
            "projected_alliance_seats": projected_alliance_seats,
            "seat_gain": projected_alliance_seats - original_alliance_seats,
            "flipped_seats": sum(1 for r in results if r["flipped"]),
            "lost_seats": sum(1 for r in results if r["lost"]),
        },
        "seats_without_alliance": seats_without,
        "seats_with_alliance": seats_with_alliance,
        "acs": results,
    }


def find_opportunities(
    alliance_parties: list[str],
    transfer_rate: float,
    records: list[ElectionRecord],
    elections: dict[str, Election],
    geo_units: dict[str, GeoUnit],
) -> list[dict]:
    """Find ACs where the alliance could flip the seat."""
    sim = simulate_alliance(alliance_parties, transfer_rate, records, elections, geo_units)
    opps = []
    for ac in sim["acs"]:
        if ac["flipped"]:
            opps.append({
                "ac_id": ac["ac_id"],
                "name": ac["name"],
                "district": ac["district"],
                "current_winner": ac["original_winner"],
                "current_margin": ac["original_margin"],
                "alliance_candidate": ac["alliance_candidate"],
                "alliance_share": ac["alliance_combined_share"],
                "projected_margin": ac["projected_margin"],
                "flip_probability": "High" if ac["projected_margin"] > 5 else "Medium" if ac["projected_margin"] > 2 else "Low",
            })
    opps.sort(key=lambda o: -o["projected_margin"])
    return opps


def candidate_recommendation(
    alliance_parties: list[str],
    records: list[ElectionRecord],
    elections: dict[str, Election],
    geo_units: dict[str, GeoUnit],
) -> list[dict]:
    """For each AC, recommend which alliance party should field the candidate."""
    latest_recs = _latest_election_records(records, elections)
    recs = []
    for ac_id, rec in latest_recs.items():
        unit = geo_units.get(ac_id)
        if not unit:
            continue
        shares = _vote_shares(rec)
        allied = {p: shares.get(p, 0.0) for p in alliance_parties if shares.get(p, 0.0) > 0}
        if not allied:
            continue
        recommended = max(allied, key=lambda p: allied[p])
        recs.append({
            "ac_id": ac_id,
            "name": unit.name,
            "district": unit.district,
            "recommended_party": recommended,
            "recommended_share": allied[recommended],
            "other_allied_shares": {p: s for p, s in allied.items() if p != recommended},
            "total_allied_share": round(sum(allied.values()), 2),
        })
    recs.sort(key=lambda r: -r["recommended_share"])
    return recs
