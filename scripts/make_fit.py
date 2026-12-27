"""Maakt een aflevering voor format `fit`: "How many countries fit inside India?" (regels in docs/BRAIN.md, "De reeks").
De 193 VN-landen gaan van klein naar groot in de vorm van één land, op oppervlakte, inwoners of economie. Van klein naar groot
geeft altijd het hoogst mogelijke aantal, dus het antwoord klopt. Alle cijfers komen uit data/worldbank.

  python3 scripts/make_fit.py list                       antwoord per land en maatstaf (om te kiezen)
  python3 scripts/make_fit.py in area f001 --slot 17:30  schrijft series/fit/f001.json (met --voice: met Aiden)
"""
import argparse, csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# area: 2023, want in 2024 ontbreekt een land in de data
MEASURES = {
    "area": {"indicator": "AG.LND.TOTL.K2", "year": 2023, "tag": "BY LAND AREA", "what": "land area in square kilometers"},
    "people": {"indicator": "SP.POP.TOTL", "year": 2025, "tag": "BY POPULATION", "what": "population"},
    "money": {"indicator": "NY.GDP.MKTP.CD", "year": 2025, "tag": "BY ECONOMY (GDP)", "what": "GDP in current US dollars"},
}
NOT_UN = set("aw as bm ky cw fo pf gi gl gu hk im mo nc mp ps pr sx mf tc vg vi xk jg".split())  # gebieden en niet-leden
NAMES = {"us": "America", "gb": "Britain", "ae": "UAE", "ba": "Bosnia", "bn": "Brunei", "cf": "Central Africa", "cd": "DR Congo", "cg": "Congo", "eg": "Egypt",
         "fm": "Micronesia", "ir": "Iran", "kr": "South Korea", "kp": "North Korea", "nr": "Nauru", "ru": "Russia", "so": "Somalia", "sy": "Syria", "ve": "Venezuela",
         "vn": "Vietnam", "ye": "Yemen", "tr": "Turkey", "kg": "Kyrgyzstan", "sk": "Slovakia", "la": "Laos", "ci": "Ivory Coast", "cv": "Cape Verde",
         "st": "Sao Tome", "bs": "Bahamas", "gm": "Gambia", "ag": "Antigua", "kn": "St. Kitts", "vc": "St. Vincent", "tt": "Trinidad"}
THE = {"ph": "the Philippines"}


def load(measure):
    m = MEASURES[measure]
    iso = json.loads((ROOT / "data/iso3to2.json").read_text())
    out = []
    for r in csv.DictReader(open(ROOT / f"data/worldbank/{m['indicator']}.csv")):
        c = iso.get(r["iso3"])
        if c and c not in NOT_UN and r["year"] == str(m["year"]) and r["value"]:
            out.append((float(r["value"]), c, NAMES.get(c, r["country"])))
    return sorted(out)


def solve(code, measure):
    """Kleinste land eerst, tot het volgende er niet meer bij kan."""
    rows = load(measure)
    size = next(v for v, c, _ in rows if c == code)
    items, total = [], 0.0
    for v, c, n in rows:
        if c == code:
            continue
        if total + v > size:
            return {"size": size, "items": items, "total": total, "next": [c, n, v], "universe": len(rows) - 1}
        items.append([c, n, v]); total += v
    return None  # alles past (alleen als het land groter is dan de rest samen)


def flag(c):
    return "".join(chr(0x1F1E6 + ord(x) - 97) for x in c)


def build(code, measure, eid, slot, voice, music):
    m, s = MEASURES[measure], solve(code, measure)
    label = next(n for _, c, n in load(measure) if c == code)
    name = THE.get(code, label)
    pos = f"{name}'" if name.endswith("s") else f"{name}'s"
    q = {"area": f"How many countries fit inside {name}?", "people": f"How many countries fit inside {pos} population?", "money": f"How many countries fit inside {pos} economy?"}[measure]
    n, nxt = len(s["items"]), s["next"][1]
    ep = {
        "id": eid, "format": "fit", "hook_type": "question", "slot": slot, "measure": measure, "voiceless": not voice,
        "title": q.replace(label, f"{label} {flag(code)}", 1) if measure == "area" else f"{q} {flag(code)}",
        "headline": f"How many fit in {name.replace(label, f'*{label}*')}?", "topic": f"Fit: {label}, {measure}",
        "description": f"Smallest first: we pour the world's countries into {name} until the next one no longer fits. {m['tag'].capitalize().replace('(gdp)', '(GDP)')}, everything to scale, "
                       f"{s['universe']} UN countries with data. Which country should we fill next?",
        "tags": [f"how big is {label.lower()}", f"how many countries fit in {label.lower()}", f"{label.lower()} size comparison", "true size", "country comparison", "geography"],
        "hashtags": [label.lower().replace(" ", ""), "geography", "countrycomparison"],
        "source": f"World Bank, World Development Indicators: {m['what']} {m['year']} ({m['indicator']}), data.worldbank.org",
        "music": music, "voice": "am_michael", "question": "Which country should we fill next?",
        "fit": {"flag": code, "label": label, "tag": m["tag"], "indicator": m["indicator"], "year": m["year"], **s},
        # start = seconde waarop de zin begint; zonder stem staan deze zinnen alleen in beeld.
        "segments": [
            {"scene": "fit", "text": q, "start": 0.05, "props": {"tone": "Curious, a real question, starting instantly."}},
            {"scene": "fit", "text": "Smallest first.", "start": 3.4, "props": {"tone": "Quick and casual."}},
            {"scene": "fit", "text": "It's getting tight!", "start": 9.0, "props": {"tone": "Nervous and excited."}},
            {"scene": "fit", "text": f"{nxt} doesn't fit!", "start": 12.2, "props": {"tone": "Disbelief, laughing."}},
        ],
    }
    return ep


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("code"); a.add_argument("measure", nargs="?", choices=MEASURES); a.add_argument("id", nargs="?")
    a.add_argument("--slot", default="17:30"); a.add_argument("--voice", action="store_true"); a.add_argument("--music", default="hyperfun")
    o = a.parse_args()
    if o.code == "list":
        for c in "in id pk ph bd vn my ng eg br mx us cn gb jp de fr tr sa ru".split():
            print(c, *(f"{k}: {len(s['items'])} ({s['total'] / s['size']:.0%}), dan {s['next'][1]} |" if (s := solve(c, k)) else f"{k}: alles past |" for k in MEASURES))
    else:
        out = ROOT / "series/fit" / f"{o.id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(build(o.code, o.measure, o.id, o.slot, o.voice, o.music), ensure_ascii=False, indent=1) + "\n")
        print(out)
