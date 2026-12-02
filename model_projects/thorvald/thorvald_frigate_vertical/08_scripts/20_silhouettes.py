"""Cut the five views of the vertical concept into masks (ship vs dark background) and save them with their boxes.
    <python with numpy, scipy, scikit-image, Pillow> 20_silhouettes.py <concept.png> <out_dir>
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
sm = ndi.gaussian_filter(im, sigma=(3, 3, 0))           # the background is noisy; smooth before thresholding
lum = sm.mean(axis=2)
bg = np.median(lum)                                   # the dark background dominates the sheet
bgc = np.median(sm.reshape(-1, 3), axis=0)
dist = np.linalg.norm(sm - bgc, axis=2)
mask = (lum > bg + 9) | (dist > 16) | (im.max(axis=2) - im.min(axis=2) > 40)   # incl. the dark, shadowed flanks
mask = ndi.binary_closing(mask, iterations=6)
mask = ndi.binary_fill_holes(mask)
mask = ndi.binary_opening(mask, iterations=2)
lab, n = ndi.label(mask)
sizes = ndi.sum(mask, lab, range(1, n + 1))
keep = np.argsort(sizes)[::-1][:5] + 1               # the five views
boxes = []
for k in keep:
    ys, xs = np.where(lab == k)
    boxes.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, int(k)))
boxes.sort()
info = []
dbg = Image.fromarray(im.astype(np.uint8)).convert("RGB")
for i, (x0, y0, x1, y1, k) in enumerate(boxes, 1):
    m = (lab[y0:y1, x0:x1] == k)
    Image.fromarray((m * 255).astype(np.uint8)).save(os.path.join(out, f"view{i}_mask.png"))
    Image.fromarray(im[y0:y1, x0:x1].astype(np.uint8)).save(os.path.join(out, f"view{i}_rgb.png"))
    info.append({"view": i, "box": [x0, y0, x1, y1], "w": x1 - x0, "h": y1 - y0, "area": int(m.sum())})
ov = np.asarray(dbg).copy(); ov[mask & np.isin(lab, keep)] = (ov[mask & np.isin(lab, keep)] * 0.5 + np.array([255, 60, 60]) * 0.5)
Image.fromarray(ov.astype(np.uint8)).save(os.path.join(out, "masks_overlay.jpg"), quality=85)
json.dump({"source": src, "background_lum": float(bg), "views": info}, open(os.path.join(out, "views.json"), "w"), indent=1)
print(json.dumps(info))
