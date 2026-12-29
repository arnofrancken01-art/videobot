"""Maakt een 3D-toren (format `stack3d`) op inwoners, zonder Claude. Regels: docs/BRAIN.md, "3D-hero".
Alle cijfers komen uit data/worldbank/SP.POP.TOTL.csv. De afloop is altijd spannend: 96 tot 99,4% of 101 tot 104%.

  python3 scripts/make_stack.py uit.json --toren us --groep europa --afloop niet
  python3 scripts/make_stack.py uit.json --toren bd --landen nz,au,sa,ca,gb        (zelf de landen kiezen)
"""
import argparse, itertools, json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from make_fit import load  # noqa: E402

TORENS = ["in", "cn", "us", "id", "pk", "ng", "br", "bd"]
# groep: (landen, "five ... countries" in de tekst). Alleen landen die veel kijkers kennen; geen Niger (klinkt als Nigeria).
GROEPEN = {
    "wereld": ("us id pk br ng bd ru mx jp eg ph vn ir tr de th gb fr za it es ca au nl kr co ar pl my sa".split(), "countries"),
    "europa": ("de gb fr it es pl ro nl be se pt gr ua ch at".split(), "European countries"),
    "azie": ("id pk bd jp ph vn ir th kr my sa np lk uz".split(), "Asian countries"),
    "afrika": ("ng et eg cd tz za ke sd ug dz ma gh ao mz".split(), "African countries"),
}
KENT = set("us in cn id pk br ng bd ru mx jp et ph eg cd vn ir tr de th gb tz fr za it ke co es ar ca ua dz ma pl gh sa pe my au np "
           "nl be se pt gr ch at dk fi no ie nz cr uy jm qa sg hu cu pa il ro cl lk kr my ae jo is mt lu".split())
