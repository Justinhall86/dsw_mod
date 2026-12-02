#!/usr/bin/env python3
"""Check an image edit: what changed between the original and each edited pass, and where.

    python check_edit.py <original> <edit1> [<edit2> ...] -o <out_dir> [--labels "pass 1" "pass 2"] [--top 9] [--thresh 12]

Writes into <out_dir>:
  before_after.jpg   original and every pass stacked, labelled, <= 2000 px wide (for the user / phone)
  diff_<i>.jpg       per pass: the edit with changed areas tinted red (vs the ORIGINAL, so drift from chained passes adds up)
  changes_<i>.jpg    per pass: before / after crops of the biggest changed regions, enlarged (check each one is a wanted change)
  report.json        sizes, aspect ratios, % of the image changed, and each region's box (in original pixels) and strength

Why: image-model edits are never pixel-exact. Wanted changes, missed instances and unwanted redraws all show up as
changed regions; the crops let you judge which is which in one look instead of eyeballing two full images.
Needs Pillow and numpy.
"""
import argparse
import json
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CELL = 24          # px (at the edit's size) per grid cell for region finding
THRESH = 12.0      # default mean abs diff (0-255) for a changed cell; --thresh overrides (lower = finds faint edits, more noise)


def font(n):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        try:
            return ImageFont.truetype(p, n)
        except OSError:
            pass
    return ImageFont.load_default()


def load_pair(orig, edit):
    """Original resized to the edit's size (edits usually come back smaller/larger but with the same aspect)."""
    e = Image.open(edit).convert("RGB")
    o = Image.open(orig).convert("RGB").resize(e.size, Image.LANCZOS)
    return o, e


def diff_map(o, e):
    # blur first so 1-px redraw jitter and compression noise do not count as change
    a = np.asarray(o.filter(ImageFilter.GaussianBlur(2)), dtype=np.float32)
    b = np.asarray(e.filter(ImageFilter.GaussianBlur(2)), dtype=np.float32)
    return np.abs(a - b).mean(axis=2)


def regions(d):
    """Connected groups of changed grid cells -> [(x0, y0, x1, y1, strength)] at the edit's pixel size."""
    h, w = d.shape
    gh, gw = (h + CELL - 1) // CELL, (w + CELL - 1) // CELL
    g = np.zeros((gh, gw), dtype=np.float32)
    for j in range(gh):
        for i in range(gw):
            g[j, i] = d[j * CELL:(j + 1) * CELL, i * CELL:(i + 1) * CELL].mean()
    hot = g > THRESH
    seen = np.zeros_like(hot)
    out = []
    for j in range(gh):
        for i in range(gw):
            if hot[j, i] and not seen[j, i]:
                stack, cells = [(j, i)], []
                seen[j, i] = True
                while stack:
                    y, x = stack.pop(); cells.append((y, x))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            yy, xx = y + dy, x + dx
                            if 0 <= yy < gh and 0 <= xx < gw and hot[yy, xx] and not seen[yy, xx]:
                                seen[yy, xx] = True; stack.append((yy, xx))
                ys = [c[0] for c in cells]; xs = [c[1] for c in cells]
                strength = float(sum(g[c] for c in cells))
                out.append((min(xs) * CELL, min(ys) * CELL, min(w, (max(xs) + 1) * CELL), min(h, (max(ys) + 1) * CELL), strength))
    return sorted(out, key=lambda r: -r[4])


def tinted(e, d):
    m = np.clip((d - THRESH * 0.6) / 30.0, 0, 1)[..., None]
    arr = np.asarray(e, dtype=np.float32)
    red = np.array([255, 40, 40], dtype=np.float32)
    return Image.fromarray((arr * (1 - 0.8 * m) + red * 0.8 * m).astype(np.uint8))


