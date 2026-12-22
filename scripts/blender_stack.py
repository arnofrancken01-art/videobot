"""3D-beeld voor format `stack3d`: landen vallen als blokken op elkaar naast één hoge toren (bv. India).

Leest src/timeline.json (dus NA tts.py en align.py: elk blok landt op het woord) en maakt:
  public/plate/layout.json   schermposities per frame, zodat Remotion de labels op de blokken kan tekenen
  public/plate/00000.jpg ... de beelden zelf
Gebruik (Python 3.11 met `pip install bpy==4.2.0 resvg-py`, geen Blender-installatie of GPU nodig):
  python scripts/blender_stack.py layout
  python scripts/blender_stack.py frames 0 10      (deel 0 van 10; GitHub Actions draait de delen tegelijk)
  python scripts/blender_stack.py still 0,40,200   (losse beelden om te bekijken)
"""
import json, math, random, re, sys
from pathlib import Path

import bpy, bmesh, resvg_py
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public/plate"
TEX = Path("/tmp/plate-tex")
OUT.mkdir(parents=True, exist_ok=True)
TEX.mkdir(exist_ok=True)

tl = json.loads((ROOT / "src/timeline.json").read_text())
FPS, N = tl["fps"], tl["durationInFrames"]
norm = lambda w: "".join(c for c in w.lower() if c.isalnum())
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
T1 = drops[0]["t"]                # tot vlak voor het eerste blok blijft het openingsbeeld staan: nooit een leeg moment
END = N / FPS

# ---------- wiskunde voor de beweging ----------
clamp = lambda x: max(0.0, min(1.0, x))
smooth = lambda x: (lambda c: c * c * c * (c * (6 * c - 15) + 10))(clamp(x))
mix = lambda a, b, k: a + (b - a) * k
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
    # Na de onthulling: inzoomen op het gaatje bovenaan, daarna terug naar het begin.
    gap = (Vector((3.5, -25, 26.5)), Vector((0.2, 0, 23.0)))
    g = smooth((t - reveal - 1.1) / 0.9) * (1 - smooth((t - END + 0.75) / 0.7))
    pos, look = pos.lerp(gap[0], g), look.lerp(gap[1], g)
    for d in drops:  # schok bij elke landing
        u = t - d["t"]
        if u >= 0:
            a = 0.10 + 0.075 * d["h"]
            look = look + Vector((0.4 * math.sin(u * 61), 0, math.sin(u * 47))) * a * math.exp(-u * 9)
    return pos, look


# ---------- scène ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
link = sc.collection.objects.link


def mat(name, rgb=None, img=None, rough=0.35, coat=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    if img:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(img))
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*rgb, 1)
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
    return m


def flag_png(code, tall=False):
    """Vlag als textuur. Voor de hoge toren worden de banen uitgerekt, maar blijft het embleem in het midden rond."""
    out = TEX / f"{code}{'-tall' if tall else ''}.png"
    svg = (ROOT / f"public/flags/{code}.svg").read_text()
    if tall:
        inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S)
        w, h = 640, round(640 * TOP / W)
        # Achtergrond: smalle strook links van de vlag, uitgerekt. Midden: de echte vlag (4:3), alleen de middelste baan.
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}">'
               f'<svg x="0" y="0" width="{w}" height="{h}" viewBox="4 0 40 480" preserveAspectRatio="none">{inner}</svg>'
               f'<svg x="0" y="{h / 2 - 240}" width="{w}" height="480" viewBox="213 166 214 148" preserveAspectRatio="xMidYMid slice">{inner}</svg></svg>')
    out.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=640 if tall else 900)))
    return out


