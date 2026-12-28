"""Controleer een episode-bestand voor het naar de render gaat.
Gebruik: python3 scripts/validate.py episodes/ep002.json
Stopt met een duidelijke fout als iets niet klopt.
"""
import json, re, sys
from pathlib import Path

NEW = ["truefalse", "choice", "clues", "thennow", "dots", "podium", "battle", "ticker", "receipt", "bubbles", "truesize", "worldsplit"]
SCENES = {"hook", "rank", "versus", "bars", "bignumber", "line", "outro", "quiz", "race", "grid", "photo", "chat", *NEW}
FORMATS = {"countdown", "quiz", "race", "story", "facts", "tale", "chat", *NEW}
FLAGS = {f.stem for f in (Path(__file__).resolve().parent.parent / "public/flags").glob("*.svg")}
ICONS = {None, "burger", "globe", "house", "clock", "coin"}
errors, warnings = [], []
norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
path = Path(sys.argv[1])
ep = json.loads(path.read_text())

if ep.get("long"):  # lange video: eigen, lichte controle (regels in docs/LONG.md)
    segs = ep.get("segments", [])
    words = sum(len(s.get("text", "").split()) for s in segs)
    for key in ("id", "title", "headline", "description", "source", "segments", "hashtags"):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    th = ep.get("thumb")  # eigen thumbnail, verplicht vanaf lv007
    if int(re.sub(r"\D", "", path.stem) or 0) >= 7 and not th:
        errors.append("veld 'thumb' ontbreekt: {text, left {flag, mood, size}, right {flag, mood, size}} (zie docs/LONG.md)")
    if th:
        if not 1 <= len(th.get("text", "").replace("*", "").split()) <= 4 or len(th.get("text", "").replace("*", "")) > 22:
            errors.append("thumb.text: 1 tot 4 woorden, max. 22 tekens")
        for k in ("left", "right"):
            if th.get(k, {}).get("flag") not in FLAGS:
                errors.append(f"thumb.{k}: onbekende vlag")
    if not 330 <= words <= 1400:
        errors.append(f"{words} woorden; een lange video heeft er 330 tot 1400 (ca. 2 tot 9 minuten)")
    if segs and segs[-1].get("scene") != "outro":
        errors.append("laatste segment moet scene 'outro' zijn")
    if len([s for s in segs if s.get("props", {}).get("chapter")]) < 4:
        errors.append("minstens 4 hoofdstukken (prop 'chapter') nodig")
    for i, s in enumerate(segs):
        if s.get("scene") not in SCENES:
            errors.append(f"segment {i + 1}: onbekende scene '{s.get('scene')}'")
        if len(s.get("text", "").split()) > 22:
            warnings.append(f"segment {i + 1}: lange zin, splitsen houdt het tempo hoog")
        def flags_in(v):
            if isinstance(v, dict):
                for k, x in v.items():
                    if k == "flag" and x not in FLAGS:
                        errors.append(f"segment {i + 1}: onbekende vlag '{x}'")
                    flags_in(x)
            elif isinstance(v, list):
                for x in v:
                    flags_in(x)
        flags_in(s.get("props", {}))
        st = s.get("props", {}).get("stat")
        if s.get("scene") == "battle" and st and not all(isinstance(st.get(k), (int, float)) for k in ("a", "b")):
            errors.append(f"segment {i + 1}: stat heeft getallen a en b nodig")
    for w in warnings:
        print("LET OP:", w)
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    print(f"OK (lange video): {len(segs)} segmenten, {words} woorden, ca. {words / 2.7 / 60:.1f} min")
    sys.exit(0)

if ep.get("format") == "fit":  # reeks "How many countries fit in ...?" (docs/BRAIN.md, "De reeks")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import make_fit
    for key in ("id", "title", "headline", "description", "source", "hashtags", "hook_type", "slot", "music", "measure", "question", "voiceless", "fit", "segments"):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    got = ep.get("fit", {})
    real = make_fit.solve(got.get("flag"), ep["measure"]) if ep.get("measure") in make_fit.MEASURES and got.get("flag") in FLAGS else None
    if not real:
        errors.append("measure (area, people of money) of fit.flag klopt niet, of alle landen passen erin")
    else:
        if json.loads(json.dumps(real)) != {k: got.get(k) for k in real}:
            errors.append("fit: de landen of cijfers wijken af van data/worldbank; maak het bestand opnieuw met scripts/make_fit.py")
        if (got.get("indicator"), got.get("year")) != (make_fit.MEASURES[ep["measure"]]["indicator"], make_fit.MEASURES[ep["measure"]]["year"]):
            errors.append("fit: indicator of year hoort niet bij measure")
        if real["next"][1] not in ep["segments"][-1]["text"]:
            errors.append(f"de laatste zin noemt het land dat niet past ({real['next'][1]})")
        if not real["items"] or not all((Path(__file__).resolve().parent.parent / f"public/flags/{c}.svg").exists() for c, *_ in [*real["items"], real["next"]]):
            errors.append("er ontbreekt een vlag in public/flags")
        if re.search(rf"\b{len(real['items'])}\b", ep.get("title", "") + ep.get("headline", "") + ep.get("description", "")):
            errors.append("het antwoord staat al in titel, kop of beschrijving; dat is de spanning")
    if ep.get("voice") != "am_fenrir":
        errors.append("voice is am_fenrir (vaste stem van de reeks, keuze van Arno)")
    if len(ep.get("title", "")) > 70:
        errors.append("title: max. 70 tekens")
    if not ep.get("title", "").startswith("How many countries fit"):
        errors.append("title begint met 'How many countries fit' (vaste vraag van de reeks)")
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    print(f"OK (reeks): {len(got['items'])} landen in {got['label']} ({got['total'] / got['size']:.1%} vol), {'zonder stem' if ep['voiceless'] else 'met Fenrir'}")
    sys.exit(0)

