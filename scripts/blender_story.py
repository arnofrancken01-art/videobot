"""3D-verhaal voor format `story3d`: landen als personages (bollen met een vlag en ogen) in een speelgoedwereld.

Alles komt uit de aflevering: wie waar staat, welke emotie, welk camerashot en welke actie op welk woord (regels in docs/BRAIN.md, "3D-verhaal").
Leest src/timeline.json (na tts.py en align.py) en schrijft net als blender_stack.py public/plate/layout.json en de beelden:
  python scripts/blender_story.py layout | frames 0 18 | still 0,40,200
"""
import json, math, random

import bpy, bmesh, resvg_py
from mathutils import Euler, Vector
from blender_kit import OUT, ROOT, TEX, aim, box, clamp, cloud, flag_png, link, mat, mesh_object, mix, norm, puffs, run, smooth, studio, to_screen

tl = json.loads((ROOT / "src/timeline.json").read_text())
FPS, N = tl["fps"], tl["durationInFrames"]
SEGS = tl["segments"]
CAST = {c["id"]: c for c in tl["cast"]}
HOME = tl["cast"][1]              # het tweede personage krijgt het eilandje
FLY = 1.0                         # duur van een vlucht na een trap


def word_time(s, at):
    return s["start"] if at is None else next(w["start"] for w in s["words"] if norm(w["word"]).startswith(norm(at)))


acts = [{**a, "t": word_time(s, a.get("at")), "seg": i} for i, s in enumerate(SEGS) for a in s["props"].get("do", [])]
of = lambda kind: [a for a in acts if a["act"] == kind]
first = lambda kind: next((a["t"] for a in acts if a["act"] == kind), 1e9)
kicks = of("kick")
STAGE = tl.get("stage", "isle")  # isle = vasteland en eilandje, land = samen op één eiland, split = elk zijn eigen land met zee ertussen
GROUND = tl.get("ground", "grass")
DECOR = tl.get("decor", "town")
ISLE = (kicks[0]["to"] if kicks else HOME["at"]) if STAGE == "isle" else HOME["at"] if STAGE == "split" else 0.0
starts = [0.0] + [s["start"] - 0.04 for s in SEGS[1:]] + [N / FPS + 1]
seg_at = lambda t: next(i for i in range(len(SEGS)) if t < starts[i + 1])


def pop_in(u, d=0.45):
    """0 naar 1 met een veer erin."""
    return 0.0 if u <= 0 else 1 - math.exp(-u / d * 5) * math.cos(u / d * 7)


def size_at(cid, t):
    """Straal van een personage; de actie `grow` laat hem groeien of krimpen."""
    r = CAST[cid]["size"]
    for a in of("grow"):
        if a["who"] == cid and t >= a["t"]:
            r = mix(r, a["to"], min(1.15, pop_in(t - a["t"], 0.6)))
    return r


# ---------- waar is elk personage, en in welke houding ----------
def state(cid, t):
    """(positie van het onderste punt, hoogteschaal, draaiing om de kijkas, kijkrichting -1..1)."""
    c = CAST[cid]
    r, i = size_at(cid, t), seg_at(t)
    p, squash, roll = Vector((c["at"], 0, 0)), 1.0, 0.0
    for s in SEGS[: i + 1]:
        k = SEGS.index(s)
        if cid in s["props"].get("place", {}):
            p.x = s["props"]["place"][cid]
        for a in (a for a in acts if a["seg"] == k):
            u = t - a["t"]
            if a["act"] == "go" and a["who"] == cid and t >= starts[k]:
                q = clamp((t - starts[k]) / a.get("dur", 0.7))
                p.x = mix(p.x, a["to"], smooth(q))
                p.z = abs(math.sin(q * math.pi * 2)) * r * 0.45
            if a["act"] in ("kick", "launch") and a["who"] == cid:
                way = 1 if a["act"] == "kick" else -1
                hit = -0.35 < u < 0.35
                if hit:                    # uithalen en dan beuken
                    p.x += way * r * (-0.35 * smooth((u + 0.35) / 0.2) + 1.0 * smooth((u + 0.12) / 0.12)) * (1 - smooth(u / 0.35))
                    roll = way * 0.35 * smooth((u + 0.12) / 0.12) * (1 - smooth(u / 0.35))
            if a["act"] in ("kick", "launch") and a.get("target") == cid and u > 0:  # `pass` heeft ook een target, maar daar vliegt alleen het voorwerp
                q = clamp(u / FLY)
                if a["act"] == "kick":
                    p.x, p.z = mix(p.x, a["to"], q), 4 * 3.4 * q * (1 - q)
                    roll = math.tau * 2 * q if q < 1 else 0
                    if u > FLY:
                        squash = 1 - 0.4 * math.exp(-(u - FLY) * 7) * math.cos((u - FLY) * 19)
                else:
                    p.x, p.z, roll = p.x - 15 * u, 11 * u - 5 * u * u, -9 * u
    s, sg = SEGS[i], SEGS[i]["props"]
    u = t - s["start"]
    if sg.get("who") == cid and t < s["end"]:      # wie praat, stuitert mee op zijn woorden
        w = next((w for w in s["words"] if w["start"] <= t < w["end"] + 0.05), None)
        if w:
            q = clamp((t - w["start"]) / max(0.12, w["end"] - w["start"]))
            squash *= 1 + 0.10 * math.sin(q * math.pi)
            p.z += 0.10 * r * math.sin(q * math.pi)
    mood = mood_of(cid, t)
    if p.z < 0.01:
        squash *= 1 + 0.018 * math.sin(t * 5 + r * 3)
        if 0 <= u < 0.4:
            squash *= 1 - 0.12 * math.exp(-u * 9) * math.cos(u * 24)
    if mood == "sad":
        p.x += 0.03 * r * math.sin(t * 34)
    if mood == "angry":
        p.x += 0.02 * r * math.sin(t * 60)
    for a in of("coins"):                          # op zijn eigen stapel munten, op schaal
        if a["seg"] == i:
            for q in a["stacks"]:
                if q["who"] == cid:
                    p.z += stack_height(a, q, t)
    others = [k for k in CAST if k != cid]
    face = sg.get("look", {}).get(cid)
    if face is None:
        shot = sg["shot"].split(":")[0]
        face = 0.0 if shot in ("close", "tv", "city") or (shot == "island" and STAGE == "isle") else math.copysign(0.75, CAST_X(others[0], t) - p.x) if others else 0.0
    return p, squash, roll, face


