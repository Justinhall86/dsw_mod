"""Close-up sheet: our frigate next to vanilla frigates, seen from the closest game-camera angle (pitch 22.5 deg, 70 m away,
turned 35 deg), magnified so the painted and modelled detail can be compared. Same lights and loader as the lineup
(gallery/vehicles/frigate_lead/scripts/10_render.py, ships.py); vanilla ships at their data.cdb scale.

    FRIG_WORK=<scratch with fbx/> <bpy python> 73_closeup.py -- <our baked.blend> <out dir> [label] [--ships Wraith,Overlord] [--native <lineup dir>]
        [--more KEY=label=path.blend]...   (more of our builds; KEY = its key in the lineup renders, e.g. TV2, for the real-size tile)

Writes <out dir>/closeup_<key>.png (each ship alone, 900 x 900, same magnification for all) and 08_closeup_vs_vanilla.png
(the sheet; with --native, the lineup's real-size closest-zoom tiles go underneath).
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
REPO = PROJ
while not os.path.isdir(os.path.join(REPO, "model_inputs")):
    REPO = os.path.dirname(REPO)
sys.path.insert(0, os.path.join(REPO, "gallery", "vehicles", "frigate_reference", "scripts"))
argv = sys.argv[sys.argv.index("--") + 1:]
BLEND, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1]); LABEL = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "Thorvald"
SHIPS = argv[argv.index("--ships") + 1].split(",") if "--ships" in argv else ["Wraith", "Overlord"]
NATIVE = argv[argv.index("--native") + 1] if "--native" in argv else None
MORE = [argv[i + 1].split("=", 2) for i, a in enumerate(argv) if a == "--more"]
os.makedirs(OUT, exist_ok=True)
import bpy
from mathutils import Matrix, Vector
import ships as SH

PITCH, DIST, YAW, RES, SPAN = 22.5, 70.0, -35.0, 900, 17.0     # SPAN: metres across the frame (same for every ship)


def scene():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 64; sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = RES; sc.view_settings.view_transform = "Standard"
    wd = bpy.data.worlds.new("W"); sc.world = wd
    bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.62, 0.62, 0.64, 1); bg.inputs[1].default_value = 1.0
    for name, energy, rot in (("Sun", 3.0, (55, 0, 35)), ("Fill", 0.8, (65, 0, -140))):
        ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy; ld.angle = math.radians(3)
        lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.rotation_euler = [math.radians(a) for a in rot]
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    return sc, cam


def place(objs):
    pts = [v.co for o in objs for v in o.data.vertices]
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2; cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2; zmin = min(p.z for p in pts)
    M = Matrix.Rotation(math.radians(YAW), 4, "Z") @ Matrix.Translation(Vector((-cx, -cy, -zmin)))
    for o in objs:
        o.data.transform(M)


def load_ours(path=None):
    with bpy.data.libraries.load(path or BLEND, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = []
    for o in dst.objects:
        if o is not None and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o); o.data = o.data.copy(); o.data.transform(o.matrix_world); o.matrix_world.identity(); objs.append(o)
    return objs


def shot(key, objs):
    place(objs)
    sc, cam = scene()
    pts = [v.co for o in objs for v in o.data.vertices]
    target = Vector((0, 0, (min(p.z for p in pts) + max(p.z for p in pts)) / 2))
    cam.location = target + Vector((0, -math.cos(math.radians(PITCH)), math.sin(math.radians(PITCH)))) * DIST
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "PERSP"; cam.data.sensor_fit = "VERTICAL"; cam.data.angle_y = 2 * math.atan(SPAN / 2 / DIST)   # the game camera, magnified
    sc.render.filepath = os.path.join(OUT, f"closeup_{key}.png"); bpy.ops.render.render(write_still=True)


done = []
for key in SHIPS:
    SH.reset(); s = next(x for x in SH.SHIPS if x["key"] == key)
    objs = SH.load_ship(s); SH.wire(objs, s, rough_floor=0.3)
    for o in objs:
        o.data.transform(Matrix.Scale(s["cdb_scale"], 4))
    shot(key, objs); done.append((key, s["name"] + " (" + s["faction"] + ")"))
SH.reset(); shot("TV", load_ours()); done.append(("TV", LABEL))
for key, lab, path in MORE:
    SH.reset(); shot(key, load_ours(os.path.abspath(path))); done.append((key, lab))

from PIL import Image, ImageDraw, ImageFont
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"; FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ims = [Image.open(os.path.join(OUT, f"closeup_{k}.png")).convert("RGB") for k, _ in done]
T = 110; gap = 16; nat_h = 0
nat = []
if NATIVE:
    for k, _ in done:
        p = os.path.join(NATIVE, f"cam_closest_{k}.png")
        nat.append(Image.open(p).convert("RGB") if os.path.exists(p) else None)
    nat_h = max((n.height for n in nat if n), default=0) + 50
S = Image.new("RGB", (len(ims) * (RES + gap) - gap, RES + T + nat_h), "white"); d = ImageDraw.Draw(S)
d.text((20, 12), "Close-up at the closest game camera: Thorvald next to vanilla", font=ImageFont.truetype(FB, 32), fill=(25, 25, 28))
d.text((20, 58), f"Camera pitch {PITCH}°, {DIST:.0f} m away, ship turned 35°, magnified to {SPAN:.0f} m across {RES} px (the same for every ship). Shipped textures (vanilla), baked set (ours).",
       font=ImageFont.truetype(F, 18), fill=(100, 100, 108))
for i, ((k, lab), im) in enumerate(zip(done, ims)):
    x = i * (RES + gap); S.paste(im, (x, T)); d.text((x + 14, T + 10), lab, font=ImageFont.truetype(FB, 24), fill=(176, 84, 30) if k.startswith("TV") else (25, 25, 28))
    if NATIVE and nat[i]:
        y = T + RES + 12; d.text((x + 14, y), "real size at the closest zoom:", font=ImageFont.truetype(F, 16), fill=(100, 100, 108)); S.paste(nat[i], (x + 14, y + 26))
if S.width > 3600:
    S = S.resize((3600, int(S.height * 3600 / S.width)))
S.save(os.path.join(OUT, "08_closeup_vs_vanilla.png"), optimize=True); print("CLOSEUP_OK", OUT)
