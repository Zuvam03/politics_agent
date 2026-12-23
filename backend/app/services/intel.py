"""Political intelligence analytics: fragility, competitiveness, trends, consolidation."""

from __future__ import annotations

from app.models.types import ElectionRecord, GeoUnit, Election


def _get_ac_records_by_election(
    ac_id: str,
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> list[tuple[Election, ElectionRecord]]:
    """Return (election, record) pairs sorted newest-first for one AC."""
    pairs = []
    for r in records:
        if r.geo_unit_id == ac_id and r.election_id in elections:
            pairs.append((elections[r.election_id], r))
    pairs.sort(key=lambda p: p[0].year, reverse=True)
    return pairs


def _winner_and_margin(rec: ElectionRecord) -> tuple[str, float]:
    if not rec.votes_by_party:
        return ("None", 0.0)
    sorted_p = sorted(rec.votes_by_party.items(), key=lambda x: x[1], reverse=True)
    winner = sorted_p[0]
    runner_up = sorted_p[1] if len(sorted_p) > 1 else ("None", 0)
    total = rec.total_votes or sum(rec.votes_by_party.values())
    if total == 0:
        return (winner[0], 0.0)
    margin = (winner[1] - runner_up[1]) / total
    return (winner[0], margin)


def _vote_shares(rec: ElectionRecord) -> dict[str, float]:
    total = rec.total_votes or sum(rec.votes_by_party.values())
    if total == 0:
        return {}
    return {p: v / total for p, v in rec.votes_by_party.items()}


def compute_competitiveness(margin: float) -> str:
    if margin > 0.20:
        return "Safe"
    if margin > 0.10:
        return "Comfortable"
    if margin > 0.05:
        return "Competitive"
    return "Swing"


def compute_fragility(
    ac_id: str,
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict:
    """Compute fragility index (0-100) for an AC. Higher = more flippable.

    Factors:
    - Margin factor (0-40): how close the latest election was
    - Volatility factor (0-30): swing between recent elections
    - Multi-party factor (0-15): competition from multiple parties
    - Anti-incumbency factor (0-15): whether winner changed
    """
    pairs = _get_ac_records_by_election(ac_id, records, elections)
    if not pairs:
        return {"score": 0, "factors": {}, "explanation": "No data"}

    latest = pairs[0][1]
    winner_latest, margin_latest = _winner_and_margin(latest)

    # Margin factor (0-40): smaller margin = higher fragility
    if margin_latest <= 0.02:
        margin_score = 40
    elif margin_latest <= 0.05:
        margin_score = 35
    elif margin_latest <= 0.10:
        margin_score = 25
    elif margin_latest <= 0.20:
        margin_score = 15
    else:
        margin_score = max(0, 5 - int((margin_latest - 0.20) * 50))

    # Volatility factor (0-30): swing between consecutive elections
    volatility_score = 0
    swing_pct = 0.0
    if len(pairs) >= 2:
        prev = pairs[1][1]
        shares_latest = _vote_shares(latest)
        shares_prev = _vote_shares(prev)
        all_parties = set(shares_latest) | set(shares_prev)
        max_swing = 0.0
        for p in all_parties:
            diff = abs(shares_latest.get(p, 0) - shares_prev.get(p, 0))
            max_swing = max(max_swing, diff)
        swing_pct = max_swing
        if swing_pct > 0.15:
            volatility_score = 30
        elif swing_pct > 0.10:
            volatility_score = 25
        elif swing_pct > 0.05:
            volatility_score = 15
        else:
            volatility_score = 5

    # Multi-party factor (0-15): parties above 10% vote share
    shares = _vote_shares(latest)
    significant_parties = sum(1 for s in shares.values() if s > 0.10)
    if significant_parties >= 4:
        multiparty_score = 15
    elif significant_parties >= 3:
        multiparty_score = 10
    elif significant_parties >= 2:
        multiparty_score = 5
    else:
        multiparty_score = 0

    # Anti-incumbency factor (0-15): winner changed between elections
    anti_incumbency_score = 0
    winner_changes = 0
    for i in range(len(pairs) - 1):
        w1, _ = _winner_and_margin(pairs[i][1])
        w2, _ = _winner_and_margin(pairs[i + 1][1])
        if w1 != w2:
            winner_changes += 1
    if winner_changes >= 2:
        anti_incumbency_score = 15
    elif winner_changes == 1:
        anti_incumbency_score = 10

    total_score = margin_score + volatility_score + multiparty_score + anti_incumbency_score
    total_score = min(100, total_score)

    return {
        "score": total_score,
        "factors": {
            "margin": {"score": margin_score, "max": 40,
                       "detail": f"Margin {margin_latest*100:.1f}%"},
            "volatility": {"score": volatility_score, "max": 30,
                          "detail": f"Max swing {swing_pct*100:.1f}%"},
            "multiparty": {"score": multiparty_score, "max": 15,
                          "detail": f"{significant_parties} parties above 10%"},
            "anti_incumbency": {"score": anti_incumbency_score, "max": 15,
                               "detail": f"{winner_changes} winner change(s)"},
        },
        "explanation": (
            f"Fragility {total_score}/100 — "
            f"Margin: {margin_score}/40 ({margin_latest*100:.1f}%), "
            f"Volatility: {volatility_score}/30 ({swing_pct*100:.1f}% swing), "
            f"Multi-party: {multiparty_score}/15 ({significant_parties} parties >10%), "
            f"Anti-incumbency: {anti_incumbency_score}/15 ({winner_changes} change(s))"
        ),
    }


def compute_consolidation(
    ac_id: str,
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict:
    """Consolidation score (0-100): inverse of fragility — how locked-in a seat is.

    Factors:
    - Consistent high margins (0-40)
    - Same party winning repeatedly (0-30)
    - Growing vote share trend (0-30)
    """
    pairs = _get_ac_records_by_election(ac_id, records, elections)
    if not pairs:
        return {"score": 0, "factors": {}, "explanation": "No data"}

    # Margin consistency (0-40)
    margins = []
    for _, rec in pairs:
        _, m = _winner_and_margin(rec)
        margins.append(m)
    avg_margin = sum(margins) / len(margins) if margins else 0
    if avg_margin > 0.25:
        margin_score = 40
    elif avg_margin > 0.15:
        margin_score = 30
    elif avg_margin > 0.10:
        margin_score = 20
    elif avg_margin > 0.05:
        margin_score = 10
    else:
        margin_score = 0

    # Same winner consistency (0-30)
    winners = [_winner_and_margin(rec)[0] for _, rec in pairs]
    if len(set(winners)) == 1 and len(winners) >= 3:
        consistency_score = 30
    elif len(set(winners)) == 1 and len(winners) >= 2:
        consistency_score = 25
    elif len(set(winners)) == 1:
        consistency_score = 15
    elif winners[0] == winners[1] if len(winners) >= 2 else False:
        consistency_score = 10
    else:
        consistency_score = 0

    # Vote share trend for dominant party (0-30)
    trend_score = 0
    if len(pairs) >= 2:
        dominant = winners[0]
        shares_over_time = []
        for _, rec in reversed(pairs):
            s = _vote_shares(rec)
            shares_over_time.append(s.get(dominant, 0))
        if len(shares_over_time) >= 2:
            growth = shares_over_time[-1] - shares_over_time[0]
            if growth > 0.10:
                trend_score = 30
            elif growth > 0.05:
                trend_score = 20
            elif growth > 0:
                trend_score = 10
            else:
                trend_score = 0

    total_score = min(100, margin_score + consistency_score + trend_score)

    return {
        "score": total_score,
        "factors": {
            "margin_consistency": {"score": margin_score, "max": 40,
                                   "detail": f"Avg margin {avg_margin*100:.1f}%"},
            "winner_consistency": {"score": consistency_score, "max": 30,
                                   "detail": f"{len(set(winners))} different winner(s) in {len(winners)} elections"},
            "vote_trend": {"score": trend_score, "max": 30,
                          "detail": f"Dominant party trend"},
        },
        "explanation": (
            f"Consolidation {total_score}/100 — "
            f"Margin consistency: {margin_score}/40 (avg {avg_margin*100:.1f}%), "
            f"Winner consistency: {consistency_score}/30 ({len(set(winners))} winner(s)), "
            f"Vote trend: {trend_score}/30"
        ),
    }


def compute_trends(
    ac_id: str,
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict:
    """Vote share trends across elections for an AC."""
    pairs = _get_ac_records_by_election(ac_id, records, elections)
    if not pairs:
        return {"elections": [], "party_trends": {}, "swings": []}

    election_data = []
    all_parties: set[str] = set()
    for elec, rec in reversed(pairs):
        shares = _vote_shares(rec)
        winner, margin = _winner_and_margin(rec)
        all_parties.update(shares.keys())
        election_data.append({
            "election_id": elec.id,
            "year": elec.year,
            "type": elec.election_type.value,
            "name": elec.name,
            "winner": winner,
            "margin": round(margin * 100, 1),
            "turnout": round(rec.turnout_pct, 1),
            "shares": {p: round(s * 100, 2) for p, s in shares.items()},
        })

    # Party trends: vote share per election (chronological)
    party_trends: dict[str, list[dict]] = {}
    for p in all_parties:
        points = []
        for ed in election_data:
            points.append({
                "year": ed["year"],
                "type": ed["type"],
                "share": ed["shares"].get(p, 0),
            })
        party_trends[p] = points

    # Swings between consecutive elections
    swings = []
    for i in range(1, len(election_data)):
        curr = election_data[i]
        prev = election_data[i - 1]
        party_swings = {}
        for p in all_parties:
            diff = curr["shares"].get(p, 0) - prev["shares"].get(p, 0)
            if abs(diff) > 0.5:
                party_swings[p] = round(diff, 1)
        swings.append({
            "from_year": prev["year"],
            "to_year": curr["year"],
            "from_election": prev["name"],
            "to_election": curr["name"],
            "party_swings": party_swings,
            "winner_changed": curr["winner"] != prev["winner"],
        })

    return {
        "elections": election_data,
        "party_trends": party_trends,
        "swings": swings,
    }


def compute_ac_profile(
    ac_id: str,
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict:
    """Full AC intelligence profile."""
    unit = geo_units.get(ac_id)
    if not unit:
        return {}

    pairs = _get_ac_records_by_election(ac_id, records, elections)
    latest = pairs[0][1] if pairs else None
    winner, margin = _winner_and_margin(latest) if latest else ("None", 0.0)

    fragility = compute_fragility(ac_id, records, elections)
    consolidation = compute_consolidation(ac_id, records, elections)
    trends = compute_trends(ac_id, records, elections)

    return {
        "ac_id": ac_id,
        "name": unit.name,
        "district": unit.district,
        "population": unit.population,
        "current_pc": unit.current_pc,
        "latest_winner": winner,
        "latest_margin": round(margin * 100, 1),
        "competitiveness": compute_competitiveness(margin),
        "fragility": fragility,
        "consolidation": consolidation,
        "trends": trends,
        "demographics": unit.demographics,
    }


def compute_all_fragility(
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> list[dict]:
    """Fragility scores for all ACs, sorted highest-first."""
    results = []
    for ac_id, unit in geo_units.items():
        pairs = _get_ac_records_by_election(ac_id, records, elections)
        if not pairs:
            continue
        latest = pairs[0][1]
        winner, margin = _winner_and_margin(latest)
        frag = compute_fragility(ac_id, records, elections)
        results.append({
            "ac_id": ac_id,
            "name": unit.name,
            "district": unit.district,
            "current_pc": unit.current_pc,
            "winner": winner,
            "margin": round(margin * 100, 1),
            "competitiveness": compute_competitiveness(margin),
            "fragility_score": frag["score"],
            "fragility_factors": frag["factors"],
            "fragility_explanation": frag["explanation"],
        })
    results.sort(key=lambda x: x["fragility_score"], reverse=True)
    return results


def compute_swing_analysis(
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
    party: str | None = None,
) -> list[dict]:
    """Swing seats analysis: ACs where margins are narrow or changed hands."""
    sorted_elecs = sorted(elections.values(), key=lambda e: e.year, reverse=True)
    if len(sorted_elecs) < 2:
        return []

    latest_id = sorted_elecs[0].id
    prev_id = sorted_elecs[1].id

    results = []
    for ac_id, unit in geo_units.items():
        latest_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == latest_id), None)
        prev_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == prev_id), None)
        if not latest_rec:
            continue

        w_latest, m_latest = _winner_and_margin(latest_rec)
        shares_latest = _vote_shares(latest_rec)

        entry: dict = {
            "ac_id": ac_id,
            "name": unit.name,
            "district": unit.district,
            "latest_winner": w_latest,
            "latest_margin": round(m_latest * 100, 1),
            "competitiveness": compute_competitiveness(m_latest),
        }

        if prev_rec:
            w_prev, m_prev = _winner_and_margin(prev_rec)
            shares_prev = _vote_shares(prev_rec)
            entry["prev_winner"] = w_prev
            entry["prev_margin"] = round(m_prev * 100, 1)
            entry["flipped"] = w_latest != w_prev

            party_swings = {}
            for p in set(shares_latest) | set(shares_prev):
                diff = shares_latest.get(p, 0) - shares_prev.get(p, 0)
                if abs(diff) > 0.005:
                    party_swings[p] = round(diff * 100, 1)
            entry["swings"] = party_swings

        if party and party in shares_latest:
            entry["party_share"] = round(shares_latest[party] * 100, 1)
            if prev_rec:
                prev_s = _vote_shares(prev_rec)
                entry["party_prev_share"] = round(prev_s.get(party, 0) * 100, 1)
                entry["party_swing"] = round((shares_latest[party] - prev_s.get(party, 0)) * 100, 1)

        results.append(entry)

    if party:
        results.sort(key=lambda x: x.get("party_swing", 0), reverse=True)
    else:
        results.sort(key=lambda x: x["latest_margin"])

    return results


def detect_patterns(
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> list[dict]:
    """Auto-detect interesting political patterns."""
    sorted_elecs = sorted(elections.values(), key=lambda e: e.year, reverse=True)
    if len(sorted_elecs) < 2:
        return []

    latest_id = sorted_elecs[0].id
    prev_id = sorted_elecs[1].id
    latest_name = sorted_elecs[0].name
    prev_name = sorted_elecs[1].name

    patterns: list[dict] = []

    # Track per-party metrics
    party_gains: dict[str, list[str]] = {}
    party_losses: dict[str, list[str]] = {}
    flipped_acs: list[dict] = []
    declining_winners: list[str] = []
    close_losses: dict[str, list[str]] = {}

    for ac_id, unit in geo_units.items():
        latest_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == latest_id), None)
        prev_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == prev_id), None)
        if not latest_rec or not prev_rec:
            continue

        w_latest, m_latest = _winner_and_margin(latest_rec)
        w_prev, m_prev = _winner_and_margin(prev_rec)
        shares_latest = _vote_shares(latest_rec)
        shares_prev = _vote_shares(prev_rec)

        # Flipped seats
        if w_latest != w_prev:
            flipped_acs.append({"ac": unit.name, "from": w_prev, "to": w_latest})

        # Party gaining >5% in an AC
        for p in set(shares_latest) | set(shares_prev):
            diff = shares_latest.get(p, 0) - shares_prev.get(p, 0)
            if diff > 0.05:
                party_gains.setdefault(p, []).append(unit.name)
            elif diff < -0.05:
                party_losses.setdefault(p, []).append(unit.name)

        # Winner with declining share
        if w_latest == w_prev and shares_latest.get(w_latest, 0) < shares_prev.get(w_latest, 0) - 0.03:
            declining_winners.append(unit.name)

        # Close losses (within 5%)
        if m_latest < 0.05:
            runner_up_parties = sorted(shares_latest.items(), key=lambda x: -x[1])
            if len(runner_up_parties) >= 2:
                loser = runner_up_parties[1][0]
                close_losses.setdefault(loser, []).append(unit.name)

    for party, acs in sorted(party_gains.items(), key=lambda x: -len(x[1])):
        if len(acs) >= 5:
            patterns.append({
                "type": "party_surge",
                "party": party,
                "description": f"{party} gained >5% vote share in {len(acs)} ACs between {prev_name} and {latest_name}",
                "ac_count": len(acs),
                "sample_acs": acs[:5],
            })

    for party, acs in sorted(party_losses.items(), key=lambda x: -len(x[1])):
        if len(acs) >= 5:
            patterns.append({
                "type": "party_decline",
                "party": party,
                "description": f"{party} lost >5% vote share in {len(acs)} ACs between {prev_name} and {latest_name}",
                "ac_count": len(acs),
                "sample_acs": acs[:5],
            })

    if flipped_acs:
        flip_summary: dict[str, int] = {}
        for f in flipped_acs:
            key = f"{f['from']}→{f['to']}"
            flip_summary[key] = flip_summary.get(key, 0) + 1
        patterns.append({
            "type": "flipped_seats",
            "description": f"{len(flipped_acs)} ACs changed hands between {prev_name} and {latest_name}",
            "flips": flip_summary,
            "ac_count": len(flipped_acs),
        })

    if declining_winners:
        patterns.append({
            "type": "declining_winners",
            "description": f"Winning party's vote share declined >3% in {len(declining_winners)} ACs despite winning again",
            "ac_count": len(declining_winners),
            "sample_acs": declining_winners[:5],
        })

    for party, acs in sorted(close_losses.items(), key=lambda x: -len(x[1])):
        if len(acs) >= 3:
            patterns.append({
                "type": "close_losses",
                "party": party,
                "description": f"{party} lost by <5% margin in {len(acs)} ACs — potential pickup targets",
                "ac_count": len(acs),
                "sample_acs": acs[:5],
            })

    patterns.sort(key=lambda x: x.get("ac_count", 0), reverse=True)
    return patterns


