"""Silhouette check: overlay two builds from the front, side and top with one fixed camera.
    <bpy python> 72_silhouette_diff.py -- <a.blend> <b.blend> <out.png>
Aligned on the hull bottom. Red = only in A, green = only in B, grey = both. Prints the overlap (IoU) per view.
"""
import math, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
import bpy
import numpy as np
from mathutils import Vector
VIEWS = {"front": (0, -1, 0), "side": (1, 0, 0), "top": (0, -0.0001, 1)}


def masks(path):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = sc.render.resolution_y = 600
    sc.display.shading.light = "FLAT"; sc.display.shading.color_type = "SINGLE"; sc.display.shading.single_color = (1, 1, 1)
    sc.display.shading.background_type = "VIEWPORT" if hasattr(sc.display.shading, "background_type") else None
    sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"
    for o in [o for o in bpy.data.objects if o.type in ("CAMERA", "LIGHT")]:
        bpy.data.objects.remove(o)
    cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cd.ortho_scale = 12.0
    cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
    h = bpy.data.objects.get("Hull")            # align on the hull's bottom (v6's chin cone set its ground line)
    top = os.environ.get("ALIGN") == "top"                # ALIGN=top: line the hulls up on their top (when the bottom changed, e.g. v7.5's suspensor)
    zs_ = [(h.matrix_world @ v.co).z for v in h.data.vertices] if h else [0.0]
    hz = (max(zs_) - 10.5) if top else min(zs_)
    c = Vector((0, 0, 5.4 + hz)); out = {}
    for n, d in VIEWS.items():
        cam.location = c + Vector(d).normalized() * 40; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        f = os.path.abspath(argv[2]) + f".{n}.png"; sc.render.filepath = f; bpy.ops.render.render(write_still=True)
        from PIL import Image
        out[n] = np.array(Image.open(f).convert("RGBA"))[..., 3] > 128; os.remove(f)
    return out


A, B = masks(argv[0]), masks(argv[1])
from PIL import Image, ImageDraw
tiles = []; rep = {}
for n in VIEWS:
    a, b = A[n], B[n]; iou = (a & b).sum() / max((a | b).sum(), 1); rep[n] = round(float(iou), 3)
    im = np.full(a.shape + (3,), 245, np.uint8); im[a & b] = (150, 150, 150); im[a & ~b] = (220, 40, 40); im[b & ~a] = (40, 170, 60)
    t = Image.fromarray(im); ImageDraw.Draw(t).text((8, 8), f"{n}: IoU {iou:.3f}", fill=(0, 0, 0)); tiles.append(t)
W = Image.new("RGB", (600 * len(tiles), 600), "white")
for i, t in enumerate(tiles):
    W.paste(t, (600 * i, 0))
W.save(os.path.abspath(argv[2])); print("SIL", rep)
