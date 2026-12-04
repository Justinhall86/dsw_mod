"""Renders for the lead-frigate scale test. Vanilla frigates come from ../../frigate_reference/scripts/ships.py
(the same loader, textures and cdb scales as the reference sheets); A and B are built by blockout.py.

    FRIG_WORK=<scratch with fbx/> <bpy python> 10_render.py <out dir> [--set A,B] [--tq A,B]
    --set: the two blockouts in row 2 / after the vanilla ships (A, B, A2 = revised A, A3 = widened A); --tq: which get a 3/4 view.

Writes into <out dir>:
  top_alpha.png / top_grey.png    one top-down scene, 7 vanilla in row 1, A and B in row 2, one ortho camera
  cam_<zoom>_<ship>.png, cam.json  each ship through the game camera (fovY 60, 1920 x 1080 screen) at three zooms, cropped tile
  tq_A.png, tq_B.png              3/4 views of the blockouts at the default-zoom pitch, 20 m across 1000 px
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'frigate_reference', 'scripts'))
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
import ships as SH
import blockout as BO
import blockout_v2 as B2

out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
def _opt(flag, default):
    return tuple(sys.argv[sys.argv.index(flag) + 1].split(',')) if flag in sys.argv else default
SET = _opt('--set', ('A', 'B')); TQ = _opt('--tq', SET)
# --blend KEY=path.blend (repeat): a finished model instead of a parametric blockout (all its meshes, at in-game size)
BLENDS = dict(x.split('=', 1) for i, x in enumerate(sys.argv) if i > 0 and sys.argv[i - 1] == '--blend')
BLK = json.load(open(os.path.join(HERE, '..', 'blockouts', 'blockouts.json')))
VANILLA = [s for s in SH.SHIPS if s['key'] != 'Thorvald']
PITCH_X = 18.0           # metres between ship centres in a row
ROW_Y = 20.0             # metres between the vanilla row and the blockout row
# game camera (data.cdb constants): Camera_FOV 60, PitchMin 22.5 / PitchMax 55, DistMin 70 / DistMax 210,
# DefaultZoom 0.6, PitchCurve 0.6, TargetZOffset 2. The zoom -> dist/pitch mapping is my guess (linear dist,
# pitch = min + (max - min) * zoom ** curve); the two end points are the constants themselves.
def cam_at(zoom):
    return 70 + (210 - 70) * zoom, 22.5 + (55 - 22.5) * zoom ** 0.6
ZOOMS = {'closest': 0.0, 'default': 0.6, 'farthest': 1.0}


def scene(w, h, transparent=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'; sc.render.film_transparent = transparent
    if not sc.world:
        wd = bpy.data.worlds.new('W'); sc.world = wd
        bg = wd.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.62, 0.62, 0.64, 1); bg.inputs[1].default_value = 1.0
        for name, energy, rot in (('Sun', 3.0, (55, 0, 35)), ('Fill', 0.8, (65, 0, -140))):
            ld = bpy.data.lights.new(name, 'SUN'); ld.energy = energy; ld.angle = math.radians(3)
            lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.rotation_euler = [math.radians(a) for a in rot]
        cd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    return sc, sc.camera


def place(objs, at, yaw=0.0):
    """centre objs on x/y, sit on z = 0, turn by yaw (deg) and move to at."""
    pts = [v.co for o in objs for v in o.data.vertices]
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2; cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    zmin = min(p.z for p in pts)
    M = Matrix.Translation(Vector((at[0], at[1], 0))) @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Translation(Vector((-cx, -cy, -zmin)))
    for o in objs:
        o.data.transform(M)


def add_vanilla(s):
    objs = SH.load_ship(s); SH.wire(objs, s, rough_floor=0.3)
    for o in objs:
        o.data.transform(Matrix.Scale(s['cdb_scale'], 4))
    return objs


def add_blockout(key):
    if key in BLENDS:
        with bpy.data.libraries.load(os.path.abspath(BLENDS[key]), link=False) as (src, dst):
            dst.objects = [n for n in src.objects]
        objs = []
        for o in dst.objects:
            if o is not None and o.type == 'MESH':
                bpy.context.scene.collection.objects.link(o)
                o.data = o.data.copy(); o.data.transform(o.matrix_world); o.matrix_world.identity()
                objs.append(o)
        return objs
    b = BLK[key]
    if key == 'A2':
        return B2.build_v2(b['target_L'], b['target_W'], name='LeadA2')
    if key == 'A3':
        return B2.build_v2(b['target_L'], b['target_W'], name='LeadA3', body_W=b['body_W'], hull_lift=b['hull_lift'])
    return BO.build(b['target_L'], b['target_W'], name='Lead' + key)


def lineup(yaw=0.0, row_y=ROW_Y):
    """row 1: the 7 vanilla frigates; row 2: A and B under the middle. Returns [(label, (x, y))]."""
    placed = []
    for i, s in enumerate(VANILLA):
        at = ((i - 3) * PITCH_X, row_y / 2)
        place(add_vanilla(s), at, yaw); placed.append((s['key'], at))
    for j, k in enumerate(SET):
        at = (((j - (len(SET) - 1) / 2) * PITCH_X * 1.5), -row_y / 2)
        place(add_blockout(k), at, yaw); placed.append((k, at))
    return placed


# ---------------------------------------------------------------- 1. top-down lineup (silhouette + grey values)
SH.reset()
placed = lineup()
sc, cam = scene(2000, 680, transparent=True)
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 7 * PITCH_X; cam.data.clip_end = 1000
cam.location = Vector((0, 0, 300)); cam.rotation_euler = (0, 0, 0)
sc.render.filepath = os.path.join(out, 'top_alpha.png'); bpy.ops.render.render(write_still=True)
sc.render.film_transparent = False
sc.render.filepath = os.path.join(out, 'top_grey.png'); bpy.ops.render.render(write_still=True)
json.dump({'ortho_m': 7 * PITCH_X, 'px': [2000, 680], 'placed': placed}, open(os.path.join(out, 'top.json'), 'w'))
print('TOP_DONE', flush=True)

# ---------------------------------------------------------------- 2. in-game camera thumbnails
# Each ship alone at the screen centre, seen through the game camera (perspective, fovY 60, 1920 x 1080 screen),
# rendered only inside a centred tile (render border), so every tile is at the exact on-screen pixel size.
# Turned -35 deg so the camera sees it three-quarter, as ships usually are in play.
TILE = {'closest': (218, 170), 'default': (120, 90), 'farthest': (96, 72)}
info = {}
for key in [s['key'] for s in VANILLA] + list(SET):
    SH.reset()
    objs = add_blockout(key) if key in SET else add_vanilla(next(s for s in VANILLA if s['key'] == key))
    place(objs, (0, 0), -35.0)
    sc, cam = scene(1920, 1080)
    cam.data.type = 'PERSP'; cam.data.sensor_fit = 'VERTICAL'; cam.data.angle_y = math.radians(60); cam.data.clip_end = 2000
    pts = [v.co for o in objs for v in o.data.vertices]
    target = Vector((0, 0, (min(p.z for p in pts) + max(p.z for p in pts)) / 2))
    for name, z in ZOOMS.items():
        dist, pitch = cam_at(z)
        cam.location = target + Vector((0, -math.cos(math.radians(pitch)), math.sin(math.radians(pitch)))) * dist
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        tw, th = TILE[name]
        sc.render.use_border = True; sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = 0.5 - tw / 3840, 0.5 + tw / 3840
        sc.render.border_min_y, sc.render.border_max_y = 0.5 - th / 2160, 0.5 + th / 2160
        sc.render.filepath = os.path.join(out, f'cam_{name}_{key}.png'); bpy.ops.render.render(write_still=True)
        info[name] = dict(zoom=z, dist=round(dist, 1), pitch=round(pitch, 1), tile=TILE[name],
                          px_per_m=round(1080 / (2 * dist * math.tan(math.radians(30))), 2))
    print('CAM_DONE', key, flush=True)
json.dump(info, open(os.path.join(out, 'cam.json'), 'w'), indent=1)

# ---------------------------------------------------------------- 3. 3/4 views of A and B at the default pitch
dist, pitch = cam_at(ZOOMS['default'])
for k in TQ:
    SH.reset()
    objs = add_blockout(k); place(objs, (0, 0), yaw=-35.0)
    pts = [v.co for o in objs for v in o.data.vertices]; zc = (min(p.z for p in pts) + max(p.z for p in pts)) / 2
    sc, cam = scene(1000, 700)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 20.0; cam.data.clip_end = 1000
    t = Vector((0, 0, zc))
    cam.location = t + Vector((0, -math.cos(math.radians(pitch)), math.sin(math.radians(pitch)))) * 200
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(out, f'tq_{k}.png'); bpy.ops.render.render(write_still=True)
print('ALL_DONE', flush=True)