def detect_cross_election_patterns(
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> list[dict]:
    """Detect cross-election patterns: LS vs Assembly splits, turnout, anti-incumbency."""
    patterns: list[dict] = []

    assembly_elecs = sorted(
        [e for e in elections.values() if e.election_type.value == "assembly"],
        key=lambda e: e.year, reverse=True,
    )
    ls_elecs = sorted(
        [e for e in elections.values() if e.election_type.value == "lok_sabha"],
        key=lambda e: e.year, reverse=True,
    )

    # --- Split voting: ACs that vote differently in Assembly vs LS ---
    if assembly_elecs and ls_elecs:
        latest_asm = assembly_elecs[0]
        latest_ls = ls_elecs[0]
        split_acs = []
        for ac_id, unit in geo_units.items():
            asm_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == latest_asm.id), None)
            ls_rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == latest_ls.id), None)
            if not asm_rec or not ls_rec:
                continue
            w_asm, _ = _winner_and_margin(asm_rec)
            w_ls, _ = _winner_and_margin(ls_rec)
            if w_asm != w_ls:
                split_acs.append({
                    "ac_id": ac_id, "name": unit.name, "district": unit.district,
                    "assembly_winner": w_asm, "ls_winner": w_ls,
                })
        if split_acs:
            split_summary: dict[str, int] = {}
            for s in split_acs:
                key = f"Asm:{s['assembly_winner']}/LS:{s['ls_winner']}"
                split_summary[key] = split_summary.get(key, 0) + 1
            patterns.append({
                "type": "split_voting",
                "description": f"{len(split_acs)} ACs voted differently in {latest_asm.name} vs {latest_ls.name}",
                "ac_count": len(split_acs),
                "splits": split_summary,
                "sample_acs": [s["name"] for s in split_acs[:8]],
            })

    # --- Turnout impact: correlation between turnout change and winner change ---
    sorted_all = sorted(elections.values(), key=lambda e: e.year, reverse=True)
    if len(sorted_all) >= 2:
        e1, e2 = sorted_all[0], sorted_all[1]
        turnout_up_flipped = []
        turnout_down_flipped = []
        turnout_up_held = []
        turnout_down_held = []
        for ac_id, unit in geo_units.items():
            r1 = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == e1.id), None)
            r2 = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == e2.id), None)
            if not r1 or not r2:
                continue
            turnout_diff = r1.turnout_pct - r2.turnout_pct
            w1, _ = _winner_and_margin(r1)
            w2, _ = _winner_and_margin(r2)
            flipped = w1 != w2
            if turnout_diff > 2:
                (turnout_up_flipped if flipped else turnout_up_held).append(unit.name)
            elif turnout_diff < -2:
                (turnout_down_flipped if flipped else turnout_down_held).append(unit.name)

        if turnout_up_flipped or turnout_down_flipped:
            patterns.append({
                "type": "turnout_impact",
                "description": (
                    f"Turnout rose >2% in {len(turnout_up_flipped) + len(turnout_up_held)} ACs "
                    f"({len(turnout_up_flipped)} flipped); fell >2% in "
                    f"{len(turnout_down_flipped) + len(turnout_down_held)} ACs "
                    f"({len(turnout_down_flipped)} flipped)"
                ),
                "ac_count": len(turnout_up_flipped) + len(turnout_down_flipped),
                "turnout_up_total": len(turnout_up_flipped) + len(turnout_up_held),
                "turnout_up_flipped": len(turnout_up_flipped),
                "turnout_down_total": len(turnout_down_flipped) + len(turnout_down_held),
                "turnout_down_flipped": len(turnout_down_flipped),
            })

    # --- Anti-incumbency: sitting party lost ground across multiple elections ---
    if len(sorted_all) >= 3:
        e_latest = sorted_all[0]
        anti_inc_acs = []
        for ac_id, unit in geo_units.items():
            recs_for_ac = _get_ac_records_by_election(ac_id, records, elections)
            if len(recs_for_ac) < 3:
                continue
            winners = [_winner_and_margin(r)[0] for _, r in recs_for_ac[:3]]
            if len(set(winners)) == 3:
                anti_inc_acs.append({
                    "ac_id": ac_id, "name": unit.name,
                    "sequence": " → ".join(reversed(winners)),
                })
        if anti_inc_acs:
            patterns.append({
                "type": "anti_incumbency",
                "description": f"{len(anti_inc_acs)} ACs changed winner in each of the last 3 elections — persistent anti-incumbency",
                "ac_count": len(anti_inc_acs),
                "sample_acs": [a["name"] for a in anti_inc_acs[:8]],
                "sample_sequences": [a["sequence"] for a in anti_inc_acs[:5]],
            })

    # --- Competitive but losing: parties close in many seats but winning few ---
    if sorted_all:
        latest = sorted_all[0]
        competitive_but_losing: dict[str, list[str]] = {}
        party_wins: dict[str, int] = {}
        for ac_id, unit in geo_units.items():
            rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == latest.id), None)
            if not rec:
                continue
            shares = _vote_shares(rec)
            sorted_p = sorted(shares.items(), key=lambda x: -x[1])
            if len(sorted_p) < 2:
                continue
            winner = sorted_p[0][0]
            party_wins[winner] = party_wins.get(winner, 0) + 1
            margin = sorted_p[0][1] - sorted_p[1][1]
            if margin < 0.10:
                loser = sorted_p[1][0]
                competitive_but_losing.setdefault(loser, []).append(unit.name)

        for party, acs in sorted(competitive_but_losing.items(), key=lambda x: -len(x[1])):
            wins = party_wins.get(party, 0)
            if len(acs) >= 10 and len(acs) > wins * 2:
                patterns.append({
                    "type": "competitive_but_losing",
                    "party": party,
                    "description": f"{party} is competitive (<10% margin) in {len(acs)} ACs but won only {wins} seats",
                    "ac_count": len(acs),
                    "wins": wins,
                    "sample_acs": acs[:8],
                })

    # --- Combined Left vote tracking ---
    left_parties = {"CPIM", "AIFB", "RSP", "CPI"}
    if len(sorted_all) >= 2:
        for elec in sorted_all[:2]:
            left_above_15 = 0
            left_above_25 = 0
            for ac_id in geo_units:
                rec = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == elec.id), None)
                if not rec:
                    continue
                shares = _vote_shares(rec)
                combined = sum(shares.get(p, 0) for p in left_parties)
                if combined > 0.15:
                    left_above_15 += 1
                if combined > 0.25:
                    left_above_25 += 1
            patterns.append({
                "type": "left_strength",
                "description": f"Left Front combined vote >15% in {left_above_15} ACs, >25% in {left_above_25} ACs ({elec.name})",
                "ac_count": left_above_15,
                "election": elec.name,
                "above_15_pct": left_above_15,
                "above_25_pct": left_above_25,
            })

    # --- Stronghold erosion: party winning by >20% in prev but <10% now ---
    if len(sorted_all) >= 2:
        e1, e2 = sorted_all[0], sorted_all[1]
        eroding: dict[str, list[str]] = {}
        for ac_id, unit in geo_units.items():
            r1 = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == e1.id), None)
            r2 = next((r for r in records if r.geo_unit_id == ac_id and r.election_id == e2.id), None)
            if not r1 or not r2:
                continue
            w1, m1 = _winner_and_margin(r1)
            w2, m2 = _winner_and_margin(r2)
            if w1 == w2 and m2 > 0.20 and m1 < 0.10:
                eroding.setdefault(w1, []).append(unit.name)
        for party, acs in sorted(eroding.items(), key=lambda x: -len(x[1])):
            if len(acs) >= 3:
                patterns.append({
                    "type": "stronghold_erosion",
                    "party": party,
                    "description": f"{party} won {len(acs)} former strongholds (>20% margin) by <10% — eroding base",
                    "ac_count": len(acs),
                    "sample_acs": acs[:8],
                })

    patterns.sort(key=lambda x: x.get("ac_count", 0), reverse=True)
    return patterns


