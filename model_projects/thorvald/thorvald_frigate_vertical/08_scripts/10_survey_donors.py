"""Survey the donor frigates (Chronos/Cronos, Kraken, Monument): geometry islands, UV layout, island map renders.

    FRIG_WORK=<scratch with fbx/> <bpy python> 10_survey_donors.py <out_dir>

Per donor writes: <name>_islands.json (every island: faces, bbox in mesh units, material, UV bbox),
<name>_uv.png (UV wireframe over the albedo, islands numbered), <name>_islandmap_{front,side,top,tq}.png
(each island a flat random colour, numbered). Read-only on all game and mod files.
"""
import colorsys
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "gallery", "vehicles", "frigate_reference", "scripts"))
import bpy
import bmesh
from mathutils import Vector
import ships as SH

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else sys.argv[1])
os.makedirs(out, exist_ok=True)
DONORS = ["Chronos", "Kraken", "Monument"]


def islands(obj):
    """Connected face groups after welding coincident vertices (HMD meshes are split at UV seams)."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    seen, groups = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, grp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop(); grp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index); stack.append(h)
        groups.append(grp)
    info = []
    for grp in groups:
        vs = [v.co for f in grp for v in f.verts]
        uvs = [l[uv].uv for f in grp for l in f.loops] if uv else []
        mn = [min(v[i] for v in vs) for i in range(3)]; mx = [max(v[i] for v in vs) for i in range(3)]
        info.append({"faces": len(grp), "tris": sum(len(f.verts) - 2 for f in grp),
                     "bbox_min": [round(x, 3) for x in mn], "bbox_max": [round(x, 3) for x in mx],
                     "size": [round(mx[i] - mn[i], 3) for i in range(3)],
                     "centre": [round((mx[i] + mn[i]) / 2, 3) for i in range(3)],
                     "material": f"{grp[0].material_index}",
                     "uv_bbox": ([round(min(u.x for u in uvs), 3), round(min(u.y for u in uvs), 3),
                                  round(max(u.x for u in uvs), 3), round(max(u.y for u in uvs), 3)] if uvs else None),
                     "faces_idx": [f.index for f in grp]})
    bm.free()
    info.sort(key=lambda d: -d["tris"])
    for i, d in enumerate(info):
        d["id"] = i
    return info


def uv_sheet(obj, info, ship, path):
    from PIL import Image, ImageDraw
    me = obj.data
    recs = SH.hmd_materials(ship)
    mats = [s.material.name.split(".")[0] for s in obj.material_slots]
    uvl = me.uv_layers.active.data
    sheets = []
    for mi, mname in enumerate(mats):
        rec = recs.get(mname)
        img = Image.open(SH.game_tex(rec.diffuseTexture)).convert("RGB").resize((1024, 1024)) if rec else Image.new("RGB", (1024, 1024), "grey")
        d = ImageDraw.Draw(img)
        face_to_isl = {fi: isl["id"] for isl in info for fi in isl["faces_idx"]}
        rng = random.Random(1)
        cols = {isl["id"]: tuple(int(c * 255) for c in colorsys.hsv_to_rgb(rng.random(), 0.9, 1.0)) for isl in info}
        for p in me.polygons:
            if p.material_index != mi:
                continue
            pts = [(uvl[li].uv.x * 1024, (1 - uvl[li].uv.y) * 1024) for li in p.loop_indices]
            d.line(pts + [pts[0]], fill=cols.get(face_to_isl.get(p.index, -1), (255, 255, 255)), width=1)
        for isl in info[:40]:
            b = isl["uv_bbox"]
            if b and any(me.polygons[fi].material_index == mi for fi in isl["faces_idx"][:1]):
                d.text(((b[0] + b[2]) / 2 * 1024, (1 - (b[1] + b[3]) / 2) * 1024), str(isl["id"]), fill=(255, 255, 255))
        sheets.append((mname, img))
    W = Image.new("RGB", (1024 * len(sheets), 1060), "white")
    for i, (n, im) in enumerate(sheets):
        W.paste(im, (1024 * i, 36)); ImageDraw.Draw(W).text((1024 * i + 8, 8), f"{ship['key']} {n}: UV islands over albedo", fill="black")
    W.save(path)


def island_map(obj, info, key):
    rng = random.Random(7)
    mats = []
    for isl in info:
        m = bpy.data.materials.new(f"isl{isl['id']}")
        r, g, b = colorsys.hsv_to_rgb(rng.random(), 0.65, 0.95)
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (r, g, b, 1)
        obj.data.materials.append(m); mats.append(len(obj.data.materials) - 1)
    f2m = {fi: mats[k] for k, isl in enumerate(info) for fi in isl["faces_idx"]}
    for p in obj.data.polygons:
        p.material_index = f2m.get(p.index, p.material_index)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 16; sc.render.resolution_x = sc.render.resolution_y = 900
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.82, 1)
    ld = bpy.data.lights.new("S", "SUN"); ld.energy = 3; lo = bpy.data.objects.new("S", ld); sc.collection.objects.link(lo)
    lo.rotation_euler = (math.radians(50), 0, math.radians(30))
    vs = [v.co for v in obj.data.vertices]
    mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)])
    c = (mn + mx) / 2; span = max(mx - mn)
    cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cd.ortho_scale = span * 1.15
    cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
    for name, d in (("front", (0, -1, 0.15)), ("side", (-1, 0, 0.15)), ("top", (0, -0.001, 1)), ("tq", (-0.7, -0.7, 0.55))):
        cam.location = c + Vector(d).normalized() * span * 4
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{key}_islandmap_{name}.png"); bpy.ops.render.render(write_still=True)
    # number labels: project island centres
    from bpy_extras.object_utils import world_to_camera_view
    from PIL import Image, ImageDraw
    for name, d in (("front", (0, -1, 0.15)), ("side", (-1, 0, 0.15)), ("top", (0, -0.001, 1)), ("tq", (-0.7, -0.7, 0.55))):
        cam.location = c + Vector(d).normalized() * span * 4
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        p = os.path.join(out, f"{key}_islandmap_{name}.png"); im = Image.open(p).convert("RGB"); dr = ImageDraw.Draw(im)
        for isl in info[:30]:
            q = world_to_camera_view(sc, cam, Vector(isl["centre"]))
            dr.text((q.x * 900, (1 - q.y) * 900), str(isl["id"]), fill=(0, 0, 0))
        im.save(p)


summary = {}
for s in SH.SHIPS:
    if s["key"] not in DONORS:
        continue
    SH.reset()
    objs = SH.load_ship(s)
    SH.wire(objs, s)
    obj = objs[0]
    if len(objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = obj; bpy.ops.object.join()
    info = islands(obj)
    uv_sheet(obj, info, s, os.path.join(out, f"{s['key']}_uv.png"))
    json.dump([{k: v for k, v in d.items() if k != "faces_idx"} for d in info], open(os.path.join(out, f"{s['key']}_islands.json"), "w"), indent=1)
    summary[s["key"]] = {"islands": len(info), "tris": sum(d["tris"] for d in info),
                         "top10": [(d["id"], d["tris"], d["size"]) for d in info[:10]],
                         "materials": [sl.material.name for sl in obj.material_slots]}
    print(s["key"], json.dumps(summary[s["key"]]), flush=True)
    island_map(obj, info, s["key"])
json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
print("SURVEY_DONE")
