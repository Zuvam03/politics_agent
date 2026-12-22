"""
Scrape AC-segment-wise Lok Sabha results from Wikipedia.

For each PC in West Bengal, Wikipedia has a table showing Winner/Runner-up/Third
place candidates with their party and votes per Assembly Constituency segment.

Output CSV: pc_name\tac_no\tac_name\tcandidate\tparty\tvotes
(tab-separated to avoid issues with names containing commas)
"""

import requests
from bs4 import BeautifulSoup
import re
import csv
import os
import time

URLS = {
    2024: "https://en.wikipedia.org/wiki/2024_Indian_general_election_in_West_Bengal",
    2019: "https://en.wikipedia.org/wiki/2019_Indian_general_election_in_West_Bengal",
}

HEADERS = {
    "User-Agent": "BoundaryLab-Research/1.0 (electoral redistricting academic project)"
}

OUTDIR = os.path.dirname(os.path.dirname(__file__))


def scrape_year(year: int) -> list[dict]:
    url = URLS[year]
    print(f"Fetching {url} ...")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # Find the "Assembly seat wise leads" or similar section
    target_heading = None
    for tag in soup.find_all(["h2", "h3", "h4"]):
        text = tag.get_text(strip=True).lower()
        if "assembly seat wise leads" in text or "assembly segment" in text:
            target_heading = tag
            break

    if not target_heading:
        # Try alternative heading patterns
        for tag in soup.find_all(["h2", "h3", "h4"]):
            text = tag.get_text(strip=True).lower()
            if "assembly" in text and ("lead" in text or "wise" in text):
                target_heading = tag
                break

    if not target_heading:
        print(f"  Could not find AC-segment section for {year}")
        return []

    print(f"  Found heading: {target_heading.get_text(strip=True)}")

    # Find the table after this heading
    # The heading is inside a span inside h2/h3, so we need to traverse up
    parent = target_heading.parent
    sibling = parent.find_next_sibling() if parent.name != "h2" and parent.name != "h3" else target_heading.find_next_sibling()

    # Actually, find the first big table after the heading
    table = None
    el = target_heading
    while el:
        el = el.find_next()
        if el and el.name == "table":
            rows = el.find_all("tr")
            if len(rows) > 50:  # The AC table should have 294+ rows
                table = el
                break

    if not table:
        print(f"  Could not find the AC data table for {year}")
        return []

    rows = table.find_all("tr")
    print(f"  Found table with {len(rows)} rows")

    records = []
    current_pc = ""

    for row in rows:
        cells = row.find_all(["th", "td"])
        texts = [c.get_text(strip=True) for c in cells]

        # PC header rows have 1-2 cells with "Lok Sabha" in text
        if len(cells) <= 3:
            combined = " ".join(texts)
            if "lok sabha" in combined.lower():
                current_pc = combined.replace("Lok Sabha constituency", "").replace("Lok Sabha", "").strip()
                continue

        # Skip empty or header rows
        if not texts or not texts[0]:
            continue
        if any(t in texts[0] for t in ["Constituency", "#", "Winner", "Total"]):
            continue

        # Data rows start with AC number
        if not re.match(r"^\d+$", texts[0]):
            continue

        ac_no = int(texts[0])
        ac_name = texts[1] if len(texts) > 1 else ""

        # Table formats vary between years:
        # 2024: ac_no, ac_name, cand, [color], party, votes, cand, [color], party, votes, cand, [color], party, votes, margin (15 cells)
        # 2019: ac_no, ac_name, [color], party, votes, %, [color], party, votes, %, [color], party, votes, %, margin (15 cells, no candidate names)
        # Strategy: skip cells 0,1 (ac_no, ac_name), then parse remaining cells
        # by filtering out empty strings and % values to find (party, votes) pairs

        def parse_votes(s):
            s = s.replace(",", "").replace("\u00a0", "").strip()
            return int(s) if s and re.match(r"^\d+$", s) else 0

        # Get remaining cells after ac_no and ac_name
        remaining = texts[2:]
        # Filter: collect non-empty tokens that are meaningful (not just color cells)
        tokens = [t for t in remaining if t.strip()]

        # Find party-votes pairs: a party name is a short uppercase string,
        # votes is a comma-separated number
        candidates = []
        i = 0
        while i < len(tokens):
            t = tokens[i]
            # Check if this looks like a party abbreviation (2-10 chars, mostly uppercase)
            is_party = (len(t) <= 15 and t == t.upper() and re.match(r"^[A-Z()\-\s]+$", t)
                       and t not in ["SC", "ST", "GEN"])
            if is_party:
                # Next token should be votes
                if i + 1 < len(tokens):
                    votes = parse_votes(tokens[i + 1])
                    if votes > 0:
                        # Check if there's a candidate name before the party
                        # (look back for a non-party, non-number token)
                        cand = ""
                        if i > 0 and not re.match(r"^[\d,.%]+$", tokens[i-1]) and tokens[i-1] != tokens[i]:
                            prev = tokens[i-1]
                            if not (len(prev) <= 15 and prev == prev.upper() and re.match(r"^[A-Z()\-\s]+$", prev)):
                                cand = prev
                        candidates.append((cand, t, votes))
                i += 2
                # Skip % if present
                if i < len(tokens) and re.match(r"^[\d.]+$", tokens[i]):
                    i += 1
            else:
                i += 1

        for cand, party, votes in candidates[:3]:  # top 3 only
            records.append({
                "pc_name": current_pc,
                "ac_no": ac_no,
                "ac_name": ac_name,
                "candidate": cand,
                "party": party,
                "votes": votes,
            })

    # Verify
    ac_numbers = set(r["ac_no"] for r in records)
    pcs = set(r["pc_name"] for r in records)
    print(f"  Extracted {len(records)} rows, {len(ac_numbers)} ACs, {len(pcs)} PCs")

    missing = [i for i in range(1, 295) if i not in ac_numbers]
    if missing:
        print(f"  WARNING: Missing AC numbers: {missing}")

    return records


def save_csv(records: list[dict], year: int):
    outfile = os.path.join(OUTDIR, f"wb_ls_{year}_ac.csv")
    with open(outfile, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["pc_name", "ac_no", "ac_name", "candidate", "party", "votes"])
        for r in records:
            writer.writerow([r["pc_name"], r["ac_no"], r["ac_name"],
                           r["candidate"], r["party"], r["votes"]])
    print(f"  Saved {len(records)} rows to {outfile}")


def main():
    for year in [2024, 2019]:
        print(f"\n=== Scraping {year} LS AC-segment data ===")
        records = scrape_year(year)
        if records:
            save_csv(records, year)
        else:
            print(f"  FAILED to get data for {year}")
        time.sleep(2)


if __name__ == "__main__":
    main()
