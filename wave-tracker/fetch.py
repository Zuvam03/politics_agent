"""Fetch daily Indian news counts per issue and state from the public GDELT DOC API.

Resumable: every answer is cached in data/raw, so re-running only fetches what is missing.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAW = Path(__file__).parent / "data" / "raw"
START, END = "20240101000000", "20261221235959"
API = "https://api.gdeltproject.org/api/v2/doc/doc"

ISSUES = {
    "prices": '("price rise" OR inflation)',
    "fuel": '("fuel price" OR "petrol price" OR "diesel price" OR "LPG price")',
    "jobs": '(unemployment OR "job seekers" OR "recruitment scam")',
    "corruption": "(corruption OR scam OR bribery)",
    "farm": '("farmers protest" OR "farmer distress" OR "minimum support price")',
    "safety": '("law and order" OR "crime against women" OR rape)',
    "civic": '("water crisis" OR "water shortage" OR "power cuts" OR potholes)',
    "identity": '("communal violence" OR "caste violence" OR "caste census")',
    "incumbency": '("anti-incumbency" OR "anti incumbency")',
}

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
]


def get(params, tries=5):
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(tries):
        time.sleep(12)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "wave-tracker-demo"})
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read().decode("utf-8", "replace")
            return json.loads(body, strict=False)
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(120 * (attempt + 1))
    return None


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = []
    for state in STATES:
        jobs.append((f"total__{state}", f'"{state}" sourcecountry:IN'))
    for issue, terms in ISSUES.items():
        for state in STATES:
            jobs.append((f"{issue}__{state}", f'{terms} "{state}" sourcecountry:IN'))

    misses = 0
    for i, (name, query) in enumerate(jobs, 1):
        if misses >= 3:
            print("stopping: the service keeps refusing; run again later", flush=True)
            break
        path = RAW / f"{name}.json"
        if path.exists():
            continue
        data = get({"query": query, "mode": "timelinevolraw", "format": "json",
                    "startdatetime": START, "enddatetime": END})
        if data and data.get("timeline"):
            path.write_text(json.dumps(data), encoding="utf-8")
            misses = 0
            print(f"{i}/{len(jobs)} {name}", flush=True)
        else:
            misses += 1
            print(f"{i}/{len(jobs)} FAILED {name}: {str(data)[:200]}", flush=True)
    print(f"done: {len(list(RAW.glob('*.json')))}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
