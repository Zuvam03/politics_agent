"""Write movements.html: replay of past Indian movements (curated events + Wikipedia readership)."""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
UA = {"User-Agent": "wave-tracker-demo"}

CITY = {  # longitude, latitude
    "Delhi": [77.2, 28.6], "Mumbai": [72.9, 19.1], "Pune": [73.9, 18.5], "Ahmedabad": [72.6, 23], "Bengaluru": [77.6, 13],
    "Chennai": [80.3, 13.1], "Hyderabad": [78.5, 17.4], "Kolkata": [88.4, 22.6], "Lucknow": [80.9, 26.8], "Patna": [85.1, 25.6],
    "Guwahati": [91.7, 26.1], "Kochi": [76.3, 10], "Chandigarh": [76.8, 30.7], "Punjab": [75.3, 31], "Haryana": [76.3, 29.2],
    "West UP": [77.7, 29.5], "Jaipur": [75.8, 26.9], "Siliguri": [88.4, 26.7], "Durgapur": [87.3, 23.5], "Aligarh": [78.1, 27.9],
}

# Each step: (date, headline, what happened, {place: strength 0-3}, checked)
MOVEMENTS = [
    {"name": "Anna Hazare anti-corruption", "years": "2011–2013", "color": "#ff4d6d",
     "wiki": "2011 Indian anti-corruption movement",
     "ending": "Faded as a street movement, lived on as law and as a party: the Lokpal Act passed (weaker than demanded) and the Aam Aadmi Party came out of it.",
     "steps": [
         ("5 Apr 2011", "Fast at Jantar Mantar", "Anna Hazare starts an indefinite fast for a strong anti-corruption ombudsman.", {"Delhi": 2}, True),
         ("Apr 2011", "Cities join", "Solidarity gatherings appear in other big cities.", {"Delhi": 2, "Mumbai": 1, "Bengaluru": 1, "Pune": 1, "Ahmedabad": 1}, False),
         ("Aug 2011", "Ramlila Maidan, the peak", "Hazare is detained, then fasts at Ramlila Maidan until 28 August.", {"Delhi": 3, "Mumbai": 2, "Bengaluru": 2, "Pune": 2, "Ahmedabad": 1, "Chennai": 1, "Hyderabad": 1, "Kolkata": 1, "Lucknow": 1}, True),
         ("Dec 2011", "Parliament debates the bill", "Attention returns, but the momentum is visibly lower.", {"Delhi": 2, "Mumbai": 1, "Bengaluru": 0, "Chennai": 0, "Hyderabad": 0, "Kolkata": 0, "Ahmedabad": 0, "Lucknow": 0, "Pune": 0}, True),
         ("Nov 2012", "Movement splits into politics", "Arvind Kejriwal and supporters launch the Aam Aadmi Party.", {"Delhi": 2, "Mumbai": 0}, True),
         ("Dec 2013", "Outcome", "Parliament passes the Lokpal Act; AAP takes office in Delhi.", {"Delhi": 1}, True),
     ]},
    {"name": "Nirbhaya protests", "years": "2012–2013", "color": "#b388ff", "wiki": "2012 Delhi gang rape and murder",
     "ending": "Short and intense. It ended once the state acted: a judicial committee, then a tougher criminal law within about three months.",
     "steps": [
         ("16 Dec 2012", "The crime", "A gang rape on a moving bus in Delhi.", {"Delhi": 1}, True),
         ("Late Dec 2012", "India Gate and beyond", "Large crowds in Delhi face water cannon; protests spread to other cities.", {"Delhi": 3, "Mumbai": 2, "Bengaluru": 2, "Kolkata": 2, "Chennai": 1, "Hyderabad": 1, "Lucknow": 1}, True),
         ("Jan 2013", "Verma Committee reports", "The government-appointed panel recommends changes to the law.", {"Delhi": 2, "Mumbai": 1, "Bengaluru": 1, "Kolkata": 1, "Chennai": 0, "Hyderabad": 0, "Lucknow": 0}, True),
         ("Feb–Mar 2013", "Outcome", "An ordinance, then the Criminal Law (Amendment) Act 2013.", {"Delhi": 1, "Mumbai": 0, "Bengaluru": 0, "Kolkata": 0}, True),
     ]},
    {"name": "Anti-CAA / NRC", "years": "2019–2020", "color": "#ff6ad5", "wiki": "Citizenship Amendment Act protests",
     "ending": "Cut off rather than resolved: violence in Delhi, then the Covid lockdown cleared the streets. The law stayed; its rules came in March 2024.",
     "steps": [
         ("4 Dec 2019", "Starts in Assam", "Protests begin as the bill reaches Parliament.", {"Guwahati": 2}, True),
         ("15 Dec 2019", "Jamia and Shaheen Bagh", "Police action on campus; a women-led sit-in starts at Shaheen Bagh.", {"Guwahati": 3, "Delhi": 3, "Aligarh": 2}, True),
         ("Late Dec 2019", "Nationwide", "Demonstrations spread to many cities.", {"Guwahati": 2, "Delhi": 3, "Mumbai": 2, "Kolkata": 3, "Lucknow": 2, "Bengaluru": 2, "Hyderabad": 2, "Chennai": 2, "Kochi": 2, "Patna": 1}, True),
         ("Feb 2020", "Delhi violence", "Communal violence in north-east Delhi kills dozens.", {"Delhi": 3, "Mumbai": 1, "Kolkata": 2, "Lucknow": 1, "Bengaluru": 1, "Hyderabad": 1, "Chennai": 1, "Kochi": 1, "Aligarh": 1}, True),
         ("24 Mar 2020", "Lockdown", "The Covid lockdown ends the street protests.", {"Delhi": 0, "Mumbai": 0, "Kolkata": 0, "Lucknow": 0, "Bengaluru": 0, "Hyderabad": 0, "Chennai": 0, "Kochi": 0, "Aligarh": 0, "Guwahati": 0, "Patna": 0}, True),
         ("Mar 2024", "Aftermath", "Rules to implement the law are notified.", {"Guwahati": 1, "Delhi": 1}, False),
     ]},
    {"name": "Farmers' protest", "years": "2020–2021", "color": "#80d86b", "wiki": "2020–2021 Indian farmers' protest",
     "ending": "Won its central demand: the three farm laws were repealed after about a year at Delhi's borders.",
     "steps": [
         ("Jun–Sep 2020", "Laws arrive", "Ordinances, then Acts. Protests begin, strongest in Punjab.", {"Punjab": 2, "Haryana": 1}, True),
         ("Nov 2020", "March to Delhi", "Farmers reach Delhi's borders and settle in.", {"Punjab": 3, "Haryana": 3, "Delhi": 3, "West UP": 1}, True),
         ("26 Jan 2021", "Republic Day clashes", "Tractor rally; protesters enter the Red Fort.", {"Delhi": 3, "Punjab": 3, "Haryana": 2, "West UP": 2}, True),
         ("Sep 2021", "Mass gathering in west UP", "A very large farmers' assembly widens the political stakes.", {"West UP": 3, "Delhi": 2, "Jaipur": 1, "Lucknow": 1}, True),
         ("19 Nov 2021", "Repeal announced", "The Prime Minister announces repeal; Parliament passes it on 29 November.", {"Delhi": 2, "Punjab": 2, "Haryana": 2, "West UP": 2, "Jaipur": 0, "Lucknow": 0}, True),
         ("Dec 2021", "Camps lift", "Farmers suspend the agitation and go home.", {"Delhi": 0, "Punjab": 1, "Haryana": 0, "West UP": 0}, False),
     ]},
    {"name": "RG Kar protests", "years": "2024–2025", "color": "#2ee6c5", "wiki": "2024 Kolkata rape and murder",
     "ending": "Street energy ebbed over months as the case moved to court; the accused was convicted and sentenced to life in January 2025.",
     "steps": [
         ("9 Aug 2024", "The crime", "A trainee doctor is found killed at RG Kar hospital, Kolkata.", {"Kolkata": 1}, True),
         ("14 Aug 2024", "Reclaim the Night", "Women-led midnight marches; protests spread within and beyond Bengal.", {"Kolkata": 3, "Siliguri": 2, "Durgapur": 2, "Delhi": 2, "Mumbai": 1, "Bengaluru": 1, "Hyderabad": 1}, True),
         ("Sep 2024", "Second wave", "Large night gatherings again; junior doctors keep up pressure.", {"Kolkata": 3, "Siliguri": 2, "Durgapur": 1, "Delhi": 1, "Mumbai": 0, "Bengaluru": 0, "Hyderabad": 0}, True),
         ("Oct 2024", "Hunger strike", "Junior doctors fast, then call it off after talks with the state.", {"Kolkata": 2, "Siliguri": 1, "Durgapur": 0, "Delhi": 0}, False),
         ("Jan 2025", "Outcome", "Sanjay Roy is convicted and sentenced to life.", {"Kolkata": 1, "Siliguri": 0}, True),
     ]},
]