def CAST_X(cid, t):
    """Ruwe x van een ander personage (zonder zijn animatie), alleen om naar elkaar te kijken."""
    x = CAST[cid]["at"]
    for k, s in enumerate(SEGS[: seg_at(t) + 1]):
        x = s["props"].get("place", {}).get(cid, x)
        for a in (a for a in acts if a["seg"] == k and t >= a["t"]):
            if a["act"] == "go" and a["who"] == cid or a["act"] == "kick" and a["target"] == cid:
                x = a["to"]
    return x


def mood_of(cid, t):
    m = "neutral"
    for s in SEGS[: seg_at(t) + 1]:
        m = s["props"].get("mood", {}).get(cid, m)
    return m


COIN = 13.0
def stack_height(a, q, t):
    top = max(x["value"] for x in a["stacks"])
    return COIN * q["value"] / top * smooth((t - a["t"] + 0.15) / 0.9)


# ---------- camera: elk segment is een eigen shot, met een harde knip en een trage beweging ----------
def camera(t):
    i = seg_at(t)
    s = SEGS[i]
    kind, _, who = s["props"]["shot"].partition(":")
    q = clamp((t - starts[i]) / max(0.5, starts[i + 1] - starts[i]))
    ids = list(CAST)
    if kind == "duo":
        a, b = (state(c, starts[i])[0] for c in ids[:2])
        m = Vector(((a.x + b.x) / 2 + 0.3, 0, 1.9))
        d, h = max(19, 2.35 * (abs(a.x - b.x) + size_at(ids[0], t) + size_at(ids[1], t))) - 1.5 * q, 1.6
    elif kind == "follow":
        p, r = state(who, t)[0], CAST[who]["size"]
        m = Vector((p.x, 0, r + p.z * 0.75))
        d, h = mix(16, 9.5, smooth((q - 0.12) / 0.8)), 1.8
    elif kind == "tv":
        m = Vector((CAST_X(who, t), 0, CAST[who]["size"] * 1.15))
        d, h = 14 - 2 * q, 0.5
    elif kind == "close":
        r = size_at(who, t)
        m = Vector((CAST_X(who, t), 0, r * 1.45))
        d, h = r * (8.6 - 1.6 * q), 0.6
    elif kind == "island":
        m = Vector((ISLE, 0, 1.7))
        d, h = (15.5 if STAGE == "isle" else 23) - 2.0 * q, 3.4
    elif kind == "prop":                           # inzoomen op een voorwerp
        a = next(a for a in of("prop") if a["kind"] == who)
        m = Vector((a.get("x", 0), a.get("y", -0.6), 0.9))
        d, h = 9.5 - 2.0 * q, 1.5
    elif kind == "city":
        m = Vector((ISLE, 0, 2.6))
        d, h = 25 + 3 * q, 7.5
    elif kind == "wide":
        xs = [CAST_X(c, t) for c in ids]
        k = max([smooth((t - a["t"] + 0.15) / 1.0) for a in of("coins") if a["seg"] == i] or [0])
        m = Vector((sum(xs) / 2 + 0.2, 0, mix(3.0, 8.3, k)))
        d, h = mix(25, 33, k), mix(3, 4, k)
    else:                                          # meet
        xs = [CAST_X(c, starts[i + 1] - 0.05) for c in ids]
        m = Vector((sum(xs) / 2 - 0.35, 0, 2.2))
        d, h = 18.5 - 1.5 * q, 1.6
    side = 0.10 * math.sin(i * 2.3) + 0.05 * (q - 0.5)
    pos = m + Vector((d * side, -d, h))
    for a in acts:                                 # schok bij een klap of landing
        for t0, size in ((a["t"], 0.3), (a["t"] + FLY, 0.2)) if a["act"] in ("kick", "launch") else ((a["t"] + 0.12, 0.08),) if a["act"] in ("towers", "factories") else ():
            u = t - t0
            if 0 <= u < 1:
                m = m + Vector((0.5 * math.sin(u * 61), 0, math.sin(u * 47))) * size * math.exp(-u * 8)
    return pos, m


# ---------- scène ----------
sc, cam = studio()
rnd = random.Random(tl["id"])
white = mat("wit", (1, 1, 1), rough=1.0, emit=0.25)

# Ogen: per stemming een vorm (dezelfde als in src/scenes/Chat.tsx): ooglid boven en onder als schuine lijn, binnen en buiten.
LIDS = {"neutral": (-1.3, -1.3, 1.3, 1.3), "happy": (-1.3, -1.3, 0.25, 0.25), "angry": (0.05, -0.95, 1.3, 1.3), "smug": (-0.2, -0.3, 1.3, 1.3),
        "shocked": (-1.3, -1.3, 1.3, 1.3), "sad": (-0.95, 0.0, 1.3, 1.3), "blink": (0.0, 0.0, 0.12, 0.12)}
eye_white = mat("oogwit", (1, 1, 1), rough=0.4, emit=0.35)
eye_black = mat("oogrand", (0.01, 0.01, 0.015), rough=0.5)


def eyes(mood, r):
    """Beide ogen als dun velletje op de bol: wit met een zwarte rand."""
    grow = 1.25 if mood == "shocked" else 1.0
    rx, rz, cz, dx = 0.20 * grow, 0.27 * grow, 0.12, 0.29
    bm = bmesh.new()
    for layer, (edge, lift) in enumerate([(0.036, 1.008), (0.0, 1.018)]):
        for side in (-1, 1):
            ti, to, bi, bo = LIDS[mood]
            a, b, e = rx + edge, rz + edge, edge / rz
            rows, cols, grid = 10, 28, []
            for j in range(cols + 1):
                x = -math.cos(math.pi * j / cols)          # -1 .. 1, dichter bij de randen
                k = (1 - side * x) / 2                     # 1 = binnenkant (bij de neus)
                hi = min(math.sqrt(max(0, 1 - x * x)) * b / rz, -mix(to, ti, k) + e)
                lo = max(-math.sqrt(max(0, 1 - x * x)) * b / rz, -mix(bo, bi, k) - e)
                if hi < lo:
                    hi = lo = (hi + lo) / 2
                col = []
                for n in range(rows + 1):
                    px, pz = side * dx + x * a, cz + mix(lo, hi, n / rows) * rz
                    v = Vector((px, -math.sqrt(max(0.05, 1 - px * px - pz * pz)), pz)).normalized() * r * lift
                    col.append(bm.verts.new(v))
                grid.append(col)
            for j in range(cols):
                for n in range(rows):
                    f = bm.faces.new((grid[j][n], grid[j + 1][n], grid[j + 1][n + 1], grid[j][n + 1]))
                    f.material_index = layer
    return mesh_object("ogen-" + mood, bm, eye_black, eye_white, smooth_shade=True)


