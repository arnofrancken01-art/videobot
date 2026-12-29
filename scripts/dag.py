"""Het dagelijkse werk van Money, Mapped, zonder Claude: zet de drie video's van een dag klaar en start hun render.
Claude vult één keer per week de voorraad (docs/WEEK.md); dit programma doet elke dag de rest.

  python3 scripts/dag.py                      vandaag klaarzetten, pushen en de renders starten (.github/workflows/dag.yml)
  python3 scripts/dag.py --datum 2026-12-31   een andere dag
  python3 scripts/dag.py --controle 8         de komende 8 dagen naspelen in een kopie: klopt de voorraad? Verandert niets

series/planning.json zegt welk bestand op welke dag komt: {"2026-12-30": {"11:30": "series/moon/m001.json", ...}}.
Ontbreekt er iets, dan kiest dit programma zelf: 11:30 de volgende wereldbol of remake, 14:30 een nieuwe toren uit
scripts/make_stack.py, 17:30 de volgende aflevering uit series/fit/. Wat gedaan is staat in state/dag.json, dus nog eens
starten kan nooit een dubbele video geven. Er gaat niets online zonder de tik van Arno in Telegram.
"""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(os.environ.get("DAG_ROOT") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_stack  # noqa: E402

SLOTS = ("11:30", "14:30", "17:30")
WORKFLOW = {"stack3d": "hero.yml", "story3d": "hero.yml", "globe": "globe.yml", "moon": "moon.yml"}  # de rest: render.yml
RUST = 4  # zoveel dagen tussen twee video's met dezelfde toren
lees = lambda p, leeg: json.loads((ROOT / p).read_text()) if (ROOT / p).exists() else leeg


def bewaar(log):
    (ROOT / "state/dag.json").write_text(json.dumps(log, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


def torens_sinds(log, datum):
    """Torens die te kort geleden (of diezelfde dag) al in een video zaten."""
    grens = (dt.date.fromisoformat(datum) - dt.timedelta(days=RUST)).isoformat()
    return {s["toren"] for d, slots in log.items() if grens < d <= datum for s in slots.values() if s.get("toren")}


def straks(plan, datum):
    """Torens die de planning de komende dagen al gebruikt: daar blijft een zelfgekozen toren van weg."""
    uit, tot = set(), (dt.date.fromisoformat(datum) + dt.timedelta(days=RUST)).isoformat()
    for d, slots in plan.items():
        if datum <= d < tot:
            uit |= {lees(f, {}).get("hero", {}).get("flag") for f in slots.values()}
    return uit


def volgend_nummer():
    return f"h{max([int(p.stem[1:]) for p in (ROOT / 'episodes').glob('h[0-9]*.json')] or [0]) + 1:03d}"


def afloop_vorige():
    """Eindigden de laatste twee torens gelijk? Dan moet de volgende anders eindigen (regel van validate.py)."""
    uit = []
    for p in sorted((ROOT / "episodes").glob("h[0-9]*.json")):
        e = json.loads(p.read_text())
        if e.get("format") == "stack3d":
            uit.append(sum(d["value"] for s in e["segments"] for d in s.get("props", {}).get("drops", [])) > e["hero"]["value"])
    return uit[-2:]


def keur(pad):
    r = subprocess.run([sys.executable, "scripts/validate.py", str(pad)], cwd=ROOT, capture_output=True, text=True)
    return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()


def zet_klaar(bron, datum, slot, bezet):
    """Verplaats een voorraadbestand naar episodes/. Geeft (gegevens, fout); bij een fout blijft alles zoals het was."""
    pad = ROOT / bron
    if not pad.is_file() or not re.fullmatch(r"series/[a-z0-9-]+/[a-z0-9-]+\.json", bron):
        return None, f"{bron} bestaat niet"
    tekst = pad.read_text()
    ep = json.loads(tekst)
    if ep.get("slot") != slot:
        return None, f"{bron} heeft slot {ep.get('slot')}, niet {slot}"
    toren = ep.get("hero", {}).get("flag") if ep.get("format") == "stack3d" else None
    if toren in bezet:
        return None, f"{bron}: toren {toren} zat minder dan {RUST} dagen geleden al in een video"
    naam = volgend_nummer() if ep.get("format") in ("stack3d", "story3d") else pad.stem
    doel = ROOT / f"episodes/{naam}.json"
    if doel.exists():
        return None, f"episodes/{naam}.json bestaat al"
    nieuw = re.sub(r'"id":\s*"[^"]*"', f'"id": "{naam}", "datum": "{datum}"', tekst, count=1)
    doel.write_text(nieuw)
    if json.loads(nieuw) != {**ep, "id": naam, "datum": datum}:
        fout = "het veld id staat niet vooraan"
    else:
        fout = keur(doel.relative_to(ROOT))
    if fout:
        doel.unlink()
        return None, f"{bron}: {fout}"
    pad.unlink()
    return {"bestand": f"episodes/{naam}.json", "bron": bron, "format": ep["format"], "titel": ep["title"], **({"toren": toren} if toren else {})}, ""


def eigen_toren(log, plan, datum, bezet):
    """Een nieuwe toren uit de data: de toren die het langst niet kwam, met een wisselende groep en afloop."""
    dag = dt.date.fromisoformat(datum).toordinal()
    laatst = {s["toren"]: d for d, slots in sorted(log.items()) for s in slots.values() if s.get("toren")}
    oud = [json.loads(p.read_text()) for p in (ROOT / "episodes").glob("h[0-9]*.json")]
    oud += [json.loads(p.read_text()) for p in (ROOT / "series").glob("*/*.json")]
    eerder = {}
    for e in oud:
        if e.get("format") == "stack3d":
            eerder.setdefault(e["hero"]["flag"], []).append([d["flag"] for s in e["segments"] for d in s.get("props", {}).get("drops", [])])
    vorige = afloop_vorige()
    aflopen = ["wel", "niet"] if dag % 2 else ["niet", "wel"]
    if len(vorige) == 2 and vorige[0] == vorige[1]:
        aflopen = ["niet" if vorige[0] else "wel"]
    groepen = list(make_stack.GROEPEN)
    groepen = groepen[dag % len(groepen):] + groepen[:dag % len(groepen)]
    mijd = bezet | straks(plan, datum)
    for toren in sorted((t for t in make_stack.TORENS if t not in mijd), key=lambda t: laatst.get(t, "")):
        for groep in groepen:
            for afloop in aflopen:
                codes = make_stack.kies(toren, groep, afloop, eerder.get(toren, []), dag)
                if not codes:
                    continue
                bron = f"series/stack/auto-{datum}.json"
                make_stack.schrijf(make_stack.zonder_dubbele_titel(toren, codes, groep, dag), ROOT / bron)
                klaar, fout = zet_klaar(bron, datum, "14:30", bezet)
                if klaar:
                    return klaar
                print("eigen toren afgekeurd:", fout)
                (ROOT / bron).unlink(missing_ok=True)
    return None


def reserve(slot, plan, datum):
    """Bestanden voor een slot zonder planning, zonder wat voor een andere dag vastligt."""
    vast = {f for d, slots in plan.items() if d != datum for f in slots.values()}
    mappen = {"11:30": ["globe", "remake"], "17:30": ["story", "fit"] if dt.date.fromisoformat(datum).weekday() == 6 else ["fit", "story"]}.get(slot, [])
    return [f for m in mappen for f in sorted(f"series/{m}/{p.name}" for p in (ROOT / "series" / m).glob("*.json")) if f not in vast]


def dag(datum, log):
    """Zet de ontbrekende slots van deze dag klaar. Geeft de problemen terug als tekst."""
    plan, problemen = lees("series/planning.json", {}), []
    vandaag = log.setdefault(datum, {})
    for slot in SLOTS:
        if slot in vandaag:
            continue
        bezet, klaar = torens_sinds(log, datum), None
        gepland = plan.get(datum, {}).get(slot)
        if gepland:
            klaar, fout = zet_klaar(gepland, datum, slot, bezet)
            if fout:
                problemen.append(f"{slot}: {fout}")
        if not klaar and slot == "14:30":
            klaar = eigen_toren(log, plan, datum, bezet)
        for bron in [] if klaar else reserve(slot, plan, datum)[:6]:
            klaar, fout = zet_klaar(bron, datum, slot, bezet)
            if klaar:
                break
            print("reserve afgekeurd:", fout)
        if klaar:
            vandaag[slot] = {**klaar, "gestart": False}
        else:
            problemen.append(f"{slot}: geen video, de voorraad is leeg")
    return problemen


def naspelen(dagen, vanaf, log):
    """Speel de komende dagen na in een tijdelijke kopie. Geeft {datum: (slots, problemen)}."""
    global ROOT
    echt = ROOT
    with tempfile.TemporaryDirectory() as tmp:
        for m in ("episodes", "series", "scripts", "state", "data", "public/flags"):
            shutil.copytree(echt / m, Path(tmp) / m)
        for m in ("long", "public/music", "src"):
            if (echt / m).exists():
                (Path(tmp) / m).parent.mkdir(exist_ok=True)
                (Path(tmp) / m).symlink_to(echt / m)
        ROOT = make_stack.ROOT = Path(tmp)
        try:
            kopie, uit = json.loads(json.dumps(log)), {}
            for i in range(dagen):
                d = (dt.date.fromisoformat(vanaf) + dt.timedelta(days=i)).isoformat()
                fouten = dag(d, kopie)
                uit[d] = (kopie[d], fouten)
            return uit
        finally:
            ROOT = make_stack.ROOT = echt


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check, capture_output=True, text=True)


def push(boodschap):
    git("add", "-A", "episodes", "series", "state/dag.json")
    if git("diff", "--cached", "--quiet", check=False).returncode:
        git("commit", "-qm", boodschap)
    for i in range(6):
        if git("pull", "-q", "--rebase", "--autostash", check=False).returncode == 0 and git("push", "-q", check=False).returncode == 0:
            return
        git("rebase", "--abort", check=False)
        time.sleep(5 * (i + 1))
    sys.exit("Pushen lukt niet: er is niets gestart. De volgende ronde probeert het opnieuw.")


def start(log, datum):
    """Start de render van elke video die nog niet gestart is. (Een push van GitHub zelf start geen andere workflows.)"""
    fouten = []
    for slot, s in sorted(log[datum].items()):
        if s.get("gestart", True):
            continue
        r = subprocess.run(["gh", "workflow", "run", WORKFLOW.get(s["format"], "render.yml"), "--ref", "main", "-f", f"episode={s['bestand']}"],
                           cwd=ROOT, capture_output=True, text=True)
        s["gestart"] = r.returncode == 0
        print(slot, s["bestand"], "render gestart" if s["gestart"] else "STARTEN MISLUKT")
        if r.returncode:
            fouten.append(f"{slot}: de render van {Path(s['bestand']).stem} startte niet, ik probeer het later opnieuw")
    return fouten


def meld(regels):
    import html
    import telegram
    telegram.send("<b>Money, Mapped: even kijken</b>\n" + "\n".join("• " + html.escape(r[:300]) for r in regels))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--datum", default="")
    p.add_argument("--controle", type=int, default=0)
    a = p.parse_args()
    nu = dt.datetime.now(ZoneInfo("Europe/Brussels"))
    datum = dt.date.fromisoformat(a.datum).isoformat() if a.datum else nu.date().isoformat()
    if not a.datum and not a.controle and nu.hour < 3:
        sys.exit(print("Te vroeg: 's nachts sturen we niets."))
    if not a.datum and not a.controle and lees("state/queue.json", {}).get("_pauze"):
        sys.exit(print("Het kanaal staat op pauze (gekozen in de app van Arno)."))
    log = lees("state/dag.json", {})
    if a.controle:
        slecht = 0
        for d, (slots, fouten) in naspelen(a.controle, datum, log).items():
            print(d, ["ma", "di", "wo", "do", "vr", "za", "zo"][dt.date.fromisoformat(d).weekday()])
            for slot in SLOTS:
                if slot in slots:
                    print("  ", slot, slots[slot]["format"], "|", slots[slot]["titel"], "|", slots[slot]["bron"])
            for f in fouten:
                print("   FOUT", f)
            slecht += len(fouten)
        sys.exit(1 if slecht else 0)
    al = all(log.get(datum, {}).get(s, {}).get("gestart") for s in SLOTS)
    if al:
        sys.exit(print("Alles van", datum, "is al gestart."))
    eerste = datum not in log
    problemen = dag(datum, log)
    bewaar(log)
    push(f"Video's van {datum} klaargezet")
    niet_gestart = start(log, datum)
    bewaar(log)
    push(f"Renders van {datum} gestart")
    if eerste:  # één keer per dag: is er voor morgen genoeg?
        morgen = (dt.date.fromisoformat(datum) + dt.timedelta(days=1)).isoformat()
        for d, (_, fouten) in naspelen(1, morgen, log).items():
            problemen += [f"morgen {f}" for f in fouten]
        if problemen:
            meld(problemen)
    if niet_gestart:  # de workflow meldt dit in Telegram, en de volgende ronde probeert het opnieuw
        sys.exit("\n".join(niet_gestart))
