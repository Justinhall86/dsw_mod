"""Label and assemble the lead-frigate test sheets (Pillow only).
    python 20_sheets.py <render dir> <gallery out dir>          # first run: A and B  -> 01..04, views/
    python 20_sheets.py <render dir> <gallery out dir> --v2     # second run: A and revised A (A2) -> 05..08, views_v2/
    python 20_sheets.py <render dir> <gallery out dir> --v3     # third run: revised A (A2) and widened A (A3) -> 09..12, views_v3/
"""
import json, os, shutil, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps
src, out = sys.argv[1], sys.argv[2]
V3 = '--v3' in sys.argv
V2 = '--v2' in sys.argv
SET = ('A2', 'A3') if V3 else ('A', 'A2') if V2 else ('A', 'B')
FN = (['09_LINEUP_silhouette_v3.png', '10_LINEUP_grey_v3.png', '11_LINEUP_ingame_camera_v3.png', '12_tq_revisedA_vs_widenedA.png'] if V3 else
      ['05_LINEUP_silhouette_v2.png', '06_LINEUP_grey_v2.png', '07_LINEUP_ingame_camera_v2.png', '08_tq_A_vs_revisedA.png'] if V2 else
      ['01_LINEUP_silhouette.png', '02_LINEUP_grey.png', '03_LINEUP_ingame_camera.png', '04_tq_A_B.png'])
VIEWS = 'views_v3' if V3 else 'views_v2' if V2 else 'views'
os.makedirs(os.path.join(out, VIEWS), exist_ok=True)
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def font(n, b=False): return ImageFont.truetype(FB if b else F, n)
BG = (255, 255, 255); INK = (25, 25, 28); MUTE = (100, 100, 108); ACC = (176, 84, 30)
BLK = json.load(open(os.path.join(out, 'blockouts', 'blockouts.json')))
NAME = {'Kraken': 'Kraken', 'Overlord': 'Overlord', 'Chronos': 'Cronos', 'Wraith': 'Wraith', 'Altar': 'Altar',
        'Monument': 'Monument', 'FolderRelay': 'Folder Relay',
        'A': 'A  (original)' if V2 else 'A  (L = 1.6 W)', 'B': 'B  (L = 2 W)', 'A2': 'A  revised', 'A3': 'A  widened'}
FAC = {'Kraken': 'Atreides', 'Overlord': 'Harkonnen', 'Chronos': 'Corrino', 'Wraith': 'Smugglers', 'Altar': 'Fremen',
       'Monument': 'Ecaz', 'FolderRelay': 'Vernius', 'A': f'{BLK["A"]["L"]} × {BLK["A"]["W"]} m', 'B': f'{BLK["B"]["L"]} × {BLK["B"]["W"]} m',
       'A2': f'{BLK["A2"]["L"]} × {BLK["A2"]["W"]} m' if 'A2' in BLK else '',
       'A3': f'{BLK["A3"]["L"]} × {BLK["A3"]["W"]} m' if 'A3' in BLK else ''}


def scalebar(d, x, y, metres, ppm, label):
    w = int(metres * ppm)
    d.rectangle([x, y, x + w, y + 7], fill=INK)
    for i in range(metres + 1):
        d.line([x + int(i * ppm), y - 4, x + int(i * ppm), y + 11], fill=INK, width=1)
    d.text((x + w + 12, y - 8), label, font=font(20), fill=INK)


def top_sheet(img, title, sub, fname, bg=BG):
    tj = json.load(open(os.path.join(src, 'top.json')))
    ppm = tj['px'][0] / tj['ortho_m']
    T = 100
    S = Image.new('RGB', (img.width, img.height + T + 60), BG)
    S.paste(Image.new('RGB', (img.width, img.height + 60), img.getpixel((5, img.height - 5))), (0, T))   # extend the render's background under the labels
    S.paste(img, (0, T)); d = ImageDraw.Draw(S)
    d.text((24, 12), title, font=font(34, True), fill=INK)
    d.text((24, 58), sub, font=font(20), fill=MUTE)
    for key, (x, y) in tj['placed']:
        px = x * ppm + img.width / 2; py = img.height / 2 - y * ppm + T + 8.9 * ppm
        col = ACC if key in SET else INK
        for i, t in enumerate((NAME[key], FAC[key])):
            f = font(20 if i == 0 else 17, i == 0)
            w = d.textlength(t, font=f); d.text((px - w / 2, py + i * 24), t, font=f, fill=col if i == 0 else MUTE)
    scalebar(d, 30, img.height + T + 26, 10, ppm, '10 m')
    S.save(os.path.join(out, fname), optimize=True)


# 1. silhouette
a = Image.open(os.path.join(src, 'top_alpha.png')).split()[3]
sil = Image.merge('RGB', [a.point(lambda v: 255 - v)] * 3)
top_sheet(sil, 'Silhouette test: top-down, one shared scale',
          'Row 1: the 7 vanilla frigates (mesh × data.cdb scale). Row 2: lead Thorvald blockout ' + ('A revised and A widened' if V3 else 'A as first drawn and A revised' if V2 else 'A and B') + '. Nose down. One ortho camera.',
          FN[0])
