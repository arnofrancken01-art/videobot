"""Gedeelde bouwstenen voor de 3D-video's (blender_stack.py en blender_story.py): materialen, vlaggen, lucht, wolken, render.
Vraagt Python 3.11 met `pip install bpy==4.2.0 resvg-py`; geen Blender-installatie of GPU nodig."""
import json, math, os, sys
from pathlib import Path

import bpy, bmesh, resvg_py
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public/plate"
TEX = Path("/tmp/plate-tex")
OUT.mkdir(parents=True, exist_ok=True)
TEX.mkdir(exist_ok=True)

clamp = lambda x: max(0.0, min(1.0, x))
smooth = lambda x: (lambda c: c * c * c * (c * (6 * c - 15) + 10))(clamp(x))
mix = lambda a, b, k: a + (b - a) * k
norm = lambda w: "".join(c for c in w.lower() if c.isalnum())


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def mat(name, rgb=None, img=None, rough=0.35, coat=0.0, emit=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Metallic"].default_value = metal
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


def flag_svg(code):
    return (ROOT / f"public/flags/{code}.svg").read_text()


def flag_png(code):
    out = TEX / f"{code}.png"
    out.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=flag_svg(code), width=900)))
    return out


def mesh_object(name, bm, *mats, smooth_shade=False):
    if smooth_shade:
        for f in bm.faces:
            f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return link(bpy.data.objects.new(name, me))


def box(name, w, d, h, m, bevel=0.10):
    """Blok met de oorsprong onderaan; elke zijkant toont de hele textuur."""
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
    o = mesh_object(name, bm, m, smooth_shade=True)
    b = o.modifiers.new("bevel", "BEVEL")
    b.width, b.segments = min(bevel, h * 0.3), 3
    o.modifiers.new("wn", "WEIGHTED_NORMAL")
    return o


def cloud(rnd, m, x, y, z, s):
    bm = bmesh.new()
    for j in range(7):
        q = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=s * rnd.uniform(0.55, 1.0))["verts"]
        off = Vector(((j - 3) * 0.75 * s, rnd.uniform(-0.4, 0.4) * s, rnd.uniform(-0.15, 0.45) * s * (1 - abs(j - 3) / 4)))
        for v in q:
            v.co = Vector((v.co.x, v.co.y, v.co.z * 0.75)) + off
    o = mesh_object("wolk", bm, m, smooth_shade=True)
    o.location = (x, y, z)
    return o


def puffs(rnd, m, n):
    """Stofbolletjes voor een landing: lijst van (object, hoek, variatie)."""
    out = []
    for i in range(n):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        o = mesh_object("stof", bm, m, smooth_shade=True)
        o.visible_shadow = False
        out.append((o, i / n * math.tau, rnd.uniform(0.45, 1.35)))
    return out


def studio(samples=14):
    """Lege scène met zon, blauwe lucht en camera. Geeft (scène, camera)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sun = link(bpy.data.objects.new("zon", bpy.data.lights.new("zon", "SUN")))
    sun.data.energy, sun.data.angle, sun.data.color = 3.1, math.radians(3), (1.0, 0.94, 0.84)
    sun.rotation_euler = (math.radians(48), 0, math.radians(38))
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
    cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height, cam.data.clip_end = 45, "VERTICAL", 36, 2000
    sc.camera = cam
    r, c = sc.render, sc.cycles
    r.engine = "CYCLES"
    c.device, c.samples, c.use_denoising = "CPU", samples, True
    c.use_adaptive_sampling, c.adaptive_threshold = True, 0.05
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 2, 2
    c.caustics_reflective = c.caustics_refractive = False
    r.use_persistent_data = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = 720, 1280, int(os.environ.get("PLATE_PCT", 100))  # kleiner om snel te bekijken
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 93
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "Medium High Contrast"
    return sc, cam


def aim(cam, pos, look):
    cam.location = pos
    cam.rotation_euler = (look - pos).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def to_screen(p):
    """Wereldpunt naar pixels in het 1080x1920-beeld."""
    sc = bpy.context.scene
    v = world_to_camera_view(sc, sc.camera, Vector(p))
    return [round(v.x * 1080, 1), round((1 - v.y) * 1920, 1)]


def run(n, pose, layout):
    """Opdrachtregel: `layout`, `frames <deel> <delen>` of `still 0,40,200`. n = aantal frames, pose(f) zet de scène klaar."""
    mode = sys.argv[1]
    if mode == "layout":
        (OUT / "layout.json").write_text(json.dumps(layout()))
        print(f"layout: {n} frames")
        return
    if mode == "still":
        todo = [int(x) for x in sys.argv[2].split(",")]
    else:
        part, parts = int(sys.argv[2]), int(sys.argv[3])
        todo = list(range(part, n, parts))  # om en om, zodat elke server even veel zware beelden krijgt
    for f in todo:
        pose(f)
        bpy.context.scene.render.filepath = str(OUT / f"{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        print("beeld", f, flush=True)