# ---------------------------------------------------------------------------
# Region mapping for clustering
# ---------------------------------------------------------------------------

REGION_MAP: dict[str, str] = {
    "DARJILING": "North Bengal", "JALPAIGURI": "North Bengal",
    "KOCH BIHAR": "North Bengal", "UTTAR DINAJPUR": "North Bengal",
    "DAKSHIN DINAJPUR": "North Bengal", "MALDAH": "North Bengal",
    "ALIPURDUAR": "North Bengal", "KALIMPONG": "North Bengal",
    "MURSHIDABAD": "Central Bengal", "BIRBHUM": "Central Bengal",
    "BARDDHAMAN": "Central Bengal", "NADIA": "Central Bengal",
    "PURBA BARDHAMAN": "Central Bengal", "PASCHIM BARDHAMAN": "Central Bengal",
    "NORTH 24 PARGANAS": "South Bengal", "SOUTH 24 PARGANAS": "South Bengal",
    "HAORA": "South Bengal", "HUGLI": "South Bengal",
    "KOLKATA": "Kolkata",
    "PURBA MEDINIPUR": "South Bengal", "PASCHIM MEDINIPUR": "South Bengal",
    "JHARGRAM": "South Bengal",
    "BANKURA": "Western Bengal", "PURULIA": "Western Bengal",
}