# 2. grey values
g = Image.open(os.path.join(src, 'top_grey.png')).convert('L').convert('RGB')
top_sheet(g, 'Value test: the same lineup in grey values',
          ('Vanilla: shipped textures turned to luminance. Revised and widened A: hull #707070, nose panel #A0A0A0, bay #141414, rim #D2D2D2.' if V2 or V3 else 'Vanilla: shipped textures turned to luminance. A and B: hull mid-grey, colour field light grey, bay near-black, rim light grey.'),
          FN[1], bg=(255, 255, 255))

# 3. in-game camera thumbnails, native pixels
cj = json.load(open(os.path.join(src, 'cam.json')))
keys = ['Kraken', 'Overlord', 'Chronos', 'Wraith', 'Altar', 'Monument', 'FolderRelay'] + list(SET)
rows = []
for zoom, title in (('closest', 'Closest zoom'), ('default', 'Default zoom (guess)'), ('farthest', 'Farthest zoom')):
    tw, th = Image.open(os.path.join(src, f'cam_{zoom}_Kraken.png')).size; gap = 2
    R = Image.new('RGB', (len(keys) * (tw + gap) - gap, th + 34), (236, 236, 238)); d = ImageDraw.Draw(R)
    c = cj[zoom]
    R.info['title'] = f'{title}: camera {c["dist"]:.0f} m away, pitch {c["pitch"]}°, ~{c["px_per_m"]} px per metre on a 1080p screen. Tiles at native size.'
    for i, k in enumerate(keys):
        t = Image.open(os.path.join(src, f'cam_{zoom}_{k}.png')).convert('RGB')
        R.paste(t, (i * (tw + gap), 6))
        lab = ({'A2': 'A rev', 'A3': 'A wide'} if V3 else {'A': 'A orig', 'A2': 'A rev'} if V2 else {'A': 'A 1.6', 'B': 'B 2.0'}).get(k, NAME[k])
        f = font(13 if tw < 110 else 15, k in SET)
        d.text((i * (tw + gap) + 3, 6 + th + 3), lab, font=f, fill=ACC if k in SET else INK)
    rows.append(R)
W = max(r.width for r in rows) + 24
H = 110 + sum(r.height + 46 for r in rows) + 40
S = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(S)
d.text((12, 12), 'Thumbnail test: through the game camera, at real on-screen size', font=font(30, True), fill=INK)
d.text((12, 54), 'Each ship rendered alone at screen centre, perspective, 1920 × 1080; pixels not resized. Ships turned 35° (three-quarter).', font=font(17), fill=MUTE)
d.text((12, 78), 'Camera constants from data.cdb: Camera_FOV 60, PitchMin 22.5 / Max 55, DistMin 70 / Max 210, DefaultZoom 0.6, PitchCurve 0.6.', font=font(17), fill=MUTE)
y = 110
for r in rows:
    d.text((12, y), r.info['title'], font=font(17, True), fill=INK); y += 28
    S.paste(r, (12, y)); y += r.height + 18
d.text((12, y), 'Default-zoom distance and pitch are my reading of how zoom maps onto those ranges, not checked in game.', font=font(16), fill=MUTE)
S.save(os.path.join(out, FN[2]), optimize=True)

# 4. 3/4 views of A and B
T = 100
S = Image.new('RGB', (2000, 700 + T), BG); d = ImageDraw.Draw(S)
d.text((24, 12), ('Blockout A revised (left) and widened to 10 m (right), three-quarter view' if V3 else 'Blockout A as first drawn (left) and revised (right), three-quarter view' if V2 else 'Blockouts A and B, three-quarter view from the game camera pitch'), font=font(32, True), fill=INK)
d.text((24, 56), f'Orthographic, 20 m across each half, pitch {cj["default"]["pitch"]}° (default zoom guess), ship turned 35°. Same scale as the reference sheets.', font=font(19), fill=MUTE)
for i, k in enumerate(SET):
    p = os.path.join(src, f'tq_{k}.png')
    if not os.path.exists(p):                    # original A's 3/4 view comes from the first run
        p = next(q for q in (os.path.join(out, v, f'tq_{k}.png') for v in ('views_v2', 'views')) if os.path.exists(q))
    S.paste(Image.open(p).convert('RGB'), (i * 1000, T))
    d.text((i * 1000 + 16, T + 700 - 40), f'{NAME[k]}   {BLK[k]["L"]} × {BLK[k]["W"]} × {BLK[k]["H"]} m', font=font(24, True), fill=ACC)
S.save(os.path.join(out, FN[3]), optimize=True)

for f in os.listdir(src):
    if f.endswith('.png') or f.endswith('.json'):
        shutil.copy(os.path.join(src, f), os.path.join(out, VIEWS, f))
print('done')