if ep.get("format") == "moon":  # landen op de maan (docs/NICHE.md, recept 2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import moon
    for key in ("id", "title", "headline", "description", "source", "hashtags", "tags", "hook_type", "slot", "music", "question", "voiceless"):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    if ep.get("id") != path.stem or not re.fullmatch(r"m\d{3}", path.stem):
        errors.append("id is gelijk aan de bestandsnaam: mNNN")
    if len(ep.get("title", "")) > 70:
        errors.append("title: max. 70 tekens")
    if not (moon.ROOT / f"public/music/{ep.get('music')}.mp3").exists():
        errors.append("music: onbekend nummer")
    errors += moon.check(ep)
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    x = moon.expand()
    print(f"OK (maan): {x['n']} van {x['total']} landen passen, {x['full']:.0%} vol, {x['frames'] / 30:.1f} s")
    sys.exit(0)

if ep.get("format") == "globe":  # wereldbol met torens (docs/BRAIN.md, "De wereldbol")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import globe
    for key in ("id", "title", "headline", "description", "source", "hashtags", "tags", "hook_type", "slot", "music", "question", "voiceless", "globe"):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    if ep.get("id") != path.stem or not re.fullmatch(r"g\d{3}", path.stem):
        errors.append("id is gelijk aan de bestandsnaam: gNNN")
    if len(ep.get("title", "")) > 70:
        errors.append("title: max. 70 tekens")
    if "YOUR" not in ep.get("title", ""):
        errors.append("title bevat YOUR: de kijker moet zijn eigen land zoeken")
    if not (Path(__file__).resolve().parent.parent / f"public/music/{ep.get('music')}.mp3").exists():
        errors.append("music: onbekend nummer (zie src/music.json)")
    errors += globe.check(ep)
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    x = globe.expand(ep)
    print(f"OK (wereldbol): {len(x['landen'])} landen, {x['frames'] / 30:.1f} s, slot: {' '.join(x['end'])}")
    sys.exit(0)

if ep.get("format") == "stack3d":  # 3D-hero: eigen controle (regels in docs/BRAIN.md, "3D-hero")
    import csv
    root = Path(__file__).resolve().parent.parent
    segs, hero = ep.get("segments", []), ep.get("hero", {})
    for key in ("id", "title", "headline", "description", "source", "hashtags", "hook_type", "slot", "music", "hero", "indicator", "year"):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    if len(ep.get("headline", "").replace("*", "")) > 24 or " vs " not in ep.get("headline", ""):
        errors.append("headline: max. 24 tekens en met ' vs ' erin (bv. '10 countries vs *India*')")
    drops = [d for s in segs for d in s.get("props", {}).get("drops", [])]
    if not 5 <= len(drops) <= 10:
        errors.append(f"5 tot 10 blokken (drops) nodig (nu {len(drops)})")
    if [d["value"] for d in drops] != sorted(d["value"] for d in drops):
        errors.append("drops van klein naar groot: de spanning stijgt tot het laatste blok")
    if len(segs) < 4 or sum(1 for s in segs if s.get("props", {}).get("reveal")) != 1 or not segs[-2].get("props", {}).get("reveal"):
        errors.append("het voorlaatste segment heeft props.reveal = true, het laatste is de slotvraag")
    words = sum(len(s.get("text", "").split()) for s in segs)
    if not 18 <= words <= 36:
        errors.append(f"{words} woorden; 18 tot 36 (10 tot 14 seconden)")
    for s in segs:
        for d in s.get("props", {}).get("drops", []):
            if not any(norm(w).startswith(norm(d["at"])) for w in s["text"].split()):
                errors.append(f"woord '{d['at']}' staat niet in de tekst van zijn segment")
        if re.search(r"\d", s.get("text", "")):
            errors.append("schrijf getallen voluit in de gesproken tekst")
    iso = {v: k for k, v in json.loads((root / "data/iso3to2.json").read_text()).items()}
    if ep.get("indicator") not in ("SP.POP.TOTL", "AG.LND.TOTL.K2"):
        errors.append("indicator: SP.POP.TOTL (inwoners) of AG.LND.TOTL.K2 (oppervlakte), beide in miljoenen; andere cijfers mag je niet optellen")
    src = root / f"data/worldbank/{ep.get('indicator')}.csv"
    if not src.exists():
        errors.append(f"onbekende indicator '{ep.get('indicator')}'")
    else:
        real = {r["iso3"]: float(r["value"]) for r in csv.DictReader(src.open()) if r["year"] == str(ep.get("year")) and r["value"]}
        for d in [hero, *drops]:
            if d.get("flag") not in FLAGS:
                errors.append(f"onbekende vlag '{d.get('flag')}'")
            v = real.get(iso.get(d.get("flag"), ""), 0) / 1e6
            if abs(v - d.get("value", 0)) > (0.0006 if str(ep.get("indicator")).startswith("AG.LND") else max(0.06, v * 0.001)):
                errors.append(f"{d.get('label')}: {d.get('value')} klopt niet met de data ({v:.4g} miljoen)")
    total = sum(d["value"] for d in drops)
    share = total / hero.get("value", 1)
    if not (0.9 <= share < 0.995 or 1.01 <= share <= 1.06):
        errors.append(f"de stapel is {share:.1%} van de toren; mik op 90 tot 99% (net niet) of 101 tot 106% (net wel)")
    if drops and total - drops[-1]["value"] >= hero.get("value", 1):
        errors.append("de stapel is al voor het laatste blok hoger dan de toren; dan is de spanning weg")
    # De uitslag moet onzeker blijven: nooit drie keer na elkaar dezelfde afloop (vanaf h011; h001-h010 waren allemaal "net niet").
    number = re.fullmatch(r"h(\d+)", str(ep.get("id")))
    if number and int(number[1]) > 10:
        before = []
        for p in sorted((root / "episodes").glob("h[0-9]*.json")):
            other = json.loads(p.read_text())
            if other.get("format") == "stack3d" and p.stem < ep["id"]:
                stack = sum(d["value"] for s in other["segments"] for d in s.get("props", {}).get("drops", []))
                before.append(stack > other["hero"]["value"])
        if before[-2:] == [share > 1] * 2:
            errors.append(f"de laatste twee vergelijkingen eindigden ook op \"net {'wel' if share > 1 else 'niet'}\"; laat deze op \"net {'niet' if share > 1 else 'wel'}\" eindigen")
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    print(f"OK (3D): {len(drops)} blokken, stapel {total / hero['value']:.1%} van {hero['label']}, {words} woorden")
    sys.exit(0)