tear_mat = mat("traan", (0.25, 0.65, 1.0), rough=0.05, coat=1.0, emit=0.25)
black = mat("zwart", (0.01, 0.01, 0.012), rough=0.12, coat=1.0)


# Kenmerk per land: daaraan herkent de kijker de vaste groep. Alles in eenheden van de straal, bovenop het hoofd.
def shape(name, m, *rings, sx=1.0, sy=1.0, at=(0, 0, 0), tilt=(0, 0, 0), seg=40):
    """Draaivorm uit (straal, hoogte)-ringen; gedraaid en geplaatst in de mesh zelf, zodat hij aan de bol kan hangen."""
    bm = bmesh.new()
    loops = [[bm.verts.new((q * sx * math.cos(k / seg * math.tau), q * sy * math.sin(k / seg * math.tau), z)) for k in range(seg)] for q, z in rings]
    for a, b in zip(loops, loops[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(loops[-1]); bm.faces.new(loops[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rot = Euler(tilt).to_matrix()
    for v in bm.verts:
        v.co = rot @ v.co + Vector(at)
    o = mesh_object(name, bm, m, smooth_shade=True)
    o.modifiers.new("wn", "WEIGHTED_NORMAL")
    return o


def accessory(item, r):
    R = lambda *rings: [(q * r, z * r) for q, z in rings]
    top = lambda z, y=0.0: (0, y * r, z * r)
    if item == "tophat":
        felt, band = mat("hoed", (0.015, 0.015, 0.02), rough=0.45), mat("lint", (0.55, 0.03, 0.05), rough=0.5)
        return [shape("hoed", felt, *R((0.80, 0), (0.82, 0.04), (0.80, 0.07), (0.50, 0.08), (0.48, 0.3), (0.52, 0.82), (0.50, 0.86), (0.1, 0.86)), at=top(0.80), tilt=(0, 0.12, 0)),
                shape("lint", band, *R((0.505, 0.10), (0.505, 0.26)), at=top(0.80), tilt=(0, 0.12, 0))]
    if item == "cowboyhat":
        hide, band = mat("leer", (0.42, 0.20, 0.07), rough=0.7), mat("band", (0.12, 0.05, 0.02), rough=0.5)
        brim = shape("rand", hide, *R((0.45, 0.02), (0.9, 0.0), (1.14, 0.05), (1.16, 0.09), (0.9, 0.05), (0.45, 0.08)), at=top(0.74))
        for v in brim.data.vertices:                 # rand krult links en rechts omhoog
            v.co.z += 0.30 * r * (abs(v.co.x) / (1.16 * r)) ** 3
        return [brim, shape("kroon", hide, *R((0.62, 0), (0.60, 0.25), (0.50, 0.50), (0.40, 0.56), (0.2, 0.50), (0.05, 0.46)), sy=0.85, at=top(0.76)),
                shape("band", band, *R((0.628, 0.05), (0.618, 0.17)), sy=0.86, at=top(0.76))]
    if item == "hardhat":
        yellow = mat("helm", (0.98, 0.62, 0.02), rough=0.25, coat=0.8)
        return [shape("helm", yellow, *R((0.86, 0), (0.88, 0.05), (0.78, 0.07), (0.74, 0.22), (0.60, 0.42), (0.38, 0.55), (0.1, 0.60)), at=top(0.58), tilt=(-0.05, 0, 0)),
                shape("klep", yellow, *R((0.72, 0), (0.74, 0.03), (0.70, 0.06)), at=top(0.56, -0.28), tilt=(0.06, 0, 0)),
                shape("kam", yellow, *R((0.55, 0), (0.50, 0.22), (0.30, 0.36), (0.05, 0.40)), sx=0.2, at=top(0.82))]
    if item == "cricketcap":
        blue = mat("pet", (0.02, 0.10, 0.48), rough=0.6)
        return [shape("pet", blue, *R((0.76, 0), (0.77, 0.12), (0.68, 0.32), (0.45, 0.48), (0.08, 0.54)), at=top(0.62)),
                shape("klep", blue, *R((0.62, 0), (0.64, 0.03), (0.60, 0.06)), sy=0.85, at=top(0.66, -0.55), tilt=(0.18, 0, 0)),
                shape("knop", mat("knop", (0.95, 0.45, 0.05), rough=0.5), *R((0.07, 0), (0.08, 0.04), (0.02, 0.07)), at=top(1.15))]
    if item == "beanie":
        wool, edge = mat("wol", (0.90, 0.88, 0.80), rough=1.0), mat("boord", (0.72, 0.28, 0.08), rough=1.0)
        return [shape("muts", wool, *R((0.74, 0.1), (0.70, 0.32), (0.50, 0.55), (0.15, 0.66)), at=top(0.58)),
                shape("boord", edge, *R((0.80, 0), (0.86, 0.06), (0.86, 0.17), (0.78, 0.22)), at=top(0.56)),
                shape("pompon", edge, *R((0.05, -0.16), (0.14, -0.08), (0.17, 0), (0.14, 0.08), (0.05, 0.16)), at=top(1.32))]
    if item == "flower":
        petal, heart = mat("bloem", (1.0, 0.92, 0.86), rough=0.6, emit=0.1), mat("hart", (1.0, 0.62, 0.05), rough=0.6)
        c = Vector((0.52, -0.42, 0.80)) * r
        out = [shape("hart", heart, *R((0.12, 0), (0.12, 0.05), (0.03, 0.09)), at=c, tilt=(0.55, 0.55, 0))]
        rot = Euler((0.55, 0.55, 0)).to_matrix()
        for k in range(5):
            a = k / 5 * math.tau
            out.append(shape("blad", petal, *R((0.20, 0), (0.22, 0.02), (0.12, 0.05)), sy=0.72, seg=20, at=c + rot @ (Vector((math.cos(a), math.sin(a), 0)) * 0.24 * r), tilt=tuple((rot @ Euler((0, 0, a)).to_matrix()).to_euler())))
        return out
    return []


balls = {}
for cid, c in CAST.items():
    r = c["size"]
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=40, radius=r)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        for l in f.loops:
            q = l.vert.co / r
            l[uv].uv = (0.5 + q.x * 0.485, 0.5 + q.z * 0.485)
    ball = mesh_object(cid, bm, mat(cid, img=flag_png(c["flag"]), rough=0.28, coat=0.5), smooth_shade=True)
    faces = {}
    for m in LIDS:
        faces[m] = eyes(m, r)
        faces[m].parent = ball
    shades = []
    if any(a["act"] == "shades" and a["who"] == cid for a in acts):
        for x, w, h in ((-0.33, 0.54, 0.60), (0.33, 0.54, 0.60), (0, 0.4, 0.10)):
            g = box("bril", w * r, 0.10 * r, h * r, black, 0.07 * r)
            g.parent = ball
            shades.append((g, Vector((x * r, -1.04 * r, (-0.20 if h > 0.2 else 0.20) * r))))
    tears = []
    if any(a["act"] == "cry" and a["who"] == cid for a in acts):
        for j in range(16):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.10 * r)
            tears.append(mesh_object("traan", bm, tear_mat, smooth_shade=True))
    for o in accessory(c.get("item"), r):
        o.parent = ball
    balls[cid] = {"ob": ball, "eyes": faces, "shades": shades, "tears": tears}

# Vasteland links, eilandje rechts, zee eromheen.
grass, sand = mat("gras", {"grass": (0.17, 0.47, 0.10), "snow": (0.86, 0.92, 0.98), "sand": (0.84, 0.62, 0.32)}[GROUND], rough=0.9), mat("zand", (0.86, 0.70, 0.42), rough=0.9)


def disc(name, r, z0, z1, m):
    """Ronde plak met zachte rand; oorsprong in het midden."""
    bm = bmesh.new()
    prof = [(0, z1), (r - 0.35, z1), (r - 0.1, z1 - 0.08), (r, z1 - 0.3), (r, z0)]
    rings = [[bm.verts.new((q * math.cos(a / 96 * math.tau), q * math.sin(a / 96 * math.tau), z)) for a in range(96)] if q else [bm.verts.new((0, 0, z))] for q, z in prof]
    for a, b in zip(rings, rings[1:]):
        for j in range(96):
            k = (j + 1) % 96
            bm.faces.new((a[0], b[j], b[k]) if len(a) == 1 else (a[j], b[j], b[k], a[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm, m, smooth_shade=True)


LAND_X, LAND_R = {"isle": (-13.2, 13.4), "split": (-13.2, 12.0), "land": (0.0, 10.5)}[STAGE]
land = [disc("land", LAND_R, -1.4, 0, grass), disc("strand", LAND_R + 0.7, -1.4, -0.28, sand)]
for o in land:
    o.location = (LAND_X, 3, 0)
if STAGE == "split":                               # spiegelbeeld rechts
    for o in [disc("land2", LAND_R, -1.4, 0, grass), disc("strand2", LAND_R + 0.7, -1.4, -0.28, sand)]:
        o.location = (-LAND_X, 3, 0)
isle = [disc("eiland", 2.0, -1.4, 0, grass), disc("eilandstrand", 2.6, -1.4, -0.28, sand)]
for o in isle:
    o.location = (ISLE, 0.4, 0)
bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -0.62))
bpy.context.object.data.materials.append(mat("zee", (0.02, 0.27, 0.52), rough=0.16))

walls = [mat(f"huis{i}", c, rough=0.7) for i, c in enumerate([(0.85, 0.83, 0.78), (0.80, 0.42, 0.25), (0.90, 0.70, 0.35), (0.45, 0.60, 0.72)])]
roof, leaf, bark = mat("dak", (0.62, 0.17, 0.10), rough=0.8), mat("blad", (0.05, 0.27, 0.06), rough=0.9), mat("stam", (0.33, 0.19, 0.09), rough=0.9)


def prism(bm, x, y, z, w, d, h, tip=1.0):
    for v in bmesh.ops.create_cube(bm, size=1)["verts"]:
        k = tip if v.co.z > 0 else 1.0
        v.co = Vector((x + v.co.x * w * k, y + v.co.y * d, z + (v.co.z + 0.5) * h))


town, roofs, trees = {m.name: bmesh.new() for m in walls}, bmesh.new(), bmesh.new()
for n in range(0 if DECOR == "none" else 330 if STAGE == "isle" else 520):
    side = -1 if STAGE == "split" and n % 2 else 1
    a, q = rnd.random() * math.tau, (LAND_R - 1.2) * math.sqrt(rnd.random())
    x, y = LAND_X + q * math.cos(a), 3 + q * math.sin(a)
    if y < 3.6 and (x > -11 or STAGE == "land"):                       # speelveld vrij houden
        continue
    x *= side
    if DECOR == "town" and rnd.random() < 0.4:
        w, h = rnd.uniform(0.7, 1.1), rnd.uniform(0.6, 1.1)
        prism(town[rnd.choice(walls).name], x, y, 0, w, w, h)
        prism(roofs, x, y, h, w * 1.15, w * 1.15, 0.45, 0.05)
    else:
        if GROUND == "snow":                       # dennen in de sneeuw
            k = rnd.uniform(0.8, 1.6)
            for j in range(3):
                for v in bmesh.ops.create_cone(trees, cap_ends=True, segments=10, radius1=k * (0.55 - 0.13 * j), radius2=0.02, depth=k * 0.75)["verts"]:
                    v.co += Vector((x, y, k * (0.5 + 0.42 * j)))
            continue
        k = rnd.uniform(0.35, 0.75)
        for v in bmesh.ops.create_icosphere(trees, subdivisions=2, radius=k)["verts"]:
            v.co += Vector((x, y, k * 0.95))
for name, bm in town.items():
    mesh_object(name, bm, bpy.data.materials[name])
mesh_object("daken", roofs, roof)
mesh_object("bomen", trees, leaf, smooth_shade=True)

# Palmboom op het eilandje: klein, eenzaam.
bm = bmesh.new()
rings = [[bm.verts.new((0.6 * (j / 20) ** 2 + math.cos(k / 12 * math.tau) * (0.13 - j * 0.0025 + 0.018 * (j % 2)), math.sin(k / 12 * math.tau) * (0.13 - j * 0.0025 + 0.018 * (j % 2)), j * 0.131)) for k in range(12)] for j in range(21)]
for a, b in zip(rings, rings[1:]):
    for k in range(12):
        bm.faces.new((a[k], a[(k + 1) % 12], b[(k + 1) % 12], b[k]))
palm = [mesh_object("stam", bm, bark, smooth_shade=True)]
bm = bmesh.new()
for j in range(8):
    a = j / 8 * math.tau
    pts = []
    for k in range(7):
        q = k / 6
        c = Vector((0.6 + math.cos(a) * 1.35 * q, math.sin(a) * 1.35 * q, 2.6 + 0.38 * math.sin(q * 2.6) - 0.75 * q * q))
        w = Vector((-math.sin(a), math.cos(a), 0)) * 0.21 * math.sin(math.pi * (0.12 + 0.86 * q))
        pts.append((bm.verts.new(c - w - Vector((0, 0, 0.06))), bm.verts.new(c), bm.verts.new(c + w - Vector((0, 0, 0.06)))))
    for a1, b1 in zip(pts, pts[1:]):
        bm.faces.new((a1[0], b1[0], b1[1], a1[1])); bm.faces.new((a1[1], b1[1], b1[2], a1[2]))
palm.append(mesh_object("palmblad", bm, leaf))
for o in palm:
    o.location = (ISLE - 1.75, 1.0, 0)

GROW = min(first("factories"), first("towers"), first("ships")) - 0.35


def facade(name, wall, glass, cols, rows):
    """Gevel met ramen als textuur."""
    cells = "".join(f'<rect x="{6 + i * 20}" y="{5 + j * 16}" width="13" height="10" rx="1.5" fill="{rnd.choice(glass)}"/>' for i in range(cols) for j in range(rows))
    p = TEX / f"{name}.png"
    p.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=f'<svg xmlns="http://www.w3.org/2000/svg" width="{cols * 20 + 5}" height="{rows * 16 + 5}"><rect width="100%" height="100%" fill="{wall}"/>{cells}</svg>', width=(cols * 20 + 5) * 3)))
    return mat(name, img=p, rough=0.3, coat=0.3)


