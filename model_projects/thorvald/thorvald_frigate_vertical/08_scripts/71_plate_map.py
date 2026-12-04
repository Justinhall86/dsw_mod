"""Flat colour per hull plate (plate_id attribute), numbered, copper plates outlined in the label. Tuning aid for 42_build_v7.py.
    <bpy python> 71_plate_map.py -- <built.blend> <out.png>
"""
import colorsys, math, os, random, sys
argv = sys.argv[sys.argv.index("--") + 1:]
import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(argv[0])); OUT = os.path.abspath(argv[1])
hull = bpy.data.objects["Hull"]; me = hull.data; pid = me.attributes["plate_id"]
n = max(d.value for d in pid.data) + 1; rng = random.Random(3)
mats = []
for i in range(n):
    m = bpy.data.materials.new(f"p{i}"); r, g, b = colorsys.hsv_to_rgb(rng.random(), 0.6, 0.9)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (r, g, b, 1); mats.append(m)
me.materials.clear()
for m in mats:
    me.materials.append(m)
for p in me.polygons:
    p.material_index = pid.data[p.index].value
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 12; sc.render.resolution_x, sc.render.resolution_y = 500, 720
sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.9, 1)
ld = bpy.data.lights.new("S", "SUN"); ld.energy = 2.5; lo = bpy.data.objects.new("S", ld); sc.collection.objects.link(lo); lo.rotation_euler = (0.9, 0, 0.6)
cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cd.ortho_scale = 12.5; cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
from bpy_extras.object_utils import world_to_camera_view
from PIL import Image, ImageDraw
cent = {}
for p in me.polygons:
    r = pid.data[p.index].value; c, a = cent.get(r, (Vector(), 0.0)); cent[r] = (c + p.center * p.area, a + p.area)
c0 = Vector((0, 0, 5.3)); tiles = []
for name, d in (("front", (0, -1, 0.05)), ("side", (1, 0, 0.05)), ("tq_front", (0.75, -0.75, 0.45)), ("tq_rear", (-0.75, 0.75, 0.45)), ("top", (0, -0.0001, 1))):
    cam.location = c0 + Vector(d).normalized() * 40; cam.rotation_euler = (c0 - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update(); f = OUT + f".{name}.png"; sc.render.filepath = f; bpy.ops.render.render(write_still=True)
    im = Image.open(f).convert("RGB"); dr = ImageDraw.Draw(im)
    for r, (c, a) in cent.items():
        if a < 0.3:
            continue
        q = c / a
        nrm = sum((p.normal * p.area for p in me.polygons if pid.data[p.index].value == r), Vector()).normalized()
        if nrm.dot(Vector(d).normalized()) < 0.2:
            continue
        s = world_to_camera_view(sc, cam, q); dr.text((s.x * 500 - 6, (1 - s.y) * 720 - 6), str(r), fill=(0, 0, 0))
    tiles.append(im); os.remove(f)
W = Image.new("RGB", (500 * len(tiles), 720), "white")
for i, t in enumerate(tiles):
    W.paste(t, (500 * i, 0))
W.save(OUT); print("PLATEMAP_OK", n)
