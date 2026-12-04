"""Build blockouts A (L = 1.6 W) and B (L = 2 W), save .blend + .fbx, print footprints.

Footprint target: top-down bounding-box area ~112 m^2 at in-game size. From the earlier table
(gallery/vehicles/frigate_reference/stats.json): the median vanilla bbox area is 104 m^2 (Wraith) and
median length x median width is 12.8 x 9.6 = 123 m^2; 112 sits between them.
    <bpy python> 01_build.py <out dir>
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import blockout as BO

AREA = 112.0
VARIANTS = {'A': 1.6, 'B': 2.0}
out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
res = {}
for key, ratio in VARIANTS.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    W = math.sqrt(AREA / ratio); L = ratio * W
    objs = BO.build(L, W, name='Lead' + key)
    fp = BO.footprint(objs)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
    res[key] = dict(ratio=ratio, target_L=round(L, 2), target_W=round(W, 2), L=round(fp[0], 2), W=round(fp[1], 2), H=round(fp[2], 2),
                    ratio_actual=round(fp[0] / fp[1], 3), tris=tris)
    print(key, res[key], flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=f'{out}/Thorvald_Lead_{key}.blend')
    bpy.ops.export_scene.fbx(filepath=f'{out}/Thorvald_Lead_{key}.fbx', apply_unit_scale=True, use_selection=False)
json.dump(res, open(f'{out}/blockouts.json', 'w'), indent=1)
