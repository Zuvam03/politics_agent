"""Quick test: scrape one AC page and print results."""
import re
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def fetch(url):
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")

# Test 1: Get a few slugs from index
url = "https://www.indiavotes.com/vidhan-sabha/west-bengal/2026/"
soup = fetch(url)

pattern = re.compile(r"/vidhan-sabha/west-bengal/2026/([^/]+)/")
slugs = []
seen = set()
for a in soup.find_all("a", href=pattern):
    m = pattern.search(a["href"])
    if not m:
        continue
    slug = m.group(1)
    if slug in seen or "/party/" in a["href"]:
        continue
    seen.add(slug)
    slugs.append((a.get_text(strip=True), slug))

print(f"Total ACs found: {len(slugs)}")
print("First 5:", slugs[:5])
print("Last 5:", slugs[-5:])

# Test 2: Scrape one AC page
print("\n--- Testing Mekliganj ---")
url2 = "https://www.indiavotes.com/vidhan-sabha/west-bengal/2026/mekliganj/"
soup2 = fetch(url2)

# Print all tables to understand structure
tables = soup2.find_all("table")
print(f"Found {len(tables)} tables")
for ti, table in enumerate(tables):
    rows = table.find_all("tr")
    print(f"\nTable {ti}: {len(rows)} rows")
    for ri, row in enumerate(rows[:15]):
        cells = row.find_all(["td", "th"])
        texts = [c.get_text(strip=True) for c in cells]
        print(f"  Row {ri}: {texts}")
