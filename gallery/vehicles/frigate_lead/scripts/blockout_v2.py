"""Revised blockout A ("A2", 2026-11-30). Same footprint, proportion, bay, pods and engine cap as blockout.build(); changes:

  1. sponsons -> broad, flat, swept wing-like plates from the hull side to near the full width, so the ship reads wide from above
  2. guns     -> two short, thick barrels per side at the wing tips (were three thin ones on narrow rails: read as insect legs)
  3. field    -> a panel on the top of the nose only (was the whole nose incl. the sides), toned down to #A0 so the bay
                 (near-black with a light rim) is the strongest contrast on the ship
  4. fins     -> flattened outwards (72 deg from vertical, was 42) so they read as tailplanes, not rocket fins
The hull is narrower (0.44 W, was 0.56 W) so the wings carry the width inside the same footprint.
build_v2(L, W) has the same conventions as blockout.build(): nose -Y, width across X, sitting on z = 0.

Widened A ("A3", 2026-12-01): build_v2(L, W, body_W=8.37, hull_lift=h). Hull, bay, pods and fins are sized from body_W
(revised A's width); only the wings use W, so all the extra width goes into the wings. hull_lift raises the hull's top deck
(and with it the bay, panel and fins) by h metres; the wings stay where they are.
"""
import math
import bmesh
from mathutils import Matrix, Vector
import blockout as BO

BO.COLOURS['panel'] = 0xA0


def _slab(name, poly, z0, z1, material, bevel=0.0, segs=3):
    """extrude a plan polygon [(x, y)] from z0 to z1"""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in poly]
    hi = [bm.verts.new((x, y, z1)) for x, y in poly]
    bm.faces.new(hi); bm.faces.new(list(reversed(lo)))
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = BO._obj(name, bm, material, smooth_angle=30)
    if bevel:
        BO._bevel(o, bevel, segs)
    return o


