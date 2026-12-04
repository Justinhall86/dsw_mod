"""Where does the 'crumpled' look come from? Splits a baked frigate into its layers and renders each one.

    <bpy python> 70_diag_shading.py -- <baked.blend> <out_dir>

Renders the same 3/4 front view five ways: full material | grey, no textures (geometry + mesh normals only) |
grey + the baked normal map | albedo only (unlit) | grey, smooth-shaded by angle (what the geometry gives with soft normals).
Prints numbers: triangle sizes, flat/smooth faces, faces whose normal points into the ship, normal-map deviation.
"""
import json, math, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1]); os.makedirs(OUT, exist_ok=True)
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

bpy.ops.wm.open_mainfile(filepath=SRC)
ship = next(o for o in bpy.data.objects if o.type == "MESH")
me = ship.data
areas = np.array([p.area for p in me.polygons]); smooth = sum(p.use_smooth for p in me.polygons)
# inward normals: cast from a little outside the face along -normal... simpler: a ray from the face centre along +normal must leave the ship
bvh = BVHTree.FromObject(ship, bpy.context.evaluated_depsgraph_get())
inward = 0
for p in me.polygons:
    o = p.center + p.normal * 1e-3
    hit = bvh.ray_cast(o, p.normal)
    if hit[0] is not None and hit[3] > 1e-3:
        # hit something in front: count only when we hit the BACK of a face (we were inside)
        if hit[1].dot(p.normal) > 0:
            inward += 1
mat = ship.data.materials[0]; nt = mat.node_tree
imgs = {n.image.name: n.image for n in nt.nodes if n.type == "TEX_IMAGE"}
nimg = next(i for k, i in imgs.items() if "Normal" in k)
N = np.array(nimg.pixels[:]).reshape(nimg.size[1], nimg.size[0], 4)[..., :3] * 2 - 1
used = np.linalg.norm(N, axis=-1) > 0.5
dev = np.degrees(np.arccos(np.clip(N[..., 2][used], -1, 1)))
stats = {"tris": len(me.polygons), "smooth_faces": int(smooth), "flat_faces": int(len(me.polygons) - smooth),
         "tri_area_m2_median": round(float(np.median(areas)), 4), "tri_area_m2_p90": round(float(np.percentile(areas, 90)), 4),
         "tris_under_0.05m2": int((areas < 0.05).sum()), "faces_pointing_inward": inward,
         "normalmap_deviation_deg_median": round(float(np.median(dev)), 2), "normalmap_deviation_deg_p90": round(float(np.percentile(dev, 90)), 2),
         "normalmap_texels_over_10deg_pct": round(float((dev > 10).mean() * 100), 1)}
print("DIAG", json.dumps(stats))
json.dump(stats, open(os.path.join(OUT, "diag.json"), "w"), indent=1)

sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.device = "CPU"
sc.render.resolution_x, sc.render.resolution_y = 520, 740; sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.56, 0.58, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
    bpy.data.objects.remove(o)
ld = bpy.data.lights.new("S", "SUN"); ld.energy = 3.5; lo = bpy.data.objects.new("S", ld); sc.collection.objects.link(lo)
lo.rotation_euler = (math.radians(50), 0, math.radians(-35))
vs = [ship.matrix_world @ v.co for v in me.vertices]
mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)]); c = (mn + mx) / 2
cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cd.ortho_scale = (mx - mn).z * 1.12
cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = c + Vector((0.75, -1.0, 0.35)).normalized() * 40
cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()

b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
saved = {s.name: [l.from_socket for l in nt.links if l.to_socket == s] for s in b.inputs}
def relink(keep):
    for l in [l for l in nt.links if l.to_node == b]:
        nt.links.remove(l)
    for name, srcs in saved.items():
        if name in keep and srcs:
            nt.links.new(srcs[0], b.inputs[name])
def shot(name):
    sc.render.filepath = os.path.join(OUT, name + ".png"); bpy.ops.render.render(write_still=True)
grey = (0.18, 0.18, 0.19, 1)
relink(set(saved)); shot("a_full")
old_bc = tuple(b.inputs["Base Color"].default_value)
relink(set()); b.inputs["Base Color"].default_value = grey; b.inputs["Roughness"].default_value = 0.5; b.inputs["Metallic"].default_value = 0.0
b.inputs["Emission Strength"].default_value = 0.0; shot("b_grey_geometry")
relink({"Normal"}); shot("c_grey_normalmap")
relink(set()); em = nt.nodes.new("ShaderNodeEmission"); out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
old_surf = [l.from_socket for l in nt.links if l.to_node == out][0]
nt.links.new(saved["Base Color"][0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs["Surface"]); shot("d_albedo_unlit")
nt.links.new(old_surf, out.inputs["Surface"])
for p in me.polygons:
    p.use_smooth = True
bpy.context.view_layer.objects.active = ship
try:
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
except Exception as e:
    print("smooth_by_angle failed", e)
shot("e_grey_smooth30")
from PIL import Image, ImageDraw
ims = [Image.open(os.path.join(OUT, n + ".png")).convert("RGB") for n in ("a_full", "b_grey_geometry", "c_grey_normalmap", "d_albedo_unlit", "e_grey_smooth30")]
labels = ["full (as baked)", "grey: geometry only", "grey + baked normal map", "albedo only (unlit)", "grey, smooth by angle 30°"]
W = Image.new("RGB", (520 * 5, 740 + 34), "white"); d = ImageDraw.Draw(W)
for i, (im, t) in enumerate(zip(ims, labels)):
    W.paste(im, (520 * i, 34)); d.text((520 * i + 8, 10), t, fill="black")
W.save(os.path.join(OUT, "diag_layers.jpg"), quality=90)
print("DIAG_OK")