grown = []   # (object, starttijd): schiet uit de grond
if of("towers"):
    skins = [facade(f"gevel{i}", w, g, 5, 14) for i, (w, g) in enumerate([("#DDE8F2", ["#3E7FB8", "#5FA3D8", "#2F6699"]), ("#2F5F93", ["#A9DBFF", "#FFE59A", "#7FBDEB"]), ("#F3EBDD", ["#4C88B5", "#7DB1D6"]), ("#1F3B5C", ["#FFD978", "#8CCBF5", "#5C9CCB"])])]
    t0 = first("towers")
    spots = [(-3.6, 3.0, 4.6), (-2.4, 4.0, 7.4), (-1.0, 3.3, 5.6), (0.3, 4.6, 9.2), (-4.4, 4.6, 6.0), (1.5, 5.4, 6.8), (-3.1, 5.6, 8.2)]
    for j, (x, y, h) in enumerate(spots):
        b = box("toren", rnd.uniform(0.95, 1.25), 1.0, h, skins[j % 4], 0.05)
        b.location = (ISLE + x, y, 0)
        grown.append((b, t0 + 0.05 * j))
    for j in range(3):                            # drie torens met een schip erop: de skyline die iedereen herkent
        b = box("hotel", 0.8, 0.9, 5.0, skins[2], 0.05)
        b.location = (ISLE + 2.1 + j * 1.15, 3.2, 0)
        grown.append((b, t0 + 0.25))
    deck = box("dek", 4.1, 1.1, 0.32, mat("dek", (0.92, 0.92, 0.9), rough=0.5), 0.14)
    deck.location = (ISLE + 3.35, 3.2, 5.0)
    grown.append((deck, t0 + 0.6))
