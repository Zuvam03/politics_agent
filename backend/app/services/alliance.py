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


def _winner(shares: dict[str, float]) -> tuple[str, float, str]:
    """Return (winner_party, margin, runner_up_party)."""
    if not shares:
        return ("None", 0.0, "None")
    sorted_p = sorted(shares.items(), key=lambda x: x[1], reverse=True)
    winner_share = sorted_p[0][1]
    runner_up = sorted_p[1] if len(sorted_p) > 1 else ("None", 0.0)
    return (sorted_p[0][0], round(winner_share - runner_up[1], 2), runner_up[0])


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
        original_winner, original_margin, _ = _winner(shares)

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

        proj_winner, proj_margin, proj_runner_up = _winner(projected)

        # Determine alliance's rank in projected results
        sorted_proj = sorted(projected.items(), key=lambda x: x[1], reverse=True)
        alliance_key = f"Alliance ({strongest_ally})" if strongest_ally else ""
        alliance_rank = next(
            (i + 1 for i, (p, _) in enumerate(sorted_proj) if p == alliance_key), 0
        )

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
            "projected_runner_up": proj_runner_up,
            "alliance_rank": alliance_rank,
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

    # --- Competitive fights: lost but within 5% margin ---
    competitive_losses = [
        r for r in results
        if not r["flipped"] and not r["lost"]
        and not r["projected_winner"].startswith("Alliance")
        and r["projected_margin"] < 5
        and r["alliance_combined_share"] > 0
    ]
    competitive_losses.sort(key=lambda r: r["projected_margin"])

    # --- Demographic consolidation analysis ---
    demo_keys = [
        ("muslim_pct", "Muslim-majority (>40%)", lambda v: v > 40),
        ("sc_pct", "SC-dominant (>20%)", lambda v: v > 20),
        ("st_pct", "ST-dominant (>10%)", lambda v: v > 10),
        ("urban_pct", "Urban (>50%)", lambda v: v > 50),
        ("urban_pct", "Rural (<30% urban)", lambda v: v < 30),
        ("literacy_pct", "Low literacy (<65%)", lambda v: v < 65),
        ("worker_participation_pct", "High workers (>40%)", lambda v: v is not None and v > 40),
    ]
    demographic_analysis = []
    for demo_field, demo_label, condition in demo_keys:
        matching_acs = []
        for r in results:
            u = geo_units.get(r["ac_id"])
            if not u:
                continue
            val = u.demographics.get(demo_field)
            if val is not None and condition(val):
                matching_acs.append(r)
        if len(matching_acs) < 3:
            continue
        total_in_seg = len(matching_acs)
        flipped_in_seg = sum(1 for r in matching_acs if r["flipped"])
        competitive_in_seg = sum(
            1 for r in matching_acs
            if not r["flipped"] and not r["projected_winner"].startswith("Alliance")
            and r["projected_margin"] < 5
        )
        won_in_seg = sum(1 for r in matching_acs if r["projected_winner"].startswith("Alliance"))
        avg_alliance_share = round(
            sum(r["alliance_combined_share"] for r in matching_acs) / total_in_seg, 1
        )
        # Compare to overall alliance average
        overall_avg = round(
            sum(r["alliance_combined_share"] for r in results if r["alliance_combined_share"] > 0)
            / max(1, sum(1 for r in results if r["alliance_combined_share"] > 0)),
            1,
        )
        demographic_analysis.append({
            "segment": demo_label,
            "total_acs": total_in_seg,
            "alliance_wins": won_in_seg,
            "flipped": flipped_in_seg,
            "competitive_losses": competitive_in_seg,
            "avg_alliance_share": avg_alliance_share,
            "vs_overall": round(avg_alliance_share - overall_avg, 1),
            "win_rate": round(won_in_seg / total_in_seg * 100, 1),
        })
    demographic_analysis.sort(key=lambda d: -d["avg_alliance_share"])

    # --- Opponent distribution for flips and competitive losses ---
    flip_by_opponent: dict[str, int] = {}
    for r in results:
        if r["flipped"]:
            flip_by_opponent[r["original_winner"]] = flip_by_opponent.get(r["original_winner"], 0) + 1
    comp_by_opponent: dict[str, int] = {}
    for r in competitive_losses:
        w = r["projected_winner"]
        comp_by_opponent[w] = comp_by_opponent.get(w, 0) + 1

    # Margin histogram buckets for competitive losses
    margin_hist = {"0-1%": 0, "1-2%": 0, "2-3%": 0, "3-4%": 0, "4-5%": 0}
    for r in competitive_losses:
        m = r["projected_margin"]
        if m < 1:
            margin_hist["0-1%"] += 1
        elif m < 2:
            margin_hist["1-2%"] += 1
        elif m < 3:
            margin_hist["2-3%"] += 1
        elif m < 4:
            margin_hist["3-4%"] += 1
        else:
            margin_hist["4-5%"] += 1

    # --- Key Discoveries ---
    discoveries: list[dict] = []
    # 1. Strongest demographic hold
    if demographic_analysis:
        best_demo = max(demographic_analysis, key=lambda d: d["win_rate"])
        if best_demo["win_rate"] > 0:
            discoveries.append({
                "type": "strength",
                "title": f"Strongest hold: {best_demo['segment']}",
                "detail": f"Alliance wins {best_demo['win_rate']}% of {best_demo['total_acs']} ACs in this segment, {best_demo['vs_overall']:+.1f}% above average",
            })
        # Weakest / opportunity
        worst_demo = min(demographic_analysis, key=lambda d: d["win_rate"])
        if worst_demo["total_acs"] >= 5 and worst_demo != best_demo:
            discoveries.append({
                "type": "weakness",
                "title": f"Weakest segment: {worst_demo['segment']}",
                "detail": f"Only {worst_demo['win_rate']}% win rate across {worst_demo['total_acs']} ACs, {worst_demo['vs_overall']:+.1f}% vs average",
            })
        # Best opportunity — high competitive losses
        opp_demo = max(demographic_analysis, key=lambda d: d["competitive_losses"])
        if opp_demo["competitive_losses"] >= 3:
            discoveries.append({
                "type": "opportunity",
                "title": f"Biggest opportunity: {opp_demo['segment']}",
                "detail": f"{opp_demo['competitive_losses']} close losses in {opp_demo['total_acs']} ACs — small swing could flip these seats",
            })

    # 2. Dominant opponent analysis
    if comp_by_opponent:
        top_opp = max(comp_by_opponent, key=lambda k: comp_by_opponent[k])
        discoveries.append({
            "type": "threat",
            "title": f"Main barrier: {top_opp}",
            "detail": f"{top_opp} blocks alliance in {comp_by_opponent[top_opp]} of {len(competitive_losses)} close fights",
        })

    # 3. Near-win concentration
    near_wins = [r for r in competitive_losses if r["projected_margin"] < 2]
    if len(near_wins) >= 3:
        districts: dict[str, int] = {}
        for r in near_wins:
            d = r.get("district", "")
            districts[d] = districts.get(d, 0) + 1
        top_dist = max(districts, key=lambda k: districts[k])
        if districts[top_dist] >= 2:
            discoveries.append({
                "type": "opportunity",
                "title": f"Near-win cluster: {top_dist}",
                "detail": f"{districts[top_dist]} seats lost by <2% in this district alone — targeted campaign could flip them",
            })

    # 4. Cross-demographic pattern: find strongest interaction
    for da in demographic_analysis:
        if da["flipped"] >= 2 and da["win_rate"] > 50:
            discoveries.append({
                "type": "strength",
                "title": f"Flip engine: {da['segment']}",
                "detail": f"Alliance flipped {da['flipped']} seats in this segment with {da['avg_alliance_share']}% combined vote — this is where consolidation works best",
            })
            break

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
            "competitive_losses": len(competitive_losses),
            "flip_by_opponent": flip_by_opponent,
            "comp_by_opponent": comp_by_opponent,
            "margin_histogram": margin_hist,
        },
        "seats_without_alliance": seats_without,
        "seats_with_alliance": seats_with_alliance,
        "acs": results,
        "competitive_losses": [
            {
                "ac_id": r["ac_id"], "name": r["name"], "district": r["district"],
                "alliance_share": r["alliance_combined_share"],
                "winner": r["projected_winner"], "margin": r["projected_margin"],
                "alliance_candidate": r["alliance_candidate"],
                "runner_up": r["projected_runner_up"],
                "alliance_rank": r["alliance_rank"],
            }
            for r in competitive_losses
        ],
        "demographic_consolidation": demographic_analysis,
        "key_discoveries": discoveries,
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
