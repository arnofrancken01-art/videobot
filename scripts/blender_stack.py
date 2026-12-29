"""3D-beeld voor format `stack3d`: landen vallen als blokken op elkaar naast één hoge toren (bv. India).

Leest src/timeline.json (dus NA tts.py en align.py: elk blok landt op het woord) en maakt:
  public/plate/layout.json   schermposities per frame, zodat Remotion de labels op de blokken kan tekenen
  public/plate/00000.jpg ... de beelden zelf
Gebruik (Python 3.11 met `pip install bpy==4.2.0 resvg-py`, geen Blender-installatie of GPU nodig):
  python scripts/blender_stack.py layout
  python scripts/blender_stack.py frames 0 10      (deel 0 van 10; GitHub Actions draait de delen tegelijk)
  python scripts/blender_stack.py still 0,40,200   (losse beelden om te bekijken)
"""
import json, math, random, re

import bpy, bmesh, resvg_py
from mathutils import Vector
from blender_kit import ROOT, TEX, aim, box, clamp, cloud, flag_png, flag_svg, link, mat, mix, norm, puffs, run, smooth, studio, to_screen

tl = json.loads((ROOT / "src/timeline.json").read_text())
FPS, N = tl["fps"], tl["durationInFrames"]
hero = tl["hero"]
TOP = 24.0                       # hoogte van de grote toren
UNIT = TOP / hero["value"]       # alle hoogtes op dezelfde schaal: de vergelijking klopt dus echt
W, D, X = 4.6, 4.0, 2.75         # breedte, diepte en afstand van de torens tot het midden

drops, reveal = [], None
for s in tl["segments"]:
    for d in s["props"].get("drops", []):
        w = next(w for w in s["words"] if norm(w["word"]).startswith(norm(d["at"])))
        drops.append({**d, "t": w["start"] + 0.1})
    if s["props"].get("reveal"):
        reveal = s["start"]
z = 0.0
for d in drops:
    d["z"], d["h"] = z, d["value"] * UNIT
    z += d["h"]
STACK = z
OVER = max(0.0, STACK - TOP)      # "net wel": zoveel steekt de stapel boven de toren uit (0 bij "net niet")
T1 = drops[0]["t"]                # tot vlak voor het eerste blok blijft het openingsbeeld staan: nooit een leeg moment
END = N / FPS

# ---------- wiskunde voor de beweging ----------
FALL = 0.26


def block(d, t):
    """(z van de onderkant, hoogteschaal) van een blok op tijd t; None = nog niet in beeld."""
    u = t - d["t"]
    if u < -FALL:
        return None
    if u < 0:
        return d["z"] + 11 * (1 - (1 + u / FALL) ** 2), 1.12
    return d["z"], 1 - 0.34 * math.exp(-u * 11) * math.cos(u * 26) * min(1, 1.6 / max(d["h"], 0.8))


def drift(i, d, t):
    """Openingsbeeld: de blokken zweven verkleind naast de toren. Ze schieten weg en vallen daarna een voor een.
    Op het einde springt de stapel terug in deze stand, zodat de lus naadloos is. Geeft (positie, schaal, draai, aandeel)."""
    gone = smooth((t - T1 + 0.85) / 0.45)
    back = smooth((t - END + 0.6) / 0.5)
    k = back if t > END / 2 else 1.0
    base = 1.3 + sum(q["h"] * 0.6 + 1.0 for q in drops[:i])
    wob = math.tau * (t if t < END / 2 else t - END) / 4 + i * 1.9
    pos = Vector((X + 0.5 + 0.7 * math.sin(i * 2.4), 0, base + 0.25 * math.sin(wob) + (gone * 34 if t < END / 2 else 0)))
    return pos, 0.6, (0.10 * math.sin(wob + 1), 0.16 * math.sin(i * 1.7 + wob * 0.5), 0.35 * math.sin(i * 2.1)), k


def stack_top(t):
    """Vloeiende hoogte van de stapel (de camera volgt die)."""
    return sum(d["h"] * smooth((t - d["t"] + 0.35) / 0.7) for d in drops)


