"""Close-up renders of chosen donor islands (textured) to pick parts.  <bpy> 11_part_closeups.py -- <out_dir>"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import donors as DN

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); os.makedirs(out, exist_ok=True)
pick = {"Monument": range(1, 22), "Overlord": range(1, 12), "Chronos": range(0, 34)}
for key, rng in pick.items():
    DN.SH.reset()
    d = DN.load(key)
    isl = DN.islands(d)
    print(key, "islands", len(isl), [len(g) for g in isl[:30]], flush=True)
    for i in rng:
        if i >= len(isl):
            break
        DN.SH.reset() if False else None
        part = DN.extract(d, isl[i], f"{key}_{i}")
        d.hide_render = True
        for o in bpy.data.objects:
            if o.type == "MESH" and o is not part:
                o.hide_render = True
        part.hide_render = False
        vs = [part.matrix_world @ v.co for v in part.data.vertices]
        mn = Vector([min(v[k] for v in vs) for k in range(3)]); mx = Vector([max(v[k] for v in vs) for k in range(3)])
        c = (mn + mx) / 2; span = max(max(mx - mn), 0.05)
        sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 12
        sc.render.resolution_x = sc.render.resolution_y = 260; sc.view_settings.view_transform = "Standard"
        if not sc.world:
            w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.75, 0.77, 1)
            w.node_tree.nodes["Background"].inputs[1].default_value = 1.5
        cam = sc.camera
        if cam is None:
            cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
        cam.data.ortho_scale = span * 1.3
        cam.location = c + Vector((-0.6, -0.7, 0.5)).normalized() * span * 5
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{key}_{i:02d}_{len(isl[i])}f_{(mx - mn).x:.2f}x{(mx - mn).y:.2f}x{(mx - mn).z:.2f}.png")
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(part, do_unlink=True)
print("DONE")