smoke = []
if of("factories"):
    brick, metal = mat("baksteen", (0.70, 0.27, 0.16), rough=0.8), mat("schouw", (0.88, 0.86, 0.82), rough=0.6)
    for j, x in enumerate((-3.5, 2.9)):
        b = box("fabriek", 1.9, 1.3, 1.15, brick, 0.05)
        b.location = (ISLE + x, 1.5, 0)
        parts = [b]
        for k in (-0.55, 0.0, 0.55):
            tooth = box("tand", 0.5, 1.2, 0.35, metal, 0.05)
            tooth.location = (ISLE + x + k, 1.5, 1.12)
            parts.append(tooth)
        ch = box("schoorsteen", 0.3, 0.3, 2.2, metal, 0.04)
        ch.location = (ISLE + x + 0.6, 2.2, 0)
        for o in [*parts, ch]:
            grown.append((o, first("factories") + 0.12 * j))
        for o, a, k in puffs(rnd, white, 6):
            smoke.append((o, Vector((ISLE + x + 0.6, 2.2, 2.25)), a, k))
ships = []
if of("ships"):
    hull = [mat("romp0", (0.75, 0.10, 0.08), rough=0.4), mat("romp1", (0.05, 0.16, 0.40), rough=0.4)]
    boxes = [mat(f"container{i}", c, rough=0.5) for i, c in enumerate([(0.95, 0.60, 0.05), (0.10, 0.45, 0.75), (0.80, 0.15, 0.12), (0.12, 0.55, 0.30), (0.9, 0.9, 0.88)])]
    for j, (y, x1) in enumerate([(-6.0, -2.4), (-8.2, 1.4)]):
        root = link(bpy.data.objects.new("schip", None))
        h = box("romp", 3.6, 0.95, 0.62, hull[j], 0.16)
        cab = box("brug", 0.45, 0.8, 1.15, boxes[4], 0.05)
        cab.location = (1.4, 0, 0.6)
        parts = [h, cab]
        for a in range(5):
            for b in range(2 + (a % 2)):
                k = box("container", 0.5, 0.75, 0.30, rnd.choice(boxes), 0.02)
                k.location = (-1.4 + a * 0.53, 0, 0.6 + b * 0.31)
                parts.append(k)
        for o in parts:
            o.parent = root
        ships.append((root, parts, y, ISLE + x1, first("ships") + 0.25 * j))

# Voorwerpen: vallen met een veer in beeld op een woord (`prop`), of vliegen van het ene personage naar het andere (`pass`).
def ball_part(m, r, at, sc=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * sc[0], v.co.y * sc[1], v.co.z * sc[2])) + Vector(at)
    return mesh_object("deel", bm, m, smooth_shade=True)


def rod(m, r0, r1, h, at=(0, 0, 0), tilt=(0, 0, 0)):
    return shape("staaf", m, (r0, 0), (r1, h), at=at, tilt=tilt, seg=20)


def at_box(w, d, h, m, at, bevel=0.05):
    o = box("doos", w, d, h, m, bevel)
    o.location = at
    return o


