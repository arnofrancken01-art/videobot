"""Format `globe`: wereldbol waarop landen als gouden torens omhoogkomen (regels in docs/BRAIN.md, "De wereldbol").

  python3 scripts/globe.py list NY.GDP.PCAP.CD [--per]     waarden per land (om te kiezen); --per: gedeeld door het aantal inwoners
  python3 scripts/globe.py check episodes/g006.json        landen, cijfers en slotzin
  python3 scripts/globe.py montage episodes/g006.json      beelden (public/plate) + tekst + geluid -> out/video.mp4
Beelden maakt scripts/globe_scene.py. Staat er een kant-en-klare video in klaar/<id>.mp4, dan gebruikt montage die.
"""
import csv, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FPS, SLOT, FIRST, LAST = 30, 1.62, 1.75, 5.2  # seconden per land, eerste land, nummer 1
PLATE = ROOT / "public/plate"
# code: (iso3, naam in beeld, naam in data/countries-50m.json, extra's). mid = midden van het land, zoom = verder weg, mini = kleinere eilandjes weglaten,
# breder = zo klein dat het land breder getekend wordt (dat komt dan in beeld te staan)
LAND = {
    "us": ("USA", "USA", "United States of America", {"mid": [-97, 39]}), "br": ("BRA", "BRAZIL", "Brazil", {}), "ng": ("NGA", "NIGERIA", "Nigeria", {"zoom": 1.25}),
    "in": ("IND", "INDIA", "India", {"zoom": 1.15}), "pk": ("PAK", "PAKISTAN", "Pakistan", {"zoom": 1.3}), "cn": ("CHN", "CHINA", "China", {}),
    "id": ("IDN", "INDONESIA", "Indonesia", {"mid": [117, -2], "zoom": 1.3}), "ph": ("PHL", "PHILIPPINES", "Philippines", {"mid": [122.5, 12]}),
    "jp": ("JPN", "JAPAN", "Japan", {"mini": 0.012}), "gb": ("GBR", "UNITED KINGDOM", "United Kingdom", {"mini": 0.03}), "ch": ("CHE", "SWITZERLAND", "Switzerland", {}),
    "mc": ("MCO", "MONACO", "Monaco", {"breder": 120}), "au": ("AUS", "AUSTRALIA", "Australia", {}), "no": ("NOR", "NORWAY", "Norway", {"mini": 0.05}),
    "is": ("ISL", "ICELAND", "Iceland", {}), "sa": ("SAU", "SAUDI ARABIA", "Saudi Arabia", {}), "sg": ("SGP", "SINGAPORE", "Singapore", {"breder": 16}),
    "ar": ("ARG", "ARGENTINA", "Argentina", {"mini": 0.03}), "tr": ("TUR", "TURKEY", "Turkey", {}), "ve": ("VEN", "VENEZUELA", "Venezuela", {"mini": 0.01}),
    "de": ("DEU", "GERMANY", "Germany", {}), "fr": ("FRA", "FRANCE", "France", {"mid": [2.5, 46.5], "mini": 0.03}), "it": ("ITA", "ITALY", "Italy", {}),
    "es": ("ESP", "SPAIN", "Spain", {"mid": [-3.5, 40], "mini": 0.03}), "ca": ("CAN", "CANADA", "Canada", {"mid": [-100, 57], "zoom": 1.1}), "mx": ("MEX", "MEXICO", "Mexico", {}),
    "eg": ("EGY", "EGYPT", "Egypt", {}), "za": ("ZAF", "SOUTH AFRICA", "South Africa", {"mini": 0.03}), "ke": ("KEN", "KENYA", "Kenya", {}), "kr": ("KOR", "SOUTH KOREA", "South Korea", {}),
    "vn": ("VNM", "VIETNAM", "Vietnam", {}), "bd": ("BGD", "BANGLADESH", "Bangladesh", {}), "my": ("MYS", "MALAYSIA", "Malaysia", {}), "ae": ("ARE", "UAE", "United Arab Emirates", {}),
    "qa": ("QAT", "QATAR", "Qatar", {}), "ie": ("IRL", "IRELAND", "Ireland", {}), "nl": ("NLD", "NETHERLANDS", "Netherlands", {"mini": 0.03}), "se": ("SWE", "SWEDEN", "Sweden", {}),
    "pl": ("POL", "POLAND", "Poland", {}), "dj": ("DJI", "DJIBOUTI", "Djibouti", {"breder": 2.2}), "gr": ("GRC", "GREECE", "Greece", {"mini": 0.02}),
}


def latest(code):
    out = {}
    for r in csv.DictReader(open(ROOT / f"data/worldbank/{code}.csv")):
        if r["value"]:
            out[r["iso3"]] = (int(r["year"]), float(r["value"]))
    return out


