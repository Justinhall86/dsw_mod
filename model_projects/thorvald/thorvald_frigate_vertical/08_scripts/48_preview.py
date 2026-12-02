"""Preview renders of a frigate .blend next to the concept: front, side, 3/4 front, 3/4 rear (+ a sheet).
    <bpy python> 48_preview.py -- <model.blend> <out_dir> [label]
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]
import bpy
from mathutils import Vector
blend, out = os.path.abspath(argv[0]), os.path.abspath(argv[1]); label = argv[2] if len(argv) > 2 else os.path.basename(blend)
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 40; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 700, 1000; sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("W"); sc.world = w
bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.62, 0.62, 0.64, 1); bg.inputs[1].default_value = 1.0
for name, energy, rot in (("Sun", 3.0, (55, 0, 35)), ("Fill", 0.8, (65, 0, -140))):
    ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy; lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = [math.radians(a) for a in rot]
objs = [o for o in bpy.data.objects if o.type == "MESH"]
pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
c = (mn + mx) / 2
cd = bpy.data.cameras.new("C"); cd.type = "ORTHO"; cd.ortho_scale = 13.0
cam = bpy.data.objects.new("C", cd); sc.collection.objects.link(cam); sc.camera = cam
P = math.radians(46.4)                     # default-zoom game camera pitch (frigate_lead README)
views = {"front": (0, -1, 0.05), "side": (-1, 0, 0.05), "tq_front": (0.75, -0.75, 0.45), "tq_rear": (-0.75, 0.75, 0.45), "top": (0, -0.0001, 1),
         "game_tq_front": (math.sin(math.radians(35)) * math.cos(P), -math.cos(math.radians(35)) * math.cos(P), math.sin(P)),
         "game_tq_rear": (-math.sin(math.radians(35)) * math.cos(P), math.cos(math.radians(35)) * math.cos(P), math.sin(P))}
for n, d in views.items():
    cam.location = c + Vector(d).normalized() * 60
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out, f"{n}.png"); bpy.ops.render.render(write_still=True)
# sheet: concept side + front views, then the model's side / front / 3/4s
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
sil = os.path.join(os.path.dirname(HERE), "02_progress_photos", "01_silhouettes")
tiles = [("concept side (view 1)", Image.open(os.path.join(sil, "view1_rgb.png"))), ("concept front (view 2)", Image.open(os.path.join(sil, "view2_rgb.png")))]
tiles += [(f"model {n}", Image.open(os.path.join(out, f"{n}.png"))) for n in ("side", "front", "tq_front", "tq_rear")]
H = 520
tiles = [(t, im.convert("RGB").resize((int(im.width * H / im.height), H))) for t, im in tiles]
W = sum(im.width + 10 for _, im in tiles)
sheet = Image.new("RGB", (W, H + 80), (236, 236, 238)); d = ImageDraw.Draw(sheet)
d.text((10, 8), label, font=F, fill=(20, 20, 20))
x = 0
for t, im in tiles:
    sheet.paste(im, (x, 70)); d.text((x + 4, 42), t, font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16), fill=(40, 40, 40)); x += im.width + 10
if sheet.width > 2000:
    sheet = sheet.resize((2000, int(sheet.height * 2000 / sheet.width)), Image.LANCZOS)
sheet.save(os.path.join(out, "vs_concept.jpg"), quality=90)
print("PREVIEW_OK", out)