def build(kind, a):
    if kind in ("pig", "panda"):
        if kind == "pig":
            body = face = legs = mat("varken", (0.95, 0.48, 0.52), rough=0.55)
            dark, ear = mat("snuit", (0.80, 0.28, 0.34), rough=0.5), mat("oor", (0.85, 0.36, 0.42), rough=0.6)
        else:
            body = face = mat("pandawit", (0.95, 0.95, 0.93), rough=0.8)
            legs = dark = ear = mat("pandazwart", (0.02, 0.02, 0.025), rough=0.8)
        out = [ball_part(body, 0.62, (0.1, 0, 0.72), (1.25, 0.95, 0.95)), ball_part(face, 0.46, (-0.62, -0.18, 0.98))]
        for x in (-0.35, 0.55):
            for y in (-0.3, 0.3):
                out.append(rod(legs, 0.15, 0.17, 0.45, (x, y, 0)))
        for s in (-1, 1):
            out.append(ball_part(ear, 0.15, (-0.62 + s * 0.28, -0.12, 1.40), (1, 0.6, 1.1)))
            if kind == "panda":
                out.append(ball_part(dark, 0.13, (-0.66 + s * 0.18, -0.56, 1.04), (0.9, 0.5, 1.2)))
            out.append(ball_part(eye_white if kind == "panda" else black, 0.05, (-0.66 + s * 0.17, -0.63 if kind == "panda" else -0.60, 1.08)))
        out.append(ball_part(dark, 0.17, (-0.68, -0.62, 0.90), (1.1, 0.6, 0.8)) if kind == "pig" else ball_part(dark, 0.07, (-0.66, -0.65, 0.90)))
        return out
    if kind == "flag":
        pole, cloth = mat("mast", (0.85, 0.85, 0.88), rough=0.3, metal=0.4), mat("doek", img=flag_png(a["flag"]), rough=0.7)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new()
        g = [[bm.verts.new((0.05 + 1.9 * u / 14, 0.12 * math.sin(u * 0.75) * u / 14, 2.2 + 1.3 * v / 4)) for v in range(5)] for u in range(15)]
        for u in range(14):
            for v in range(4):
                f = bm.faces.new((g[u][v], g[u + 1][v], g[u + 1][v + 1], g[u][v + 1]))
                for l, (p, q) in zip(f.loops, ((u, v), (u + 1, v), (u + 1, v + 1), (u, v + 1))):
                    l[uv].uv = (p / 14, q / 4)
        return [rod(pole, 0.06, 0.05, 3.6), ball_part(gold, 0.11, (0, 0, 3.65)), mesh_object("doek", bm, cloth, smooth_shade=True)]
    if kind == "tents":
        out = []
        for j, (x, y) in enumerate([(-1.3, 0.5), (0.1, 0.9), (1.4, 0.4)]):
            out.append(shape("tent", mat("tent", (0.90, 0.86, 0.74), rough=0.9), (0.72, 0), (0.05, 1.05), at=(x, y, 0), seg=4, tilt=(0, 0, 0.35)))
        return out
    if kind == "gold":
        out = []
        for j, (x, z) in enumerate([(-0.55, 0), (0, 0), (0.55, 0), (-0.28, 0.27), (0.28, 0.27), (0, 0.54)]):
            out.append(at_box(0.5, 0.95, 0.25, gold, (x, 0, z), 0.05))
        return out
    if kind == "moneybag":
        sack = mat("zak", (0.66, 0.46, 0.22), rough=0.9)
        return [shape("zak", sack, (0.45, 0), (0.68, 0.25), (0.66, 0.6), (0.36, 0.98), (0.20, 1.08), (0.34, 1.28), (0.05, 1.24)),
                shape("touw", gold, (0.23, 1.03), (0.25, 1.08), (0.23, 1.13)), shape("munt", gold, (0.24, 0), (0.24, 0.05), (0.18, 0.06), at=(0, -0.62, 0.52), tilt=(1.57, 0, 0))]
    if kind == "bottle":
        glass, label = mat("glas", (0.25, 0.10, 0.02), rough=0.08, coat=1.0), mat("etiket", (0.95, 0.90, 0.75), rough=0.8)
        return [shape("fles", glass, (0.34, 0), (0.36, 0.08), (0.36, 0.95), (0.13, 1.25), (0.13, 1.62), (0.15, 1.7)), shape("etiket", label, (0.365, 0.28), (0.365, 0.75))]
    if kind == "teapot":
        china, blue = mat("porselein", (0.95, 0.96, 0.98), rough=0.15, coat=0.8), mat("blauw", (0.06, 0.18, 0.62), rough=0.2, coat=0.8)
        return [shape("pot", china, (0.35, 0), (0.62, 0.2), (0.68, 0.48), (0.52, 0.8), (0.30, 0.92)), shape("rand", blue, (0.685, 0.42), (0.69, 0.48), (0.67, 0.54)),
                shape("deksel", blue, (0.32, 0.9), (0.2, 1.02), (0.05, 1.05)), ball_part(blue, 0.09, (0, 0, 1.12)), rod(china, 0.13, 0.08, 0.72, (0.52, 0, 0.35), (0, 0.85, 0)),
                shape("oor", china, (0.24, -0.05), (0.32, 0), (0.24, 0.05), (0.2, 0), at=(-0.72, 0, 0.5), tilt=(1.57, 0, 0))]
    if kind == "plant":
        pot = mat("bloempot", (0.72, 0.30, 0.14), rough=0.8)
        out = [shape("bloempot", pot, (0.32, 0), (0.44, 0.45), (0.50, 0.46), (0.50, 0.58), (0.42, 0.58)), rod(bark, 0.06, 0.04, 0.6, (0, 0, 0.5))]
        for j in range(9):
            q = j / 9 * math.tau * 2
            out.append(ball_part(leaf, 0.26, (0.34 * math.cos(q), 0.34 * math.sin(q), 0.95 + 0.10 * j), (1, 1, 0.55)))
        return out
    if kind == "crate":
        wood, dark = mat("kist", (0.55, 0.34, 0.15), rough=0.85), mat("lat", (0.36, 0.20, 0.08), rough=0.85)
        out = [at_box(1.1, 1.1, 1.0, wood, (0, 0, 0.04))]
        for x in (-0.5, 0.5):
            out.append(at_box(0.16, 1.18, 1.08, dark, (x, 0, 0), 0.03))
        return out
    if kind == "island":                               # een klein eiland om te ruilen of te verkopen
        a1, b1 = disc("ruil", 1.1, -0.2, 0.55, grass), disc("ruilstrand", 1.3, -0.2, 0.3, sand)
        return [a1, b1, *[ball_part(leaf, 0.28, (x, y, 0.75)) for x, y in ((-0.45, 0.2), (0.1, 0.45), (0.5, 0.0))]]
    raise SystemExit(f"onbekend voorwerp {kind}")


