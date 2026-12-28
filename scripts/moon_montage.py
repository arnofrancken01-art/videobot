"""Montage voor format `moon`: Engelse tekst, landkaartjes en geluid over 3D-beelden.

  python scripts/moon_montage.py episodes/m001.json [--still 0,90,300]
"""
import argparse
import io
import json
import math
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon

ROOT, FPS = moon.ROOT, moon.FPS
PLATE = ROOT / "public/plate/moon"
FLAGS = ROOT / "public/flags"
W, H = 1080, 1920

WHITE = (255, 255, 255)
YELLOW = (255, 214, 51)
RED_PINK = (255, 82, 118)
FOOT_COLOR = (225, 238, 255)
STROKE = (8, 16, 40)

FOOT_TEXT = "Real land areas \u00b7 tiniest countries drawn larger \u00b7 2025 GDP per person \u00b7 World Bank"

# Korte Engelse namen voor alle 63 landen plus RUS
NAMES = {
    "MCO": "MONACO", "LIE": "LIECHTENSTEIN", "LUX": "LUXEMBOURG", "IRL": "IRELAND",
    "CHE": "SWITZERLAND", "SGP": "SINGAPORE", "ISL": "ICELAND", "NOR": "NORWAY",
    "USA": "USA", "DNK": "DENMARK", "QAT": "QATAR", "NLD": "NETHERLANDS",
    "AUS": "AUSTRALIA", "SWE": "SWEDEN", "AUT": "AUSTRIA", "DEU": "GERMANY",
    "ISR": "ISRAEL", "BEL": "BELGIUM", "SMR": "SAN MARINO", "GBR": "UK",
    "FIN": "FINLAND", "CAN": "CANADA", "AND": "ANDORRA", "ARE": "UAE",
    "NZL": "NEW ZEALAND", "FRA": "FRANCE", "MLT": "MALTA", "CYP": "CYPRUS",
    "ITA": "ITALY", "BHS": "BAHAMAS", "ESP": "SPAIN", "SVN": "SLOVENIA",
    "KOR": "SOUTH KOREA", "JPN": "JAPAN", "CZE": "CZECHIA", "EST": "ESTONIA",
    "SAU": "SAUDI ARABIA", "LTU": "LITHUANIA", "KWT": "KUWAIT", "BRN": "BRUNEI",
    "GUY": "GUYANA", "PRT": "PORTUGAL", "BHR": "BAHRAIN", "POL": "POLAND",
    "SVK": "SLOVAKIA", "BRB": "BARBADOS", "HRV": "CROATIA", "GRC": "GREECE",
    "LVA": "LATVIA", "HUN": "HUNGARY", "URY": "URUGUAY", "KNA": "ST. KITTS",
    "ATG": "ANTIGUA", "ROU": "ROMANIA", "BGR": "BULGARIA", "CRI": "COSTA RICA",
    "OMN": "OMAN", "PLW": "PALAU", "PAN": "PANAMA", "SYC": "SEYCHELLES",
    "TTO": "TRINIDAD", "TUR": "TURKEY", "CHL": "CHILE",
    "RUS": "RUSSIA",
}

# Verspreide vaste punten voor --still wanneer info.json ontbreekt
FALLBACK_PTS = [
    (320, 740), (740, 820), (540, 960), (300, 1080), (760, 1140),
    (460, 700), (680, 940), (360, 900), (620, 1180), (500, 820),
    (280, 840), (780, 720), (540, 1100), (380, 1200), (700, 1040),
]


def font_file():
    from fontTools.ttLib import TTFont
    out = Path("/tmp/inter900.ttf")
    if not out.exists():
        f = TTFont(ROOT / "node_modules/@fontsource/inter/files/inter-latin-900-normal.woff2")
        f.flavor = None
        f.save(out)
    return str(out)


@lru_cache(maxsize=None)
def _load_font(font_path, size):
    from PIL import ImageFont
    return ImageFont.truetype(font_path, size)