def fetch_json(url):
    time.sleep(8)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def readership(title):
    """Monthly Wikipedia readers of the article: English plus its Hindi/Bengali editions."""
    q = urllib.parse.urlencode({"action": "query", "titles": title, "redirects": 1, "prop": "langlinks",
                                "lllimit": 500, "format": "json"})
    page = next(iter(fetch_json("https://en.wikipedia.org/w/api.php?" + q)["query"]["pages"].values()))
    titles = {"en": page["title"]}
    titles.update({l["lang"]: l["*"] for l in page.get("langlinks", []) if l["lang"] in ("hi", "bn")})
    out = {}
    for lang, name in titles.items():
        slug = urllib.parse.quote(name.replace(" ", "_"), safe="")
        try:
            items = fetch_json("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
                               f"{lang}.wikipedia/all-access/user/{slug}/monthly/2015070100/2026113000")["items"]
        except Exception as e:  # a missing language just drops that line
            print(f"  no readership for {lang}:{name}: {e}")
            continue
        out[lang] = {i["timestamp"][:6]: i["views"] for i in items}
    print(title, "->", page["title"], {k: len(v) for k, v in out.items()})
    return out


def main():
    for m in MOVEMENTS:
        try:
            m["views"] = readership(m["wiki"])
        except Exception as e:
            print(f"  readership failed for {m['name']}: {e}")
            m["views"] = {}
    blob = json.dumps({"city": CITY, "moves": MOVEMENTS}, ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "movements_template.html").read_text(encoding="utf-8").replace("__DATA__", blob)
    (HERE / "movements.html").write_text(page, encoding="utf-8")
    print("movements.html written")


if __name__ == "__main__":
    main()