KINDS = ("pig", "panda", "flag", "tents", "gold", "moneybag", "bottle", "teapot", "plant", "crate", "island")
gold = mat("goud", (0.95, 0.60, 0.08), rough=0.28, metal=0.55, coat=0.3)
props = []
for a in [*of("prop"), *of("pass")]:
    root = link(bpy.data.objects.new("voorwerp", None))
    parts = build(a["kind"], a)
    for o in parts:
        o.parent = root
    props.append((root, parts, a))

# Oorlogsschepen met zeilen.
if of("warships"):
    wood, sail = mat("scheepshout", (0.30, 0.15, 0.06), rough=0.7), mat("zeil", (0.95, 0.92, 0.84), rough=0.9)
    for j, (y, x1) in enumerate([(-9.8, 1.7), (-11.4, -1.5)] if STAGE == "land" else [(-6.0, -1.8), (-7.6, 1.8)]):
        root = link(bpy.data.objects.new("oorlogsschip", None))
        parts = [box("romp", 3.8, 1.0, 0.75, wood, 0.22), box("achterdek", 0.9, 0.95, 0.5, wood, 0.1), box("streep", 3.6, 1.04, 0.14, sail, 0.03)]
        parts[1].location, parts[2].location = (1.45, 0, 0.7), (0, 0, 0.42)
        for x, h in ((-1.1, 2.6), (0.1, 3.1), (1.2, 2.3)):
            parts.append(rod(wood, 0.06, 0.04, h, (x, 0, 0.6)))
            for k in range(2):
                s1 = box("zeil", 0.10, 1.35 - 0.35 * k, h * 0.36, sail, 0.03)
                s1.location, s1.rotation_euler = (x - 0.12, 0, 0.95 + h * 0.42 * k), (0, 0, 1.1)
                parts.append(s1)
        for o in parts:
            o.parent, o["oorlog"] = root, 1
        root.scale = (0.62,) * 3
        ships.append((root, parts, y, ISLE + x1, first("warships") + 0.3 * j))

# Muntstapels, op schaal.
coins = []
CH = 0.26
for a in of("coins"):
    for q in a["stacks"]:
        r = CAST[q["who"]]["size"] * 0.72
        n = max(1, round(COIN * q["value"] / max(x["value"] for x in a["stacks"]) / CH))
        bm = bmesh.new()
        for j in range(n):
            ox, oy = rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05)
            for ring in (r,):
                vs = bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=ring, radius2=ring, depth=CH * 0.86)["verts"]
                for v in vs:
                    v.co += Vector((ox, oy, -(j + 0.5) * CH))
        o = mesh_object("munten", bm, gold)
        o.modifiers.new("rand", "BEVEL").width = 0.035
        coins.append((o, a, q, n * CH))

# Televisie rond een personage.
tvs = []
for a in of("tv"):
    r = CAST[a["who"]]["size"]
    root = link(bpy.data.objects.new("tv", None))
    case, scr = mat("kast", (0.42, 0.20, 0.08), rough=0.35, coat=0.6), mat("scherm", (0.05, 0.10, 0.26), rough=0.9, emit=0.12)
    w, h, th = 4.0 * r, 3.0 * r, 0.32 * r
    parts = [(box("k", w, 0.8 * r, th, case, 0.08), (0, -1.1 * r, -0.12 * r)), (box("k", w, 0.8 * r, th, case, 0.08), (0, -1.1 * r, h - th)),
             (box("k", th, 0.76 * r, h - 0.1 * r, case, 0.08), (-w / 2 + th / 2 + 0.01, -1.1 * r, -0.02 * r)), (box("k", th * 1.9, 0.76 * r, h - 0.1 * r, case, 0.08), (w / 2 - th * 0.95 - 0.01, -1.1 * r, -0.02 * r)),
             (box("k", w * 1.12, 0.1, h * 1.1, scr, 0.02), (0, 1.35 * r, 0))]
    for k in (0.62, 0.42):
        parts.append((box("knop", 0.3 * r, 0.14 * r, 0.3 * r, mat("knop", (0.9, 0.82, 0.62), rough=0.4), 0.06), (w / 2 - th * 0.95, -1.52 * r, h * k)))
    for d in (-1, 1):
        an = box("antenne", 0.05, 0.05, 1.25 * r, black, 0.01)
        an.rotation_euler = (0, d * 0.5, 0)
        parts.append((an, (0, -1.0 * r, h)))
    for o, p in parts:
        o.location, o.parent = p, root
    tvs.append((root, [o for o, _ in parts], a))

clouds = []
for cx, cy, cz, cs in [(-15, 26, 9, 1.8), (-3, 32, 13, 2.2), (9, 28, 8, 1.7), (17, 34, 14, 2.3), (3, 36, 20, 2.0), (-10, 34, 21, 1.9)]:
    clouds.append((cloud(rnd, white, cx, cy, cz, cs), cx, 0.25 if cx < 0 else -0.25))
dust = puffs(rnd, white, 26)
# Stof: bij de trap, bij de landing en als de gebouwen uit de grond schieten.
bursts = []
for a in acts:
    if a["act"] in ("kick", "launch"):
        s0 = state(a["target"], a["t"] - 0.02)[0]
        bursts.append((a["t"], Vector((s0.x, -0.3, CAST[a["target"]]["size"] * 0.8)), 0.8))
        if a["act"] == "kick":
            bursts.append((a["t"] + FLY, Vector((a["to"], 0, 0.1)), 1.0))
    if a["act"] == "towers":
        bursts.append((a["t"] + 0.05, Vector((ISLE, 2.4, 0.2)), 2.2))


def show(o, on):
    o.hide_render = not on


