"""Blender proof of concept: South Asia countries rise as 3D towers by population.

Run: blender -b -P lab/blender/south_asia_towers.py -- countries.geojson out.mp4 [frames] [samples]
Renders with Cycles on the CPU, so it works on a plain GitHub runner without a GPU.
"""
import bpy, bmesh, json, math, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
GEO, OUT = argv[0], argv[1]
FRAMES = int(argv[2]) if len(argv) > 2 else 150
SAMPLES = int(argv[3]) if len(argv) > 3 else 24
FPS = 30
LON0, LAT0 = 80.0, 22.0
K = math.cos(math.radians(LAT0))

# population in millions (UN WPP 2024), colour, label
DATA = {
    "IND": (1451, (1.00, 0.45, 0.08), "INDIA"),
    "PAK": (251, (0.05, 0.55, 0.25), "PAKISTAN"),
    "BGD": (173, (0.00, 0.42, 0.30), "BANGLADESH"),
    "MMR": (54, (0.95, 0.75, 0.10), "MYANMAR"),
    "AFG": (42, (0.20, 0.20, 0.22), "AFGHANISTAN"),
    "NPL": (30, (0.80, 0.08, 0.20), "NEPAL"),
    "LKA": (23, (0.55, 0.10, 0.15), "SRI LANKA"),
    "BTN": (0.8, (1.00, 0.60, 0.10), "BHUTAN"),
}
ORDER = ["BTN", "LKA", "NPL", "AFG", "MMR", "BGD", "PAK", "IND"]  # India last
H_MAX = 14.0

def proj(lon, lat):
    return ((lon - LON0) * K, lat - LAT0)

def ring_area(r):
    a = 0.0
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        a += x1 * y2 - x2 * y1
    return abs(a) / 2

# ---------- scene reset ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, FRAMES
sc.render.fps = FPS

def material(name, rgb, emit=0.0, rough=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m

def prism(name, rings, mat):
    bm = bmesh.new()
    for r in rings:
        vs = [bm.verts.new((x, y, 0)) for x, y in r]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            continue
        ext = bmesh.ops.extrude_face_region(bm, geom=[f])
        top = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=top, vec=(0, 0, 1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    sc.collection.objects.link(ob)
    return ob

# ---------- countries ----------
geo = json.load(open(GEO))
land = material("land", (0.10, 0.11, 0.14), rough=0.8)
centers, objs = {}, {}
for feat in geo["features"]:
    p = feat["properties"]
    iso = p.get("ADM0_A3") or p.get("ISO_A3")
    g = feat["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    rings = []
    for poly in polys:
        r = [proj(x, y) for x, y in poly[0]]
        if r[0] == r[-1]:
            r = r[:-1]
        if abs(r[0][0]) > 40 or abs(r[0][1]) > 30 or len(r) < 3:
            continue
        if ring_area(r) < 0.02:
            continue
        rings.append(r)
    if not rings:
        continue
    if iso in DATA:
        pop, rgb, label = DATA[iso]
        ob = prism(iso, rings, material(iso, rgb, emit=0.6 if iso == "IND" else 0.15, rough=0.35))
        objs[iso] = ob
        big = max(rings, key=ring_area)
        centers[iso] = (sum(x for x, _ in big) / len(big), sum(y for _, y in big) / len(big))
    else:
        ob = prism("n_" + str(iso), rings, land)
        ob.scale.z = 0.15

# ocean
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.01))
bpy.context.object.data.materials.append(material("ocean", (0.01, 0.025, 0.06), rough=0.3))

# ---------- rise animation ----------
font = None
for i, iso in enumerate(ORDER):
    ob = objs.get(iso)
    if not ob:
        continue
    pop = DATA[iso][0]
    h = max(0.25, H_MAX * pop / 1451)
    start = 12 + i * 9 if iso != "IND" else 12 + len(ORDER) * 9 + 6
    dur = 14 if iso != "IND" else 30
    ob.scale.z = 0.02
    ob.keyframe_insert("scale", index=2, frame=start)
    ob.scale.z = h * 1.08
    ob.keyframe_insert("scale", index=2, frame=start + dur)
    ob.scale.z = h
    ob.keyframe_insert("scale", index=2, frame=start + dur + 8)
    # label with population
    cx, cy = centers[iso]
    txt = f"{DATA[iso][2]}\n{pop/1000:.2f}B" if pop >= 1000 else f"{DATA[iso][2]}\n{pop:g}M"
    bpy.ops.object.text_add(location=(cx, cy, h + 0.9))
    t = bpy.context.object
    t.data.body = txt
    t.data.align_x = "CENTER"
    t.data.size = 2.2 if iso == "IND" else 0.9
    t.data.extrude = 0.04
    t.data.materials.append(material("lbl_" + iso, (1, 1, 1), emit=2.5))
    t.scale = (0.001, 0.001, 0.001)
    t.keyframe_insert("scale", frame=start + dur - 4)
    t.scale = (1, 1, 1)
    t.keyframe_insert("scale", frame=start + dur + 4)
    tc = t.constraints.new("TRACK_TO")
    tc.track_axis, tc.up_axis = "TRACK_Z", "UP_Y"

# ---------- camera ----------
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 28
cam = bpy.data.objects.new("cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
target = bpy.data.objects.new("target", None)
sc.collection.objects.link(target)
ct = cam.constraints.new("TRACK_TO")
ct.target, ct.track_axis, ct.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"
for t in [o for o in sc.objects if o.type == "FONT"]:
    t.constraints[0].target = cam
keys = [  # frame, camera location, target location
    (1, (-6, -48, 62), (0, -2, 0)),
    (int(FRAMES * 0.55), (10, -40, 26), (0, 0, 2)),
    (FRAMES, (4, -26, 14), (0, 2, 6)),
]
for f, loc, tl in keys:
    cam.location = loc
    cam.keyframe_insert("location", frame=f)
    target.location = tl
    target.keyframe_insert("location", frame=f)

# ---------- light & world ----------
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.data.angle = math.radians(8)
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
sc.collection.objects.link(sun)
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.03, 0.08, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
sc.world = w
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"

# ---------- render ----------
r = sc.render
r.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.use_persistent_data = True
r.use_motion_blur = True
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "HIGH"
r.filepath = OUT
bpy.ops.render.render(animation=True)
