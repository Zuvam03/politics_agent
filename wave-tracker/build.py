"""Turn data/raw into monthly waves and write index.html (one self-contained file)."""
import json
import math
from datetime import datetime
from pathlib import Path

from fetch import ISSUES, RAW, STATES, get

HERE = Path(__file__).parent
MONTHS = [f"{y}{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)]


def monthly(name):
    path = RAW / f"{name}.json"
    if not path.exists():
        return None
    out = [0] * len(MONTHS)
    for point in json.loads(path.read_text(encoding="utf-8"), strict=False)["timeline"][0]["data"]:
        month = point["date"][:6]
        if month in MONTHS:
            out[MONTHS.index(month)] += point["value"]
    return out


def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def percentile(values, q):
    s = sorted(values)
    return s[int(q * (len(s) - 1))] if s else 0


def main():
    totals = {s: monthly(f"total__{s}") for s in STATES}
    counts, share, missing = {}, {}, []
    for issue in ISSUES:
        counts[issue], share[issue] = {}, {}
        for s in STATES:
            c, t = monthly(f"{issue}__{s}"), totals[s]
            if c is None or t is None:
                missing.append(f"{issue}/{s}")
                continue
            counts[issue][s] = c
            share[issue][s] = [100 * x / y if y else 0 for x, y in zip(c, t)]

    # Heat: a state's share of news on an issue, against that issue's own high-water mark.
    # Fewer than 10 stories in a month is damped so tiny samples cannot look like a wave.
    heat, national, scale = {}, {}, {}
    for issue in ISSUES:
        scale[issue] = percentile([v for row in share[issue].values() for v in row if v > 0], 0.92) or 1
        heat[issue] = {
            s: [round(min(1.5, v / scale[issue]) * min(1, n / 10), 3)
                for v, n in zip(share[issue][s], counts[issue][s])]
            for s in share[issue]
        }
        national[issue] = []
        for i in range(len(MONTHS)):
            have = [s for s in share[issue] if totals[s][i]]
            base = sum(totals[s][i] for s in have)
            national[issue].append(round(100 * sum(counts[issue][s][i] for s in have) / base, 4) if base else 0)

    keys = list(ISSUES)
    similar = {a: sorted(((b, round(corr(national[a], national[b]), 2)) for b in keys if b != a),
                         key=lambda p: -p[1])[:2] for a in keys}

    headlines = fetch_headlines(share, counts, national)
    data = {
        "months": MONTHS, "states": STATES, "heat": heat, "counts": counts,
        "national": national, "similar": similar, "headlines": headlines,
        "missing": len(missing), "expected": len(ISSUES) * len(STATES),
        "built": datetime.now().strftime("%d %b %Y"),
    }
    blob = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "template.html").read_text(encoding="utf-8").replace("__DATA__", blob)
    (HERE / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html written, {len(page) // 1024} KB, {len(missing)} series missing", missing[:10])


def fetch_headlines(share, counts, national):
    """Sample headlines for each issue's two biggest months, from the state that drove each."""
    cache = HERE / "data" / "headlines.json"
    saved = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for issue, terms in ISSUES.items():
        picked = []
        for i in sorted(range(len(MONTHS)), key=lambda i: -national[issue][i]):
            if all(abs(i - j) > 2 for j in picked):
                picked.append(i)
            if len(picked) == 2:
                break
        for i in picked:
            key = f"{issue}|{MONTHS[i]}"
            if key in saved:
                continue
            state = max((s for s in share[issue] if counts[issue][s][i] >= 10),
                        key=lambda s: share[issue][s][i], default=None)
            if not state:
                continue
            y, m = int(MONTHS[i][:4]), int(MONTHS[i][4:])
            end = f"{y + (m == 12)}{m % 12 + 1:02d}01000000"
            res = get({"query": f'{terms} "{state}" sourcecountry:IN sourcelang:english',
                       "mode": "artlist", "format": "json", "maxrecords": 12, "sort": "hybridrel",
                       "startdatetime": f"{MONTHS[i]}01000000", "enddatetime": end}, tries=3)
            titles, seen = [], set()
            for a in (res or {}).get("articles", []):
                t = " ".join(a.get("title", "").split())
                if t and t[:40].lower() not in seen and a.get("url", "").startswith("http"):
                    seen.add(t[:40].lower())
                    titles.append({"t": t, "u": a["url"], "d": a.get("domain", "")})
            if titles:
                saved[key] = {"state": state, "items": titles[:4]}
                cache.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
                print("headlines", key, state, flush=True)
    return saved


if __name__ == "__main__":
    main()
