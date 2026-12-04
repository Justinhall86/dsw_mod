"""Body volume from the concept's side and front silhouettes (a 'visual hull'), as a mesh in metres.

    <python with numpy, scipy, scikit-image, Pillow> 30_visual_hull.py <silhouette_dir> <out_dir> [height_m=10.5]

Side profile: view 1 (front of the ship to the image's right). Front profile: view 2's left half up to the emblem's centre line,
mirrored (view 2 is turned a little, so its right half shows the shadowed flank). Thin barrels are opened away (the cannons are
added later as vanilla parts). Axes: x = width, y = length (nose to -y), z = up; bottom of the hull at z = 0.
Writes body_hull.obj and hull_masks.png (the two profiles actually used).
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure

src, out = sys.argv[1], sys.argv[2]
H = float(sys.argv[3]) if len(sys.argv) > 3 else 10.5
os.makedirs(out, exist_ok=True)
side = np.asarray(Image.open(os.path.join(src, "view1_mask.png"))) > 0
front_raw = np.asarray(Image.open(os.path.join(src, "view2_mask.png"))) > 0
rgb2 = np.asarray(Image.open(os.path.join(src, "view2_rgb.png")).convert("RGB")).astype(int)
teal = (rgb2[..., 1] > rgb2[..., 0] + 40) & (rgb2[..., 2] > rgb2[..., 0] + 30)       # glowing panel/emblem
cx = int(np.median(np.where(teal)[1]))                                             # centre line of the front view
left = front_raw[:, :cx]
front = np.concatenate([left, left[:, ::-1]], axis=1)                              # symmetric front profile
glass = (rgb2[..., 1] > rgb2[..., 0] + 18) & (rgb2[..., 2] > rgb2[..., 0] + 15)    # the muted teal glass of the hex panel
glass = ndi.binary_opening(glass, iterations=2)
lab_, n_ = ndi.label(glass)
if n_:                                                                             # the panel is the largest teal blob
    glass = lab_ == (np.argmax(ndi.sum(glass, lab_, range(1, n_ + 1))) + 1)
tl = glass[:, :cx]
panel = np.concatenate([tl, tl[:, ::-1]], axis=1)                                  # the glowing panel, same frame
from skimage.morphology import convex_hull_image
panel = convex_hull_image(ndi.binary_opening(panel, iterations=2)) if panel.any() else panel
open_r = max(3, int(front.shape[1] * 0.045))                                       # remove barrels (thin), keep housings
st = ndi.generate_binary_structure(2, 1)
front = ndi.binary_opening(front, structure=st, iterations=open_r)
side = ndi.binary_opening(side, structure=st, iterations=max(3, int(side.shape[1] * 0.012)))
SM = float(os.environ.get("HULL_OUTLINE_SMOOTH", "5"))                             # smooth the outlines (removes housing bumps)
front = ndi.gaussian_filter(front.astype(np.float32), SM) > 0.5
side = ndi.gaussian_filter(side.astype(np.float32), SM) > 0.5

def box(m):
    ys, xs = np.where(m)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
y0, y1, x0, x1 = box(side); side = side[y0:y1, x0:x1]
y0, y1, x0, x1 = box(front); front = front[y0:y1, x0:x1]; panel = panel[y0:y1, x0:x1]
ps, pf = H / side.shape[0], H / front.shape[0]                                     # metres per pixel (each view to the same height)
D, W = side.shape[1] * ps, front.shape[1] * pf
vox = 0.06
nz, ny, nx = int(H / vox) + 1, int(D / vox) + 1, int(W / vox) + 1
z = (np.arange(nz) * vox); y = (np.arange(ny) * vox); x = (np.arange(nx) * vox)
# image rows run top->bottom; z runs bottom->top
side_s = side[np.clip(((H - z) / ps).astype(int), 0, side.shape[0] - 1)][:, np.clip((y / ps).astype(int), 0, side.shape[1] - 1)]
front_s = front[np.clip(((H - z) / pf).astype(int), 0, front.shape[0] - 1)][:, np.clip((x / pf).astype(int), 0, front.shape[1] - 1)]
occ = side_s[:, :, None] & front_s[:, None, :]                                     # [z, y, x]
# chamfer every horizontal section: cut the corners of the width x depth rectangle (faceted octagon, like the concept)
CH = float(os.environ.get("HULL_CHAMFER", "0.42"))
for k in range(nz):
    sl = occ[k]
    if not sl.any():
        continue
    yy, xx = np.where(sl)
    cy_, cx_ = (yy.min() + yy.max()) / 2, (xx.min() + xx.max()) / 2
    hy, hx = max((yy.max() - yy.min()) / 2, 1), max((xx.max() - xx.min()) / 2, 1)
    Y, X = np.mgrid[0:ny, 0:nx]
    occ[k] &= (np.abs(Y - cy_) / hy + np.abs(X - cx_) / hx) <= 2 - CH
occ = np.pad(occ, 2)
field = ndi.gaussian_filter(occ.astype(np.float32), (2.2, 1.3, 1.3))              # more along z: no stacked-slice ridges
verts, faces, _, _ = measure.marching_cubes(field, 0.5, spacing=(vox, vox, vox))
verts -= 2 * vox
# (z, y, x) -> (x, y, z); side image x runs back(left) -> front(right): put the nose at -y
X = verts[:, 2] - W / 2
Y = -(verts[:, 1] - D / 2)
Z = verts[:, 0]
with open(os.path.join(out, "body_hull.obj"), "w") as f:
    for a, b, c in zip(X, Y, Z):
        f.write(f"v {a:.4f} {b:.4f} {c:.4f}\n")
    for t in faces:
        f.write(f"f {t[0] + 1} {t[2] + 1} {t[1] + 1}\n")
Image.fromarray((panel * 255).astype(np.uint8)).save(os.path.join(out, "panel_mask.png"))   # front frame: u = x/W + 0.5, v = 1 - z/H
Image.fromarray(np.concatenate([np.pad(side, ((0, max(0, front.shape[0] - side.shape[0])), (0, 20))) * 255,
                                np.pad(front, ((0, max(0, side.shape[0] - front.shape[0])), (0, 0))) * 255], axis=1).astype(np.uint8)).save(os.path.join(out, "hull_masks.png"))
py, px = np.where(panel)
info = {"panel_box_uv": [float(px.min() / panel.shape[1]), float(py.min() / panel.shape[0]), float((px.max() + 1) / panel.shape[1]), float((py.max() + 1) / panel.shape[0])] if panel.any() else None,
        "chamfer": CH, "height_m": H, "length_m": round(D, 3), "width_m": round(W, 3), "voxel_m": vox, "verts": int(len(verts)), "tris": int(len(faces)),
        "front_centre_px": cx, "barrel_opening_px": open_r}
json.dump(info, open(os.path.join(out, "body_hull.json"), "w"), indent=1)
print(info)
