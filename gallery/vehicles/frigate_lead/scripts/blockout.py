"""Parametric blockout of the lead Thorvald frigate (owner's capital-ship concept). Runs inside bpy.

build(L, W) makes the ship in the current scene with its nose to -Y, width across X, sitting on z = 0,
and returns the list of objects. L and W are the TOTAL top-down footprint (barrel tips to barrel tips,
nose tip to engine cap), in metres at in-game size.

Parts (only what the brief lists, plus the round engine cap both concept images show):
  hull        rounded forward hull: superellipse plan, blunt round nose, boxy rear, chamfered top edge
  field       light-grey colour field: flat plate on the forward top deck + a band on the forward hull sides
  bay         rectangular launch bay cut into the top deck mid-ship: near-black liner, light rim
  sponsons    one per side, with three short stubby barrels pointing outwards
  pods        four round hover pods underneath
  fins        two rear fins, canted outwards
  engine      round engine cap at the stern
Colours: mid-grey hull, light-grey field, near-black bay, light rim. Nothing else.
"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# sRGB hex -> linear for Blender
def _lin(h):
    c = h / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

COLOURS = {'hull': 0x70, 'field': 0xC8, 'bay': 0x14, 'rim': 0xD2}


def mat(name):
    m = bpy.data.materials.get('BO_' + name)
    if m:
        return m
    m = bpy.data.materials.new('BO_' + name)
    b = m.node_tree.nodes['Principled BSDF']
    v = _lin(COLOURS[name])
    b.inputs['Base Color'].default_value = (v, v, v, 1)
    b.inputs['Roughness'].default_value = 0.65
    b.inputs['Specular IOR Level'].default_value = 0.2
    return m


def _obj(name, bm, material, smooth_angle=35):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat(material))
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(smooth_angle))
    except Exception:
        pass
    return o


def _bevel(o, width, segs=3, limit=40):
    mod = o.modifiers.new('bevel', 'BEVEL')
    mod.width = width; mod.segments = segs; mod.limit_method = 'ANGLE'; mod.angle_limit = math.radians(limit)
    mod.harden_normals = False
    return o


def _box(name, size, centre, material, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(centre), verts=bm.verts)
    o = _obj(name, bm, material)
    if bevel:
        _bevel(o, bevel)
    return o


def _apply(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)


def _bool(target, cutter, op='DIFFERENCE'):
    m = target.modifiers.new('bool', 'BOOLEAN'); m.operation = op; m.object = cutter; m.solver = 'EXACT'
    _apply(target)
    bpy.data.objects.remove(cutter, do_unlink=True)


def plan_outline(L, Wh, n=96):
    """Hull plan: superellipse, blunt round nose (exp 2.3) to -Y, boxy rear (exp 5). Returns [(x, y)]."""
    y_nose = -0.5 * L
    bn, br = 0.38 * L, 0.54 * L          # nose half-length, rear half-length
    yc = y_nose + bn
    a = Wh / 2
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        e = 2.3 if s < 0 else 5.0
        x = a * math.copysign(abs(c) ** (2 / e), c)
        b = bn if s < 0 else br
        y = yc + b * math.copysign(abs(s) ** (2 / e), s)
        pts.append((x, y))
    return pts


def width_at(pts, y):
    """half-width of the plan outline at y (max |x| of the polygon crossing)."""
    best = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 - y) * (y2 - y) <= 0 and y1 != y2:
            best = max(best, abs(x1 + (x2 - x1) * (y - y1) / (y2 - y1)))
    return best


def build(L, W, name='Lead'):
    objs = []
    Wh = 0.56 * W                       # hull width
    zb, zt = 1.6, 3.8                   # hull bottom / top deck
    pts = plan_outline(L, Wh)
    yc = -0.5 * L + 0.38 * L
    y_field = -0.17 * L                 # colour field runs from the nose back to here
    bay_len, bay_w, bay_y = 0.30 * L, 0.44 * Wh, 0.06 * L

    # --- hull: rings (bottom inset, side, side, top inset) -> chamfered slab
    rings = [(zb, 0.86), (zb + 0.55, 1.0), (zt - 0.5, 1.0), (zt, 0.88)]
    bm = bmesh.new()
    vrings = []
    for z, s in rings:
        vrings.append([bm.verts.new(((x) * s, yc + (y - yc) * (0.96 + 0.04 * s), z)) for x, y in pts])
    n = len(pts)
    side_faces = []
    for r in range(len(vrings) - 1):
        for i in range(n):
            j = (i + 1) % n
            side_faces.append(bm.faces.new((vrings[r][i], vrings[r][j], vrings[r + 1][j], vrings[r + 1][i])))
    bm.faces.new(list(reversed(vrings[0])))
    bm.faces.new(vrings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hull = _obj(name + '_hull', bm, 'hull', smooth_angle=50)
    hull.data.materials.append(mat('field'))
    for p in hull.data.polygons:        # side band of the colour field on the forward hull
        if p.center.y < y_field and abs(p.normal.z) < 0.9:
            p.material_index = 1

    # --- launch bay: cut, dark liner, light rim
    depth = 1.1
    cut = _box('cut', (bay_w, bay_len, depth + 1.0), (0, bay_y, zt - depth + (depth + 1.0) / 2), 'bay')
    _bool(hull, cut)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((bay_w * 0.995, bay_len * 0.995, depth)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, bay_y, zt - depth / 2 - 0.001)), verts=bm.verts)
    top = [f for f in bm.faces if f.normal.z > 0.9]
    bmesh.ops.delete(bm, geom=top, context='FACES_ONLY')
    bmesh.ops.reverse_faces(bm, faces=bm.faces)          # normals point into the bay
    liner = _obj(name + '_bay', bm, 'bay', smooth_angle=1)
    rim_m = 0.24
    rim = _box(name + '_rim', (bay_w + 2 * rim_m, bay_len + 2 * rim_m, 0.22), (0, bay_y, zt + 0.06), 'rim', bevel=0.05)
    _apply(rim)
    _bool(rim, _box('rimcut', (bay_w, bay_len, 1.0), (0, bay_y, zt), 'bay'))
    objs += [hull, liner, rim]

    # --- colour field plate on the forward top deck (top-ring outline clipped at y_field, inset)
    top_pts = [(x * 0.88 * 0.93, yc + (y - yc) * 0.995) for x, y in pts]
    fwd = [p for p in top_pts if p[1] < y_field]
    hw = width_at(top_pts, y_field)
    # order: right edge -> around the nose -> left edge
    right = sorted([p for p in fwd if p[0] >= 0], key=lambda p: -p[1])
    left = sorted([p for p in fwd if p[0] < 0], key=lambda p: p[1])
    poly = [(hw * 0.93, y_field)] + right + left + [(-hw * 0.93, y_field)]
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, zt - 0.02)) for x, y in poly]
    hi = [bm.verts.new((x, y, zt + 0.06)) for x, y in poly]
    bm.faces.new(hi); bm.faces.new(list(reversed(lo)))
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    objs.append(_obj(name + '_field', bm, 'field', smooth_angle=30))

    # --- sponsons + barrels
    sp_len, sp_w, sp_h = 0.40 * L, 0.11 * W, 1.15
    sp_y, sp_z = 0.03 * L, 2.55
    half = width_at(pts, sp_y)
    bar_len = W / 2 - (half - 0.15 + sp_w)
    bar_r = 0.2 + 0.012 * W
    for sgn in (1, -1):
        cx = sgn * (half - 0.15 + sp_w / 2)
        objs.append(_box(f'{name}_sponson{"R" if sgn > 0 else "L"}', (sp_w + 0.3, sp_len, sp_h), (cx - sgn * 0.15, sp_y, sp_z), 'hull', bevel=0.22))
        for k in (-1, 0, 1):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=bar_r, radius2=bar_r, depth=bar_len + 0.2)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'))
            bmesh.ops.translate(bm, vec=Vector((sgn * (half - 0.15 + sp_w + bar_len / 2 - 0.1), sp_y + k * sp_len * 0.27, sp_z)), verts=bm.verts)
            o = _obj(f'{name}_barrel', bm, 'hull'); _bevel(o, 0.05, 2)
            objs.append(o)

    # --- hover pods
    for sx in (1, -1):
        for py in (-0.20 * L, 0.24 * L):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1.0)
            bmesh.ops.scale(bm, vec=Vector((0.12 * W, 0.10 * L, 0.75)), verts=bm.verts)
            bmesh.ops.translate(bm, vec=Vector((sx * 0.25 * W, py, 1.55)), verts=bm.verts)
            objs.append(_obj(f'{name}_pod', bm, 'hull', smooth_angle=80))

    # --- rear fins (canted outwards)
    cant = math.radians(42)
    y_rear = -0.5 * L + 0.92 * L
    root_x = width_at(pts, y_rear - 0.1 * L) * 0.88 - 0.25
    span = min(0.36 * W, (W / 2 - root_x - 0.1) / math.sin(cant))
    cr, ct, sweep = 0.22 * L, 0.10 * L, 0.10 * L
    for sgn in (1, -1):
        bm = bmesh.new()
        prof = [(0.0, y_rear - cr), (0.0, y_rear), (span, y_rear + sweep * 0.3), (span, y_rear + sweep * 0.3 - ct)]
        th = 0.28
        lo = [bm.verts.new((-th / 2, y, z)) for z, y in prof]
        hi = [bm.verts.new((th / 2, y, z)) for z, y in prof]
        bm.faces.new(hi); bm.faces.new(list(reversed(lo)))
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(sgn * cant, 3, 'Y'))
        bmesh.ops.translate(bm, vec=Vector((sgn * root_x, 0, zt - 0.35)), verts=bm.verts)
        o = _obj(f'{name}_fin', bm, 'hull'); _bevel(o, 0.08, 2)
        objs.append(o)

    # --- engine cap at the stern
    cap_len = 0.08 * L + 0.4
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.95, radius2=0.95, depth=cap_len)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'))
    bmesh.ops.translate(bm, vec=Vector((0, 0.5 * L - cap_len / 2, 2.6)), verts=bm.verts)
    o = _obj(f'{name}_engine', bm, 'hull', smooth_angle=60); _bevel(o, 0.3, 4)
    objs.append(o)

    for o in objs:
        _apply(o)
    # sit on z = 0
    zmin = min((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
    for o in objs:
        o.data.transform(Matrix.Translation((0, 0, -zmin)))
    return objs


def footprint(objs):
    xs = [v.co.x for o in objs for v in o.data.vertices]
    ys = [v.co.y for o in objs for v in o.data.vertices]
    zs = [v.co.z for o in objs for v in o.data.vertices]
    return (max(ys) - min(ys), max(xs) - min(xs), max(zs) - min(zs))