if ep.get("format") == "story3d":  # 3D-verhaal: eigen controle (regels in docs/BRAIN.md, "3D-verhaal")
    import csv
    root = Path(__file__).resolve().parent.parent
    fixed = json.loads((root / "data/cast.json").read_text())  # de vaste groep van zes
    segs, cast = ep.get("segments", []), {c.get("id"): {**fixed.get(c.get("id"), {}), **c} for c in ep.get("cast", [])}
    for key in ("id", "title", "headline", "description", "source", "sources", "hashtags", "hook_type", "slot", "music", "cast") + (("kind",) if path.stem > "h002" else ()):
        if key not in ep:
            errors.append(f"veld '{key}' ontbreekt")
    if len(ep.get("headline", "").replace("*", "")) > 26:
        errors.append("headline: max. 26 tekens")
    if len([x for x in ep.get("sources", []) if "http" in x or "data/" in x]) < 2:
        errors.append("sources: minstens 2 bronnen (link of data-bestand) die je zelf geopend hebt")
    if len(cast) != 2 or any(c.get("flag") not in FLAGS or not c.get("voice") or not 0.8 <= c.get("size", 0) <= 2.4 or "at" not in c for c in cast.values()):
        errors.append("cast: precies 2 personages, elk {id, size (0.8 tot 2.4), at}; buiten de vaste groep (data/cast.json) ook flag, name en voice")
    if path.stem > "h002":
        if not set(cast) & set(fixed):
            errors.append(f"cast: minstens 1 land uit de vaste groep ({', '.join(k for k in fixed if k != '_uitleg')})")
        if ep.get("kind") not in ("funny", "underdog", "history"):
            errors.append("kind: funny (grappige ruzie), underdog (van niets naar rijk) of history (vreemde geschiedenis)")
    if ep.get("stage", "isle") not in ("isle", "land", "split") or ep.get("ground", "grass") not in ("grass", "snow", "sand") or ep.get("decor", "town") not in ("town", "forest", "none"):
        errors.append("stage = isle, land of split; ground = grass, snow of sand; decor = town, forest of none")
    words = sum(len(s.get("text", "").split()) for s in segs)
    if not 45 <= words <= 85 or not 7 <= len(segs) <= 13:
        errors.append(f"{words} woorden in {len(segs)} shots; een verhaal heeft er 45 tot 85 (20 tot 32 seconden) in 7 tot 13 shots")
    if segs and len(segs[0].get("text", "").split()) > 6:
        errors.append("de eerste zin is max. 6 woorden: val midden in de ruzie binnen")
    if sum(1 for s in segs if s.get("props", {}).get("who")) < 3:
        errors.append("minstens 3 shots waarin een personage zelf praat (props.who)")
    ACTS = {"kick": ("who", "target", "to"), "launch": ("who", "target"), "go": ("who", "to"), "cry": ("who",), "tv": ("who",), "shades": ("who",),
            "coins": ("stacks",), "factories": (), "ships": (), "towers": (), "warships": (),
            "grow": ("who", "to"), "prop": ("kind",), "pass": ("kind", "who", "target")}
    KINDS = {"pig", "panda", "flag", "tents", "gold", "moneybag", "bottle", "teapot", "plant", "crate", "island"}
    props_used = {a.get("kind") for s in segs for a in s.get("props", {}).get("do", []) if a.get("act") == "prop"}
    SHOTS = {"duo", "follow", "tv", "close", "island", "city", "wide", "meet"}
    iso = {v: k for k, v in json.loads((root / "data/iso3to2.json").read_text()).items()}

    def latest(indicator):
        """Laatste cijfer per land voor een indicator van de Wereldbank."""
        f = root / f"data/worldbank/{indicator}.csv"
        if not f.exists():
            errors.append(f"onbekende indicator '{indicator}'")
            return {}
        return {r["iso3"]: float(r["value"]) for r in csv.DictReader(f.open()) if r["value"]}
    for i, s in enumerate(segs):
        p, where = s.get("props", {}), f"shot {i + 1}"
        said = [norm(w) for w in s.get("text", "").split()]
        kind, _, target = p.get("shot", "").partition(":")
        if kind == "prop":
            if target not in props_used:
                errors.append(f"{where}: 'prop:{target}' toont een voorwerp dat met do/prop in beeld kwam")
        elif kind not in SHOTS or (kind in ("follow", "tv", "close") and target not in cast):
            errors.append(f"{where}: shot is duo, island, city, wide, meet, of follow/tv/close met een personage (bv. 'close:sg')")
        if p.get("who") and (p["who"] not in cast or len(said) > 8):
            errors.append(f"{where}: who moet in cast staan en een personage zegt max. 8 woorden")
        if len(said) > 18:
            errors.append(f"{where}: max. 18 woorden per shot, splits de zin")
        if re.search(r"\d", s.get("text", "")):
            errors.append(f"{where}: schrijf getallen voluit in de gesproken tekst")
        for cid, m in p.get("mood", {}).items():
            if cid not in cast or m not in ("neutral", "happy", "angry", "smug", "shocked", "sad"):
                errors.append(f"{where}: mood = {{personage: neutral, happy, angry, smug, shocked of sad}}")
        for a in [*p.get("do", []), {"act": "big", "at": p.get("at")}]:
            if a["act"] != "big" and (a["act"] not in ACTS or any(k not in a for k in ACTS[a["act"]])):
                errors.append(f"{where}: actie {a} klopt niet; kies uit {ACTS}")
            if a.get("at") and not any(w.startswith(norm(a["at"])) for w in said):
                errors.append(f"{where}: woord '{a['at']}' staat niet in de tekst")
            if a["act"] in ("prop", "pass") and (a.get("kind") not in KINDS or (a.get("kind") == "flag" and a.get("flag") not in FLAGS)):
                errors.append(f"{where}: kind is een van {sorted(KINDS)}; bij flag ook een vlagcode in 'flag'")
            if a["act"] == "coins" and a.get("indicator") and not a.get("label"):
                errors.append(f"{where}: coins met een eigen indicator heeft ook 'label' nodig (staat onderaan in beeld)")
            real = latest(a.get("indicator", "NY.GDP.PCAP.CD")) if a.get("stacks") else {}
            for q in a.get("stacks", []):
                v = real.get(iso.get(cast.get(q.get("who"), {}).get("flag"), ""), 0) / a.get("scale", 1)
                if abs(v - q.get("value", 0)) > max(0.6 * 10 ** -a.get("digits", 0), 1 if not a.get("indicator") else 0):
                    errors.append(f"{where}: {q} klopt niet met data/worldbank/{a.get('indicator', 'NY.GDP.PCAP.CD')}.csv ({v:.4g})")
    if errors:
        sys.exit("FOUT:\n- " + "\n- ".join(errors))
    print(f"OK (3D-verhaal): {len(segs)} shots, {words} woorden, ca. {words / 2.6:.0f} s")
    sys.exit(0)