def box(name, w, d, h, m, bevel=0.10):
    """Blok met de oorsprong onderaan; elke zijkant toont de hele vlag."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, (v.co.z + 0.5) * h))
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        n = f.normal
        for l in f.loops:
            c = l.vert.co
            if abs(n.y) > 0.5: u, v = c.x / w + 0.5, c.z / h
            elif abs(n.x) > 0.5: u, v = c.y / d + 0.5, c.z / h
            else: u, v = c.x / w + 0.5, c.y / d + 0.5
            l[uv].uv = (u, v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(m)
    b = o.modifiers.new("bevel", "BEVEL")
    b.width, b.segments = min(bevel, h * 0.3), 3
    for p in me.polygons:
        p.use_smooth = True
    o.modifiers.new("wn", "WEIGHTED_NORMAL")
    link(o)
    return o


tower = box("hero", W, D, TOP, mat("hero", img=flag_png(hero["flag"], tall=True), rough=0.3, coat=0.4), 0.16)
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
    bm = bmesh.new()
    for j in range(7):
        q = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=cs * rnd.uniform(0.55, 1.0))["verts"]
        off = Vector(((j - 3) * 0.75 * cs, rnd.uniform(-0.4, 0.4) * cs, rnd.uniform(-0.15, 0.45) * cs * (1 - abs(j - 3) / 4)))
        for v in q:
            v.co = Vector((v.co.x, v.co.y, v.co.z * 0.75)) + off
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("wolk")
    bm.to_mesh(me)
    me.materials.append(cm)
    o = bpy.data.objects.new("wolk", me)
    o.location = (cx, cy, cz)
    link(o)
    clouds.append((o, cx, 0.25 if cx < 0 else -0.25))

# Stofwolkjes bij een landing.
dust = []
for i in range(44):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
    o = bpy.context.object
    o.data.materials.append(cm)
    o.visible_shadow = False
    dust.append((o, i / 44 * math.tau, rnd.uniform(0.45, 1.35)))

# Licht, lucht en camera.
sun = bpy.data.objects.new("zon", bpy.data.lights.new("zon", "SUN"))
sun.data.energy, sun.data.angle = 3.1, math.radians(3)
sun.data.color = (1.0, 0.94, 0.84)
sun.rotation_euler = (math.radians(48), 0, math.radians(38))
link(sun)
w = bpy.data.worlds.new("lucht")
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes["Background"]
tc, sep, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs[0])
nt.links.new(ramp.outputs[0], bg.inputs["Color"])
ramp.color_ramp.elements[0].color = (0.62, 0.85, 1.0, 1)
ramp.color_ramp.elements[1].position = 0.45
ramp.color_ramp.elements[1].color = (0.04, 0.27, 0.80, 1)
bg.inputs["Strength"].default_value = 0.72
sc.world = w
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = 45, "VERTICAL", 36
cam.data.clip_end = 2000
link(cam)
sc.camera = cam

r = sc.render
r.engine = "CYCLES"
c = sc.cycles
c.device, c.samples, c.use_denoising = "CPU", 14, True
c.use_adaptive_sampling, c.adaptive_threshold = True, 0.05
c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 2, 2
c.caustics_reflective = c.caustics_refractive = False
r.use_persistent_data = True
r.resolution_x, r.resolution_y, r.resolution_percentage = 720, 1280, 100
r.image_settings.file_format, r.image_settings.quality = "JPEG", 93
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "Medium High Contrast"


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
    cam.location = pos
    cam.rotation_euler = (look - pos).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def to_screen(p):
    v = world_to_camera_view(sc, cam, Vector(p))
    return [round(v.x * 1080, 1), round((1 - v.y) * 1920, 1)]


mode = sys.argv[1]
if mode == "layout":
    rows = []
    for f in range(N):
        pose(f)
        row = {"hero": to_screen((-X, -D / 2, TOP)), "blocks": []}
        for d in drops:
            s = block(d, f / FPS)
            row["blocks"].append(None if s is None else [to_screen((d["ob"].location.x, -D / 2, s[0])), to_screen((d["ob"].location.x, -D / 2, s[0] + d["h"] * s[1]))])
        rows.append(row)
    meta = {"drops": [{k: d[k] for k in ("flag", "label", "value", "t")} for d in drops], "reveal": reveal, "frames": rows}
    (OUT / "layout.json").write_text(json.dumps(meta))
    print(f"layout: {N} frames, stapel {STACK:.2f} van {TOP}")
else:
    if mode == "still":
        todo = [int(x) for x in sys.argv[2].split(",")]
    else:
        part, parts = int(sys.argv[2]), int(sys.argv[3])
        todo = list(range(N))[N * part // parts: N * (part + 1) // parts]
    for f in todo:
        pose(f)
        r.filepath = str(OUT / f"{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print("beeld", f, flush=True)
