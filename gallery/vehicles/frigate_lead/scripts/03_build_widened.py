"""Build widened blockout A ("A3", 2026-12-01): revised A with the width raised to 10 m, all of the extra width in the wings,
hull top raised 0.6 m. Saves .blend + .fbx and adds it to blockouts.json.
    <bpy python> 03_build_widened.py <blockouts dir>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blockout as BO
import blockout_v2 as B2

W_NEW, LIFT = 10.0, 0.6
out = os.path.abspath(sys.argv[1])
p = os.path.join(out, 'blockouts.json'); res = json.load(open(p))
a2 = res['A2']
bpy.ops.wm.read_factory_settings(use_empty=True)
objs = B2.build_v2(a2['target_L'], W_NEW, name='LeadA3', body_W=a2['target_W'], hull_lift=LIFT)
fp = BO.footprint(objs)
tris = sum(sum(len(q.vertices) - 2 for q in o.data.polygons) for o in objs)
res['A3'] = dict(target_L=a2['target_L'], target_W=W_NEW, body_W=a2['target_W'], hull_lift=LIFT,
                 L=round(fp[0], 2), W=round(fp[1], 2), H=round(fp[2], 2), ratio_actual=round(fp[0] / fp[1], 3), tris=tris,
                 note='widened revised A (2026-12-01): extra width only in the wings, hull top +0.6 m')
print('A3', res['A3'], flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'Thorvald_Lead_A3.blend'))
bpy.ops.export_scene.fbx(filepath=os.path.join(out, 'Thorvald_Lead_A3.fbx'), apply_unit_scale=True)
json.dump(res, open(p, 'w'), indent=1)