def _resolve_region(district: str) -> str:
    d = district.upper().strip().rstrip(" *")
    for key, region in REGION_MAP.items():
        if key in d or d in key:
            return region
    return "Other"


# ---------------------------------------------------------------------------
# Party Intelligence Engine — SWOT, clusters, voter recovery
# ---------------------------------------------------------------------------

_DEMO_SEGMENTS: list[tuple[str, str, object]] = [
    ("hindu_pct", "Hindu-majority (>70%)", lambda v: v is not None and v > 70),
    ("muslim_pct", "Muslim-majority (>40%)", lambda v: v is not None and v > 40),
    ("sc_pct", "SC-dominant (>20%)", lambda v: v is not None and v > 20),
    ("st_pct", "ST-dominant (>10%)", lambda v: v is not None and v > 10),
    ("urban_pct", "Urban (>50%)", lambda v: v is not None and v > 50),
    ("urban_pct", "Rural (<30% urban)", lambda v: v is not None and v < 30),
    ("literacy_pct", "High literacy (>80%)", lambda v: v is not None and v > 80),
    ("literacy_pct", "Low literacy (<65%)", lambda v: v is not None and v < 65),
    ("graduate_pct", "Educated (grad >5%)", lambda v: v is not None and v > 5),
    ("worker_participation_pct", "High workers (>40%)", lambda v: v is not None and v > 40),
    ("agri_labourer_pct", "Agri-labour (>25%)", lambda v: v is not None and v > 25),
]