def camera(t):
    """(positie, kijkpunt). Begint en eindigt op hetzelfde totaalbeeld, zodat de video naadloos opnieuw start."""
    wide = (Vector((4.5, -47, 9.0)), Vector((0, 0, 14.2)))
    top = stack_top(t)
    near = (Vector((mix(7.0, 3.0, top / TOP), -21 - 0.30 * top, top + 4.2)), Vector((0.7, 0, top + 0.6)))
    k_in = smooth((t - T1 + 0.85) / 0.75)
    k_out = smooth((t - reveal + 0.1) / 0.9)
    k = k_in * (1 - k_out)
    pos, look = wide[0].lerp(near[0], k), wide[1].lerp(near[1], k)
    # Na de onthulling: inzoomen op het verschil bovenaan (gaatje of voorsprong), daarna terug naar het begin.
    gap = (Vector((3.5, -25, 26.5 + OVER)), Vector((0.2, 0, 23.0 + OVER)))
    g = smooth((t - reveal - 1.1) / 0.9) * (1 - smooth((t - END + 0.75) / 0.7))
    pos, look = pos.lerp(gap[0], g), look.lerp(gap[1], g)
    for d in drops:  # schok bij elke landing
        u = t - d["t"]
        if u >= 0:
            a = 0.10 + 0.075 * d["h"]
            look = look + Vector((0.4 * math.sin(u * 61), 0, math.sin(u * 47))) * a * math.exp(-u * 9)
    return pos, look


# ---------- scène ----------
sc, cam = studio()


def tall_flag(code):
    """Vlag voor de hoge toren: de banen worden uitgerekt, maar het embleem in het midden blijft rond."""
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", flag_svg(code), flags=re.S)
    w, h = 640, round(640 * TOP / W)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}">'
           f'<svg x="0" y="0" width="{w}" height="{h}" viewBox="4 0 40 480" preserveAspectRatio="none">{inner}</svg>'
           f'<svg x="0" y="{h / 2 - 240}" width="{w}" height="480" viewBox="213 166 214 148" preserveAspectRatio="xMidYMid slice">{inner}</svg></svg>')
    out = TEX / f"{code}-tall.png"
    out.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=w)))
    return out


def flag_tower(code):
    """Toren voor de andere landen: de vlag telkens opnieuw boven elkaar."""
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", flag_svg(code), flags=re.S)
    n = round(TOP / (W * 0.75))
    rows = "".join(f'<svg x="0" y="{k * 480}" width="640" height="480" viewBox="0 0 640 480">{inner}</svg>' for k in range(n))
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="640" height="{n * 480}">{rows}</svg>'
    out = TEX / f"{code}-tower.png"
    out.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=640)))
    return out


tower = box("hero", W, D, TOP, mat("hero", img=(tall_flag if hero["flag"] == "in" else flag_tower)(hero["flag"]), rough=0.3, coat=0.4), 0.16)
tower.location.x = -X
for d in drops:
    d["ob"] = box(d["flag"], W, D, d["h"], mat(d["flag"], img=flag_png(d["flag"]), rough=0.3, coat=0.4))
    d["ob"].location.x = X

# Eiland met een speelgoedstad: geeft schaal, zodat de torens reusachtig aanvoelen.
rnd = random.Random(7)
grass = mat("gras", (0.16, 0.46, 0.10), rough=0.9)
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=21, depth=2, location=(0, 4, -1))
bpy.context.object.data.materials.append(grass)
bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -1.2))
bpy.context.object.data.materials.append(mat("zee", (0.02, 0.24, 0.50), rough=0.18))
plaza = box("plein", 14, 9, 0.12, mat("plein", (0.72, 0.68, 0.60), rough=0.8), 0.04)
walls = [mat(f"huis{i}", c, rough=0.7) for i, c in enumerate([(0.85, 0.83, 0.78), (0.80, 0.42, 0.25), (0.90, 0.70, 0.35), (0.45, 0.60, 0.72)])]
houses = {}
for m in walls:
    houses[m.name] = bmesh.new()
