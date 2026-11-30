"""Build revised blockout A2 at A's footprint, save .blend + .fbx, add it to blockouts.json.
    <bpy python> 02_build_v2.py <blockouts dir>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blockout as BO
import blockout_v2 as B2

out = os.path.abspath(sys.argv[1])
p = os.path.join(out, 'blockouts.json'); res = json.load(open(p))
a = res['A']
bpy.ops.wm.read_factory_settings(use_empty=True)
objs = B2.build_v2(a['target_L'], a['target_W'])
fp = BO.footprint(objs)
tris = sum(sum(len(q.vertices) - 2 for q in o.data.polygons) for o in objs)
res['A2'] = dict(ratio=1.6, target_L=a['target_L'], target_W=a['target_W'], L=round(fp[0], 2), W=round(fp[1], 2), H=round(fp[2], 2),
                 ratio_actual=round(fp[0] / fp[1], 3), tris=tris, note='revised A (2026-11-30), blockout_v2.py')
print('A2', res['A2'], flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'Thorvald_Lead_A2.blend'))
bpy.ops.export_scene.fbx(filepath=os.path.join(out, 'Thorvald_Lead_A2.fbx'), apply_unit_scale=True)
json.dump(res, open(p, 'w'), indent=1)
