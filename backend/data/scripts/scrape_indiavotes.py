"""Scrape full candidate-wise results from IndiaVotes.com.

Usage:
    python scrape_indiavotes.py assembly 2026
    python scrape_indiavotes.py assembly 2021
    python scrape_indiavotes.py ls 2024
    python scrape_indiavotes.py ls 2019

Output: CSV files in backend/data/ with all candidates per AC.
"""

import csv
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.indiavotes.com"
DATA_DIR = Path(__file__).resolve().parent.parent
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}
DELAY = 1.5  # seconds between requests


def get_soup(url: str) -> BeautifulSoup:
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")


def scrape_assembly_index(year: int) -> list[dict]:
    """Get all AC slugs from the index page."""
    url = f"{BASE_URL}/vidhan-sabha/west-bengal/{year}/"
    print(f"Fetching index: {url}")
    soup = get_soup(url)

    acs = []
    # Find all links matching /vidhan-sabha/west-bengal/{year}/{slug}/
    pattern = re.compile(rf"/vidhan-sabha/west-bengal/{year}/([^/]+)/")
    seen_slugs = set()

    for a_tag in soup.find_all("a", href=pattern):
        match = pattern.search(a_tag["href"])
        if not match:
            continue
        slug = match.group(1)
        if slug in ("party",) or slug in seen_slugs:
            continue
        # Skip party pages
        if "/party/" in a_tag["href"]:
            continue
        seen_slugs.add(slug)
        name = a_tag.get_text(strip=True)
        acs.append({"name": name, "slug": slug})

    print(f"Found {len(acs)} constituencies")
    return acs


def _parse_candidate_table(soup: BeautifulSoup) -> list[dict]:
    """Parse the candidate results table. Columns: #, Candidate, Party, Votes, Share."""
    candidates = []
    tables = soup.find_all("table")
    for table in tables:
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue
        header = rows[0].get_text().lower()
        if "candidate" not in header:
            continue
        for row in rows[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) < 5:
                continue
            texts = [c.get_text(strip=True) for c in cells]
            # Fixed layout: [#, Candidate, Party, Votes, Share]
            candidate_name = re.sub(r"Winner$", "", texts[1]).strip()
            party = texts[2]
            votes_str = texts[3].replace(",", "")
            if not votes_str.isdigit():
                continue
            votes = int(votes_str)
            candidates.append({
                "candidate": candidate_name,
                "party": party,
                "votes": votes,
            })
        break
    return candidates


def scrape_ac_candidates(year: int, slug: str) -> list[dict]:
    """Scrape all candidates from a single AC page."""
    url = f"{BASE_URL}/vidhan-sabha/west-bengal/{year}/{slug}/"
    soup = get_soup(url)
    return _parse_candidate_table(soup)


def scrape_ls_index(year: int) -> list[dict]:
    """Get all PC slugs from the LS index page."""
    url = f"{BASE_URL}/lok-sabha/{year}/west-bengal/"
    print(f"Fetching index: {url}")
    soup = get_soup(url)

    pcs = []
    pattern = re.compile(rf"/lok-sabha/{year}/west-bengal/([^/]+)/")
    seen_slugs = set()

    for a_tag in soup.find_all("a", href=pattern):
        match = pattern.search(a_tag["href"])
        if not match:
            continue
        slug = match.group(1)
        if slug in ("party",) or slug in seen_slugs:
            continue
        if "/party/" in a_tag["href"]:
            continue
        seen_slugs.add(slug)
        name = a_tag.get_text(strip=True)
        pcs.append({"name": name, "slug": slug})

    print(f"Found {len(pcs)} parliamentary constituencies")
    return pcs


def scrape_ls_candidates(year: int, slug: str) -> list[dict]:
    """Scrape all candidates from a single LS PC page."""
    url = f"{BASE_URL}/lok-sabha/{year}/west-bengal/{slug}/"
    soup = get_soup(url)
    return _parse_candidate_table(soup)


def scrape_assembly(year: int):
    """Scrape full assembly election results."""
    acs = scrape_assembly_index(year)
    if not acs:
        print("ERROR: No ACs found!")
        return

    output_file = DATA_DIR / f"wb_assembly_{year}_full.csv"
    all_rows = []
    failed = []

    for i, ac in enumerate(acs):
        print(f"  [{i+1}/{len(acs)}] {ac['name']} ({ac['slug']})...", end=" ")
        try:
            candidates = scrape_ac_candidates(year, ac["slug"])
            if not candidates:
                print(f"WARNING: no candidates found!")
                failed.append(ac)
            else:
                print(f"{len(candidates)} candidates")
                for c in candidates:
                    all_rows.append({
                        "ac_name": ac["name"],
                        "slug": ac["slug"],
                        "candidate": c["candidate"],
                        "party": c["party"],
                        "votes": c["votes"],
                    })
        except Exception as e:
            print(f"ERROR: {e}")
            failed.append(ac)

        if i < len(acs) - 1:
            time.sleep(DELAY)

    # Write CSV
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["ac_name", "slug", "candidate", "party", "votes"])
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nWritten {len(all_rows)} rows to {output_file}")
    if failed:
        print(f"FAILED ({len(failed)}): {[a['slug'] for a in failed]}")

    # Summary
    parties = {}
    for row in all_rows:
        parties[row["party"]] = parties.get(row["party"], 0) + row["votes"]
    print("\nParty vote totals:")
    for party, votes in sorted(parties.items(), key=lambda x: -x[1])[:15]:
        print(f"  {party}: {votes:,}")


def scrape_ls(year: int):
    """Scrape full LS election results (PC level, all candidates)."""
    pcs = scrape_ls_index(year)
    if not pcs:
        print("ERROR: No PCs found!")
        return

    output_file = DATA_DIR / f"wb_ls_{year}_full.csv"
    all_rows = []
    failed = []

    for i, pc in enumerate(pcs):
        print(f"  [{i+1}/{len(pcs)}] {pc['name']} ({pc['slug']})...", end=" ")
        try:
            candidates = scrape_ls_candidates(year, pc["slug"])
            if not candidates:
                print(f"WARNING: no candidates found!")
                failed.append(pc)
            else:
                print(f"{len(candidates)} candidates")
                for c in candidates:
                    all_rows.append({
                        "pc_name": pc["name"],
                        "slug": pc["slug"],
                        "candidate": c["candidate"],
                        "party": c["party"],
                        "votes": c["votes"],
                    })
        except Exception as e:
            print(f"ERROR: {e}")
            failed.append(pc)

        if i < len(pcs) - 1:
            time.sleep(DELAY)

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["pc_name", "slug", "candidate", "party", "votes"])
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nWritten {len(all_rows)} rows to {output_file}")
    if failed:
        print(f"FAILED ({len(failed)}): {[p['slug'] for p in failed]}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python scrape_indiavotes.py [assembly|ls] [year]")
        sys.exit(1)

    election_type = sys.argv[1].lower()
    year = int(sys.argv[2])

    if election_type == "assembly":
        scrape_assembly(year)
    elif election_type == "ls":
        scrape_ls(year)
    else:
        print(f"Unknown election type: {election_type}")
        sys.exit(1)
