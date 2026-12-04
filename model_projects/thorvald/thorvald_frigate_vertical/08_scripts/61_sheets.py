"""Sheets for the vertical frigate: silhouette and grey-value lineups (7 vanilla + this ship), game-camera thumbnails at three
zooms, 3/4 front and back, and the model next to the concept.
    python 61_sheets.py <lineup render dir (frigate_lead 10_render.py --set TV --blend TV=...)> <preview dir (48_preview.py)> <out dir> [LABEL]
           [--b <preview dir of variant B> <LABEL B>]   (a second ship: render it as key TV2, --set TV,TV2 --blend TV2=...)
           [--letter X] [--var <preview dir> <letter> <label>]...   (any number of variants: keys TV2, TV3, ... in that order;
                                                                      adds 06_options_tq_front.png, every variant's 3/4 front side by side)
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
args = sys.argv[1:]; PREV_B = LABEL_B = None; VARS = []; LETTER = "A"
if "--b" in args:
    i = args.index("--b"); PREV_B, LABEL_B = args[i + 1], args[i + 2]; args = args[:i] + args[i + 3:]
    VARS = [(PREV_B, "B", LABEL_B)]
if "--letter" in args:
    i = args.index("--letter"); LETTER = args[i + 1]; args = args[:i] + args[i + 2:]
while "--var" in args:
    i = args.index("--var"); VARS.append((args[i + 1], args[i + 2], args[i + 3])); args = args[:i] + args[i + 4:]
src, prev, out = args[0], args[1], args[2]
LABEL = args[3] if len(args) > 3 else "kitbash"
os.makedirs(out, exist_ok=True)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"; FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def f(n, b=False): return ImageFont.truetype(FB if b else F, n)
INK, MUTE, ACC = (25, 25, 28), (100, 100, 108), (176, 84, 30)
NAME = {"Kraken": ("Kraken", "Atreides"), "Overlord": ("Overlord", "Harkonnen"), "Chronos": ("Cronos", "Corrino"), "Wraith": ("Wraith", "Smugglers"),
        "Altar": ("Altar", "Fremen"), "Monument": ("Monument", "Ecaz"), "FolderRelay": ("Folder Relay", "Vernius"), "TV": ("Thorvald (vertical)", LABEL)}
VKEYS = [f"TV{i + 2}" for i in range(len(VARS))]
if VARS:
    NAME["TV"] = (f"Thorvald {LETTER}", LABEL)
    for k, (_, L, lab) in zip(VKEYS, VARS):
        NAME[k] = (f"Thorvald {L}", lab)
TVK = tuple(["TV"] + VKEYS)


def top_sheet(img, title, sub, fname):
    tj = json.load(open(os.path.join(src, "top.json"))); ppm = tj["px"][0] / tj["ortho_m"]; T = 100
    S = Image.new("RGB", (img.width, img.height + T + 60), "white")
    S.paste(Image.new("RGB", (img.width, img.height + 60), img.getpixel((5, img.height - 5))), (0, T)); S.paste(img, (0, T))
    d = ImageDraw.Draw(S); d.text((24, 12), title, font=f(34, True), fill=INK); d.text((24, 58), sub, font=f(20), fill=MUTE)
    for key, (x, y) in tj["placed"]:
        px = x * ppm + img.width / 2; py = img.height / 2 - y * ppm + T + 8.9 * ppm
        for i, t in enumerate(NAME[key]):
            ft = f(20 if i == 0 else 17, i == 0); w = d.textlength(t, font=ft)
            d.text((px - w / 2, py + i * 24), t, font=ft, fill=(ACC if key in TVK else INK) if i == 0 else MUTE)
    w = int(10 * ppm); y = img.height + T + 26
    d.rectangle([30, y, 30 + w, y + 7], fill=INK); d.text((30 + w + 12, y - 8), "10 m", font=f(20), fill=INK)
    S.save(os.path.join(out, fname), optimize=True)


a = Image.open(os.path.join(src, "top_alpha.png")).split()[3]
top_sheet(Image.merge("RGB", [a.point(lambda v: 255 - v)] * 3), "Silhouette: top-down, one shared scale",
          "Row 1: the 7 vanilla frigates (mesh x data.cdb scale). Row 2: the Thorvald vertical frigate (" + LABEL + "). Nose down.", "01_LINEUP_silhouette.png")
top_sheet(Image.open(os.path.join(src, "top_grey.png")).convert("L").convert("RGB"), "Grey values: the same lineup",
          "Shipped textures (vanilla) and the baked texture set (Thorvald), turned to luminance.", "02_LINEUP_grey.png")

cj = json.load(open(os.path.join(src, "cam.json")))
keys = ["Kraken", "Overlord", "Chronos", "Wraith", "Altar", "Monument", "FolderRelay", "TV"] + VKEYS
rows = []
for zoom, title in (("closest", "Closest zoom"), ("default", "Default zoom (guess)"), ("farthest", "Farthest zoom")):
    tw, th = Image.open(os.path.join(src, f"cam_{zoom}_Kraken.png")).size; gap = 2
    R = Image.new("RGB", (len(keys) * (tw + gap) - gap, th + 34), (236, 236, 238)); d = ImageDraw.Draw(R)
    for i, k in enumerate(keys):
        R.paste(Image.open(os.path.join(src, f"cam_{zoom}_{k}.png")).convert("RGB"), (i * (tw + gap), 6))
        d.text((i * (tw + gap) + 3, 6 + th + 3), NAME[k][0].replace(" (vertical)", ""), font=f(13 if tw < 110 else 15, k in TVK), fill=ACC if k in TVK else INK)
    c = cj[zoom]; rows.append((f"{title}: camera {c['dist']:.0f} m away, pitch {c['pitch']}°, ~{c['px_per_m']} px/m on a 1080p screen. Native size.", R))
W = max(r.width for _, r in rows) + 24
S = Image.new("RGB", (W, 100 + sum(r.height + 46 for _, r in rows) + 30), "white"); d = ImageDraw.Draw(S)
d.text((12, 12), "Through the game camera, at real on-screen size", font=f(30, True), fill=INK)
d.text((12, 54), "Each ship alone at screen centre, perspective 1920 x 1080, fovY 60, turned 35°. Pixels not resized.", font=f(17), fill=MUTE)
y = 96
for t, r in rows:
    d.text((12, y), t, font=f(17, True), fill=INK); y += 28; S.paste(r, (12, y)); y += r.height + 18
S.save(os.path.join(out, "03_LINEUP_ingame_camera.png"), optimize=True)

T = 100; tiles = [("3/4 front (game camera pitch 46°)", "game_tq_front"), ("3/4 rear (game camera pitch 46°)", "game_tq_rear")]
sets = [(prev, LABEL)] + ([(PREV_B, LABEL_B)] if PREV_B and len(VARS) == 1 else [])
rowsims = [[Image.open(os.path.join(pv, f"{n}.png")).convert("RGB") for _, n in tiles] for pv, _ in sets]
ims = rowsims[0]
S = Image.new("RGB", (sum(i.width for i in ims) + 20, (ims[0].height + 40) * len(sets) + T - 40), "white"); d = ImageDraw.Draw(S)
d.text((20, 12), f"Thorvald vertical frigate ({LABEL}" + (f" / B: {LABEL_B}" if PREV_B else "") + "), baked", font=f(30, True), fill=INK)
d.text((20, 54), "Orthographic, 13 m across each view, game-camera pitch, turned 35°.", font=f(18), fill=MUTE)
for ri, ((pv, lab), ims_) in enumerate(zip(sets, rowsims)):
    x = 0; yy = T + ri * (ims[0].height + 40)
    for (t, _), im in zip(tiles, ims_):
        S.paste(im, (x, yy)); d.text((x + 12, yy + 10), (("A: " if ri == 0 else "B: ") + lab + ", " if PREV_B else "") + t, font=f(20, True), fill=ACC); x += im.width + 20
if S.width > 2000:
    S = S.resize((2000, int(S.height * 2000 / S.width)))
S.save(os.path.join(out, "04_tq_front_back.png"), optimize=True)
Image.open(os.path.join(prev, "vs_concept.jpg")).save(os.path.join(out, "05_vs_concept.jpg"), quality=90)
if len(VARS) > 1:                                             # every variant's 3/4 front, side by side
    opts = [(LETTER, LABEL, prev)] + [(L, lab, pv) for pv, L, lab in VARS]
    ims = [Image.open(os.path.join(pv, "game_tq_front.png")).convert("RGB") for _, _, pv in opts]
    tw = ims[0].width; T = 100
    S = Image.new("RGB", (len(ims) * (tw + 16) - 16, ims[0].height + T), "white"); d = ImageDraw.Draw(S)
    d.text((20, 12), "Options, identical apart from the emblem: 3/4 front at the game camera's pitch", font=f(30, True), fill=INK)
    d.text((20, 54), "Orthographic, 13 m across each view, pitch 46.4°, turned 35°. Same model, same lighting.", font=f(18), fill=MUTE)
    for i, ((L, lab, _), im) in enumerate(zip(opts, ims)):
        S.paste(im, (i * (tw + 16), T)); d.text((i * (tw + 16) + 12, T + 10), f"{L}: {lab}", font=f(22, True), fill=ACC)
    if S.width > 2400:
        S = S.resize((2400, int(S.height * 2400 / S.width)))
    S.save(os.path.join(out, "06_options_tq_front.png"), optimize=True)
print("SHEETS_OK", out)
