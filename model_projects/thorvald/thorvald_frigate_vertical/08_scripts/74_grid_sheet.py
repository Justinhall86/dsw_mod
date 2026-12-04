"""Side-by-side sheet of preview renders (48_preview.py output folders): one column per build, one row per view.
    python 74_grid_sheet.py <out.png> "<title>" "<subtitle>" --views side,front --col <preview dir> "<label>" [--col ...]
"""
import sys
from PIL import Image, ImageDraw, ImageFont
a = sys.argv[1:]; out, title, sub = a[0], a[1], a[2]
views = a[a.index("--views") + 1].split(",")
cols = [(a[i + 1], a[i + 2]) for i, x in enumerate(a) if x == "--col"]
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"; FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ims = [[Image.open(f"{d}/{v}.png").convert("RGB") for d, _ in cols] for v in views]
w, h = ims[0][0].size; T = 100; L = 34; gap = 14
S = Image.new("RGB", (len(cols) * (w + gap) - gap, T + len(views) * (h + L + gap)), "white"); d = ImageDraw.Draw(S)
d.text((20, 12), title, font=ImageFont.truetype(FB, 30), fill=(25, 25, 28)); d.text((20, 54), sub, font=ImageFont.truetype(F, 18), fill=(100, 100, 108))
for r, v in enumerate(views):
    for c, (_, lab) in enumerate(cols):
        x = c * (w + gap); y = T + r * (h + L + gap)
        d.text((x + 10, y + 4), f"{lab}: {v.replace('game_tq_', '3/4 ').replace('_', ' ')}", font=ImageFont.truetype(FB, 20), fill=(176, 84, 30))
        S.paste(ims[r][c], (x, y + L))
if S.width > 2800:
    S = S.resize((2800, int(S.height * 2800 / S.width)))
S.save(out, optimize=True); print("GRID_OK", out, S.size)