for key in ("id", "title", "source", "segments", "hashtags", "format"):
    if key not in ep:
        errors.append(f"veld '{key}' ontbreekt")
segs = ep.get("segments", [])
fmt = ep.get("format")
if fmt not in FORMATS:
    errors.append(f"format moet een van {sorted(FORMATS)} zijn")
SHORTFMT = fmt == "worldsplit"  # één beeld + vraag, 5 tot 12 seconden: een lus die mensen twee keer bekijken
if not (2 if SHORTFMT else 3) <= len(segs) <= 10:
    errors.append(f"{len(segs)} segmenten; mik op 4 tot 9")
words = sum(len(s.get("text", "").split()) for s in segs)
pauses = sum(float(s.get("props", {}).get("pause", 0)) for s in segs)
secs = words / 2.8 + pauses  # ruwe schatting van de duur
if SHORTFMT and not 8 <= words <= 35:
    errors.append(f"{words} woorden; worldsplit is kort: 8 tot 35 woorden (5 tot 12 seconden)")
elif fmt in ("tale", "chat"):
    if not 40 <= words <= 110:
        errors.append(f"tale: {words} woorden; een verhaal heeft er 50 tot 110 (20 tot 40 seconden)")
elif not SHORTFMT and (words < (14 if fmt == "truesize" else 25) or secs > 30):
    errors.append(f"{words} woorden + {pauses:.1f} s denktijd = ca. {secs:.0f} s; mik op 10 tot 25 seconden (max. 30)")
scenes = [s.get("scene") for s in segs]
if segs and scenes[0] in ("outro", "rank", "bignumber", "line", "bars", "race"):
    errors.append("eerste segment moet meteen iets sterks tonen: 'hook' of de hoofdscene van het format")
if segs and scenes[-1] != "outro" and not (fmt == "tale" and scenes[-1] == "photo") and not (fmt == "chat" and scenes[-1] == "chat"):
    errors.append("laatste segment moet scene 'outro' zijn")
if segs and len(segs[-1].get("text", "").split()) > 12:
    errors.append("outro: maximaal 12 woorden (één korte vraag die terugloopt naar de eerste zin, zonder 'Follow for more')")

if segs and "follow for more" in segs[-1].get("text", "").lower():
    errors.append("outro: geen 'Follow for more'; eindig op de vraag aan de kijker")
head = ep.get("headline", "").replace("*", "")
if not head:
    errors.append("veld 'headline' ontbreekt: de vraag van de video in max. 28 tekens, het eerste wat de scroller ziet")
elif len(head) > 28:
    errors.append(f"headline is {len(head)} tekens; maximaal 28 (reuzenletters op het eerste beeld)")
elif "*" not in ep.get("headline", ""):
    warnings.append("headline: zet het belangrijkste woord tussen *sterretjes* (wordt geel)")
# Drie per dag: elk krijgt een uur om openbaar te zetten en een soort opening (vanaf ep037 verplicht).
SLOTS, HOOKS = ("07:30", "14:30", "17:30"), ("claim", "question", "number", "you", "challenge")
new_ep = (m0 := re.fullmatch(r"ep(\d+)", path.stem)) and int(m0.group(1)) >= 37
if "slot" in ep or new_ep:
    if ep.get("slot") not in SLOTS:
        errors.append(f"veld 'slot' moet een van {SLOTS} zijn (uur waarop Arno hem openbaar zet, Belgische tijd)")
if "hook_type" in ep or new_ep:
    if ep.get("hook_type") not in HOOKS:
        errors.append(f"veld 'hook_type' moet een van {HOOKS} zijn")
badge = (ep.get("cover") or {}).get("badge")
if badge is not None and (not isinstance(badge, str) or len(badge) > 12):
    errors.append("cover.badge: korte tekst, max. 12 tekens (bv. 'PART 2')")
if fmt == "countdown" and new_ep:
    warnings.append("countdown haalde 8 keer een mediaan van 24 views; kies liever quiz of bubbles (zie state/insights.md)")
if len(ep.get("title", "")) > 60:
    warnings.append("title is langer dan 60 tekens; in de Shorts-feed wordt hij dan afgekapt")