def values(g):
    """Nieuwste cijfer per land (iso3 -> jaar, waarde), alleen vanaf 2023."""
    data = latest(g["indicator"])
    if g.get("per_person"):
        pop = latest("SP.POP.TOTL")
        data = {k: (y, v / pop[k][1]) for k, (y, v) in data.items() if k in pop and pop[k][0] == y}
    known = json.loads((ROOT / "data/iso3to2.json").read_text())
    return {k: v for k, v in data.items() if v[0] >= 2023 and k in known}


def expand(ep):
    """Van afleveringsbestand naar landen met hoogte en tijden, plus de slotzin."""
    g, val = ep["globe"], values(ep["globe"])
    route = g["route"]
    rows = [(c, *val[LAND[c][0]]) for c in route]
    top, out, t = max(v for *_, v in rows), [], 0.0
    for i, (c, year, v) in enumerate(rows):
        _, name, atlas, extra = LAND[c]
        l = {"c": c, "naam": name, "atlas": atlas, "v": v, "H": v / top * g["height"], "cam": round(t, 2), "vlucht": 0.62, "t0": round(t + 0.40, 2), "duur": 0.55, **extra}
        step = SLOT
        if i == 0:
            l.update(t0=-0.35, duur=1.5, cam=0)
            step = FIRST
        if i == len(rows) - 1:
            l.update(slot=1, t0=round(t + 0.95, 2), duur=2.0)
            step = LAST
        out.append(l)
        t += step
    years = sorted({y for _, y, _ in rows})
    ref = next((v for c, _, v in rows if c == g.get("compare")), None)
    fill = {"times": f"{round(top / ref):,}" if ref else "", "price": f"{1 + top / 100:.2f}", "of10": f"{top / 10:.0f}"}
    return {"landen": out, "frames": round(t * FPS), "label": f"{g['label']}, {years[0]}" + (f"-{str(years[-1])[2:]}" if len(years) > 1 else ""),
            "end": [s.format(**fill) for s in g["end"]]}


def check(ep):
    """Lijst met fouten (leeg = goed)."""
    e, g = [], ep.get("globe", {})
    for k in ("indicator", "route", "height", "prefix", "suffix", "decimals", "question", "short", "label", "end"):
        if k not in g:
            e.append(f"globe.{k} ontbreekt")
    if e:
        return e
    bad = [c for c in g["route"] if c not in LAND]
    if bad:
        return [f"onbekend land in route: {bad} (voeg het toe aan LAND in scripts/globe.py)"]
    if len(set(g["route"])) != len(g["route"]) or not 8 <= len(g["route"]) <= 12:
        e.append("route: 8 tot 12 verschillende landen")
    val = values(g)
    miss = [c for c in g["route"] if LAND[c][0] not in val]
    if miss:
        return e + [f"geen cijfer vanaf 2023 voor {miss}"]
    best = max(val, key=lambda k: val[k][1])
    if LAND[g["route"][-1]][0] != best:
        e.append(f"het laatste land moet echt nummer 1 van de wereld zijn; dat is {best} ({val[best][1]:,.1f}, {val[best][0]})")
    v = [val[LAND[c][0]][1] for c in g["route"]]
    if min(v) < 0:
        e.append("negatieve waarden kunnen geen toren worden")
    low = [x < 0.05 * max(v) for x in v]
    if ep["id"] > "g005" and any(all(low[i:i + 4]) for i in range(len(low) - 3)):
        e.append("4 lage torens na elkaar: wissel hoog en laag af")
    if not 0.6 <= g["height"] <= 1.25:
        e.append("height: 0.6 (groot land op 1) tot 1.25 (klein land op 1)")
    if any(len(s) > 24 for s in g["question"]) or len(g["question"]) != 2 or len("".join(g["short"])) > 28 or len(g["short"]) != 2:
        e.append("question: 2 regels van max. 24 tekens; short: 2 delen, samen max. 28")
    if any("{times}" in s for s in g["end"]) and g.get("compare") not in g["route"]:
        e.append("compare: land uit de route waarmee de slotzin vergelijkt")
    name = LAND[g["route"][-1]][1].lower()
    if name in (ep.get("title", "") + ep.get("headline", "") + ep.get("description", "")).lower():
        e.append("nummer 1 staat al in titel, kop of beschrijving; dat is de spanning")
    return e


# --- montage: tekst over de beelden
def font_file():
    from fontTools.ttLib import TTFont
    out = Path("/tmp/inter900.ttf")
    if not out.exists():
        f = TTFont(ROOT / "node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2")
        f.flavor = None
        f.save(out)
    return str(out)


