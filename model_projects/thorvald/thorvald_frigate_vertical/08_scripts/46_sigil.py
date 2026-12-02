"""House Thorvald hammer sigil as a clean vector shape (shapely), redrawn from house_thorvald/images/thorvald_sigil.webp.

    import: sigil(style) -> shapely (Multi)Polygon, height 1, centred on its bounding box, y up
    CLI:    <python with shapely + PIL> 46_sigil.py <out.png>     (original | redraws | each at game-zoom pixel sizes)

Styles:
  full   : hammer head with horns and concave top, notched head bottom, straight haft, pointed pommel, the spiral groove
           at the original's width (it ends in a small inner turn)
  simple : the same outline, the spiral as one bold hook (wider groove, no inner turn): the version that still reads when
           the emblem is ~20 px tall (the closest game zoom). At default zoom (~10 px) only the hammer outline reads.
  plain  : outline only, no groove
Points were measured on a 570 x 690 px crop of the sigil (x 420-610, y 220-450 of the 1024 x 572 webp, scaled 3x).
"""
import math
import sys

import numpy as np
from shapely.geometry import LineString, Polygon
from shapely import affinity

W0 = 570.0
LEFT = [(285, 98), (200, 93), (120, 82), (60, 66), (14, 40),            # top edge (concave) to the left horn tip
        (30, 120), (48, 220), (62, 300), (70, 358),                      # left side of the head, narrowing downwards
        (132, 358), (138, 330), (150, 322),                              # head bottom and the notch
        (180, 326), (210, 338), (232, 355), (240, 375),                  # concave sweep into the haft
        (246, 470), (250, 560),                                          # haft
        (215, 562), (196, 574), (200, 610), (208, 636), (250, 655), (285, 672)]   # pommel to its point


def outline():
    left = [(x, -y) for x, y in LEFT]
    right = [(W0 - x, y) for x, y in reversed(left[1:-1])]
    return Polygon(left + right).buffer(0)


def groove(style):
    """the spiral as a centre line in image coordinates (y up), plus its width. As in the original it enters from the top edge
    right of centre, runs down the right side, round the bottom and up the left, over the top and curls into the middle."""
    cx, cy, r0 = 258.0, -218.0, 98.0
    a0 = 38.0
    pts = [(338.0, -62.0), (cx + r0 * math.cos(math.radians(a0)), cy + r0 * math.sin(math.radians(a0)) + 30)]
    if style == "full":
        w, sweep, r1 = 26.0, 430.0, 22.0
    else:
        w, sweep, r1 = 40.0, 330.0, 70.0
    for k in range(0, 120):
        t = k / 119.0; a = math.radians(a0 - sweep * t)                 # clockwise in image terms
        r = r0 + (r1 - r0) * max(0.0, (t - 0.5) / 0.5)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return LineString(pts), w


def sigil(style="simple"):
    p = outline()
    if style in ("full", "simple"):
        line, w = groove(style)
        p = p.difference(line.buffer(w / 2, cap_style="round", join_style="round"))
    minx, miny, maxx, maxy = p.bounds
    p = affinity.translate(p, -(minx + maxx) / 2, -(miny + maxy) / 2)
    return affinity.scale(p, 1 / (maxy - miny), 1 / (maxy - miny), origin=(0, 0))


def raster(poly, px, fg=(40, 36, 32), bg=(178, 110, 60), pad=0.1):
    """draw onto a colour field at a given emblem height in pixels (supersampled, then reduced like a GPU would)"""
    from PIL import Image, ImageDraw
    ss = 8; H = int(round(px * (1 + 2 * pad))); S = H * ss
    im = Image.new("RGB", (S, S), bg); d = ImageDraw.Draw(im)
    polys = list(poly.geoms) if hasattr(poly, "geoms") else [poly]
    tf = lambda x, y: (S / 2 + x * px * ss, S / 2 - y * px * ss)
    for g in polys:
        d.polygon([tf(*c) for c in g.exterior.coords], fill=fg)
        for hole in g.interiors:
            d.polygon([tf(*c) for c in hole.coords], fill=bg)
    return im.resize((H, H), Image.LANCZOS)


if __name__ == "__main__":
    from PIL import Image, ImageDraw
    out = sys.argv[1]
    src = Image.open(sys.argv[2] if len(sys.argv) > 2 else "house_thorvald/images/thorvald_sigil.webp").convert("RGB")
    orig = src.crop((420, 220, 610, 450)).resize((300, 363))
    tiles = [("original (thorvald_sigil.webp)", orig)]
    for st in ("full", "simple", "plain"):
        tiles.append((f"redraw: {st}", raster(sigil(st), 300, pad=0.05).resize((300, 330))))
    sizes = [("closest zoom ~21 px", 21), ("default zoom ~10 px", 10), ("farthest zoom ~7 px", 7)]
    W = Image.new("RGB", (4 * 320 + 20, 420 + 3 * 120), "white"); d = ImageDraw.Draw(W)
    for i, (t, im) in enumerate(tiles):
        W.paste(im, (10 + i * 320, 40)); d.text((10 + i * 320, 12), t, fill="black")
    for j, (t, px) in enumerate(sizes):
        y = 420 + j * 120; d.text((10, y + 40), t, fill="black")
        for i, st in enumerate(("full", "simple", "plain")):
            small = raster(sigil(st), px)
            W.paste(small.resize((small.width * 6, small.height * 6), Image.NEAREST), (10 + (i + 1) * 320, y))
    d.text((10, 400), "Below: each redraw at its real on-screen size in the game (copper field, 1 px = 6x6 here). Emblem height 1.6 m; px/m from the lineup.", fill="black")
    W.save(out); print("SIGIL_OK", out)
