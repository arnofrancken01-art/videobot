"""Format `moon` (proef): de rijkste landen mogen eerst op de maan, tot het volgende land niet meer past (recept 2 in docs/NICHE.md).

  python3 scripts/moon.py check episodes/m001.json      cijfers en tijden
Alle oppervlaktes zijn op schaal. Beelden: scripts/moon_scene.py. Tekst en geluid: scripts/moon_montage.py.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import globe

ROOT, FPS = globe.ROOT, 30
MOON = 37.932  # miljoen km2: 4 pi 1737,4^2 (straal: NASA NSSDC Moon Fact Sheet; Wikipedia geeft 3,793 x 10^7)
MINI = 0.01    # kleinere landen worden zo groot getekend (staat in beeld)
# geen landen maar gebieden met eigen Wereldbank-cijfers
GEBIED = set("HKG MAC PRI BMU CYM GRL FRO IMN CHI GIB VIR GUM MNP ASM ABW CUW SXM MAF PYF NCL TCA VGB PSE XKX".split())
# Alles valt op de maat van de muziek (scripts/make_phonk.py): elke reus landt op een nieuwe maat, Rusland op de tweede grote klap.
BPM = 130
TEL, MAAT, KLAP = 60 / BPM, 240 / BPM, 2.6          # seconden per tel en per maat, en de eerste grote klap
GROOT = {"USA": KLAP, "AUS": KLAP + MAAT, "CAN": KLAP + 2 * MAAT}   # seconde waarop de drie reuzen landen
VOL, KOMT, BOTST, EINDE = KLAP + 4 * MAAT, KLAP + 4.5 * MAAT, KLAP + 5 * MAAT, KLAP + 6 * MAAT
VLUCHT, DUUR = 0.45, 16.6
OUD = [0, 3.1, 5.3, 7.7, 12.7, 13.3, 14.5, 16.6, 19.8]   # tijden van de eerste versie: warp() zet een oude tijd om
NIEUW = [0, *GROOT.values(), VOL, KOMT, BOTST, EINDE, DUUR]


def warp(t):
    for a, b, c, d in zip(OUD, OUD[1:], NIEUW, NIEUW[1:]):
        if t <= b:
            return c + (d - c) * (t - a) / (b - a)
    return DUUR


def expand():
    gdp, land = globe.values({"indicator": "NY.GDP.PCAP.CD"}), globe.latest("AG.LND.TOTL.K2")
    iso = json.loads((ROOT / "data/iso3to2.json").read_text())
    order = sorted((k for k in gdp if k in land and k not in GEBIED), key=lambda k: -gdp[k][1])
    used, rows = 0.0, []
    for k in order:
        a = land[k][1] / 1e6
        if used + a > MOON:
            break
        used += a
        rows.append({"iso3": k, "c": iso[k].lower(), "gdp": gdp[k][1], "area": a, "full": used / MOON})
    stop = order[len(rows)]
    n = {r["iso3"]: i for i, r in enumerate(rows)}
    u, au, ca = n["USA"], n["AUS"], n["CAN"]

    def spread(a, b, t0, t1, p=1.0):
        for j, i in enumerate(range(a, b)):
            t = warp(t0 + (t1 - t0) * (j / max(1, b - a - 1)) ** p)
            rows[i]["t"] = round(KLAP + round((t - KLAP) / TEL * 4) * TEL / 4, 3)   # op de zestiende noot
    spread(0, u, 0.45, 2.5)
    spread(u + 1, au, 4.0, 4.7)
    spread(au + 1, ca, 5.9, 7.1)
    spread(ca + 1, len(rows), 8.5, 12.7, 0.8)
    for k, t in GROOT.items():
        rows[n[k]]["t"] = t
    room = MOON - used
    return {"landen": rows, "n": len(rows), "total": len(order), "full": used / MOON, "room": room, "frames": round(DUUR * FPS),
            "stop": {"iso3": stop, "c": iso[stop].lower(), "area": land[stop][1] / 1e6, "times": land[stop][1] / 1e6 / room},
            "left": len(order) - len(rows), "rest": [iso[k].lower() for k in order[len(rows):]], "rank": {k: i + 1 for i, k in enumerate(order)}, "vlucht": VLUCHT, "komt": KOMT, "botst": BOTST, "einde": EINDE, "vol": VOL}


def check(ep):
    """Lijst met fouten (leeg = goed). Beeld en kop zijn gemaakt voor deze volgorde: verandert die door nieuwe cijfers, dan stopt de aflevering."""
    x, e = expand(), []
    if [r["iso3"] for r in x["landen"] if r["area"] > 6] != ["USA", "AUS", "CAN"] or x["stop"]["iso3"] != "RUS":
        e.append(f"de volgorde van de reuzen klopt niet meer met het beeld (stop: {x['stop']['iso3']})")
    if x["landen"][-1]["t"] > VOL + .01 or not 40 <= x["n"] <= 90:
        e.append(f"{x['n']} landen passen; het beeld rekent op ongeveer 63")
    years = {y for k, (y, _) in globe.values({"indicator": "NY.GDP.PCAP.CD"}).items() if k in {r["iso3"] for r in x["landen"]}}
    if max(years) != 2025:
        e.append(f"de voetregel zegt 2025, de cijfers zijn van {sorted(years)}")
    return e


if __name__ == "__main__":
    x = expand()
    print(x["n"], "passen van", x["total"], f"| vol {x['full']:.1%} | stop {x['stop']} | India", x["rank"]["IND"])
    print(" ".join(f"{r['iso3']}@{r['t']}({r['full']:.1%})" for r in x["landen"]))