def draw(job):
    import io
    from functools import lru_cache
    from PIL import Image, ImageDraw, ImageFont
    f, g, x, info, font, plate, out = job
    F = lru_cache(None)(lambda s: ImageFont.truetype(font, s))
    white, yellow, L, t = (255, 255, 255), (255, 214, 51), x["landen"], f / FPS
    im = Image.open(f"{plate}/{f:05d}.jpg").convert("RGB").resize((1080, 1920), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    fmt = lambda v: f"{g['prefix']}{v:,.{g['decimals']}f}{g['suffix']}"

    def line(y, parts, size, k=1.0):
        if size * k < 4:
            return
        while size > 20 and sum(d.textlength(s, F(size)) for s, _ in parts) > 990:
            size -= 2
        ft = F(max(4, int(size * k)))
        px = 540 - sum(d.textlength(s, ft) for s, _ in parts) / 2
        for s, c in parts:
            d.text((px, y), s, font=ft, fill=c, anchor="lm", stroke_width=max(4, int(size * k) // 11), stroke_fill=(8, 16, 40))
            px += d.textlength(s, ft)
    pop = lambda a: 1 if t > a + 0.18 else max(0.3, 1.12 - abs((t - a) / 0.18 - 0.75) * 0.9) if t > a else 0

    last = L[-1]
    done = last["t0"] + last["duur"] + 0.1
    if t < FIRST:
        line(250, [(g["question"][0], white)], 112)
        line(385, [(g["question"][1], yellow)], 128)
    elif t <= done and not last["cam"] + 0.05 <= t < last["t0"]:
        line(235, [(g["short"][0], white), (g["short"][1], yellow)], 78)
    i = max(j for j, l in enumerate(L) if t >= l["cam"])
    k = i if t >= L[i]["t0"] - 0.02 else (i - 1 if i and t < L[i]["cam"] + 0.2 and not L[i].get("slot") else None)
    if k is not None and info[f][k][2] > 0.04:
        l, (x0, y0, grow) = L[k], info[f][k]
        f1, f2, tx = F(40), F(74), fmt(l["v"] * grow)
        wide = "".join("8" if c.isdigit() else c for c in fmt(l["v"]))
        w, h = max(d.textlength(l["naam"], f1), d.textlength(wide, f2) + 6) + 150, 132
        cx, ty = min(max(x0, w / 2 + 36), 1080 - w / 2 - 36), min(max(y0 - h - 46, 470 if t < FIRST else 310), 1250)
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        e = ImageDraw.Draw(lay)
        e.rounded_rectangle((cx - w / 2 + 4, ty + 8, cx + w / 2 + 4, ty + h + 8), 30, fill=(5, 15, 50, 110))
        e.rounded_rectangle((cx - w / 2, ty, cx + w / 2, ty + h), 30, fill=(255, 255, 255, 255))
        fl = Image.open(f"{plate}/vlag/{l['c']}.png").convert("RGBA").resize((84, 63), Image.LANCZOS)
        m = Image.new("L", fl.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, 83, 62), 10, fill=255)
        fl.putalpha(m)
        lay.alpha_composite(fl, (int(cx - w / 2 + 22), int(ty + 34)))
        e.text((cx - w / 2 + 126, ty + 34), l["naam"], font=f1, fill=(60, 72, 105), anchor="lm")
        e.text((cx - w / 2 + 126, ty + 88), tx, font=f2, fill=(200, 120, 0) if grow > 0.999 else (12, 22, 56), anchor="lm")
        im.paste(lay, (0, 0), lay)
    elif L[i].get("slot"):
        line(1150, [("AND ", white), ("#1", yellow), (" IS...", white)], 118, pop(L[i]["cam"] + 0.05))
    if t > done:
        line(1322, [(x["end"][0], white)], 82, pop(done))
        line(1422, [(x["end"][1], yellow)], 100, pop(done))
    big = next((l["naam"].title() for l in L if l.get("breder") and l["cam"] <= t and (l.get("slot") or t < l["cam"] + SLOT)), None)
    line(1560, [(x["label"] + (f" · {big} drawn wider" if big else ""), white)], 38)
    line(1612, [("Heights to scale · borders simplified · World Bank · Money, Mapped", (225, 238, 255))], 28)
    im.save(f"{out}/{f:05d}.jpg", quality=95)


def sound(ep, x, out):
    import numpy as np
    SR, L = 48000, x["landen"]
    n = int(x["frames"] / FPS * SR)

    def read(p, sec=None):
        c = ["ffmpeg", "-v", "error"] + (["-t", str(sec)] if sec else []) + ["-i", str(p), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
        return np.frombuffer(subprocess.run(c, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
    mix, last, top = np.zeros((n, 2), np.float32), L[-1], max(l["v"] for l in L)
    m = read(ROOT / f"public/music/{ep['music']}.mp3", n / SR + 0.5)[:n]
    m *= 0.17 / np.sqrt((m ** 2).mean())
    # de muziek valt weg vlak voor nummer 1 en komt terug als de toren opkomt
    m *= np.interp(np.arange(len(m)) / SR, [0, 0.5, last["cam"], last["cam"] + 0.25, last["t0"], last["t0"] + 0.05], [0.6, 1, 1, 0.12, 0.12, 1.1])[:, None].astype(np.float32)
    mix[:len(m)] = m

    def add(a, t, gain):
        i = max(0, int(t * SR))
        a = a[:max(0, n - i)]
        mix[i:i + len(a)] += a * gain
    wh, boom, ding = [(lambda a: a / np.abs(a).max())(read(ROOT / f"public/sfx/{s}.wav")) for s in ("whoosh", "boom", "ding")]
    rg = np.random.default_rng(3)

    def coin(k):
        t = np.arange(int(0.09 * SR)) / SR
        f = 1150 * (1 + k * 0.25) * rg.uniform(0.94, 1.06)
        a = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.41 * t)) * np.exp(-t * 90) / 1.5
        return np.repeat(a[:, None], 2, 1).astype(np.float32)
    for i, l in enumerate(L):
        if i:
            a = wh[np.arange(0, len(wh) - 1, rg.uniform(0.75, 1.25)).astype(int)]
            add(a, l["cam"] + 0.02, rg.uniform(0.08, 0.13))
        c = max(2, min(14, int(l["v"] / top * 34) + 2))
        for j in range(c):
            k = j / c
            at = l["t0"] + l["duur"] * (k if l.get("slot") else 1 - (1 - k) ** (1 / 3))
            if at >= 0:
                add(coin(l["v"] / top * k + 0.2 * k), at, 0.018 * rg.uniform(0.6, 1.1))
        if l["v"] > 0.12 * top:
            add(boom, l["t0"] + l["duur"] * 0.9, 0.55 if l.get("slot") else 0.30)
    add(ding, last["t0"] + last["duur"] + 0.1, 0.07)
    fo = int(0.7 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "loudnorm=I=-16:TP=-2:LRA=11", "-ar", str(SR), str(out)],
                   input=np.tanh(mix * 1.1).astype(np.float32).tobytes(), check=True)


def montage(path):
    ep = json.loads(Path(path).read_text())
    x = expand(ep)
    (ROOT / "out").mkdir(exist_ok=True)
    video, ready = ROOT / "out/video.mp4", ROOT / f"klaar/{ep['id']}.mp4"
    if ready.exists():
        shutil.copy(ready, video)
        print("kant-en-klare video gebruikt:", ready.name)
    else:
        from concurrent.futures import ProcessPoolExecutor
        info, work = json.loads((PLATE / "info.json").read_text()), Path("/tmp/globe-af")
        lost = [f for f in range(x["frames"]) if not (PLATE / f"{f:05d}.jpg").exists()]
        if lost or len(info) != x["frames"]:
            sys.exit(f"beelden ontbreken: {lost[:10]} (samen {len(lost)})")
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        font = font_file()
        with ProcessPoolExecutor(4) as p:
            list(p.map(draw, [(f, ep["globe"], x, info, font, str(PLATE), str(work)) for f in range(x["frames"])], chunksize=8))
        sound(ep, x, "/tmp/globe.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{work}/%05d.jpg", "-i", "/tmp/globe.wav", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(video)], check=True)
    keep = {k: ep.get(k) for k in ("id", "format", "title", "music", "source", "voiceless")}
    (ROOT / "src/timeline.json").write_text(json.dumps({**keep, "fps": FPS, "durationInFrames": x["frames"], "segments": [], "globe": x}, indent=1))


if __name__ == "__main__":
    cmd, arg = sys.argv[1:3]
    if cmd == "list":
        codes = {v[0]: k for k, v in LAND.items()}
        rows = sorted(values({"indicator": arg, "per_person": "--per" in sys.argv}).items(), key=lambda r: -r[1][1])
        print("nummer 1 tot 5:", [(k, y, round(v, 2)) for k, (y, v) in rows[:5]])
        print("in LAND:", [(codes[k], y, round(v, 2)) for k, (y, v) in rows if k in codes])
    elif cmd == "check":
        err = check(json.loads(Path(arg).read_text()))
        sys.exit("FOUT:\n- " + "\n- ".join(err)) if err else print("OK")
    elif cmd == "montage":
        montage(arg)