def pose(f):
    t = f / FPS
    i = seg_at(t)
    for cid, b in balls.items():
        p, sq, roll, face = state(cid, t)
        r0, r, o, mood = CAST[cid]["size"], size_at(cid, t), b["ob"], mood_of(cid, t)
        g = r / r0
        wide = 1 / math.sqrt(max(0.4, sq))
        o.location = (p.x, p.y, p.z + r * sq)
        o.scale = (wide * g, wide * g, sq * g)
        o.rotation_euler = Euler((-0.06, roll, face * 0.55), "XYZ")
        worn = [a["t"] for a in of("shades") if a["who"] == cid and t >= a["t"]]
        blink = (t + r) % 2.7 < 0.11 and mood not in ("shocked", "angry")
        for m, e in b["eyes"].items():
            show(e, m == ("blink" if blink else mood))
        for g, home in b["shades"]:
            k = smooth((t - worn[0] - 0.1) / 0.35) if worn else 0
            show(g, bool(worn) and mood != "angry")   # wie boos wordt, zet zijn bril af
            g.location = home + Vector((0, 0, (1 - k) * 3 * r))
        crying = any(a["act"] == "cry" and a["who"] == cid and a["seg"] == i for a in acts)
        for j, d in enumerate(b["tears"]):
            q = (t * 1.5 + j / len(b["tears"])) % 1
            side = 1 if j % 2 else -1
            show(d, crying)
            d.location = o.location + Vector((side * r * (0.42 + 0.75 * q), -r * (0.98 + 0.25 * q), r * (0.05 + 0.75 * q - 2.0 * q * q)))
            d.scale = (0.75 + 0.25 * q,) * 2 + (1.1,)
    big = 1 + 1.35 * smooth((t - GROW) / 0.7)
    for o in isle:
        o.scale = (big, big, 1)
        show(o, STAGE == "isle")
    for o, t0 in grown:
        k = pop_in(t - t0)
        show(o, t >= t0)
        if o.name.startswith(("dek", "tand")):
            o.scale = (k, k, k) if k > 0 else (0.001,) * 3
        else:
            o.scale = (1, 1, max(0.001, k))
    for j, (o, p, a, k) in enumerate(smoke):
        q = (t * 0.55 + j / 6) % 1
        show(o, t > first("factories") + 0.35)
        o.location = p + Vector((0.5 * q + 0.1 * math.sin(a), 0, 1.9 * q))
        o.scale = (0.12 + 0.34 * q * (1.3 - q) * k * 1.6,) * 3
    for root, parts, y, x1, t0 in ships:
        q = clamp((t - t0) / 1.5)
        root.location = (mix(ISLE + 13, x1, 1 - (1 - q) ** 3) - 0.12 * max(0, t - t0), y, -0.78 + 0.05 * math.sin(t * 2.4 + y))
        root.rotation_euler = (0.03 * math.sin(t * 2 + y), 0, 0)
        for o in parts:
            show(o, t >= t0 and SEGS[i]["props"]["shot"].split(":")[0] in (("city", "wide", "island") if o.get("oorlog") else ("city", "wide", "island", "meet")))
    for root, parts, a in props:
        u, last = t - a["t"], a["seg"] + a.get("shots", 99)
        on = i < last and (u >= 0 or (a["seg"] == 0 and "at" not in a))
        if a["act"] == "pass":                         # vliegt met een boog van who naar target en blijft daar liggen
            q = smooth(u / 0.8)
            x0, x1 = CAST_X(a["who"], t), CAST_X(a["target"], t)
            s1 = 1 if x1 > x0 else -1
            x0, x1 = x0 + s1 * (size_at(a["who"], t) + 0.5), x1 - s1 * (size_at(a["target"], t) + 0.7)
            root.location = (mix(x0, x1, q), -0.9, 3.4 * 4 * q * (1 - q) * 0.8)
            root.rotation_euler = (0, s1 * math.tau * q, 0)
        else:
            drop = 0 if a["seg"] == 0 and "at" not in a else 5 * max(0, 1 - u / 0.22) ** 1
            k = 1 - 0.3 * math.exp(-max(0, u - 0.22) * 9) * math.cos(max(0, u - 0.22) * 22) if u >= 0.22 else 1.0
            root.location = (a.get("x", 0), a.get("y", -0.6), drop + (1.36 if a.get("lying") else 0))
            root.rotation_euler = (0, math.radians(172) if a.get("lying") else 0, a.get("turn", 0))
            root.scale = (a.get("scale", 1) * (2 - k), a.get("scale", 1) * (2 - k), a.get("scale", 1) * k)
        for o in parts:
            show(o, on)
    for o, a, q, full in coins:
        show(o, a["seg"] == i and t > a["t"] - 0.1)
        o.location = (CAST_X(q["who"], t), 0, stack_height(a, q, t))
    for o in palm:
        show(o, STAGE == "isle" and not any(a["seg"] == i for a in of("tv")))
    for root, parts, a in tvs:
        root.location = (CAST_X(a["who"], t), 0, 0)
        for o in parts:
            show(o, a["seg"] == i)
    hit = next((b for b in reversed(bursts) if t >= b[0]), None)
    u = (t - hit[0]) / 0.55 if hit else 9
    for o, a, k in dust:
        show(o, u < 1)
        if u < 1:
            e = 1 - (1 - u) ** 3
            o.location = hit[1] + Vector((math.cos(a) * 1.9 * e * k, math.sin(a) * 1.4 * e * k, 0.7 * e * k)) * hit[2]
            o.scale = (0.30 * k * (1 - u) ** 1.4 * hit[2] ** 0.5,) * 3
    for o, x, v in clouds:
        o.location.x = x + v * t
    pos, look = camera(t)
    aim(cam, pos, look)


def layout():
    rows = []
    for f in range(N):
        pose(f)
        row = {}
        for cid, b in balls.items():
            c, r = b["ob"].location, size_at(cid, f / FPS)
            x, y = to_screen(c)
            row[cid] = [x, y, round(abs(to_screen(c + Vector((r, 0, 0)))[0] - x), 1)]   # midden en straal op het scherm
        rows.append(row)
    sounds = []
    for a in acts:
        add = {"kick": [("whoosh", -0.15, 0.6), ("boom", 0, 1), ("pop", FLY, 0.8)], "launch": [("whoosh", -0.15, 0.6), ("boom", 0, 1)], "factories": [("pop", 0, 0.7)],
               "ships": [("whoosh", 0, 0.5)], "towers": [("boom", 0, 0.8), ("rise", -1.2, 0.35)], "coins": [("ding", 0.65, 0.7), ("whoosh", 0, 0.4)], "shades": [("pop", 0.4, 0.5)], "tv": [("pop", 0, 0.5)], "prop": [("pop", 0, 0.7)], "pass": [("whoosh", 0, 0.5), ("pop", 0.7, 0.6)], "grow": [("rise", -0.6, 0.4), ("pop", 0.1, 0.6)], "warships": [("whoosh", 0, 0.5), ("boom", 0.5, 0.5)]}.get(a["act"], [])
        sounds += [{"t": round(max(0, a["t"] + dt), 3), "sfx": s, "volume": v} for s, dt, v in add]
    money = [{"t": a["t"], "seg": a["seg"], "stacks": a["stacks"], "prefix": a.get("prefix", "$"), "suffix": a.get("suffix", ""), "digits": a.get("digits", 0),
              "label": a.get("label", "GDP per person")} for a in of("coins")]
    return {"frames": rows, "sounds": sounds, "money": money, "cuts": starts[:-1]}


run(N, pose, layout)