# Afwisseling: niet hetzelfde format als de vorige aflevering.
m = re.fullmatch(r"ep(\d+)", path.stem)
if m and fmt in FORMATS:
    for k in (1,):
        prev_path = path.parent / f"ep{int(m.group(1)) - k:03d}.json"
        if prev_path.exists() and json.loads(prev_path.read_text()).get("format", "countdown") == fmt:
            errors.append(f"afwisseling: {prev_path.name} was ook format '{fmt}'; kies een ander format")

ranks = [s.get("props", {}).get("rank") for s in segs if s.get("scene") == "rank" and s.get("props", {}).get("rank")]
rank_idx = [i for i, s in enumerate(segs) if s.get("scene") == "rank"]
if fmt == "countdown":
    if ranks not in ([5, 4, 3, 2, 1], [3, 2, 1]):
        errors.append(f"countdown: de rank-segmenten tellen af 3, 2, 1 of 5, 4, 3, 2, 1 (nu {ranks})")
    if scenes[0] != "hook":
        errors.append("countdown begint met scene 'hook'")
    if rank_idx and (rank_idx[0] > 1 or rank_idx != list(range(rank_idx[0], rank_idx[-1] + 1))):
        errors.append("countdown: de aftelling begint meteen na de hook en loopt zonder onderbreking")
elif ranks:
    errors.append(f"scene 'rank' hoort alleen bij format 'countdown'")
if fmt == "quiz":
    rounds = sum(1 for s in segs if s.get("scene") == "quiz" and s.get("props", {}).get("options"))
    if not 2 <= rounds <= 3:
        errors.append(f"quiz: 2 of 3 rondes (nu {rounds})")
    if scenes[0] != "quiz":
        errors.append("quiz begint meteen met de eerste vraag (scene 'quiz'), zonder aparte hook")
if fmt in NEW:
    if fmt not in scenes:
        errors.append(f"format '{fmt}' heeft scene '{fmt}' nodig")
    elif scenes[0] not in (fmt, "hook"):
        errors.append(f"format '{fmt}' begint met scene '{fmt}' (of een korte hook)")
    mine = [s.get("props", {}) for s in segs if s.get("scene") == fmt]
    n = lambda key: sum(1 for q in mine if key in q)
    need = {"truefalse": ("statement", 1, 3), "choice": ("question", 1, 2), "clues": ("clue", 2, 4), "thennow": ("then", 1, 3),
            "dots": ("part", 2, 6), "podium": ("place", 3, 3), "battle": ("stat", 3, 4), "ticker": ("item", 1, 3),
            "receipt": ("line", 2, 5), "bubbles": ("item", 2, 4), "truesize": ("item", 2, 7), "worldsplit": ("ref", 1, 1)}[fmt]
    if not need[1] <= n(need[0]) <= need[2]:
        errors.append(f"{fmt}: {need[1]} tot {need[2]} segmenten met '{need[0]}' (nu {n(need[0])})")
if fmt == "podium" and [q.get("place") for q in (s.get("props", {}) for s in segs) if "place" in q] != [3, 2, 1]:
    errors.append("podium: de volgorde is place 3, dan 2, dan 1")
# Hook-regels (onderzoek 2026-11-30): vanaf ep058 geen lege openers en bij weetjes de clou als headline.
if (m2 := re.fullmatch(r"ep(\d+)", path.stem)) and int(m2.group(1)) >= 58 and segs:
    first = segs[0].get("text", "").strip().lower()
    for bad in ("did you know", "here are", "today", "let's", "in this video", "welcome", "have you ever"):
        if first.startswith(bad):
            errors.append(f"hook: de eerste zin begint met '{bad}'; begin meteen met de clou (zie BRAIN, De hook)")
    zin = re.split(r"(?<=[.!?])\s", first)[0]
    if len(zin.split()) > 10:
        errors.append(f"hook: de eerste zin heeft {len(zin.split())} woorden; max. 10, liefst 8")
    if fmt == "facts" and "sounds fake" in ep.get("headline", "").lower():
        errors.append("facts: de headline is het eerste weetje zelf ('Indonesia has *real dragons*'), niet 'sounds fake'")
if fmt == "chat":
    # Landen als personages die met elkaar praten (zie BRAIN, "Landen als personages").
    cast = {c.get("id"): c for c in ep.get("cast", [])}
    if not 2 <= len(cast) <= 3 or any(not c.get("voice") or c.get("flag", c.get("id")) not in FLAGS for c in cast.values()):
        errors.append("chat: cast met 2 of 3 personages, elk {id, flag, name, voice}; de vlag moet in public/flags staan")
    if any(sc != "chat" for sc in scenes):
        errors.append("chat: alle segmenten hebben scene 'chat'")
    for i, q in enumerate(segs):
        pr = q.get("props", {})
        if pr.get("who") not in cast:
            errors.append(f"chat segment {i + 1}: props.who moet een id uit cast zijn")
        for k in ("mood", "react"):
            if pr.get(k) and pr[k] not in ("neutral", "happy", "angry", "smug", "shocked", "sad"):
                errors.append(f"chat segment {i + 1}: {k} is neutral, happy, angry, smug, shocked of sad")
        if len(q.get("text", "").split()) > 12:
            errors.append(f"chat segment {i + 1}: max. 12 woorden per beurt (past in de tekstballon); kort en snel heen en weer")
    if len({q.get("props", {}).get("who") for q in segs}) < 2:
        errors.append("chat: minstens twee personages praten")
    if sum(1 for q in segs if q.get("props", {}).get("source")) < 2:
        errors.append("chat: minstens 2 segmenten met source {wiki, check}: elk cijfer wordt op Wikipedia gecontroleerd")
    if sum(1 for q in segs if q.get("props", {}).get("twist")) > 1:
        errors.append("chat: hoogstens één twist")
    if segs and ep.get("id", "ep000") >= "ep079":
        last = segs[-1].get("text", "")
        if "?" not in last or "comment" not in last.lower() or len(last.split()) > 10:
            errors.append("chat: de laatste beurt is alleen de slotvraag aan de kijker, max. 10 woorden, met '?' en 'comment' (bv. 'So who won? India or China? Comment below!')")
