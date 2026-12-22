"""Small speed and quality test: West Bengal, fuel prices, two months, YouTube + ACLED.

Writes data/test_report.txt. Keys and passwords are never printed or written.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import keys

HERE = Path(__file__).parent
MONTHS = [("2024-03-01", "2024-04-01"), ("2026-11-01", "2026-12-01")]
QUERIES = {"English": "fuel price West Bengal", "Bengali": "পেট্রোল ডিজেলের দাম"}
lines = []


def say(text=""):
    lines.append(text)
    print(text.encode("ascii", "replace").decode())  # Windows consoles may not show Bengali


def call(url, params=None, headers=None, form=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    body = urllib.parse.urlencode(form).encode() if form else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "wave-tracker-demo", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None


def youtube(key):
    say("=== YouTube ===")
    auth = {"X-goog-api-key": key}  # in a header, so it cannot show up in an error's web address
    for start, end in MONTHS:
        for lang, q in QUERIES.items():
            t = time.time()
            found = call("https://www.googleapis.com/youtube/v3/search", {
                "part": "snippet", "q": q, "type": "video", "regionCode": "IN", "maxResults": 25,
                "publishedAfter": start + "T00:00:00Z", "publishedBefore": end + "T00:00:00Z"}, auth)
            ids = [i["id"]["videoId"] for i in found.get("items", [])]
            videos = call("https://www.googleapis.com/youtube/v3/videos",
                          {"part": "snippet,statistics", "id": ",".join(ids)}, auth)["items"] if ids else []
            say(f"\n{start[:7]} {lang}: {len(videos)} videos in {time.time() - t:.1f}s")
            for v in sorted(videos, key=lambda v: -int(v["statistics"].get("viewCount", 0)))[:8]:
                s = v["snippet"]
                say(f"  {int(v['statistics'].get('viewCount', 0)):>10,}  {s['channelTitle'][:28]} | {s['title'][:90]}")


def acled(email, password):
    say("\n=== ACLED ===")
    token = call("https://acleddata.com/oauth/token", form={
        "username": email, "password": password, "grant_type": "password",
        "client_id": "acled", "scope": "authenticated"})["access_token"]
    say("signed in")
    for start, end in MONTHS:
        t = time.time()
        res = call("https://acleddata.com/api/acled/read", {
            "_format": "json", "country": "India", "admin1": "West Bengal",
            "event_date": f"{start}|{end}", "event_date_where": "BETWEEN", "limit": 500},
            {"Authorization": "Bearer " + token})
        rows = res.get("data", [])
        say(f"\n{start[:7]}: {len(rows)} events in {time.time() - t:.1f}s")
        if not rows:
            say("  reply without events: " + json.dumps({k: v for k, v in res.items() if k != "data"})[:600])
        for r in rows[:6]:
            say(f"  {r.get('event_date')} {r.get('location')} | {r.get('sub_event_type')} | {r.get('notes', '')[:110]}")


def main():
    k = keys.load()
    for name, step, needed in (("YouTube", youtube, ["YOUTUBE_API_KEY"]), ("ACLED", acled, ["ACLED_EMAIL", "ACLED_PASSWORD"])):
        missing = [n for n in needed if not k.get(n)]
        if missing:
            say(f"{name}: skipped, {', '.join(missing)} is empty in keys.env")
            continue
        try:
            step(*(k[n] for n in needed))
        except Exception as e:
            say(f"{name} failed: {e}")
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "test_report.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\nSaved to data/test_report.txt")


if __name__ == "__main__":
    main()