AANTAL = {5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
MUZIEK = ["volatile-reaction", "clash-defiant", "galactic-rap", "hitman", "run-amok"]
RELATED = {"in": "lv001", "id": "lv003"}
# Titel en beschrijving in de taal van het torenland (alleen waar we die taal al gebruikten of de zin heel eenvoudig is).
TAAL = {
    "in": ("hi", "{n} देश बनाम भारत 🇮🇳: किसकी आबादी ज़्यादा है?", "{n} देशों की आबादी एक के ऊपर एक। क्या भारत फिर भी सबसे ऊंचा है? असली विश्व बैंक आंकड़े 2025। अगला देश कौन सा?"),
    "pk": ("ur", "پاکستان 🇵🇰 بمقابلہ {n} ممالک: کس کی آبادی زیادہ ہے؟", "{n} ممالک کی آبادی ایک کے اوپر ایک۔ کیا پاکستان پھر بھی سب سے اونچا ہے؟ ورلڈ بینک کے اصل اعداد و شمار 2025۔ اگلا ملک کون سا؟"),
    "id": ("id", "{n} negara vs Indonesia 🇮🇩: siapa lebih banyak penduduknya?", "Penduduk {n} negara ditumpuk jadi satu. Apakah Indonesia masih lebih tinggi? Data asli Bank Dunia 2025. Negara mana berikutnya?"),
    "br": ("pt", "{n} países vs Brasil 🇧🇷: quem tem mais gente?", "A população de {n} países, um em cima do outro. O Brasil ainda é mais alto? Dados reais do Banco Mundial, 2025. Qual país vem depois?"),
    "bd": ("bn", "{n}টি দেশ বনাম বাংলাদেশ 🇧🇩: কার জনসংখ্যা বেশি?", "{n}টি দেশের জনসংখ্যা একটির উপর আরেকটি। বাংলাদেশ কি তবুও সবচেয়ে উঁচু? বিশ্বব্যাংকের আসল তথ্য ২০২৫। পরের দেশ কোনটি?"),
}
emoji = lambda c: "".join(chr(0x1F1E6 + ord(x) - 97) for x in c)
zeg = lambda c, naam: {"cd": "Congo", "ae": "the Emirates"}.get(c, naam)


def landen():
    return {c: (round(v / 1e6, 1), naam) for v, c, naam in load("people")}


def verschil_land(alle, kloof, niet):
    """Het bekende land dat net iets groter is dan het verschil: dat maakt de uitslag tastbaar."""
    k = sorted((v, c) for c, (v, _) in alle.items() if c in KENT and c not in niet and kloof < v <= kloof * 1.8)
    return k[0][1] if k else None


def kies(toren, groep, afloop, vermijd=(), zaad=0):
    """De beste landenset: spannend, bekend laatste land, verschil tastbaar, en niet te gelijk aan eerdere torens (vermijd)."""
    alle, doel = landen(), landen()[toren][0]
    pool = [c for c in GROEPEN[groep][0] if c in alle and c != toren and alle[c][0] < doel]
    if len(pool) > 17:  # te veel combinaties: neem er een wisselende greep uit, met altijd de grootste vier
        groot = sorted(pool, key=lambda c: -alle[c][0])[:4]
        pool = groot + random.Random(zaad).sample([c for c in pool if c not in groot], 13)
    laag, hoog = (0.96, 0.994) if afloop == "niet" else (1.01, 1.04)
    goed = []
    for n in (5, 6, 7, 8, 9, 10):
        for combi in itertools.combinations(pool, n):
            deel = sum(alle[c][0] for c in combi) / doel
            if laag <= deel <= hoog:
                if any(len(set(combi) & set(v)) / len(set(combi) | set(v)) > 0.6 for v in vermijd):
                    continue
                anker = verschil_land(alle, abs(deel - 1) * doel, {toren, *combi})
                if anker:
                    goed.append((sorted(combi, key=lambda c: alle[c][0]), anker, deel))
        if len(goed) > 4000:
            break
    if not goed:
        return None
    # Het liefst een groot laatste blok (dat is de klap) en een klein verschil.
    goed.sort(key=lambda g: -(alle[g[0][-1]][0] / doel) + 4 * abs(g[2] - 1) + 0.02 * len(g[0]))
    return random.Random(zaad).choice(goed[:25])[0]


def maak(toren, codes, groep="wereld", zaad=0, slot="14:30", deel=None):
    alle, r = landen(), random.Random(zaad)
    codes = sorted(codes, key=lambda c: alle[c][0])
    hoog, naam = alle[toren]
    som = sum(alle[c][0] for c in codes)
    wel, n = som > hoog, len(codes)
    anker = verschil_land(alle, abs(som - hoog), {toren, *codes})
    if not anker:
        raise ValueError("geen bekend land dat net groter is dan het verschil; kies andere landen")
    soort = GROEPEN[groep][1]
    eerste = [zeg(c, alle[c][1]).replace("the ", "").split()[0] for c in codes]
    at = [w if eerste.count(w) == 1 else zeg(c, alle[c][1]).split()[-1] for w, c in zip(eerste, codes)]
    blok = [{"flag": c, "label": alle[c][1] if len(alle[c][1]) < 13 else alle[c][1][:12], "value": alle[c][0], "at": a} for c, a in zip(codes, at)]
    met_the = lambda c: "the Philippines" if c == "ph" else "the Netherlands" if c == "nl" else zeg(c, alle[c][1])
    zin = lambda cs: " ".join(f"{zeg(c, alle[c][1])[0].upper()}{zeg(c, alle[c][1])[1:]}." for c in cs)
    segs = [{"scene": "stack3d", "text": f"{r.choice(['Can', 'Do'])} {AANTAL[n]} {soort} outnumber {naam}?", "props": {}}]
    rij, rijb = codes[:-1], blok[:-1]
    knip = len(rij) if len(rij) <= 6 else (len(rij) + 1) // 2
    tonen = ["Counting up fast, each name bigger than the last.", "Even faster, getting nervous and excited."]
    for i, (a, b) in enumerate([(0, knip), (knip, len(rij))]):
        if a < b:
            segs.append({"scene": "stack3d", "text": zin(rij[a:b]), "props": {"tone": tonen[i], "drops": rijb[a:b]}})
    segs.append({"scene": "stack3d", "text": f"And now, all of {met_the(codes[-1])}!", "props": {"tone": "Huge build-up, almost shouting.", "drops": [blok[-1]]}})
    a = zeg(anker, alle[anker][1])
    segs.append({"scene": "stack3d", "text": f"They did it! By less than one {a}!" if wel else f"So close! Short by less than one {a}.",
                 "props": {"reveal": True, "tone": "Disbelief, laughing."}})
    segs.append({"scene": "stack3d", "text": r.choice(["So who would you add?", "So who could beat it?", "So which country is next?"]), "props": {}})
    kop = f"{n} countries vs *{naam}*"
    if len(kop) - 2 > 24:
        kop = f"{n} nations vs *{naam}*"
    staart = f" (Part {deel})" if deel else ""
    titel = f"{n} {soort} vs {naam} {emoji(toren)}: who has more people?{staart}"
    if len(titel) > 62:
        titel = f"{n} countries vs {naam} {emoji(toren)}: who has more people?{staart}"
    if len(titel) > 62:
        titel = f"{n} countries vs {naam} {emoji(toren)}: who is taller?{staart}"
    namen = [met_the(c) for c in codes]
    ep = {"id": "h000", "format": "stack3d", "hook_type": "challenge", "slot": slot}
    if toren in RELATED:
        ep["related"] = RELATED[toren]
    ep |= {
        "title": titel, "headline": kop, "topic": "Population in 3D",
        "description": f"We stacked the people of {AANTAL[n]} {soort} on top of each other: {', '.join(namen[:-1])} and {namen[-1]}. "
                       f"Is {naam} still taller? All heights are to scale. Which country should go on the stack next?",
        "tags": [f"{naam.lower()} population", *[f"{naam.lower()} vs {alle[c][1].lower()}" for c in codes[::-1][:3]], "population comparison", "country comparison", "3d comparison"],
        "hashtags": [naam.lower().replace(" ", ""), "population", "countrycomparison"],
        "source": "World Bank, World Development Indicators: population 2025 (SP.POP.TOTL), data.worldbank.org",
        "voice": "am_michael", "music": MUZIEK[zaad % len(MUZIEK)], "gap": 0.04, "cover": {"flags": [toren]},
        "indicator": "SP.POP.TOTL", "year": 2025, "hero": {"flag": toren, "label": naam, "value": hoog}}
    if deel:
        ep["cover"]["badge"] = f"PART {deel}"
    if toren in TAAL:
        taal, t, d = TAAL[toren]
        ep["localizations"] = {taal: {"title": t.format(n=n), "description": d.format(n=n)}}
    ep["segments"] = segs
    return ep


def zonder_dubbele_titel(toren, codes, groep, zaad):
    """Bestaat de titel al, dan wordt het deel 2, 3 enzovoort: twee video's met dezelfde titel lijken op spam."""
    titels = {json.loads(p.read_text())["title"] for m in ("episodes", "series/stack", "series/remake") for p in (ROOT / m).glob("*.json")}
    ep = maak(toren, codes, groep, zaad)
    for deel in range(2, 50):
        if ep["title"] not in titels:
            break
        ep = maak(toren, codes, groep, zaad, deel=deel)
    return ep


def schrijf(ep, pad):
    Path(pad).parent.mkdir(parents=True, exist_ok=True)
    Path(pad).write_text(json.dumps(ep, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("uit")
    p.add_argument("--toren", required=True, choices=TORENS)
    p.add_argument("--groep", default="wereld", choices=GROEPEN)
    p.add_argument("--afloop", default="niet", choices=["wel", "niet"])
    p.add_argument("--landen", default="", help="landcodes, bv. nz,au,ca")
    p.add_argument("--zaad", type=int, default=0)
    p.add_argument("--deel", type=int)
    a = p.parse_args()
    codes = a.landen.split(",") if a.landen else kies(a.toren, a.groep, a.afloop, zaad=a.zaad)
    if not codes:
        sys.exit("Geen landen gevonden die spannend genoeg zijn; kies een andere groep of afloop.")
    Path(a.uit).unlink(missing_ok=True)  # het oude bestand telt niet mee als dubbele titel
    ep = maak(a.toren, codes, a.groep, a.zaad, deel=a.deel) if a.deel else zonder_dubbele_titel(a.toren, codes, a.groep, a.zaad)
    schrijf(ep, a.uit)
    print(ep["title"], "|", " ".join(s["text"] for s in ep["segments"]))