if fmt == "tale":
    # Verhaal met echte foto's: koude opening op het straffste moment, vraag, 3-5 stappen, één wending, slot dat terugloopt.
    if any(sc not in ("photo", "outro") for sc in scenes) or scenes[0] != "photo":
        errors.append("tale: alleen scenes 'photo' (en eventueel een 'outro' op het einde), en de eerste is een foto")
    if not 5 <= scenes.count("photo") <= 9:
        errors.append(f"tale: 5 tot 9 foto's (een nieuw beeld elke 3 tot 5 seconden; nu {scenes.count('photo')})")
    if sum(1 for q in segs if q.get("props", {}).get("twist")) != 1:
        errors.append("tale: precies één segment met props.twist = true (de wending, op ongeveer twee derde)")
    if sum(1 for q in segs if q.get("props", {}).get("source")) < 2:
        errors.append("tale: minstens 2 segmenten met source {wiki, check}: de render controleert het verhaal op Wikipedia")
    if ep.get("mood") != "tense":
        warnings.append("tale: zet \"mood\": \"tense\" voor spannende muziek")
if fmt == "facts":
    ph = [s.get("props", {}) for s in segs if s.get("scene") == "photo"]
    if scenes[0] != "photo":
        errors.append("facts begint meteen met een foto (scene 'photo') en het sterkste weetje")
    if not 3 <= len(ph) <= 7:
        errors.append(f"facts: 3 tot 7 segmenten 'photo' (nu {len(ph)})")
    # Vanaf ep046: één land in titel (de gemengde "Money facts" met 4 vlaggen haalde 82 views, landvideo's ~1000) en kort.
    if (m1 := re.fullmatch(r"ep(\d+)", path.stem)) and int(m1.group(1)) >= 46:
        flags = len(re.findall(r"[\U0001F1E6-\U0001F1FF]{2}", ep.get("title", "")))
        if flags != 1:
            errors.append(f"facts: precies één land met vlag in de titel, bv. 'India 🇮🇳 facts that sound fake' (nu {flags} vlaggen)")
        if len(ph) > 5:
            errors.append(f"facts: max. 4 weetjes + eventueel 1 extra; korter = meer mensen kijken tot het einde (nu {len(ph)})")
    if sum(1 for q in ph if q.get("source")) < len([q for q in ph if q.get("big")]):
        errors.append("facts: elk weetje (segment met 'big') heeft source {wiki, check} nodig; de render controleert dat op Wikipedia")
if fmt == "race" and "race" not in scenes:
    errors.append("format 'race' heeft een scene 'race' nodig")
if fmt == "story" and not ({"grid", "versus", "line", "bars"} & set(scenes)):
    errors.append("format 'story' heeft minstens een scene 'grid', 'versus', 'line' of 'bars' nodig")

for key in ("topic", "description", "tags"):
    if key not in ep:
        warnings.append(f"veld '{key}' ontbreekt (beter bereik op YouTube)")
if len(ep.get("title", "")) > 90:
    errors.append("title is langer dan 90 tekens")