def compute_party_intelligence(
    party: str,
    geo_units: dict[str, GeoUnit],
    records: list[ElectionRecord],
    elections: dict[str, Election],
) -> dict:
    """Full party intelligence: demographics, regions, SWOT, voter recovery."""
    sorted_elecs = sorted(elections.values(), key=lambda e: e.year, reverse=True)
    if not sorted_elecs:
        return {}

    latest = sorted_elecs[0]
    prev = sorted_elecs[1] if len(sorted_elecs) >= 2 else None

    ac_data: list[dict] = []
    for ac_id, unit in geo_units.items():
        rec_latest = next(
            (r for r in records if r.geo_unit_id == ac_id and r.election_id == latest.id), None
        )
        if not rec_latest:
            continue
        shares_latest = _vote_shares(rec_latest)
        w_latest, m_latest = _winner_and_margin(rec_latest)
        party_share = shares_latest.get(party, 0.0)

        party_share_prev = 0.0
        w_prev = ""
        if prev:
            rec_prev = next(
                (r for r in records if r.geo_unit_id == ac_id and r.election_id == prev.id), None
            )
            if rec_prev:
                shares_prev = _vote_shares(rec_prev)
                party_share_prev = shares_prev.get(party, 0.0)
                w_prev, _ = _winner_and_margin(rec_prev)

        region = _resolve_region(unit.district)
        ac_data.append({
            "ac_id": ac_id, "name": unit.name, "district": unit.district,
            "region": region, "demographics": unit.demographics,
            "share": round(party_share * 100, 2),
            "share_prev": round(party_share_prev * 100, 2),
            "swing": round((party_share - party_share_prev) * 100, 2),
            "won": w_latest == party,
            "won_prev": w_prev == party,
            "winner": w_latest, "margin": round(m_latest * 100, 2),
            "close_loss": w_latest != party and m_latest < 0.05 and party_share > 0,
            "close_win": w_latest == party and m_latest < 0.05,
        })

    if not ac_data:
        return {}

    total_acs = len(ac_data)
    seats_won = sum(1 for a in ac_data if a["won"])
    seats_prev = sum(1 for a in ac_data if a["won_prev"])
    avg_share = round(sum(a["share"] for a in ac_data) / total_acs, 1)
    avg_swing = round(sum(a["swing"] for a in ac_data) / total_acs, 1)
    close_losses = sum(1 for a in ac_data if a["close_loss"])
    close_wins = sum(1 for a in ac_data if a["close_win"])

    # --- Demographic performance ---
    demo_perf: list[dict] = []
    for field, label, condition in _DEMO_SEGMENTS:
        seg_acs = [a for a in ac_data if condition(a["demographics"].get(field))]
        if len(seg_acs) < 3:
            continue
        seg_avg = round(sum(a["share"] for a in seg_acs) / len(seg_acs), 1)
        seg_swing = round(sum(a["swing"] for a in seg_acs) / len(seg_acs), 1)
        seg_wins = sum(1 for a in seg_acs if a["won"])
        seg_win_rate = round(seg_wins / len(seg_acs) * 100, 1)
        rival_shares: dict[str, float] = {}
        for a in seg_acs:
            if a["winner"] != party:
                rival_shares[a["winner"]] = rival_shares.get(a["winner"], 0) + 1
        top_rival = max(rival_shares, key=lambda k: rival_shares[k]) if rival_shares else ""
        top_rival_wins = rival_shares.get(top_rival, 0)
        demo_perf.append({
            "segment": label,
            "acs": len(seg_acs),
            "avg_share": seg_avg,
            "swing": seg_swing,
            "wins": seg_wins,
            "win_rate": seg_win_rate,
            "vs_avg": round(seg_avg - avg_share, 1),
            "top_rival": top_rival,
            "top_rival_wins": int(top_rival_wins),
        })
    demo_perf.sort(key=lambda d: -d["avg_share"])

    # --- Regional performance ---
    regions: dict[str, list] = {}
    for a in ac_data:
        regions.setdefault(a["region"], []).append(a)

    region_perf: list[dict] = []
    for region, acs in sorted(regions.items()):
        r_avg = round(sum(a["share"] for a in acs) / len(acs), 1)
        r_swing = round(sum(a["swing"] for a in acs) / len(acs), 1)
        r_wins = sum(1 for a in acs if a["won"])
        r_win_rate = round(r_wins / len(acs) * 100, 1)
        rival_shares: dict[str, float] = {}
        for a in acs:
            if a["winner"] != party:
                rival_shares[a["winner"]] = rival_shares.get(a["winner"], 0) + 1
        top_rival = max(rival_shares, key=lambda k: rival_shares[k]) if rival_shares else ""
        top_rival_wins = rival_shares.get(top_rival, 0)
        region_perf.append({
            "region": region,
            "acs": len(acs),
            "avg_share": r_avg,
            "swing": r_swing,
            "wins": r_wins,
            "win_rate": r_win_rate,
            "vs_avg": round(r_avg - avg_share, 1),
            "top_rival": top_rival,
            "top_rival_wins": int(top_rival_wins),
        })
    region_perf.sort(key=lambda r: -r["avg_share"])

    # --- Voter recovery analysis ---
    recovered = sum(1 for a in ac_data if a["won"] and not a["won_prev"])
    lost_seats = sum(1 for a in ac_data if not a["won"] and a["won_prev"])
    held_seats = sum(1 for a in ac_data if a["won"] and a["won_prev"])
    grew_share = sum(1 for a in ac_data if a["swing"] > 2)
    shrunk_share = sum(1 for a in ac_data if a["swing"] < -2)

    # --- SWOT ---
    strengths: list[dict] = []
    weaknesses: list[dict] = []
    opportunities: list[dict] = []
    threats: list[dict] = []

    for d in demo_perf:
        if d["vs_avg"] > 5 and d["win_rate"] > 60:
            strengths.append({
                "label": d["segment"], "metric": d["avg_share"],
                "detail": f"{d['win_rate']}% win rate, {d['wins']}/{d['acs']} seats",
            })
    for r in region_perf:
        if r["vs_avg"] > 5 and r["win_rate"] > 60:
            strengths.append({
                "label": r["region"], "metric": r["avg_share"],
                "detail": f"{r['win_rate']}% win rate, {r['wins']}/{r['acs']} seats",
            })
    for d in demo_perf:
        if d["vs_avg"] < -5 and d["win_rate"] < 30:
            weaknesses.append({
                "label": d["segment"], "metric": d["avg_share"],
                "detail": f"Only {d['win_rate']}% win rate, rival {d['top_rival']} wins {d['top_rival_wins']}",
            })
    for r in region_perf:
        if r["vs_avg"] < -5 and r["win_rate"] < 30:
            weaknesses.append({
                "label": r["region"], "metric": r["avg_share"],
                "detail": f"Only {r['win_rate']}% win rate",
            })
    if close_losses > 5:
        opportunities.append({
            "label": f"{close_losses} close losses (<5%)", "metric": close_losses,
            "detail": "Seats winnable with small swing",
        })
    for d in demo_perf:
        if d["swing"] > 3 and d["win_rate"] < 50:
            opportunities.append({
                "label": f"Rising in {d['segment']}", "metric": d["swing"],
                "detail": f"+{d['swing']}% swing but only {d['win_rate']}% win rate — room to convert",
            })
    for r in region_perf:
        if r["swing"] > 3 and r["win_rate"] < 50:
            opportunities.append({
                "label": f"Rising in {r['region']}", "metric": r["swing"],
                "detail": f"+{r['swing']}% swing, room to convert",
            })
    for d in demo_perf:
        if d["swing"] < -3 and d["win_rate"] > 40:
            threats.append({
                "label": f"Eroding in {d['segment']}", "metric": d["swing"],
                "detail": f"{d['swing']}% swing despite {d['win_rate']}% win rate — base under attack",
            })
    for r in region_perf:
        if r["swing"] < -3 and r["win_rate"] > 40:
            threats.append({
                "label": f"Eroding in {r['region']}", "metric": r["swing"],
                "detail": f"{r['swing']}% swing, losing ground",
            })

    # --- Competitive landscape: doing OK but rival does better ---
    outperformed: list[dict] = []
    for d in demo_perf:
        if d["top_rival"] and d["top_rival_wins"] > d["wins"] and d["avg_share"] > 15:
            outperformed.append({
                "segment": d["segment"],
                "party_share": d["avg_share"],
                "party_wins": d["wins"],
                "rival": d["top_rival"],
                "rival_wins": d["top_rival_wins"],
                "total_acs": d["acs"],
            })

    return {
        "party": party,
        "election": latest.name,
        "prev_election": prev.name if prev else None,
        "summary": {
            "seats_won": seats_won, "seats_prev": seats_prev,
            "seat_change": seats_won - seats_prev,
            "avg_share": avg_share, "avg_swing": avg_swing,
            "close_losses": close_losses, "close_wins": close_wins,
            "total_acs": total_acs,
        },
        "voter_recovery": {
            "recovered_seats": recovered, "lost_seats": lost_seats,
            "held_seats": held_seats,
            "grew_share": grew_share, "shrunk_share": shrunk_share,
            "net_seat_change": recovered - lost_seats,
        },
        "demographic_performance": demo_perf,
        "regional_performance": region_perf,
        "swot": {
            "strengths": strengths[:5], "weaknesses": weaknesses[:5],
            "opportunities": opportunities[:5], "threats": threats[:5],
        },
        "outperformed": outperformed,
    }