def build_v2(L, W, name='LeadA2', body_W=None, hull_lift=0.0):
    objs = []
    Bw = body_W or W                      # body sizing width (hull, bay, pods, fins)
    Wh = 0.44 * Bw
    zb, zt = 1.6, 3.8 + hull_lift
    pts = BO.plan_outline(L, Wh)
    yc = -0.5 * L + 0.38 * L
    bay_len, bay_w, bay_y = 0.30 * L, 0.44 * 0.56 * Bw, 0.06 * L      # same absolute bay as A

    # --- hull (as A, no side band)
    rings = [(zb, 0.86), (zb + 0.55, 1.0), (zt - 0.5, 1.0), (zt, 0.88)]
    bm = bmesh.new()
    vr = [[bm.verts.new((x * s, yc + (y - yc) * (0.96 + 0.04 * s), z)) for x, y in pts] for z, s in rings]
    n = len(pts)
    for r in range(len(vr) - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((vr[r][i], vr[r][j], vr[r + 1][j], vr[r + 1][i]))
    bm.faces.new(list(reversed(vr[0]))); bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hull = BO._obj(name + '_hull', bm, 'hull', smooth_angle=50)

    # --- launch bay (as A): cut, dark liner, light rim
    depth = 1.1
    BO._bool(hull, BO._box('cut', (bay_w, bay_len, depth + 1.0), (0, bay_y, zt - depth + (depth + 1.0) / 2), 'bay'))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((bay_w * 0.995, bay_len * 0.995, depth)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, bay_y, zt - depth / 2 - 0.001)), verts=bm.verts)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES_ONLY')
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    liner = BO._obj(name + '_bay', bm, 'bay', smooth_angle=1)
    rim = BO._box(name + '_rim', (bay_w + 0.48, bay_len + 0.48, 0.22), (0, bay_y, zt + 0.06), 'rim', bevel=0.05)
    BO._apply(rim)
    BO._bool(rim, BO._box('rimcut', (bay_w, bay_len, 1.0), (0, bay_y, zt), 'bay'))
    objs += [hull, liner, rim]

    # --- nose panel: top of the nose only, inset from the deck edge and the nose tip
    y_back = bay_y - bay_len / 2 - 1.6         # a panel on the nose; ends well short of the bay rim
    top = [(x * 0.88, yc + (y - yc) * 0.995) for x, y in pts]
    fwd = [(x * 0.70, y_back + (y - y_back) * 0.86) for x, y in top if y < y_back]
    hw = BO.width_at([(x * 0.70, y) for x, y in top], y_back)
    right = sorted([p for p in fwd if p[0] >= 0], key=lambda p: -p[1])
    left = sorted([p for p in fwd if p[0] < 0], key=lambda p: p[1])
    poly = [(hw, y_back)] + right + left + [(-hw, y_back)]
    objs.append(_slab(name + '_panel', poly, zt - 0.02, zt + 0.06, 'panel'))

    # --- wing-like sponsons: flat swept plates, hull side -> near full width
    bar_out, bar_r = 0.36, 0.34
    x_tip = W / 2 - bar_out
    th = 0.55; zw = 2.55
    yr0, yr1 = -0.26 * L, 0.22 * L             # root chord (front, back)
    yt0, yt1 = -0.09 * L, 0.19 * L             # tip chord (swept leading edge)
    for sgn in (1, -1):
        root = BO.width_at(pts, (yr0 + yr1) / 2) - 0.3
        poly = [(sgn * root, yr0), (sgn * x_tip, yt0), (sgn * x_tip, yt1), (sgn * root, yr1)]
        if sgn < 0:
            poly = poly[::-1]
        objs.append(_slab(f'{name}_wing{"R" if sgn > 0 else "L"}', poly, zw - th / 2, zw + th / 2, 'hull', bevel=0.16))
        # two stubby barrels at the wing tip, pointing outwards
        for f in (0.30, 0.72):
            y = yt0 + (yt1 - yt0) * f
            bm = bmesh.new()
            ln = bar_out + 0.5
            bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=bar_r, radius2=bar_r, depth=ln)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'))
            bmesh.ops.translate(bm, vec=Vector((sgn * (x_tip + bar_out - ln / 2), y, zw)), verts=bm.verts)
            o = BO._obj(f'{name}_barrel', bm, 'hull'); BO._bevel(o, 0.08, 2)
            objs.append(o)

    # --- hover pods (as A)
    for sx in (1, -1):
        for py in (-0.20 * L, 0.24 * L):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1.0)
            bmesh.ops.scale(bm, vec=Vector((0.12 * Bw, 0.10 * L, 0.75)), verts=bm.verts)
            bmesh.ops.translate(bm, vec=Vector((sx * 0.25 * Bw, py, 1.55)), verts=bm.verts)
            objs.append(BO._obj(f'{name}_pod', bm, 'hull', smooth_angle=80))

    # --- rear fins, flattened outwards
    cant = math.radians(72)
    y_rear = -0.5 * L + 0.92 * L
    root_x = BO.width_at(pts, y_rear - 0.1 * L) * 0.88 - 0.25
    span = min(0.36 * Bw, (Bw / 2 - root_x - 0.1) / math.sin(cant))
    cr, ct, sweep = 0.20 * L, 0.10 * L, 0.10 * L
    for sgn in (1, -1):
        bm = bmesh.new()
        prof = [(0.0, y_rear - cr), (0.0, y_rear), (span, y_rear + sweep * 0.3), (span, y_rear + sweep * 0.3 - ct)]
        t = 0.30
        lo = [bm.verts.new((-t / 2, y, z)) for z, y in prof]
        hi = [bm.verts.new((t / 2, y, z)) for z, y in prof]
        bm.faces.new(hi); bm.faces.new(list(reversed(lo)))
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(sgn * cant, 3, 'Y'))
        bmesh.ops.translate(bm, vec=Vector((sgn * root_x, 0, zt - 0.35)), verts=bm.verts)
        o = BO._obj(f'{name}_fin', bm, 'hull'); BO._bevel(o, 0.10, 2)
        objs.append(o)

    # --- engine cap (as A)
    cap_len = 0.08 * L + 0.4
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.95, radius2=0.95, depth=cap_len)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'))
    bmesh.ops.translate(bm, vec=Vector((0, 0.5 * L - cap_len / 2, 2.6)), verts=bm.verts)
    o = BO._obj(f'{name}_engine', bm, 'hull', smooth_angle=60); BO._bevel(o, 0.3, 4)
    objs.append(o)

    for o in objs:
        BO._apply(o)
    zmin = min(v.co.z for o in objs for v in o.data.vertices)
    for o in objs:
        o.data.transform(Matrix.Translation((0, 0, -zmin)))
    return objs