trees = bmesh.new()
for _ in range(520):
    r, a = 20 * math.sqrt(rnd.random()), rnd.random() * math.tau
    x, y = r * math.cos(a), 4 + r * math.sin(a)
    if abs(x) < 7.8 and abs(y) < 5.4:
        continue
    if rnd.random() < 0.55:
        s, h = rnd.uniform(0.5, 0.95), rnd.uniform(0.4, 1.0) * (2.0 if y > 7 else 1.0)
        bm = houses[rnd.choice(walls).name]
        vs = bmesh.ops.create_cube(bm, size=1)["verts"]
        for v in vs:
            v.co = Vector((x + v.co.x * s, y + v.co.y * s, (v.co.z + 0.5) * h))
    else:
        k = rnd.uniform(0.25, 0.5)
        vs = bmesh.ops.create_icosphere(trees, subdivisions=1, radius=k)["verts"]
        for v in vs:
            v.co += Vector((x, y, k * 0.9))
for name, bm in [*houses.items(), ("boom", trees)]:
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    me.materials.append(bpy.data.materials.get(name) or mat("boom", (0.05, 0.25, 0.06), rough=0.9))
    link(bpy.data.objects.new(name, me))

# Wolken: zachte bollen achter en naast de torens.
cm = mat("wolk", (1, 1, 1), rough=1.0, emit=0.25)
clouds = []
for cx, cy, cz, cs in [(-11, 9, 15, 1.5), (11.5, 8, 19.5, 1.7), (-8.5, 12, 24, 1.3), (9.5, 11, 10, 1.2), (1, 16, 28, 1.6), (-12, 14, 7, 1.2)]:
    clouds.append((cloud(rnd, cm, cx, cy, cz, cs), cx, 0.25 if cx < 0 else -0.25))

# Stofwolkjes bij een landing.
dust = puffs(rnd, cm, 44)


def pose(f):
    t = f / FPS
    for i, d in enumerate(drops):
        s, o = block(d, t), d["ob"]
        o.hide_render = s is None and t > T1 - 0.35
        if s:
            o.location = (X, 0, s[0])
            o.scale = (1 + (1 - s[1]) * 0.35, 1 + (1 - s[1]) * 0.35, s[1])
            o.rotation_euler = (0, 0, 0)
        if s is None or t > END - 0.6:
            pos, size, rot, k = drift(i, d, t)
            if s is None:
                o.location, o.scale, o.rotation_euler = pos, (size,) * 3, rot
            else:
                o.location = o.location.lerp(pos, k)
                o.scale = o.scale.lerp(Vector((size,) * 3), k)
                o.rotation_euler = [a * k for a in rot]
    last = next((d for d in reversed(drops) if t >= d["t"]), None)
    u = (t - last["t"]) / 0.5 if last else 9
    for o, a, k in dust:
        o.hide_render = not 0 <= u < 1
        if 0 <= u < 1:
            e = 1 - (1 - u) ** 3
            size = 0.42 * k * (1 - u) ** 1.5 * (0.7 + 0.12 * last["h"])
            o.location = (X + math.cos(a) * (2.5 + 2.4 * e * k), math.sin(a) * (2.2 + 2.0 * e * k), last["z"] + 0.15 + 0.5 * e * k)
            o.scale = (size,) * 3
    for o, x, v in clouds:
        o.location.x = x + v * math.sin(math.tau * t / END)
    pos, look = camera(t)
    aim(cam, pos, look)


def layout():
    rows = []
    for f in range(N):
        pose(f)
        row = {"hero": to_screen((-X, -D / 2, TOP)), "blocks": []}
        for d in drops:
            s = block(d, f / FPS)
            row["blocks"].append(None if s is None else [to_screen((d["ob"].location.x, -D / 2, s[0])), to_screen((d["ob"].location.x, -D / 2, s[0] + d["h"] * s[1]))])
        rows.append(row)
    return {"drops": [{k: d[k] for k in ("flag", "label", "value", "t")} for d in drops], "reveal": reveal, "frames": rows}


run(N, pose, layout)