def crops_sheet(o, e, regs, top, label):
    tiles = []
    for k, (x0, y0, x1, y1, s) in enumerate(regs[:top]):
        pad = CELL
        box = (max(0, x0 - pad), max(0, y0 - pad), min(o.width, x1 + pad), min(o.height, y1 + pad))
        a, b = o.crop(box), e.crop(box)
        scale = 260 / max(a.width, a.height)
        size = (max(1, int(a.width * scale)), max(1, int(a.height * scale)))
        a, b = a.resize(size, Image.LANCZOS), b.resize(size, Image.LANCZOS)
        t = Image.new("RGB", (size[0] * 2 + 6, size[1] + 26), "white")
        t.paste(a, (0, 26)); t.paste(b, (size[0] + 6, 26))
        ImageDraw.Draw(t).text((2, 4), f"#{k + 1} before | after", font=font(14), fill="black")
        tiles.append(t)
    if not tiles:
        img = Image.new("RGB", (700, 60), "white")
        ImageDraw.Draw(img).text((10, 18), f"{label}: no region changed above the threshold", font=font(18), fill="black")
        return img
    cols = 3
    cw = max(t.width for t in tiles); ch = max(t.height for t in tiles)
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cw + 10), rows * (ch + 10) + 40), "white")
    ImageDraw.Draw(sheet).text((8, 8), f"{label}: biggest changed regions vs the original", font=font(20), fill="black")
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * (cw + 10), 40 + (k // cols) * (ch + 10)))
    return sheet


def stack(images, labels, width=2000):
    rows = []
    for im, lab in zip(images, labels):
        r = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
        band = Image.new("RGB", (width, r.height + 44), "white")
        band.paste(r, (0, 44)); ImageDraw.Draw(band).text((12, 8), lab, font=font(26), fill="black")
        rows.append(band)
    out = Image.new("RGB", (width, sum(r.height for r in rows)), "white")
    y = 0
    for r in rows:
        out.paste(r, (0, y)); y += r.height
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("original"); ap.add_argument("edits", nargs="+")
    ap.add_argument("-o", "--out", required=True); ap.add_argument("--labels", nargs="*")
    ap.add_argument("--top", type=int, default=9)
    ap.add_argument("--thresh", type=float, default=THRESH, help=f"changed-cell threshold, default {THRESH}")
    a = ap.parse_args()
    globals()['THRESH'] = a.thresh
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    labels = a.labels or [f"pass {i + 1}" for i in range(len(a.edits))]
    orig = Image.open(a.original).convert("RGB")
    report = {"original": {"file": str(a.original), "size": orig.size, "aspect": round(orig.width / orig.height, 3)}, "passes": []}
    for i, (ed, lab) in enumerate(zip(a.edits, labels), 1):
        o, e = load_pair(a.original, ed)
        d = diff_map(o, e)
        regs = regions(d)
        tinted(e, d).save(out / f"diff_{i}.jpg", quality=90)
        crops_sheet(o, e, regs, a.top, lab).save(out / f"changes_{i}.jpg", quality=90)
        sx = orig.width / e.width
        report["passes"].append({
            "label": lab, "file": str(ed), "size": e.size, "aspect": round(e.width / e.height, 3),
            "changed_pct": round(100.0 * float((d > THRESH).mean()), 2),
            "regions": [{"box_in_original_px": [round(v * sx) for v in r[:4]], "strength": round(r[4], 1)} for r in regs[:a.top]]})
        print(f"{lab}: {e.size[0]}x{e.size[1]} (aspect {e.width / e.height:.3f} vs {orig.width / orig.height:.3f}), "
              f"{report['passes'][-1]['changed_pct']}% changed, {len(regs)} regions -> diff_{i}.jpg, changes_{i}.jpg")
    stack([orig] + [Image.open(p).convert("RGB") for p in a.edits], ["original"] + labels).save(out / "before_after.jpg", quality=88)
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print("wrote", out / "before_after.jpg", "and report.json")


if __name__ == "__main__":
    main()