@lru_cache(maxsize=None)
def _load_flag(code, fw, fh, radius, allow_missing):
    import resvg_py
    from PIL import Image, ImageChops, ImageDraw

    svg_path = FLAGS / f"{code}.svg"
    if svg_path.exists():
        png = resvg_py.svg_to_bytes(svg_string=svg_path.read_text(encoding="utf-8"), width=fw * 3)
        fl = Image.open(io.BytesIO(png)).convert("RGBA").resize((fw, fh), Image.LANCZOS)
    elif allow_missing:
        fl = Image.new("RGBA", (fw, fh), (60, 90, 145, 255))
        ImageDraw.Draw(fl).rectangle((0, fh // 2, fw, fh), fill=(210, 225, 245, 255))
    else:
        raise FileNotFoundError(f"vlag ontbreekt: {svg_path}")

    mask = Image.new("L", (fw, fh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, fw - 1, fh - 1), radius, fill=255)
    fl.putalpha(ImageChops.darker(fl.getchannel("A"), mask))
    return fl


def _interp_full(t, landen):
    if not landen or t <= 0.0:
        return 0.0
    dur = 0.3
    total = 0.0
    prev_f = 0.0
    for r in landen:
        rt, rf = r["t"], r["full"]
        df = max(0.0, rf - prev_f)
        prev_f = rf
        if t <= rt:
            continue
        if t - rt >= dur:
            total += df
        else:
            u = (t - rt) / dur
            total += df * (u * u * (3.0 - 2.0 * u))
    return total


def _overlaps(a, b, pad=12):
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _place_card(pref_x, pref_y, w, h, placed):
    min_x, max_x = 40.0, W - 40.0 - w - 3
    min_y, max_y = 560.0, 1340.0 - h - 6
    x0 = min(max(pref_x, min_x), max_x)
    y0 = min(max(pref_y, min_y), max_y)
    box = (x0, y0, x0 + w, y0 + h)
    if all(not _overlaps(box, p) for p in placed):
        return box

    candidates = []
    for bx0, by0, bx1, by1 in placed:
        for cx, cy in (
            (x0, by0 - h - 14),
            (x0, by1 + 14),
            (bx0 - w - 14, y0),
            (bx1 + 14, y0),
            (bx0 - w - 14, by0 - h - 14),
            (bx1 + 14, by0 - h - 14),
            (bx0 - w - 14, by1 + 14),
            (bx1 + 14, by1 + 14),
        ):
            nx = min(max(cx, min_x), max_x)
            ny = min(max(cy, min_y), max_y)
            cand = (nx, ny, nx + w, ny + h)
            if all(not _overlaps(cand, p) for p in placed):
                candidates.append(cand)

    if not candidates:
        for gy in range(int(min_y), int(max_y) + 1, 20):
            for gx in range(int(min_x), int(max_x) + 1, 40):
                cand = (float(gx), float(gy), float(gx + w), float(gy + h))
                if all(not _overlaps(cand, p) for p in placed):
                    candidates.append(cand)

    if candidates:
        return min(candidates, key=lambda c: (c[0] - x0) ** 2 + (c[1] - y0) ** 2)
    return box


def _metrics(x):
    landen = x["landen"]
    by_iso = {r["iso3"]: r for r in landen}
    n_before_usa = next(i for i, r in enumerate(landen) if r["iso3"] == "USA")
    usa_pct = round(by_iso["USA"]["area"] / moon.MOON * 100)
    aus_pct = round(by_iso["AUS"]["area"] / moon.MOON * 100)
    can_t = by_iso["CAN"]["t"]
    can_count = sum(1 for r in landen if r["t"] <= can_t)
    can_deel = round(by_iso["CAN"]["area"] / moon.MOON * 100)
    full_pct = round(x["full"] * 100)
    stop_iso = x["stop"]["iso3"]
    stop_name = NAMES.get(stop_iso, stop_iso)
    times_floor = math.floor(x["stop"]["times"])
    return {
        "n_before_usa": n_before_usa,
        "usa_pct": usa_pct,
        "aus_pct": aus_pct,
        "can_count": can_count,
        "can_deel": can_deel,
        "full_pct": full_pct,
        "stop_name": stop_name,
        "times_floor": times_floor,
        "ind_rank": x["rank"]["IND"],
    }


def draw(job):
    from PIL import Image, ImageChops, ImageDraw

    f, x, m, frame_pts, font, plate, out_path, allow_missing = job
    F = lambda s: _load_font(font, s)
    t = f / FPS
    landen = x["landen"]
    komt, botst, einde = x["komt"], x["botst"], x["einde"]

    img_path = Path(plate) / f"{f:05d}.jpg"
    if img_path.exists():
        im = Image.open(img_path).convert("RGB").resize((W, H), Image.LANCZOS)
    elif allow_missing:
        im = Image.new("RGB", (W, H), (10, 15, 30))
    else:
        raise FileNotFoundError(f"beeld ontbreekt: {img_path}")

    # Het beeld veert mee: groot bij elke klap, klein op elke tel van de muziek
    z = 0.0
    for hit_t, g in [(v, 0.075) for v in moon.GROOT.values()] + [(botst, 0.13), (einde, 0.05)]:
        if t >= hit_t:
            z += g * math.exp(-(t - hit_t) * 8)
    if t >= moon.KLAP and not komt <= t < botst:
        z += 0.014 * math.exp(-((t - moon.KLAP) % moon.TEL) * 11)
    z += 0.05 * max(0.0, min(1.0, (t - komt) / (botst - komt))) if t < botst else 0.0
    if z > 0.0005:
        zw, zh = W / (1 + z), H / (1 + z)
        zx, zy = (W - zw) / 2, 960 - zh / 2
        im = im.resize((W, H), Image.BICUBIC, box=(zx, zy, zx + zw, zy + zh))
    flash = max([0.0] + [g * (1 - (t - h) / 0.12) for h, g in [(moon.KLAP, 0.35), (botst, 0.5)] if 0 <= t - h < 0.12])
    if flash:
        im = Image.blend(im, Image.new("RGB", (W, H), WHITE), flash)

    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)

    # Kaartjes bij elke landing (max 3 tegelijk: reuzen voorrang, daarna nieuwste)
    active = []
    for i, r in enumerate(landen):
        is_big = r["iso3"] in moon.GROOT
        dur = 1.5 if is_big else 0.75
        if r["t"] <= t < r["t"] + dur:
            if frame_pts is None:
                px, py = FALLBACK_PTS[i % len(FALLBACK_PTS)]
                vis = 1
            else:
                pt = frame_pts.get(r["iso3"])
                if not pt or len(pt) < 3 or pt[2] <= 0:
                    continue
                px, py, vis = 540 + (pt[0] - 540) * (1 + z), 960 + (pt[1] - 960) * (1 + z), pt[2]
            if vis > 0:
                active.append((1 if is_big else 0, r["t"], i, r, float(px), float(py), is_big, dur))

    active.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    placed = []
    for _, _, _, r, px, py, is_big, dur in active[:3]:
        age = t - r["t"]
        rem = dur - age
        alpha = 1.0 if rem >= 0.12 else max(0.0, rem / 0.12)
        if alpha <= 0.01:
            continue

        name = NAMES.get(r["iso3"], r["iso3"])
        if is_big:
            fw, fh, frad, fsize, ch, pad_l, gap, pad_r = 64, 48, 8, 48, 92, 24, 16, 28
        else:
            fw, fh, frad, fsize, ch, pad_l, gap, pad_r = 44, 33, 6, 32, 62, 18, 12, 22
        ft = F(fsize)
        tw = ld.textlength(name, ft)
        cw = min(int(pad_l + fw + gap + tw + pad_r), W - 84)
        box = _place_card(px - cw / 2, py - ch - 18, cw, ch, placed)
        placed.append(box)

        x0, y0, _, _ = box
        rad = ch // 2

        card = Image.new("RGBA", (int(cw) + 4, int(ch) + 7), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((3, 6, cw + 2, ch + 5), rad, fill=(5, 12, 36, 120))
        cd.rounded_rectangle((0, 0, cw - 1, ch - 1), rad, fill=(255, 255, 255, 248))
        fl = _load_flag(r["c"], fw, fh, frad, allow_missing)
        card.alpha_composite(fl, (pad_l, (ch - fh) // 2))
        cd.text((pad_l + fw + gap, ch / 2), name, font=ft, fill=(14, 24, 58, 255), anchor="lm")
        if alpha < 0.999:
            a_ch = card.getchannel("A").point(lambda v: int(v * alpha))
            card.putalpha(a_ch)
        lay.alpha_composite(card, (int(round(x0)), int(round(y0))))

    # Teller onderaan (0 tot KOMT): achtergrondvlak en balk op de RGBA-laag
    full_now = 0.0
    landed_count = 0
    if t < komt:
        landed_count = sum(1 for r in landen if r["t"] <= t)
        full_now = _interp_full(t, landen)
        ld.rounded_rectangle((40, 1380, 1040, 1520), 24, fill=(8, 16, 40, 165))
        bar_x, bar_y, bar_w, bar_h = 370, 1468, 646, 36
        bar_r = bar_h // 2
        bar = Image.new("RGBA", (bar_w, bar_h), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bar)
        bd.rounded_rectangle((0, 0, bar_w - 1, bar_h - 1), bar_r, fill=(12, 20, 44, 190))
        fill_w = int(round(bar_w * max(0.0, min(1.0, full_now))))
        if fill_w > 0:
            fill_im = Image.new("RGBA", (bar_w, bar_h), (0, 0, 0, 0))
            ImageDraw.Draw(fill_im).rectangle((0, 0, fill_w - 1, bar_h - 1), fill=(255, 214, 51, 255))
            bar_mask = Image.new("L", (bar_w, bar_h), 0)
            ImageDraw.Draw(bar_mask).rounded_rectangle((0, 0, bar_w - 1, bar_h - 1), bar_r, fill=255)
            fill_im.putalpha(ImageChops.darker(fill_im.getchannel("A"), bar_mask))
            bar.alpha_composite(fill_im)
        bd.rounded_rectangle((0, 0, bar_w - 1, bar_h - 1), bar_r, outline=(255, 255, 255, 130), width=3)
        lay.alpha_composite(bar, (bar_x, bar_y))

    im = Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")
    d = ImageDraw.Draw(im)

    def pop(a):
        if t < a:
            return 0.0
        if t >= a + 0.18:
            return 1.0
        return 1.12 - abs((t - a) / 0.18 - 0.75) * 0.48

    def line(y, parts, size, k=1.0, align="center", x_pos=540):
        sz = int(round(size * k))
        if sz < 4:
            return
        while sz > 16:
            sw = max(4, sz // 11)
            if sum(d.textlength(s, F(sz)) for s, _ in parts) + 2 * sw <= 990:
                break
            sz -= 2
        ft = F(sz)
        sw = max(4, sz // 11)
        total_w = sum(d.textlength(s, ft) for s, _ in parts)
        px = x_pos - total_w / 2 if align == "center" else float(x_pos)
        for s, c in parts:
            d.text((px, y), s, font=ft, fill=c, anchor="lm", stroke_width=sw, stroke_fill=STROKE)
            px += d.textlength(s, ft)

    # Koppen: elke kop wisselt op een klap van de muziek
    usa, aus, can, vol = (*moon.GROOT.values(), moon.VOL)
    half = moon.MAAT / 2
    if t < usa - half:
        k = 1.0 if t < 0.1 else pop(0.0)
        line(262, [("WHO GETS A SPOT", WHITE)], 82, k)
        line(352, [("ON THE MOON?", YELLOW)], 88, k)
    elif t < usa:
        k = pop(usa - half)
        line(262, [(f"{m['n_before_usa']} RICHEST IN.", WHITE)], 82, k)
        line(352, [("STILL EMPTY", YELLOW)], 88, k)
    elif t < aus:
        k = pop(usa)
        line(262, [("THE USA TAKES", WHITE)], 82, k)
        line(352, [(f"{m['usa_pct']}% OF THE MOON", YELLOW)], 88, k)
    elif t < can:
        k = pop(aus)
        line(262, [("THEN AUSTRALIA", WHITE)], 82, k)
        line(352, [(f"TAKES {m['aus_pct']}%", YELLOW)], 88, k)
    elif t < can + moon.MAAT * 0.75:
        k = pop(can)
        line(262, [("CANADA TAKES", WHITE)], 82, k)
        line(352, [(f"ANOTHER {m['can_deel']}%", YELLOW)], 88, k)
    elif t < vol:
        k = pop(can + moon.MAAT * 0.75)
        line(262, [("IS YOUR COUNTRY", WHITE)], 82, k)
        line(352, [("IN YET?", YELLOW)], 88, k)
    elif t < komt:
        k = pop(vol)
        line(262, [(f"{x['n']} IN. {m['full_pct']}% FULL", WHITE)], 82, k)
        line(352, [("WHO'S NEXT?", YELLOW)], 88, k)
    elif t < botst:
        k = pop(komt)
        line(262, [("NEXT IN LINE:", WHITE)], 82, k)
        line(352, [(m["stop_name"], YELLOW)], 88, k)
    elif botst <= t < einde:
        k = pop(botst)
        line(262, [(f"{x['n']} FIT.", WHITE)], 82, k)
        line(352, [(f"{m['stop_name']} DOESN'T!", RED_PINK)], 88, k)
        line(1480, [(f"{m['times_floor']}\u00d7", RED_PINK), (" TOO BIG FOR THE GAP", WHITE)], 54, k)
    elif t >= einde:
        k = pop(einde)
        line(262, [(f"{x['left']} COUNTRIES", WHITE)], 82, k)
        line(352, [("STAY ON EARTH", YELLOW)], 88, k)
        line(1480, [("INDIA IS ", WHITE), (f"#{m['ind_rank']}", YELLOW), (" IN LINE", WHITE)], 54, k)
        line(1570, [("WHERE IS YOURS?", YELLOW)], 62, pop(einde + 0.12))

    # Kleine subkop tot de eerste klap
    if t < usa:
        line(480, [("RICHEST COUNTRIES FIRST", WHITE)], 42)

    # Tellerteksten (0 tot KOMT)
    if t < komt:
        line(1432, [(str(landed_count), YELLOW)], 96, 1.0, align="center", x_pos=196)
        line(1498, [("COUNTRIES IN", WHITE)], 28, 1.0, align="center", x_pos=196)
        line(1426, [(f"{full_now * 100:.1f}%", YELLOW), (" FULL", WHITE)], 46, 1.0, align="left", x_pos=370)

    # Voetregel op y 1690
    line(1690, [(FOOT_TEXT, FOOT_COLOR)], 28)

    im.save(out_path, quality=95)


def sound(ep, x, out):
    import numpy as np

    SR, L = 48000, x["landen"]
    n = int(x["frames"] / FPS * SR)
    komt, botst, einde = x["komt"], x["botst"], x["einde"]

    def read(p, sec=None):
        c = ["ffmpeg", "-v", "error"] + (["-t", str(sec)] if sec else []) + ["-i", str(p), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
        return np.frombuffer(subprocess.run(c, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()

    def norm(a):
        peak = float(np.abs(a).max()) if len(a) else 0.0
        return a / peak if peak > 1e-6 else a

    def pitch(a, rate):
        if len(a) < 2:
            return a
        idx = np.arange(0.0, len(a) - 1, rate)
        if len(idx) == 0:
            return a[:1]
        i0 = idx.astype(int)
        frac = (idx - i0)[:, None].astype(np.float32)
        return a[i0] * (1.0 - frac) + a[i0 + 1] * frac

    mix = np.zeros((n, 2), np.float32)
    m = read(ROOT / f"public/music/{ep['music']}.mp3", n / SR + 0.5)[:n]
    rms = float(np.sqrt((m ** 2).mean()))
    if rms > 1e-6:
        m *= 0.23 / rms
    mix[:len(m)] = m   # de stilte voor Rusland zit al in de muziek zelf

    def add(a, t_sec, gain):
        i = max(0, int(t_sec * SR))
        a = a[:max(0, n - i)]
        if len(a):
            mix[i:i + len(a)] += a * gain

    pop_sfx, wh, boom, ding = [
        norm(read(ROOT / f"public/sfx/{s}.wav"))
        for s in ("pop", "whoosh", "boom", "ding")
    ]
    rg = np.random.default_rng(7)

    # Per landing een korte pop (zacht, licht wisselende toonhoogte die geleidelijk oploopt)
    for i, r in enumerate(L):
        frac = i / max(1, len(L) - 1)
        rate = (0.85 + 0.55 * frac) * rg.uniform(0.95, 1.05)
        add(pitch(pop_sfx, rate), r["t"], 0.045 * rg.uniform(0.8, 1.15))
        if r["iso3"] in moon.GROOT:
            add(pitch(wh, rg.uniform(0.85, 1.05)), max(0.0, r["t"] - x["vlucht"] * 0.7), 0.16)
            add(boom, r["t"], 0.22)

    # rise.wav net voor KOMT, harde boom op BOTST, ding op EINDE
    add(boom, botst, 0.5)
    add(ding, einde, 0.12)

    fo = min(len(mix), int(0.7 * SR))
    if fo > 0:
        mix[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]

    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
         "-af", "loudnorm=I=-16:TP=-2:LRA=11", "-ar", str(SR), str(out)],
        input=np.tanh(mix * 1.1).astype(np.float32).tobytes(),
        check=True,
    )


def montage(ep_path, stills=None):
    ep = json.loads(Path(ep_path).read_text())
    x = moon.expand()
    m = _metrics(x)
    out_dir = ROOT / "out"
    out_dir.mkdir(exist_ok=True)
    font = font_file()
    info_path = PLATE / "info.json"

    if stills is not None:
        bad = [f for f in stills if not 0 <= f < x["frames"]]
        if bad:
            sys.exit(f"ongeldige framenummers voor --still (0..{x['frames'] - 1}): {bad}")
        info = json.loads(info_path.read_text()) if info_path.exists() else None
        for f in stills:
            frame_pts = info[f].get("p", {}) if (info is not None and f < len(info) and isinstance(info[f], dict)) else None
            out_file = out_dir / f"moon_still_{f}.jpg"
            draw((f, x, m, frame_pts, font, str(PLATE), str(out_file), True))
            print("geschreven:", out_file)
        return

    if not info_path.exists():
        sys.exit(f"info ontbreekt: {info_path}")
    info = json.loads(info_path.read_text())
    lost = [f for f in range(x["frames"]) if not (PLATE / f"{f:05d}.jpg").exists()]
    if lost or len(info) != x["frames"]:
        sys.exit(f"beelden of info ontbreken: {lost[:10]} (ontbrekend {len(lost)}, info {len(info)}/{x['frames']})")

    video = out_dir / f"{ep['id']}.mp4"
    with tempfile.TemporaryDirectory(prefix="moon_montage_") as tmp:
        tmp_dir = Path(tmp)
        frames_dir = tmp_dir / "frames"
        frames_dir.mkdir()
        wav_path = tmp_dir / "moon.wav"

        jobs = [
            (f, x, m, info[f].get("p", {}), font, str(PLATE), str(frames_dir / f"{f:05d}.jpg"), False)
            for f in range(x["frames"])
        ]
        with ProcessPoolExecutor(6) as p:
            list(p.map(draw, jobs, chunksize=8))

        sound(ep, x, wav_path)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{frames_dir}/%05d.jpg",
             "-i", str(wav_path), "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
             "-movflags", "+faststart", str(video)],
            check=True,
        )
    if ep["id"] != "video":
        (out_dir / "video.mp4").write_bytes(video.read_bytes())   # render_one.sh stuurt out/video.mp4 door
    keep = {k: ep.get(k) for k in ("id", "format", "title", "music", "source", "voiceless")}
    (ROOT / "src/timeline.json").write_text(json.dumps({**keep, "fps": FPS, "durationInFrames": x["frames"], "segments": []}, indent=1))
    print("geschreven:", video)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Moon montage: tekst, kaartjes en geluid over 3D-beelden.")
    ap.add_argument("episode", help="Pad naar afleveringsbestand, bijv. episodes/m001.json")
    ap.add_argument("--still", help="Kommagescheiden framenummers om als jpg te bewaren, bijv. 0,90,300")
    args = ap.parse_args()
    still_list = [int(s.strip()) for s in args.still.split(",") if s.strip()] if args.still else None
    montage(args.episode, stills=still_list)
