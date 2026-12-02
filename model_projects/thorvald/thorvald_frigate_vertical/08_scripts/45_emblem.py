"""Emblem mask for the front panel: the concept's three-part triangle (white on black, 512 px).
Matches the original concept; the 16-triangle version from the emblem task is a taste decision still open.
    python 45_emblem.py <out.png>"""
import sys
from PIL import Image, ImageDraw
S = 512
im = Image.new("L", (S, S), 0); d = ImageDraw.Draw(im)
cx, top, h = S / 2, S * 0.24, S * 0.42          # big triangle: apex at top
w = h * 1.155
A, B, C = (cx, top), (cx - w / 2, top + h), (cx + w / 2, top + h)
mid = lambda p, q: ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
gap = S * 0.012
for tri in ((A, mid(A, B), mid(A, C)), (mid(A, B), B, mid(B, C)), (mid(A, C), mid(B, C), C)):
    cxx = sum(p[0] for p in tri) / 3; cyy = sum(p[1] for p in tri) / 3
    shrink = [(cxx + (p[0] - cxx) * 0.9, cyy + (p[1] - cyy) * 0.9) for p in tri]   # gaps between the three parts
    d.polygon(shrink, fill=255)
im.save(sys.argv[1]); print("emblem", sys.argv[1])