prev = None
for i, s in enumerate(segs):
    sc, p, text = s.get("scene"), s.get("props", {}), s.get("text", "")
    where = f"segment {i + 1} ({sc})"
    if sc not in SCENES:
        errors.append(f"{where}: onbekende scene")
        continue
    if re.search(r"\d", re.sub(r"\b(19|20)\d\d\b", "", text)):
        errors.append(f"{where}: schrijf getallen voluit in de gesproken tekst (\"two thirty-eight\", niet \"2.38\")")
    if re.search(r"[:;]", text):
        warnings.append(f"{where}: dubbelpunt of puntkomma in de tekst; schrijf liever twee korte zinnen")
    if len(text.split()) > 22:
        warnings.append(f"{where}: lange zin ({len(text.split())} woorden), splitsen maakt het tempo hoger")
    at = p.get("at")
    if at and not any(w.lower().strip(".,?!:;").startswith(at.lower()) for w in text.split()):
        errors.append(f"{where}: woord '{at}' uit props.at komt niet voor in de tekst")
    def check_flag(obj, label):
        if obj.get("flag") and obj["flag"] not in FLAGS:
            errors.append(f"{where}: onbekende vlagcode '{obj['flag']}' bij {label}")
    check_flag(p, "hook")
    for it in p.get("items", []) + ([p["item"]] if "item" in p else []):
        check_flag(it, it.get("label"))
    def needs_reveal():
        nxt = segs[i + 1] if i + 1 < len(segs) else {}
        if not (nxt.get("scene") == sc and nxt.get("props", {}).get("reveal")):
            errors.append(f"{where}: hierna komt een {sc}-segment met \"reveal\": true")
    def needs_pause():
        if not 1.2 <= float(p.get("pause", 0)) <= 2.5:
            errors.append(f"{where}: pause (denktijd) moet tussen 1.2 en 2.5 seconden zijn")
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for obj in (p.get("row"), p.get("line"), p.get("a"), p.get("b")):
        if isinstance(obj, dict):
            check_flag(obj, obj.get("label"))
    for obj in p.get("parts", []):
        check_flag(obj, obj.get("label"))
    if sc == "truefalse" and "statement" in p:
        if not (p["statement"] and isinstance(p.get("answer"), bool) and p.get("fact")):
            errors.append(f"{where}: statement, answer (true/false) en fact (het echte cijfer) zijn nodig")
        if len(str(p["statement"])) > 70:
            errors.append(f"{where}: statement max. 70 tekens")
        needs_reveal(); needs_pause()
    if sc == "choice" and "question" in p:
        o = p.get("options", [])
        if not (len(o) == 3 and all(isinstance(x, str) and len(x) <= 18 for x in o) and p.get("answer") in (0, 1, 2)):
            errors.append(f"{where}: options = 3 korte teksten (max. 18 tekens), answer = 0, 1 of 2")
        needs_reveal(); needs_pause()
    if sc == "clues":
        if "clue" in p and not (isinstance(p["clue"], dict) and p["clue"].get("label") and isinstance(p["clue"].get("value"), str)):
            errors.append(f"{where}: clue heeft label en value (tekst, bv. \"123 million\") nodig")
        if p.get("reveal") and not (p.get("label") and p.get("flag")):
            errors.append(f"{where}: het reveal-segment heeft label en flag van het land nodig")
        if "clue" in p and not any("clue" in x.get("props", {}) for x in segs[i + 1:]):
            needs_reveal(); needs_pause()
    if sc == "thennow" and "then" in p:
        t, n2 = p.get("then", {}), p.get("now", {})
        if not (p.get("label") and num(t.get("value")) and num(n2.get("value")) and t.get("year") and n2.get("year") and t["value"] > 0 and n2["value"] > 0):
            errors.append(f"{where}: label, then {{year, value}} en now {{year, value}} (positieve getallen) zijn nodig")
        needs_reveal()
    if sc == "dots":
        if prev != "dots":
            parts = p.get("parts", [])
            if not p.get("title") or sum(x.get("count", 0) for x in parts) != 100 or not 2 <= len(parts) <= 6:
                errors.append(f"{where}: title en 2 tot 6 parts waarvan de counts samen precies 100 zijn")
            labels = {x.get("label") for x in parts}
            for j in range(i, len(segs)):
                if segs[j]["scene"] != "dots":
                    break
                if segs[j].get("props", {}).get("part") not in labels | {None}:
                    errors.append(f"segment {j + 1}: part staat niet in parts")
    if sc == "podium":
        if prev != "podium" and not (p.get("title") and "format" in p):
            errors.append(f"{where}: eerste podium-segment heeft title en format nodig")
        if "place" in p and not (p["place"] in (1, 2, 3) and p.get("label") and p.get("flag") and num(p.get("value"))):
            errors.append(f"{where}: place (3, 2 of 1), label, flag en value zijn nodig")
    if sc == "battle":
        if prev != "battle" and not all(isinstance(p.get(k), dict) and p[k].get("label") and p[k].get("flag") for k in ("a", "b")):
            errors.append(f"{where}: eerste battle-segment heeft a en b nodig, elk met label en flag")
        st = p.get("stat")
        if st is not None and not (st.get("label") and num(st.get("a")) and num(st.get("b")) and st["a"] != st["b"]):
            errors.append(f"{where}: stat heeft label en twee verschillende getallen a en b nodig")
    if sc == "ticker":
        if prev != "ticker" and not p.get("title"):
            errors.append(f"{where}: title ontbreekt")
        if "item" in p and not (p["item"].get("label") and num(p["item"].get("perSecond"))):
            errors.append(f"{where}: item heeft label en perSecond (getal per seconde) nodig")
    if sc == "receipt":
        if prev != "receipt" and not (p.get("title") and "format" in p):
            errors.append(f"{where}: eerste receipt-segment heeft title en format nodig")
        for k in ("line", "total"):
            if k in p and not (p[k].get("label") and num(p[k].get("value"))):
                errors.append(f"{where}: {k} heeft label en value nodig")
    if sc == "bubbles":
        if prev != "bubbles" and not (p.get("title") and "format" in p):
            errors.append(f"{where}: eerste bubbles-segment heeft title en format nodig")
        if "item" in p and not (p["item"].get("label") and p["item"].get("flag") and num(p["item"].get("value")) and p["item"]["value"] > 0):
            errors.append(f"{where}: item heeft label, flag en een positieve value nodig")
    if sc == "photo":
        im = p.get("image")
        if not (isinstance(im, dict) and (im.get("wiki") or im.get("file") or im.get("flag"))):
            errors.append(f"{where}: photo heeft image {{wiki: 'Artikeltitel'}}, {{file: 'File:...jpg'}} of {{flag: 'np'}} nodig")
        elif im.get("flag"):
            check_flag(im, "image")
        if p.get("big") and len(p["big"].replace("*", "")) > 34:
            errors.append(f"{where}: big is max. 34 tekens (reuzenletters over de foto)")
        src = p.get("source")
        if src is not None and not (src.get("wiki") and isinstance(src.get("check"), list) and src["check"]):
            errors.append(f"{where}: source = {{wiki: 'Artikel', check: ['woord', 'getal']}} (woorden die samen in één zin van dat artikel staan)")
        if p.get("flag"):
            check_flag(p, p.get("kicker", "photo"))
    if sc == "truesize":
        if prev != "truesize" and not (p.get("title") and p.get("base", {}).get("flag") and p.get("base", {}).get("label")):
            errors.append(f"{where}: eerste truesize-segment heeft title en base (flag, label) nodig")
        if "item" in p and not (p["item"].get("label") and p["item"].get("flag")):
            errors.append(f"{where}: item heeft label en flag nodig")
        for q in (p.get("base"), p.get("item")):
            if q and q.get("flag"):
                check_flag(q, q.get("label", "?"))
    if sc == "worldsplit":
        if not (p.get("title") and p.get("ref", {}).get("flag") and p.get("legend", {}).get("above") and p.get("legend", {}).get("below")):
            errors.append(f"{where}: worldsplit heeft title, ref (flag, label) en legend (above, below) nodig")
        if not (isinstance(p.get("above"), list) and isinstance(p.get("below"), list) and len(p["above"]) + len(p["below"]) >= 50):
            errors.append(f"{where}: above en below komen uit scripts/make_split.py (samen minstens 50 landen)")
    if sc == "quiz":
        if p.get("options"):
            o = p["options"]
            if len(o) != 2 or any(not (x.get("label") and x.get("flag") and isinstance(x.get("value"), (int, float))) for x in o):
                errors.append(f"{where}: options = precies 2 keuzes met label, flag en value")
            else:
                for x in o:
                    check_flag(x, x["label"])
                    if not any(norm(w) == norm(x["label"].split()[0]) for w in text.split()) and not x.get("say"):
                        warnings.append(f"{where}: '{x['label']}' wordt niet letterlijk uitgesproken in de vraag")
                if o[0]["value"] == o[1]["value"]:
                    errors.append(f"{where}: de twee waarden zijn gelijk")
            if not p.get("question"):
                errors.append(f"{where}: question ontbreekt")
            if not 1.2 <= float(p.get("pause", 0)) <= 2.5:
                errors.append(f"{where}: pause (denktijd) moet tussen 1.2 en 2.5 seconden zijn")
            nxt = segs[i + 1] if i + 1 < len(segs) else {}
            if not (nxt.get("scene") == "quiz" and nxt.get("props", {}).get("reveal")):
                errors.append(f"{where}: na een vraag komt een quiz-segment met \"reveal\": true")
            if not text.strip().endswith("?"):
                warnings.append(f"{where}: de vraag eindigt best op een vraagteken")
        elif not p.get("reveal"):
            errors.append(f"{where}: quiz-segment heeft 'options' (vraag) of 'reveal' nodig")
        if prev != "quiz" and "format" not in p:
            errors.append(f"{where}: eerste quiz-segment heeft 'format' nodig")
    if sc == "race" and prev != "race":
        yrs, its = p.get("years", []), p.get("items", [])
        if len(yrs) < 5 or yrs != sorted(yrs):
            errors.append(f"{where}: years = minstens 5 oplopende jaren")
        if not 4 <= len(its) <= 10:
            errors.append(f"{where}: 4 tot 10 landen in items")
        for x in its:
            if len(x.get("values", [])) != len(yrs):
                errors.append(f"{where}: {x.get('label')} heeft {len(x.get('values', []))} waarden, verwacht {len(yrs)}")
            check_flag(x, x.get("label"))
        if not p.get("title"):
            errors.append(f"{where}: title ontbreekt")
        if p.get("focus") and p["focus"] not in {x.get("label") for x in its}:
            errors.append(f"{where}: focus '{p['focus']}' staat niet in items")
        last = None
        for j in range(i, len(segs)):
            if segs[j]["scene"] != "race":
                break
            to = segs[j].get("props", {}).get("to")
            if to is not None and (not yrs or not yrs[0] <= to <= yrs[-1] or (last and to < last)):
                errors.append(f"segment {j + 1}: 'to' moet een jaar binnen years zijn en mag niet teruggaan")
            last = to or last
    if sc == "grid":
        if prev != "grid" and not (p.get("title") and p.get("icon") in ICONS and p.get("icon")):
            errors.append(f"{where}: eerste grid-segment heeft title en icon nodig")
        r = p.get("row")
        if r:
            if not (r.get("label") and r.get("flag") and isinstance(r.get("count"), int) and 1 <= r["count"] <= 36):
                errors.append(f"{where}: row heeft label, flag en count (geheel getal, 1 tot 36) nodig")
            else:
                check_flag(r, r["label"])
    if sc == "hook" and not (p.get("kicker") and isinstance(p.get("big"), (int, float))):
        errors.append(f"{where}: hook heeft 'kicker' (tekst) en 'big' (getal) nodig")
    if sc == "versus":
        if prev != "versus" and not (p.get("icon") or p.get("headline")):
            errors.append(f"{where}: eerste versus heeft een icon of headline nodig")
        if p.get("icon") not in ICONS:
            errors.append(f"{where}: icon moet een van {sorted(x for x in ICONS if x)} zijn")
        if "item" in p and not {"label", "value"} <= set(p["item"]):
            errors.append(f"{where}: item heeft label en value nodig")
    if sc == "bars" and prev != "bars":
        items = p.get("items", [])
        if not 4 <= len(items) <= 12:
            errors.append(f"{where}: 4 tot 12 balken")
        if not p.get("title"):
            errors.append(f"{where}: title ontbreekt")
        labels = {x["label"] for x in items}
        for j in range(i, len(segs)):
            if segs[j]["scene"] != "bars":
                break
            for h in segs[j].get("props", {}).get("highlight", []):
                if h not in labels:
                    errors.append(f"segment {j + 1}: highlight '{h}' staat niet in de balken")
    if sc == "rank":
        if prev != "rank" and not (p.get("title") and "format" in p):
            errors.append(f"{where}: eerste rank-segment heeft 'title' en 'format' nodig")
        if p.get("rank"):
            if not (p.get("label") and isinstance(p.get("value"), (int, float)) and p.get("flag")):
                errors.append(f"{where}: rank heeft label, value en flag nodig")
            elif not any(norm(w) == norm(p["label"].split()[0]) for w in text.split()):
                warnings.append(f"{where}: de landnaam '{p['label']}' wordt niet letterlijk uitgesproken; het land verschijnt dan pas na 1,2 s")
    if sc == "bignumber" and not isinstance(p.get("value"), (int, float)):
        errors.append(f"{where}: value moet een getal zijn")
    if sc == "line" and prev != "line":
        ser = p.get("series", [])
        if len(ser) < 5 or any(len(x) != 2 for x in ser):
            errors.append(f"{where}: series moet minstens 5 punten [x, y] hebben")
    prev = sc

for w in warnings:
    print("let op:", w)
if errors:
    print("\n".join("FOUT: " + e for e in errors))
    sys.exit(1)
print(f"OK: {len(segs)} segmenten, {words} woorden")
