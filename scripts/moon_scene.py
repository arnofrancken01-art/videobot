"""3D-beelden voor format `moon`. Eerst scripts/moon_tiles.py.
  Blender -b -P scripts/moon_scene.py -- still 0,90,300        losse beelden
  Blender -b -P scripts/moon_scene.py -- 0 498                 beelden van tot (niet meegerekend); schrijft ook info.json
  python scripts/moon_scene.py -- part 3 12                    deel 3 van 12 (zo verdeelt GitHub het werk, moon.yml)
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion
import moon
A = sys.argv[sys.argv.index("--") + 1:]
OUT = moon.ROOT / "public/plate/moon"
T = json.load(open(OUT / "tegels.json")); X = moon.expand(); ROWS = X["landen"]; N = len(ROWS); FPS = moon.FPS
P = [Vector(p) for p in T["P"]]; C = [Vector(p) for p in T["C"]]; W, R = T["w"], T["R"]
clamp = lambda v: max(0., min(1., v))
smooth = lambda v: clamp(v) ** 3 * (clamp(v) * (6 * clamp(v) - 15) + 10)
mix = lambda a, b, k: a + (b - a) * k
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
link = lambda o: (sc.collection.objects.link(o), o)[1]
UP = Vector((0, 0, 1))


def basis(n):
    e = UP.cross(n); e = e.normalized() if e.length > 1e-4 else Vector((0, 1, 0))
    return e, n.cross(e)


def material(name, image=None, rgb=(1, 1, 1), rough=.5, emit=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    if image:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(image)); t.extension = "EXTEND"
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        if emit: nt.links.new(t.outputs[0], b.inputs["Emission Color"])
    elif emit: b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = emit
    return m


# --- maan
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=7, radius=1); me = bpy.data.meshes.new("maan")
for f in bm.faces: f.smooth = True
bm.to_mesh(me); moon_o = link(bpy.data.objects.new("maan", me))
m = bpy.data.materials.new("maan"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .95; b.inputs["Specular IOR Level"].default_value = .1
co = nt.nodes.new("ShaderNodeTexCoord"); tex = []
for name in ("kleur", "hoogte"):
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(OUT / f"{name}.png"))
    if name == "hoogte": t.image.colorspace_settings.name = "Non-Color"
    e = nt.nodes.new("ShaderNodeTexEnvironment"); e.image = t.image; nt.nodes.remove(t); nt.links.new(co.outputs["Object"], e.inputs[0]); tex.append(e)
bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 1; bu.inputs["Distance"].default_value = .16
nt.links.new(tex[0].outputs[0], b.inputs["Base Color"]); nt.links.new(tex[1].outputs[0], bu.inputs["Height"]); nt.links.new(bu.outputs[0], b.inputs["Normal"]); me.materials.append(m)
edge = material("rand", rgb=(.93, .93, .96), rough=.4, emit=.08)


def patch(name, c, reach, cuts, png, thick, rect=None):
    """Stuk bolschil rond c, afgesneden door vlakken, met de vlag erop."""
    e, n = basis(c); rings = max(6, int(reach / .035)); seg = max(24, min(160, int(reach / .012))); bm = bmesh.new()
    pt = lambda a, r: (c * math.cos(r) + (e * math.cos(a) + n * math.sin(a)) * math.sin(r))
    rows = [[bm.verts.new(c)]] + [[bm.verts.new(pt(2 * math.pi * j / seg, reach * i / rings)) for j in range(seg)] for i in range(1, rings + 1)]
    for j in range(seg): bm.faces.new((rows[0][0], rows[1][j], rows[1][(j + 1) % seg]))
    for i in range(1, rings):
        for j in range(seg): bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % seg], rows[i][(j + 1) % seg]))
    for point, normal in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=point, plane_no=normal, clear_outer=True)
    flat = {}
    for v in bm.verts:
        v.co.normalize(); d = clamp(v.co.dot(c)); r = math.acos(min(1, v.co.dot(c))) if v.co.dot(c) < 1 else 0
        x, y = v.co.dot(e), v.co.dot(n); s = r / max(1e-6, math.hypot(x, y)); flat[v] = (x * s, y * s)
    xs, ys = [q[0] for q in flat.values()], [q[1] for q in flat.values()]
    mx, my, w, h = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)
    mat = material(name, png, rough=.42, emit=.22); im = mat.node_tree.nodes["Image Texture"].image; ar = im.size[0] / im.size[1]
    w, h = (w, w / ar) if w / h > ar else (h * ar, h)
    if rect: w, h = rect
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        f.smooth = True
        for l in f.loops: l[uv].uv = ((flat[l.vert][0] - mx) / w + .5, (flat[l.vert][1] - my) / h + .5)
    rim = [ed for ed in bm.edges if len(ed.link_faces) == 1]
    for v in bm.verts: v.co *= 1 + thick
    new = bmesh.ops.extrude_edge_only(bm, edges=rim)["geom"]
    for g in new:
        if isinstance(g, bmesh.types.BMVert): g.co = g.co.normalized() * .997
        if isinstance(g, bmesh.types.BMFace): g.material_index = 1; g.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.dot(f.calc_center_median()) for f in bm.faces if f.material_index == 0) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); me.materials.append(mat); me.materials.append(edge)
    o = link(bpy.data.objects.new(name, me)); o.rotation_mode = "QUATERNION"; return o


tiles = []
for i, r in enumerate(ROWS):
    cuts = []
    for j in range(N + 1):
        if j == i: continue
        nrm = P[j] - P[i]; L = nrm.length; nrm /= L
        off = (W[i] - W[j]) / (2 * L) - min(.0035, R[i] * .06)
        cuts.append((nrm * off, nrm))
    tiles.append(patch(r["iso3"], C[i], min(R[i] * 1.12 + .02, 1.5), cuts, OUT / f"vlag/{r['c']}.png", .012 + .02 * min(1, R[i]), None))
    r["size"] = max(.02, R[i])
# Rusland: rechthoekige vlag met precies zijn eigen oppervlakte
st = X["stop"]; gap = C[N]; e, n = basis(gap); af = st["area"] / moon.MOON
# rechthoek |x|<a, |y|<b op de bol: oppervlakte = 4 asin(sin a sin b) (vlakken door het midden)
hb = .1
while math.asin(math.sin(min(1.5, 1.5 * hb)) * math.sin(hb)) / math.pi < af and hb < 1.5: hb += .002
ha = min(1.5, 1.5 * hb)
cuts = [(Vector(), (s * e * math.cos(ha) - gap * math.sin(ha))) for s in (1, -1)] + [(Vector(), (s * n * math.cos(hb) - gap * math.sin(hb))) for s in (1, -1)]
rus = patch("RUS", gap, 1.555, cuts, OUT / f"vlag/{st['c']}.png", .03, None)
rus.data.materials[1] = material("randrood", rgb=(1, .02, .10), rough=.4, emit=1.2)
print("Rusland: halve breedte/hoogte in graden", round(math.degrees(ha)), round(math.degrees(hb)), "aandeel", round(math.asin(math.sin(ha) * math.sin(hb)) / math.pi, 4), "doel", round(af, 4))
wait = []
for i, c in enumerate(X["rest"]):  # wie op aarde blijft: kaartjes in twee kringen rond de maan
    me = bpy.data.meshes.new("k" + c); me.from_pydata([(-.039, -.026, 0), (.039, -.026, 0), (.039, .026, 0), (-.039, .026, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for l, q in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = q
    me.materials.append(material("k" + c, OUT / f"vlag/{c}.png", rough=.6, emit=.55)); o = link(bpy.data.objects.new("k" + c, me)); o.rotation_mode = "QUATERNION"; wait.append(o)
# --- licht, sterren, camera
sun = link(bpy.data.objects.new("zon", bpy.data.lights.new("zon", "SUN"))); sun.data.energy = 4.2; sun.data.angle = math.radians(1.2); sun.data.color = (1, .97, .9); sun.rotation_mode = "QUATERNION"
rim_l = link(bpy.data.objects.new("rand", bpy.data.lights.new("rand", "SUN"))); rim_l.data.energy = 1.6; rim_l.data.color = (.45, .62, 1); rim_l.rotation_mode = "QUATERNION"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord"); vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 90; rp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], vo.inputs["Vector"]); nt.links.new(vo.outputs["Distance"], rp.inputs[0]); el = rp.color_ramp.elements
el[0].position = .03; el[0].color = (1, 1, 1, 1); el[1].position = .07; el[1].color = (.0022, .004, .018, 1)
lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = (.17, .2, .3, 1)
nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(rp.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = 1
cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))); sc.camera = cam; cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 36; cam.data.lens = 70; cam.rotation_mode = "QUATERNION"
r = sc.render; r.engine = "CYCLES"; k = sc.cycles; k.samples = int(os.environ.get("MOON_SAMPLES", 24)); k.use_denoising = True; k.max_bounces = 3; k.caustics_reflective = k.caustics_refractive = False; r.use_persistent_data = True
if sys.platform == "darwin":
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices(); [setattr(d, "use", d.type == "METAL") for d in pr.devices]; k.device = "GPU"
r.resolution_x, r.resolution_y = 1080, 1920; r.resolution_percentage = int(os.environ.get("MOON_PCT", 67)); r.image_settings.file_format = "JPEG"; r.image_settings.quality = 94
sc.view_settings.view_transform = "Standard"

# --- beweging: de camera draait om de maan; lengte en breedte waar hij naar kijkt, en grootte van de maan in beeld (straal in px)
KEYS = [(0, -8, 30, 335), (.35, -6, 31, 345), (1.3, 4, 40, 640), (2.35, 14, 40, 660), (3.1, 48, 16, 365), (4.7, 98, 18, 360), (5.4, 150, 8, 368), (7.0, 212, 18, 368), (7.8, 262, 14, 375), (9.2, 292, 22, 380),
        (11, 318, 22, 385), (12.9, 336, 12, 390), (14.4, 339, 4, 385), (15.25, 286, 20, 370), (15.7, 290, 18, 370), (16.7, 339, 6, 385), (17.4, 340, 8, 318), (19.8, 350, 16, 318)]
KEYS = [(moon.warp(a), *u) for a, *u in KEYS]


def view(t):
    for (a, *u), (b, *v) in zip(KEYS, KEYS[1:]):
        if t <= b: return [mix(p, q, (lambda s: s * s * (3 - 2 * s))((t - a) / (b - a))) for p, q in zip(u, v)]
    return KEYS[-1][1:]


def hit(t):  # trillen bij de klappen
    s = 0
    for a, g in [(v, .012) for v in moon.GROOT.values()] + [(moon.BOTST, .03)]:
        d = t - a
        if 0 <= d < .5: s += g * math.exp(-d * 9) * math.sin(d * 70)
    return s


def pose(f):
    t = f / FPS; lon, lat, px = view(t); lo, la = math.radians(lon), math.radians(lat)
    d = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))); east, north = basis(d)
    focal = 70 / 36 * 1920; dist = math.sqrt(1 + (focal / px) ** 2)
    q = Matrix((east, north, d)).transposed().to_quaternion(); cam.rotation_quaternion = q
    cam.location = d * dist + north * hit(t); cam.data.shift_y = 0
    for l, v in ((sun, d * .8 - east * .62 + north * .55), (rim_l, -d * .35 + east * .9 - north * .2)): l.rotation_quaternion = v.normalized().to_track_quat("Z", "Y")
    for i, (o, r) in enumerate(zip(tiles, ROWS)):
        c, a0 = C[i], 2 * math.pi * i / N - t * .12 + math.pi / 2; k = clamp((t - r["t"] + moon.VLUCHT) / moon.VLUCHT); after = t - r["t"]
        big = r["iso3"] in moon.GROOT; small = .040 / r["size"]
        if k >= 1:
            b = .035 * math.exp(-after * 9) * math.cos(after * 26) if after < .7 else 0
            o.location = c * b * (1.6 if big else 1); o.scale = (1, 1, 1); o.rotation_quaternion = Quaternion(); continue
        halo = d * .25 + (east * math.cos(a0) + north * math.sin(a0)) * 1.24
        kk = k ** 1.7; qe, qn = basis(c); own = Matrix((qe, qn, c)).transposed().to_quaternion(); face = q @ own.inverted()
        rot = face.slerp(Quaternion(), smooth(k * 1.15)); s = mix(small, 1, k ** 2.2)
        pos = halo.lerp(c, kk) + (c * .9 + d * .35) * math.sin(math.pi * kk) * .55
        o.scale = (s, s, s); o.rotation_quaternion = rot; o.location = pos - (rot @ (c * s))
    # Rusland komt van rechtsboven, botst op de rand van het gat, stuitert en valt weg
    g = gap; a, b = moon.KOMT, moon.BOTST
    rus.hide_render = t < a or t > moon.EINDE + .3
    if t < b:
        k = clamp((t - a) / (b - a)); k2 = k ** 2.4 if k > 0 else 0; off = (g * 2.2 + east * .9 + north * .8) * (1 - k2); s = mix(.16, 1, k ** 1.5); turn = Quaternion(g, (1 - k) * 1.2)
    else:
        u = t - b; bounce = abs(math.sin(u * 5.2)) * .30 * math.exp(-u * 1.3); fall = smooth((u - 1.35) / .8)
        off = g * (.05 + bounce) + (g * 1.6 + east * 1.9 - north * 1.2) * fall; s = 1 - .75 * fall; turn = Quaternion(UP, .13 * math.sin(u * 9) * math.exp(-u * .8)) @ Quaternion(g, .08 * math.sin(u * 7) - fall * 2)
    rus.scale = (s, s, s); rus.rotation_quaternion = turn; rus.location = off + g * (1 - s) - (turn @ (g * s) - g * s)
    for i, o in enumerate(wait):
        inner = i < 58; j, m = (i, 58) if inner else (i - 58, len(wait) - 58); s = clamp((t - moon.EINDE - .1 - i * .006) / .22); s = s * (1 + .5 * math.sin(math.pi * s))
        a0 = math.pi / 2 - 2 * math.pi * j / m + (t - moon.EINDE) * (-.10 if inner else .08); o.hide_render = s <= 0
        o.location = d * .25 + (east * math.cos(a0) + north * math.sin(a0)) * (1.21 if inner else 1.38); o.scale = (max(s, .001),) * 3; o.rotation_quaternion = q
    bpy.context.view_layer.update(); return d


from bpy_extras.object_utils import world_to_camera_view as w2c


def info(f):
    d = pose(f); out = {}
    for i, o in enumerate(tiles + [rus]):
        c = C[i]; p = o.matrix_world @ (c * 1.03); q = w2c(sc, cam, p); name = ROWS[i]["iso3"] if i < N else st["iso3"]
        out[name] = [round(q.x * 1080), round((1 - q.y) * 1920), int((cam.location - p).normalized().dot(p.normalized()) > .08)]
    return {"p": out}


if A[0] == "still": todo = [int(v) for v in A[1].split(",")]
elif A[0] == "part": todo = range(int(A[1]), X["frames"], int(A[2]))
else: todo = range(int(A[0]), int(A[1]))
if A[0] == "still" or todo[0] == 0:
    json.dump([info(f) for f in range(X["frames"])], open(OUT / "info.json", "w"))
for f in todo:
    pose(f); r.filepath = str(OUT / f"{f:05d}.jpg"); bpy.ops.render.render(write_still=True)
