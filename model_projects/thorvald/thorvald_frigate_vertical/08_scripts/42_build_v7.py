"""v7 surface pass: same silhouette as v6, but a few large smooth armour plates with soft bevels, a modelled glass panel,
figure-8 cannon housings with clean twin barrels, round blue lights, House Thorvald colours. Live materials (bake: 50_bake.py).

    <bpy python> 42_build_v7.py -- <out.blend> [spec.json]

Why (see 02_progress_photos/16_v7_diag/diag_layers.jpg): v6's crumpled look came from (1) the baked normal map (Kraken
plating box-projected + plate-rim triangles: 34 % of texels bent > 10 deg), (2) a random value on every triangle and
light rim lines in the albedo, (3) flat shading of a decimated mesh. So here:
  hull   = v6 hull steps up to the planar dissolve, then facets are grouped into plates (region growing by normal),
           plate interiors are pulled flat, seams between plates are the only sharp edges and get a soft 2-segment bevel,
           everything else is smooth-shaded; one value per plate, no Kraken overlay, no pointiness edges, no rims.
  panel  = the hull is flattened under the concept's hexagon; a flat glass plate sits in a raised, bevelled frame;
           the emblem (three-part triangle) is real geometry on the glass, so it stays crisp at any texture size.
  cannon = per side one figure-8 plate (two circles with filleted waist, copper rim, recessed centre), a breech drum
           in each circle and a clean barrel (collar, tube, muzzle sleeve, dark bore) pointing forward (-Y).
  lights = round blue lenses in a gunmetal rim, flush on the lower front.
  removed= Monument rings/caps/chin cone, Overlord barrels/light plates/backplates, Cronos chin rib (the spindly parts).
Colours: House Thorvald faction colour 0xB26E3C (data.cdb faction Thorvald 'color'), gunmetal #2B2721 / #23201C
(house_thorvald/art_direction.md). Blue lights stay blue (owner, 2026-12-02).
Axes: x = width, y = length (nose to -Y), z = up, bottom at z = 0, metres.
"""
import json, math, os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0])
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def cross2(a, b):
    a = np.asarray(a); b = np.asarray(b)
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def srgb2lin(h):
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


COPPER = srgb2lin(0xB26E3C)            # House Thorvald faction colour (data.cdb)
GUN = srgb2lin(0x2B2721)               # gunmetal, light end (art_direction.md)
GUN_D = srgb2lin(0x23201C)             # gunmetal, dark end
# v7.1 (owner 2026-12-02): oxblood and the art direction's "by eye" colours are intended parts of the palette.
EMBER = srgb2lin(0xE87024)             # ember orange "hot" (blade fire, pinstripe): the value the Thorvald infantry recolour uses
OXBLOOD = srgb2lin(0x652929)           # oxblood accents: the value the Thorvald ship/frigate builders use (linear 0.130, 0.022, 0.022)
BRONZE = srgb2lin(0xBF8A50)            # copper-bronze (gear emblem, trim): picked by eye, a yellower, lighter metal than the house copper
CU_BRIGHT = srgb2lin(0xD8894A)         # bright copper trim (variant B): the house copper lifted
STEEL = [0.42, 0.43, 0.45]             # brushed steel (v7.5): the ship's light values, picked by eye (#ACAEB2 in sRGB)
GRIME = [0.020, 0.016, 0.011]          # grime low down (v7.5)
GREY = srgb2lin(0x8E9196)              # grey accent lines on the face
SPEC = {
    "hull_obj": os.path.join(PROJ, "03_blender", "hull", "body_hull.obj"),
    "hull_tris": 360, "planar_deg": 6, "crest_back": 0.7, "crest_up": 0.2, "crest_from_z": 7.3,
    # plates
    "plate_deg": 14, "plate_min_area": 0.5, "plate_flatten": 1.0, "bevel_w": 0.07, "bevel_seg": 2,
    "plate_variation": 0.07, "top_light": 2.0,
    # copper colour mass: whole plates, picked by facing and height (side flanks around the cannons, crest band)
    "copper_under_cannons": 0.25,      # plates under >= this share of the figure-8 area (rays from the side) are copper
    "copper_crest": {"min_nz": 0.6, "z_frac": 0.86, "min_area": 0.5},   # big upward plates on the crest are copper
    # panel (hexagon from the concept's front view)
    "panel_frame_w": 0.2, "panel_frame_h": 0.12, "panel_recess": 0.04, "panel_simplify": 0.035,
    "glass_centre": 0.6, "glass_edge": 0.5, "glass_glow": [0.85, 0.08], "frame_copper": False,   # glass: ember glow at the centre, oxblood at the frame
    "palette": "v7.1",                 # "v7.0": everything copper (glass, emblem, rims), dark gunmetal recess
    "emblem": "hammer",                # hammer sigil (thorvald_sigil.webp, canon from v7.2); "gear_star" = v7.1, "triangles" = v7.0
    "sigil_style": "simple", "sigil_h": 1.65,    # 46_sigil.py styles: full | simple | plain
    "face": "flat",                    # flat: a flat plate in house colour, emblem painted on, no glow (v7.2); glass: v7.0/v7.1 glowing glass
    "emblem_colour": "gunmetal",       # flat face: gunmetal | oxblood | bronze
    "accent_lines": True,              # flat face: a few grey lines (an inset outline and two bars)
    "crest_style": "dark",             # copper: crest top copper (v7.2 A); dark: crest top oxblood, crest side band bright copper (B, chosen 2026-12-03)
    "trim": "bright_copper",           # bronze | bright_copper: figure-8 rims (and the frame top when frame_copper)
    # v7.3 (owner 2026-12-03): no face panel; stacked horizontal armour bands down the body, each flaring out to a lip over the next
    "front": "panels",                 # panels (v7.6: smooth faceted body, painted seams, steel tiles) | bands (v7.3-v7.5) | panel (v7.0-v7.2 framed panel)
    "panel_seams_z": [6.0, 4.0], "seam_w": 0.035,
    "lower": "drum",                   # v7.7 lower-body variants: drum (v7.6: narrow chin + drum) | short (A) | block (B) | pods (C); A-C cut the hull at hover_z
    "short_r": 1.7, "block_h": 1.8, "pod_size": [1.25, 1.45, 2.0], "pod_raise": 0.55,
    "panel_plate_deg": 22, "panel_plate_min_area": 1.0, "panel_plate_flatten": 0.5,   # panels mode: fewer, larger plates (the decimated body is many thin horizontal facets)          # painted horizontal seams (fine, recessed look) dividing the body into a few panels
    "steel_tiles": [["front", -0.5, 3.6, 0.38, 0.28], ["front", 0.0, 3.6, 0.38, 0.28], ["front", 0.5, 3.6, 0.38, 0.28],
                    ["side", 0.15, 2.75, 0.55, 0.36]],    # [where, x (front) or y (side), z, w, h]: brushed-steel inset tiles; "side" = both flanks
    "band_z": [7.35, 6.05, 4.75, 3.45], "band_flare": 0.32, "band_lip": 0.12,   # seam heights (top down), outward step at each seam, lip height
    "crest_trim": 0.86,                # x scale of the crest (blended in above crest_from_z) so it is not much wider than the banded body
    "emblem_place": "inlay",           # inlay (v7.4, chosen: one flattened crest facet, copper sigil flush in it) | top (v7.3 a: deck panel) | badge | flank | none
    "inlay_h": 1.72, "inlay_facet": [2.3, 2.6], "inlay_raise": 0.006,   # sigil height (as option a), sigil footprint for the plane fit, sigil top above the facet
    "inlay_level_pct": 20, "inlay_cut_r": 1.5, "inlay_fall": 1.0,   # facet = a cut: plane at this percentile of the crest under the sigil, cut within this radius (20: flatter facet, crest 0.15 m lower)
    "band_flatten": 0.8,               # v7.4: straighten each band's vertical profile (0 = as cut, 1 = ruled between its top and bottom edges)
    "deck_h": 2.1, "badge": 0.95, "flank_sigil_h": 0.85,
    "oxblood_rough": 0.78, "oxblood_metal": 0.12,                 # oxblood stays a matte paint: no pink highlights
    "light_colour": "ember",           # ember (#E87024, v7.3) | blue
    # v7.5 (owner 2026-12-03): components and material variety; every switch off = v7.4 (specs/v7_4.json)
    "hover": True, "hover_z": 1.25, "hover_r": 1.05,             # suspensor: the pointed chin is cut here and replaced by a stacked drum with an ember ring
    "steel": True,                     # brushed steel on the gun breeches, collars, light rims and the drum collars (the light values)
    "muzzle_depth": 0.025,             # solid cannons: a shallow dark muzzle face (v7.4: 0.18 m open bore)
    "crest_grilles": 2, "grille_len": 0.85, "grille_h": 0.26,     # dark vent grilles per side on the crest's side band (none on the top or the front)
    "rear_grille": [1.1, 0.5, 5.35], "rear_lights": [[0.38, 4.05]], "rear_light_r": 0.16,   # stern: one grille (w, h, z), two small ember lights
    "paint": True, "wear": 1.0, "grime": 0.4, "paint_hull_lift": 1.45, "plate_variation_v75": 0.12,                  # hand-painted layer on every material (baked into the albedo)
    "seg_drum": 20, "seg_barrel": 16, "seg_light": 14, "outline_k": 16, "outline_kf": 4,   # fewer segments pay for the new parts (v7.4: 28/20/20/22/6)
    "gear_teeth": 10, "gear_r": 0.7,
    "emblem_h": 1.15, "emblem_raise": 0.015, "emblem_drop": 0.0,
    # cannons
    "c8_R": 1.05, "c8_spacing": 1.8, "c8_z": 5.45, "c8_y": 0.15, "c8_t": 0.18, "c8_rim": 0.13, "c8_recess": 0.05,
    "fillet_r": 0.35, "drum_r": 0.5, "drum_h": 0.5, "barrel_r": 0.36, "barrel_len": 1.25, "sleeve_len": 0.34,   # short stubby barrels (v7.0: 0.32 / 0.27 / 2.6 / 0.42)
    # lights
    "lights": [[0.32, 2.55]], "light_r": 0.24,
}
if len(argv) > 1:
    SPEC.update(json.load(open(argv[1])))


def lin4(c):
    return (c[0], c[1], c[2], 1.0)


def smooth_by_angle(me, deg, extra_sharp=()):
    """all faces smooth; edges sharper than deg (and any in extra_sharp) marked sharp"""
    bm = bmesh.new(); bm.from_mesh(me)
    sharp = set(extra_sharp)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(deg):
            sharp.add(e.index)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    a = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    for i in range(len(me.edges)):
        a.data[i].value = i in sharp


def new_obj(name, bm, mat_list):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for m in mat_list:
        me.materials.append(m)
    return o


def material(name, base, metal=0.5, rough=0.45, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin4(base); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = lin4(emit); b.inputs["Emission Strength"].default_value = strength
    return m


def mirror_obj(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; bpy.context.scene.collection.objects.link(n)
    n.data.transform(Matrix.Scale(-1, 4, (1, 0, 0))); n.data.flip_normals()
    return n


# ------------------------------------------------------------------ hull (v6 steps up to the planar dissolve)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=SPEC["hull_obj"], forward_axis="Y", up_axis="Z")
hull = bpy.context.selected_objects[0]; hull.name = "Hull"
bpy.context.view_layer.objects.active = hull
sm = hull.modifiers.new("smooth", "LAPLACIANSMOOTH"); sm.lambda_factor = 0.6; sm.iterations = 6
bpy.ops.object.modifier_apply(modifier=sm.name)
z0, top = SPEC["crest_from_z"], max(v.co.z for v in hull.data.vertices)
for v in hull.data.vertices:                              # crest overhang (as v6)
    t = max(0.0, (v.co.z - z0) / max(top - z0, 1e-3)); w = min(1.0, max(0.0, (v.co.y + 0.6) / 2.2))
    v.co.y += SPEC["crest_back"] * (t ** 1.5) * w; v.co.z += SPEC["crest_up"] * (t ** 1.5) * w
if SPEC.get("crest_trim", 1.0) != 1.0:                    # v7.3: trim the crest's width a little (blended in over 1 m above crest_from_z)
    for v in hull.data.vertices:
        k = min(1.0, max(0.0, (v.co.z - (z0 - 0.2)) / 1.0)); k = k * k * (3 - 2 * k)
        v.co.x *= 1.0 + (SPEC["crest_trim"] - 1.0) * k
INLAY = None
if SPEC["emblem_place"] == "inlay":                         # v7.4: flatten one central facet of the crest top (full-resolution hull, before decimation)
    vs_ = hull.data.vertices; ztop_ = max(v.co.z for v in vs_)
    topv = [v for v in vs_ if v.co.z > ztop_ - 0.6]; cy_ = sum(v.co.y for v in topv) / len(topv)
    near = [v for v in vs_ if v.co.x ** 2 + (v.co.y - cy_) ** 2 < 1.2 ** 2 and v.co.z > ztop_ - 1.5 and v.normal.z > 0.3]
    pts_ = np.array([v.co[:] for v in near]); c_ = pts_.mean(0); _, _, vt_ = np.linalg.svd(pts_ - c_); n_ = vt_[2]
    if n_[2] < 0:
        n_ = -n_
    FN, FC = Vector(n_), Vector(c_); FU = (Vector((0, 1, 0)) - FN * FN.y).normalized(); FR = FU.cross(FN)
    fw_, fh_ = SPEC["inlay_facet"]; nflat = 0
    foot = [v for v in vs_ if abs((v.co - FC).dot(FR)) <= fw_ / 2 and abs((v.co - FC).dot(FU)) <= fh_ / 2
            and (v.co - FC).dot(FN) > -0.8 and v.normal.z > 0.0]
    # a CUT, not a fill: the plane sits low enough that most of the sigil's footprint lies above it, and only what is above it is pushed
    # down, so the facet's outline is where the plane meets the dome (raising the low points instead built a box-like plateau)
    FC = FC + FN * float(np.percentile([(v.co - FC).dot(FN) for v in foot], SPEC["inlay_level_pct"]))
    rf_ = SPEC.get("inlay_fall", 1.0)                       # the cut fades out over this distance past inlay_cut_r (a hard edge left a step/crease)
    for v in vs_:
        q = v.co - FC; d = q.dot(FN)
        if d <= 0 or v.normal.z <= 0.0:
            continue
        rr = math.hypot(q.dot(FR), q.dot(FU))
        k = 1.0 if rr < SPEC["inlay_cut_r"] else max(0.0, 1.0 - (rr - SPEC["inlay_cut_r"]) / rf_)
        if k > 0:
            k = k * k * (3 - 2 * k); v.co -= FN * d * k; nflat += 1
    for v in (vs_ if SPEC.get("inlay_fill", False) else []):   # optional fill of the low spots under the sigil (off: it made a steep ledge)
        q = v.co - FC; d = q.dot(FN)
        if d >= 0 or d < -0.25 or v.normal.z <= 0.0:
            continue
        ex = max(abs(q.dot(FR)) - fw_ / 2, abs(q.dot(FU)) - fh_ / 2, 0.0)
        k = max(0.0, 1.0 - ex / 0.6)
        if k > 0:
            k = k * k * (3 - 2 * k); v.co -= FN * d * k; nflat += 1
    INLAY = (FC, FN)
    print("inlay facet: verts flattened", nflat, "normal", [round(x, 2) for x in FN], flush=True)
bvh0 = BVHTree.FromObject(hull, bpy.context.evaluated_depsgraph_get())

# ------------------------------------------------------------------ panel shape and plane (before the planar dissolve)
hj = json.load(open(os.path.join(os.path.dirname(SPEC["hull_obj"]), "body_hull.json")))
HW, HH = hj["width_m"], hj["height_m"]
from PIL import Image as PImage
from scipy.spatial import ConvexHull
pm = np.array(PImage.open(os.path.join(os.path.dirname(SPEC["hull_obj"]), "panel_mask.png")).convert("L")) > 127
ys_, xs_ = np.nonzero(pm); Hpx, Wpx = pm.shape
pts = np.stack([(xs_ / Wpx - 0.5) * HW, (1 - ys_ / Hpx) * HH], 1)          # (x, z) in metres
ch = pts[ConvexHull(pts).vertices]


def dp(poly, eps):
    """Douglas-Peucker on a closed polygon"""
    def rec(p):
        if len(p) < 3:
            return list(p)
        a, b = p[0], p[-1]; ab = b - a; L = np.linalg.norm(ab) + 1e-9
        d = np.abs(cross2(ab, p - a)) / L; i = int(np.argmax(d))
        return rec(p[:i + 1])[:-1] + rec(p[i:]) if d[i] > eps else [a, b]
    i0 = int(np.argmax(poly[:, 1])); p = np.roll(poly, -i0, 0); p = np.vstack([p, p[:1]])
    j = int(np.argmax(np.linalg.norm(p - p[0], axis=1)))          # split the closed loop at the far point
    return np.array(rec(p[:j + 1])[:-1] + rec(p[j:])[:-1])


hexa = dp(ch, SPEC["panel_simplify"] * HW)
print("panel polygon:", len(hexa), "corners", flush=True)
cx_, cz_ = pts.mean(0)
hits = []
for gx in np.linspace(-1, 1, 7):
    for gz in np.linspace(-1, 1, 7):
        x = cx_ + gx * (hexa[:, 0].max() - hexa[:, 0].min()) * 0.4; z = cz_ + gz * (hexa[:, 1].max() - hexa[:, 1].min()) * 0.4
        h = bvh0.ray_cast(Vector((x, -20, z)), Vector((0, 1, 0)))
        if h[0]:
            hits.append(np.array(h[0]))
hits = np.array(hits); pc = hits.mean(0); _, _, vt = np.linalg.svd(hits - pc); pn = vt[2]
if pn[1] > 0:
    pn = -pn                                                # outward = towards the nose
PN, PC = Vector(pn), Vector(pc)
EU = (Vector((1, 0, 0)) - PN * PN.x).normalized(); EV = PN.cross(EU)
if EV.z < 0:
    EV = -EV


def on_plane(x, z):
    """the front ray through (x, z) meets the panel plane here"""
    y = PC.y - (PN.x * (x - PC.x) + PN.z * (z - PC.z)) / PN.y
    return Vector((x, y, z))


P2 = np.array([[(on_plane(x, z) - PC).dot(EU), (on_plane(x, z) - PC).dot(EV)] for x, z in hexa])
if cross2(P2[1] - P2[0], P2[2] - P2[1]) < 0:
    P2 = P2[::-1]


def offset_poly(P, d):
    """convex polygon, CCW: move every edge outwards by d (miter corners)"""
    n = len(P); lines = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; t = (b - a) / np.linalg.norm(b - a); nrm = np.array([t[1], -t[0]])
        lines.append((a + nrm * d, t))
    out = []
    for i in range(n):
        (p1, t1), (p2, t2) = lines[i - 1], lines[i]
        A = np.array([t1, -t2]).T; s = np.linalg.solve(A, p2 - p1); out.append(p1 + t1 * s[0])
    return np.array(out)


def inside(P, q):
    n = len(P)
    return all(cross2(P[(i + 1) % n] - P[i], q - P[i]) >= 0 for i in range(n))


glass2 = offset_poly(P2, -SPEC["panel_frame_w"] / 2); outer2 = offset_poly(P2, SPEC["panel_frame_w"] / 2)
flat2 = offset_poly(P2, SPEC["panel_frame_w"] / 2 + 0.06)
moved = 0
for v in (hull.data.vertices if SPEC["front"] == "panel" else []):   # flatten the hull under the panel, just behind the glass
    q = v.co - PC; d = q.dot(PN)
    if d > -0.9 and inside(flat2, np.array([q.dot(EU), q.dot(EV)])) and d > -SPEC["panel_recess"]:
        v.co -= PN * (d + SPEC["panel_recess"]); moved += 1
print("panel: hull verts flattened", moved, flush=True)
# decimate AFTER the flatten, hard: the concept is a low-poly faceted hull, so few big triangles = long straight seams
dec = hull.modifiers.new("dec", "DECIMATE"); dec.ratio = SPEC["hull_tris"] / len(hull.data.polygons)
bpy.ops.object.modifier_apply(modifier=dec.name)

pl = hull.modifiers.new("planar", "DECIMATE"); pl.decimate_type = "DISSOLVE"; pl.angle_limit = math.radians(SPEC["planar_deg"])
bpy.ops.object.modifier_apply(modifier=pl.name)

# ------------------------------------------------------------------ v7.3 armour bands: cut at each seam (and a lip just under it), flare each band
# outwards towards its bottom edge so it laps over the band below; the lip faces are flagged so the plates keep them as seams
HOVER = None
if SPEC["front"] in ("bands", "panels"):                      # v7.6 panels: the same block without the band cuts, flare and lips
    bmb = bmesh.new(); bmb.from_mesh(hull.data)
    seams = SPEC["band_z"] if SPEC["front"] == "bands" else []; lip = SPEC["band_lip"]; f_ = SPEC["band_flare"]
    for zs in seams:
        for zc_ in (zs, zs - lip):
            g = list(bmb.verts) + list(bmb.edges) + list(bmb.faces)
            bmesh.ops.bisect_plane(bmb, geom=g, plane_co=(0, 0, zc_), plane_no=(0, 0, 1), dist=1e-4)
    # the cuts leave tiny edges where a ring passes near an existing vertex; the seam bevel's overlap clamp is global, so one tiny edge
    # shrinks every bevel on the ship to nothing (v7.3). Snap vertices near a cut onto it and merge the near-duplicates.
    cuts_ = sorted(set(seams + [zs - lip for zs in seams]))
    for v in bmb.verts:
        for zc_ in cuts_:
            if abs(v.co.z - zc_) < 0.06:
                v.co.z = zc_; break
    bmesh.ops.remove_doubles(bmb, verts=list(bmb.verts), dist=0.05)
    bmesh.ops.dissolve_degenerate(bmb, dist=1e-4, edges=list(bmb.edges))
    bmb.normal_update()
    zbot = min(v.co.z for v in bmb.verts)
    tops = [zs - lip for zs in seams]                         # each band's top edge, tucked under the lip above it
    bf = SPEC.get("band_flatten", 0.0)
    if bf:                                                    # v7.4: straighten each band between its top and bottom edge (no tyre bulge)
        for k in range(len(seams) - 1):
            zt, zb = tops[k], seams[k + 1]
            rT = [v for v in bmb.verts if abs(v.co.z - zt) < 2e-3]; rB = [v for v in bmb.verts if abs(v.co.z - zb) < 2e-3]
            inner = [v for v in bmb.verts if zb + 2e-3 < v.co.z < zt - 2e-3]
            if len(rT) < 3 or len(rB) < 3 or not inner:
                continue
            allv = rT + rB + inner; cx = sum(v.co.x for v in allv) / len(allv); cy = sum(v.co.y for v in allv) / len(allv)
            def polar(ring):
                return sorted((math.atan2(v.co.y - cy, v.co.x - cx), math.hypot(v.co.x - cx, v.co.y - cy)) for v in ring)
            def r_at(pol, th):
                for i in range(len(pol)):
                    a0, r0 = pol[i - 1]; a1, r1 = pol[i]
                    if i == 0:
                        a0 -= 2 * math.pi
                    if a0 <= th <= a1:
                        return r0 + (r1 - r0) * (th - a0) / max(a1 - a0, 1e-6)
                a0, r0 = pol[-1]; a1, r1 = pol[0]; a1 += 2 * math.pi; th2 = th if th >= a0 else th + 2 * math.pi
                return r0 + (r1 - r0) * (th2 - a0) / max(a1 - a0, 1e-6)
            PT, PB = polar(rT), polar(rB)
            for v in inner:
                th = math.atan2(v.co.y - cy, v.co.x - cx); r = math.hypot(v.co.x - cx, v.co.y - cy); t = (zt - v.co.z) / (zt - zb)
                rn_ = r + bf * ((1 - t) * r_at(PT, th) + t * r_at(PB, th) - r)
                v.co.x = cx + math.cos(th) * rn_; v.co.y = cy + math.sin(th) * rn_
    def band_offset(z):
        """outward offset at height z. Crest (above the first seam): 0. Band k runs from -f/2 at its top (tops[k]) to +f/2 at its bottom
        edge (seams[k+1]), so it laps over the next band. The chin (below the last lip) runs from -f/2 back to 0 at the tip."""
        if z >= seams[0] - 1e-3:
            return 0.0
        for k in range(len(seams) - 1):
            zt, zb = tops[k], seams[k + 1]
            if zb - 1e-3 <= z <= zt + 1e-3:
                return -f_ / 2 + f_ * (zt - z) / max(zt - zb, 1e-3)
        if z <= tops[-1] + 1e-3:
            return -f_ / 2 * (z - zbot) / max(tops[-1] - zbot, 1e-3)
        return 0.0
    # each horizontal slice is scaled about its own centre (offset / mean radius), so facets stay flat (moving along vertex normals twisted them)
    P0 = [(v.co.x, v.co.y, v.co.z) for v in bmb.verts]
    def slice_stats(z):
        sel = [(x, y) for x, y, zz in P0 if abs(zz - z) < 0.3] or [(x, y) for x, y, zz in P0]
        cx = sum(x for x, _ in sel) / len(sel); cy = sum(y for _, y in sel) / len(sel)
        return cx, cy, max(0.3, sum(math.hypot(x - cx, y - cy) for x, y in sel) / len(sel))
    cache = {}
    for v in (bmb.verts if seams else []):
        o_ = band_offset(v.co.z)
        if abs(o_) < 1e-6:
            continue
        key = round(v.co.z, 2)
        if key not in cache:
            cache[key] = slice_stats(v.co.z)
        cx, cy, rm = cache[key]; sc_ = 1.0 + o_ / rm
        v.co.x = cx + (v.co.x - cx) * sc_; v.co.y = cy + (v.co.y - cy) * sc_
    liplay = bmb.faces.layers.int.new("lip")
    for fc in bmb.faces:
        zs_ = [l.vert.co.z for l in fc.loops]
        fc[liplay] = int(any(min(zs_) > zs - lip - 2e-3 and max(zs_) < zs + 2e-3 for zs in seams))
    print("bands:", len(seams), "seams, lip faces:", sum(fc[liplay] for fc in bmb.faces), flush=True)
    if SPEC.get("hover"):                                     # v7.5: cut the pointed chin off; the suspensor drum stack goes underneath
        hz = SPEC["hover_z"]
        for v in bmb.verts:
            if abs(v.co.z - hz) < 0.06:
                v.co.z = hz
        bmesh.ops.bisect_plane(bmb, geom=list(bmb.verts) + list(bmb.edges) + list(bmb.faces), plane_co=(0, 0, hz), plane_no=(0, 0, 1),
                               dist=1e-4, clear_inner=True)
        at_cut = lambda e: e.is_boundary and all(abs(v.co.z - hz) < 1e-3 for v in e.verts)   # only the cut's own ring (the hull has other open edges)
        bnd = [e for e in bmb.edges if at_cut(e)]
        bmesh.ops.remove_doubles(bmb, verts=list({v for e in bnd for v in e.verts}), dist=0.05)
        bnd = [e for e in bmb.edges if at_cut(e)]; ring_ = list({v for e in bnd for v in e.verts})
        cxh = sum(v.co.x for v in ring_) / len(ring_); cyh = sum(v.co.y for v in ring_) / len(ring_)
        HOVER = (cxh, cyh, hz, max(math.hypot(v.co.x - cxh, v.co.y - cyh) for v in ring_),
                 max(abs(v.co.x - cxh) for v in ring_), max(abs(v.co.y - cyh) for v in ring_))
        bmesh.ops.holes_fill(bmb, edges=bnd, sides=0)
        print("hover: chin cut at z", hz, "ring radius", round(HOVER[3], 2), flush=True)
    bmb.to_mesh(hull.data); bmb.free()

# ------------------------------------------------------------------ plates: region growing by normal
bm = bmesh.new(); bm.from_mesh(hull.data)
bmesh.ops.triangulate(bm, faces=list(bm.faces))
bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.verts.ensure_lookup_table()
PL_DEG = SPEC["panel_plate_deg"] if SPEC["front"] == "panels" else SPEC["plate_deg"]
PL_MIN = SPEC["panel_plate_min_area"] if SPEC["front"] == "panels" else SPEC["plate_min_area"]
PL_FLAT = SPEC["panel_plate_flatten"] if SPEC["front"] == "panels" else SPEC["plate_flatten"]
_lipl = bm.faces.layers.int.get("lip")
is_lip = [bool(_lipl and f[_lipl]) for f in bm.faces]      # v7.3 band lips: their own plates, never merged (they are the band seams)
# v7.6: the larger panel settings apply to the body only; the crest keeps v7.5's plates (its oxblood top and copper band) and no plate crosses
ZC_ = SPEC["crest_from_z"] if SPEC["front"] == "panels" else -1e9
zone = [1 if f.calc_center_median().z > ZC_ else 0 for f in bm.faces]
DEG_Z = {1: SPEC["plate_deg"], 0: PL_DEG}; MIN_Z = {1: SPEC["plate_min_area"], 0: PL_MIN}; FLAT_Z = {1: SPEC["plate_flatten"], 0: PL_FLAT}
if SPEC["front"] != "panels":
    DEG_Z[1], MIN_Z[1], FLAT_Z[1] = PL_DEG, PL_MIN, PL_FLAT
region = [-1] * len(bm.faces); rnorm, rarea = [], []
for f in sorted(bm.faces, key=lambda f: -f.calc_area()):
    if region[f.index] >= 0:
        continue
    rid = len(rnorm); region[f.index] = rid; acc = f.normal * f.calc_area(); area = f.calc_area(); stack = [f]
    while stack:
        g = stack.pop()
        for e in g.edges:
            for h in e.link_faces:
                if region[h.index] < 0 and is_lip[h.index] == is_lip[f.index] and zone[h.index] == zone[f.index] \
                        and h.normal.angle(acc.normalized(), 3.14) < math.radians(DEG_Z[zone[f.index]]):
                    region[h.index] = rid; acc = acc + h.normal * h.calc_area(); area += h.calc_area(); stack.append(h)
    rnorm.append(acc.normalized()); rarea.append(area)
# merge small regions into the most similar neighbour
for _ in range(20):
    rarea = [0.0] * len(rnorm); acc = [Vector() for _ in rnorm]
    for f in bm.faces:
        rarea[region[f.index]] += f.calc_area(); acc[region[f.index]] += f.normal * f.calc_area()
    rnorm = [a.normalized() if a.length else Vector((0, 0, 1)) for a in acc]
    lipreg = {region[f.index] for f in bm.faces if is_lip[f.index]}
    rzone = {}
    for f in bm.faces:
        rzone[region[f.index]] = zone[f.index]
    small = [r for r in range(len(rnorm)) if 0 < rarea[r] < MIN_Z[rzone.get(r, 0)] and r not in lipreg]
    if not small:
        break
    remap = {}
    for r in small:
        nb = {}
        for f in bm.faces:
            if region[f.index] != r:
                continue
            for e in f.edges:
                for h in e.link_faces:
                    rr = region[h.index]
                    if rr != r and rr not in remap and rr not in lipreg and rzone.get(rr) == rzone.get(r):
                        nb[rr] = nb.get(rr, 0) + e.calc_length()
        if nb:
            remap[r] = min(nb, key=lambda rr: rnorm[r].angle(rnorm[rr], 3.14) - 0.02 * nb[rr])
    if not remap:
        break
    region = [remap.get(r, r) for r in region]
used = sorted(set(region)); ren = {r: i for i, r in enumerate(used)}; region = [ren[r] for r in region]
NR = len(used)
# region planes, pull plate interiors flat
rzone_final = {region[f.index]: zone[f.index] for f in bm.faces}
cent = [Vector() for _ in range(NR)]; area = [0.0] * NR; acc = [Vector() for _ in range(NR)]
for f in bm.faces:
    r = region[f.index]; a = f.calc_area(); cent[r] += f.calc_center_median() * a; area[r] += a; acc[r] += f.normal * a
cent = [c / max(a, 1e-9) for c, a in zip(cent, area)]; rn = [a.normalized() for a in acc]
for v in bm.verts:
    rs = {region[f.index] for f in v.link_faces}
    if len(rs) == 1:
        r = rs.pop(); d = (v.co - cent[r]).dot(rn[r]); v.co -= rn[r] * d * FLAT_Z[rzone_final.get(r, 0)]
seams = [e for e in bm.edges if len(e.link_faces) == 2 and region[e.link_faces[0].index] != region[e.link_faces[1].index]]
print("plates:", NR, "seam edges:", len(seams), flush=True)
lay = bm.faces.layers.int.new("plate_id")
bm.faces.ensure_lookup_table()
for f in bm.faces:
    f[lay] = region[f.index]
bm.edges.index_update(); seam_idx = {e.index for e in seams}
bm.to_mesh(hull.data); bm.free()
me = hull.data
bw = me.attributes.get("bevel_weight_edge") or me.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
for i in range(len(me.edges)):
    bw.data[i].value = 1.0 if i in seam_idx else 0.0
smooth_by_angle(me, 179, extra_sharp=seam_idx)            # sharp only at seams
print("shortest hull edge before the bevel:", round(min((me.vertices[e_.vertices[0]].co - me.vertices[e_.vertices[1]].co).length for e_ in me.edges), 4), flush=True)
bev = hull.modifiers.new("bevel", "BEVEL"); bev.limit_method = "WEIGHT"; bev.width = SPEC["bevel_w"]; bev.segments = SPEC["bevel_seg"]
bev.harden_normals = True; bev.profile = 0.6; bev.miter_outer = "MITER_ARC"; bev.use_clamp_overlap = True
bpy.ops.object.modifier_apply(modifier=bev.name)
_bm = bmesh.new(); _bm.from_mesh(me)                     # the bevel leaves zero-area slivers at tight corners: dissolve them
_n0 = len(_bm.faces); bmesh.ops.dissolve_degenerate(_bm, dist=2e-3, edges=list(_bm.edges)); _bm.to_mesh(me); _bm.free()
print("degenerate faces removed:", _n0 - len(me.polygons), "custom normals:", me.has_custom_normals, flush=True)
# v7.4: normals are (re)made AFTER the cleanup, so they cannot be lost by it: area-weighted, keeping the seam sharp edges
for p_ in me.polygons:
    p_.use_smooth = True
wn = hull.modifiers.new("wn", "WEIGHTED_NORMAL"); wn.mode = "FACE_AREA"; wn.weight = 50; wn.keep_sharp = True
bpy.ops.object.modifier_apply(modifier=wn.name)
print("weighted normals: custom normals", me.has_custom_normals, flush=True)
if not me.has_custom_normals:                                # v7.3 shipped like this (bevel collapsed at the band lips): never again silently
    raise SystemExit("BUILD_FAILED: the seam bevel collapsed and the custom normals were lost (check band_lip vs bevel_w)")
tr = hull.modifiers.new("tri", "TRIANGULATE"); tr.keep_custom_normals = True
bpy.ops.object.modifier_apply(modifier=tr.name)
# copper colour mass: whole plates. (1) the plates under each figure-8 (rays from the side over its area), (2) big upward crest plates
pid = me.attributes["plate_id"]
bvh = BVHTree.FromObject(hull, bpy.context.evaluated_depsgraph_get())
copper = set(); crest = set(); band = set(); hitcount = {}; ns = 0
R8, d8 = SPEC["c8_R"], SPEC["c8_R"] * SPEC["c8_spacing"] / 2
for f_ in np.linspace(-R8, R8, 9):
    for u_ in np.linspace(-(d8 + R8), d8 + R8, 13):
        if min(math.hypot(f_, u_ - d8), math.hypot(f_, u_ + d8)) > R8:
            continue
        ns += 1
        for sx in (1, -1):                                  # both flanks (counted per side)
            h = bvh.ray_cast(Vector((9 * sx, SPEC["c8_y"] - f_, SPEC["c8_z"] + u_)), Vector((-sx, 0, 0)))
            if h[0]:
                r = pid.data[h[2]].value; hitcount[r] = hitcount.get(r, 0) + 1
for r, c in hitcount.items():
    if SPEC.get("copper_under_cannons") and c / ns >= SPEC["copper_under_cannons"]:
        copper.add(r)
cc = SPEC.get("copper_crest")
if cc:
    for r in range(NR):
        if rn[r].z > cc["min_nz"] and cent[r].z > cc["z_frac"] * max(v.co.z for v in me.vertices) and area[r] > cc["min_area"]:
            crest.add(r)
ztop = max(v.co.z for v in me.vertices)
for r in range(NR):                                          # crest side band: steep plates around the crest (variant B's bright copper)
    if r not in crest and cent[r].z > SPEC.get("band_z_frac", 0.8) * ztop and rn[r].z < cc["min_nz"] and area[r] > 0.25:
        band.add(r)
if SPEC["crest_style"] == "copper":
    copper |= crest
print("copper plates:", sorted(copper), "hits under the 8:", hitcount, flush=True)
rng = random.Random(7); _pv = SPEC["plate_variation_v75"] if SPEC.get("paint") else SPEC["plate_variation"]
pval = [1.0 + rng.uniform(-1, 1) * _pv for _ in range(NR)]
pa = me.color_attributes.new("plate", "FLOAT_COLOR", "FACE")
for i in range(len(me.polygons)):
    r = pid.data[i].value; cu = 1.0 if r in copper else 0.0; ox = 0.0; v_ = pval[r]
    if SPEC["crest_style"] == "dark":
        if r in crest:
            ox = 1.0
        elif r in band:
            cu = 1.0; v_ *= 1.3                              # bright copper band round the dark crest
    pa.data[i].color = (v_, cu, ox, 1.0)

# ------------------------------------------------------------------ hull material: gunmetal / copper, soft top light
hm = bpy.data.materials.new("HullPaint"); nt = hm.node_tree; b = nt.nodes["Principled BSDF"]
geo = nt.nodes.new("ShaderNodeNewGeometry"); sxyz = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sxyz.inputs[0])
gz = nt.nodes.new("ShaderNodeMapRange"); gz.inputs["From Max"].default_value = HH * 1.05; nt.links.new(sxyz.outputs["Z"], gz.inputs["Value"])
att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_name = "plate"; sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(att.outputs["Color"], sep.inputs[0])
def ramp(lo, hi):
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.inputs["A"].default_value = lin4(lo); m.inputs["B"].default_value = lin4(hi)
    nt.links.new(gz.outputs[0], m.inputs["Factor"]); return m
g_r = ramp([c * (1.15 if SPEC.get("paint") else 1.0) for c in GUN_D], [c * SPEC["top_light"] * (SPEC.get("paint_hull_lift", 1.0) if SPEC.get("paint") else 1.0) for c in GUN]); c_r = ramp([c * 0.55 for c in COPPER], [min(1, c * 1.15) for c in COPPER])
mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; nt.links.new(sep.outputs["Green"], mix.inputs["Factor"])
nt.links.new(g_r.outputs["Result"], mix.inputs["A"]); nt.links.new(c_r.outputs["Result"], mix.inputs["B"])
o_r = ramp([c * 0.7 for c in OXBLOOD], [min(1, c * 1.25) for c in OXBLOOD])      # oxblood plates (dark crest)
mixo = nt.nodes.new("ShaderNodeMix"); mixo.data_type = "RGBA"; nt.links.new(sep.outputs["Blue"], mixo.inputs["Factor"])
nt.links.new(mix.outputs["Result"], mixo.inputs["A"]); nt.links.new(o_r.outputs["Result"], mixo.inputs["B"]); mix = mixo
mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
nt.links.new(mix.outputs["Result"], mul.inputs["A"]); nt.links.new(sep.outputs["Red"], mul.inputs["B"])
nt.links.new(mul.outputs["Result"], b.inputs["Base Color"])
SEAM_NODES = []                                              # v7.6: painted panel seams (their heights are corrected after grounding)
if SPEC["front"] == "panels" and SPEC.get("panel_seams_z"):
    w_ = SPEC["seam_w"]; dark_ = None; lite_ = None
    def _m(op, a, b_=None):
        n = nt.nodes.new("ShaderNodeMath"); n.operation = op
        for i, x in enumerate((a, b_)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                nt.links.new(x, n.inputs[i])
        return n
    def _band(zc, half, soft):
        sub = _m("SUBTRACT", sxyz.outputs["Z"], zc); SEAM_NODES.append(sub)
        ab = _m("ABSOLUTE", sub.outputs[0]); mr_ = nt.nodes.new("ShaderNodeMapRange"); mr_.clamp = True
        nt.links.new(ab.outputs[0], mr_.inputs["Value"]); mr_.inputs["From Min"].default_value = half; mr_.inputs["From Max"].default_value = half + soft
        mr_.inputs["To Min"].default_value = 1.0; mr_.inputs["To Max"].default_value = 0.0
        return mr_.outputs[0]
    for zs in SPEC["panel_seams_z"]:
        d_ = _band(zs, w_ * 0.3, w_ * 0.4)                  # the dark groove
        l_ = _band(zs - w_ * 1.1, w_ * 0.2, w_ * 0.4)        # a faint worn lip just below it (reads as recessed under a top light)
        dark_ = d_ if dark_ is None else _m("MAXIMUM", dark_, d_).outputs[0]
        lite_ = l_ if lite_ is None else _m("MAXIMUM", lite_, l_).outputs[0]
    sd = nt.nodes.new("ShaderNodeMix"); sd.data_type = "RGBA"; nt.links.new(_m("MULTIPLY", dark_, 0.8).outputs[0], sd.inputs["Factor"])
    nt.links.new(mul.outputs["Result"], sd.inputs["A"]); sd.inputs["B"].default_value = (0.004, 0.004, 0.004, 1)
    sl = nt.nodes.new("ShaderNodeMix"); sl.data_type = "RGBA"; sl.blend_type = "SCREEN"; nt.links.new(_m("MULTIPLY", lite_, 0.35).outputs[0], sl.inputs["Factor"])
    nt.links.new(sd.outputs["Result"], sl.inputs["A"]); sl.inputs["B"].default_value = (0.3, 0.29, 0.27, 1)
    nt.links.new(sl.outputs["Result"], b.inputs["Base Color"])
mt = nt.nodes.new("ShaderNodeMapRange"); mt.inputs["To Min"].default_value = 0.55; mt.inputs["To Max"].default_value = 0.7
nt.links.new(sep.outputs["Green"], mt.inputs["Value"])
rg = nt.nodes.new("ShaderNodeMapRange"); rg.inputs["To Min"].default_value = 0.42; rg.inputs["To Max"].default_value = 0.5
nt.links.new(sep.outputs["Green"], rg.inputs["Value"])
def ox_mix(src_sock, ox_val, target):                       # oxblood plates (B channel): matte paint, so the crest never goes pink
    m_ = nt.nodes.new("ShaderNodeMix"); m_.data_type = "FLOAT"
    nt.links.new(sep.outputs["Blue"], m_.inputs["Factor"]); nt.links.new(src_sock, m_.inputs["A"]); m_.inputs["B"].default_value = ox_val
    nt.links.new(m_.outputs["Result"], b.inputs[target])
ox_mix(rg.outputs[0], SPEC["oxblood_rough"], "Roughness"); ox_mix(mt.outputs[0], SPEC["oxblood_metal"], "Metallic")
me.materials.append(hm)

M_GUN = material("Gunmetal", [c * 5.0 for c in GUN], metal=0.7, rough=0.38)          # parts: a step lighter than the hull
M_GUN_D = material("GunmetalDark", GUN_D, metal=0.6, rough=0.45)
V71 = SPEC["palette"] == "v7.1"
M_CU = material("BronzeTrim", BRONZE, metal=0.75, rough=0.4) if V71 else material("CopperTrim", COPPER, metal=0.7, rough=0.45)
if SPEC["trim"] == "bright_copper":
    M_CU = material("BrightCopperTrim", CU_BRIGHT, metal=0.75, rough=0.38)
M_FACE = material("FacePlate", COPPER, metal=0.3, rough=0.55)                       # flat face: house colour, painted, no glow
M_EMBF = material("EmblemPaint", {"gunmetal": GUN_D, "oxblood": OXBLOOD, "bronze": BRONZE}[SPEC["emblem_colour"]], metal=0.4, rough=0.5)
M_GREY = material("AccentGrey", GREY, metal=0.5, rough=0.45)
M_OX = material("Oxblood", OXBLOOD, metal=SPEC["oxblood_metal"], rough=SPEC["oxblood_rough"])
M_BORE = material("Bore", [0.004, 0.004, 0.004], metal=0.0, rough=0.8)
M_STEEL = material("BrushedSteel", STEEL, metal=0.9, rough=0.32)
M_MUZZLE = material("MuzzleFace", [0.012, 0.011, 0.010], metal=0.6, rough=0.5)
M_RING = material("SuspensorRing", EMBER, metal=0.0, rough=0.3, emit=EMBER, strength=2.2)
M_GRILLE = bpy.data.materials.new("VentGrille")
M_GLASS = bpy.data.materials.new("PanelGlass")
_ec = [min(1, c * 1.35) for c in BRONZE] if V71 else [min(1, c * 1.7) for c in COPPER]
M_EMB = material("Emblem", _ec, metal=0.0, rough=0.3, emit=_ec, strength=3.0)
_lc = EMBER if SPEC["light_colour"] == "ember" else [0.10, 0.45, 1.0]
M_BLUE = material("EmberLight" if SPEC["light_colour"] == "ember" else "BlueLight", _lc, metal=0.0, rough=0.2, emit=_lc, strength=3.0)
parts = []

if SPEC["front"] == "panel":                                  # v7.0-v7.2 framed panel on the face (v7.3: bands, no panel)
    # ------------------------------------------------------------------ panel: frame, glass, emblem
    def P3(u, v, h):
        return PC + EU * float(u) + EV * float(v) + PN * float(h)


    # the glass sits in front of any hull left under it (rays back along -PN over the glass area)
    prot = -1.0
    for a_ in np.linspace(0.05, 0.95, 9):
        for b_ in np.linspace(0.05, 0.95, 9):
            q = glass2.min(0) + (glass2.max(0) - glass2.min(0)) * np.array([a_, b_])
            if not inside(glass2, q):
                continue
            h = bvh.ray_cast(PC + EU * float(q[0]) + EV * float(q[1]) + PN * 2.0, -PN)
            if h[0]:
                prot = max(prot, (h[0] - PC).dot(PN))
    shift = max(0.0, prot + 0.015); PC = PC + PN * shift
    print("panel: glass moved out by", round(shift, 3), flush=True)
    bmp = bmesh.new(); n = len(P2); fh = SPEC["panel_frame_h"]
    ring_in_lo = [bmp.verts.new(P3(*glass2[i], 0.0)) for i in range(n)]
    ring_in_hi = [bmp.verts.new(P3(*glass2[i], fh)) for i in range(n)]
    ring_out_hi = [bmp.verts.new(P3(*outer2[i], fh)) for i in range(n)]
    ring_out_lo = [bmp.verts.new(P3(*outer2[i], -0.45 - shift)) for i in range(n)]
    top_edges = []
    for i in range(n):
        j = (i + 1) % n
        bmp.faces.new((ring_in_lo[i], ring_in_lo[j], ring_in_hi[j], ring_in_hi[i]))            # inner wall
        bmp.faces.new((ring_in_hi[i], ring_in_hi[j], ring_out_hi[j], ring_out_hi[i]))          # frame top
        bmp.faces.new((ring_out_hi[i], ring_out_hi[j], ring_out_lo[j], ring_out_lo[i]))        # outer wall
    bmp.normal_update()
    for f in bmp.faces:                                         # outward normals: frame top faces +PN
        c = f.calc_center_median()
        if (c - PC).dot(PN) > fh - 1e-3 and f.normal.dot(PN) < 0:
            f.normal_flip()
    bmesh.ops.recalc_face_normals(bmp, faces=list(bmp.faces))
    be = [e for e in bmp.edges if all(((v.co - PC).dot(PN) > fh - 1e-3) for v in e.verts) or
          (all(abs((v.co - PC).dot(PN)) < 1e-3 for v in e.verts))]
    be = [e for e in bmp.edges if all(((v.co - PC).dot(PN) > fh - 1e-3) for v in e.verts) and len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.5]
    bmesh.ops.bevel(bmp, geom=be, offset=0.035, segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    frame = new_obj("PanelFrame", bmp, [M_GUN]); smooth_by_angle(frame.data, 50)
    # copper trim on the frame top (faces facing PN)
    frame.data.materials.append(M_CU)
    for p in frame.data.polygons:
        if SPEC["frame_copper"] and p.normal.dot(PN) > 0.6:
            p.material_index = 1
    parts.append(("PanelFrame", "modelled", "-", "raised bevelled frame around the glass, gunmetal (copper top: frame_copper)"))
    # glass: radial UV for a deeper centre-to-edge glow
    bmg = bmesh.new(); gv = [bmg.verts.new(P3(*glass2[i], -0.01)) for i in range(n)]
    gc = bmg.verts.new(P3(*glass2.mean(0), -0.01))
    for i in range(n):
        bmg.faces.new((gc, gv[i], gv[(i + 1) % n]))
    bmg.normal_update()
    for f in bmg.faces:
        if f.normal.dot(PN) < 0:
            f.normal_flip()
    gcol = bmg.verts.layers.float_color.new("glassgrad")       # 0 at the centre, 1 at the frame (an attribute survives the bake's join)
    bmg.verts.ensure_lookup_table()
    for i in range(len(bmg.verts)):                           # by index: gc was created last (index n)
        bmg.verts[i][gcol] = (0.0, 0.0, 0.0, 1.0) if i == n else (1.0, 1.0, 1.0, 1.0)
    glass = new_obj("PanelGlass", bmg, [M_GLASS]); smooth_by_angle(glass.data, 179)
    gnt = M_GLASS.node_tree; gb = gnt.nodes["Principled BSDF"]
    guv = gnt.nodes.new("ShaderNodeAttribute"); guv.attribute_name = "glassgrad"; gs = gnt.nodes.new("ShaderNodeSeparateXYZ"); gnt.links.new(guv.outputs["Vector"], gs.inputs[0])
    gr = gnt.nodes.new("ShaderNodeMix"); gr.data_type = "RGBA"
    if V71:
        gr.inputs["A"].default_value = lin4([c * SPEC["glass_centre"] for c in EMBER]); gr.inputs["B"].default_value = lin4([c * SPEC["glass_edge"] for c in OXBLOOD])
    else:
        gr.inputs["A"].default_value = lin4([c * SPEC["glass_centre"] for c in COPPER]); gr.inputs["B"].default_value = lin4([c * SPEC["glass_edge"] for c in COPPER])
    gnt.links.new(gs.outputs["X"], gr.inputs["Factor"]); gnt.links.new(gr.outputs["Result"], gb.inputs["Base Color"]); gnt.links.new(gr.outputs["Result"], gb.inputs["Emission Color"])
    ges = gnt.nodes.new("ShaderNodeMapRange"); ges.inputs["To Min"].default_value = SPEC["glass_glow"][0]; ges.inputs["To Max"].default_value = SPEC["glass_glow"][1]
    gnt.links.new(gs.outputs["X"], ges.inputs["Value"]); gnt.links.new(ges.outputs[0], gb.inputs["Emission Strength"])
    gb.inputs["Roughness"].default_value = 0.12; gb.inputs["Coat Weight"].default_value = 1.0 if "Coat Weight" in gb.inputs else 0; gb.inputs["Metallic"].default_value = 0.0
    parts.append(("PanelGlass", "modelled", "-", "flat glass, house copper, glow strongest at the centre"))
    if SPEC["face"] == "flat":                                    # v7.2: a flat plate in house colour, like the vanilla frigates' colour fields
        glass.name = "PanelPlate"; glass.data.materials[0] = M_FACE
        parts[-1] = ("PanelPlate", "modelled", "-", "flat plate in the house copper inside the frame, emblem painted on, no glow")
    # emblem, raised a little off the glass. gear_star = the canon house emblem (art_direction.md: a gear ring with a star inside);
    # triangles = v7.0's three-part triangle (dropped: too close to a well-known existing emblem)
    bme = bmesh.new(); ec = np.array([(glass2[:, 0].min() + glass2[:, 0].max()) / 2, glass2.mean(0)[1] - SPEC["emblem_drop"]])


    def prism(poly_top, poly_bot):
        """closed prism from two matching loops (top raised, bottom on the glass)"""
        t = [bme.verts.new(P3(p[0], p[1], SPEC["emblem_raise"])) for p in poly_top]
        b_ = [bme.verts.new(P3(p[0], p[1], -0.005)) for p in poly_bot]
        k = len(t)
        for i in range(k):
            bme.faces.new((b_[i], b_[(i + 1) % k], t[(i + 1) % k], t[i]))
        return t, b_


    if SPEC["emblem"] == "hammer":
        import importlib.util
        _sp = importlib.util.spec_from_file_location("sigil", os.path.join(HERE, "46_sigil.py")); SG = importlib.util.module_from_spec(_sp)
        _sp.loader.exec_module(SG)
        from mathutils.geometry import tessellate_polygon
        sp = SG.sigil(SPEC["sigil_style"]).simplify(SPEC.get("sigil_simplify", 0.006)); hs = SPEC["sigil_h"]   # fewer points: tri budget
        for g in (list(sp.geoms) if hasattr(sp, "geoms") else [sp]):
            loops = [np.array(g.exterior.coords[:-1]) * hs + ec] + [np.array(h_.coords[:-1]) * hs + ec for h_ in g.interiors]
            tops = []
            for lp in loops:
                t_, _ = prism(lp, lp); tops += t_
            tris = tessellate_polygon([[Vector((p_[0], p_[1], 0.0)) for p_ in lp] for lp in loops])
            for tri in tris:
                try:
                    bme.faces.new([tops[k] for k in tri])
                except ValueError:
                    pass
        emb_desc = f"hammer sigil (thorvald_sigil.webp, 46_sigil.py style '{SPEC['sigil_style']}'), " + \
                   ("painted " + SPEC["emblem_colour"] + " on the house-colour plate, no glow" if SPEC["face"] == "flat" else "emissive")
    elif SPEC["emblem"] == "gear_star":
        Rg, N_t = SPEC["gear_r"], SPEC["gear_teeth"]; Rr, Rt, Ri = Rg * 0.80, Rg, Rg * 0.60   # root, tooth tip, ring inside
        M_ = N_t * 8; outer, inner = [], []
        for j in range(M_):
            th = 2 * math.pi * j / M_ + math.pi / 2; ph = (j % 8) / 8.0
            r_ = Rt if 0.125 <= ph <= 0.5 else Rr                      # a tooth over ~half of each period, square-ish flanks
            outer.append(ec + r_ * np.array([math.cos(th), math.sin(th)])); inner.append(ec + Ri * np.array([math.cos(th), math.sin(th)]))
        to, bo = prism(outer, outer); ti, bi = prism(inner, inner)
        for i in range(M_):                                             # ring top between the two loops; inner wall faces inwards
            bme.faces.new((to[i], to[(i + 1) % M_], ti[(i + 1) % M_], ti[i]))
        star = []
        for j in range(10):                                             # five-point star, point up, inside the ring
            th = math.pi / 2 + j * math.pi / 5; r_ = Ri * 0.9 if j % 2 == 0 else Ri * 0.38
            star.append(ec + r_ * np.array([math.cos(th), math.sin(th)]))
        ts, bs = prism(star, star)
        cc = bme.verts.new(P3(ec[0], ec[1], SPEC["emblem_raise"]))
        for i in range(10):
            bme.faces.new((cc, ts[i], ts[(i + 1) % 10]))
        emb_desc = "canon gear-and-star (art_direction.md), copper-bronze, emissive, real geometry"
    else:
        H_e = SPEC["emblem_h"]; W_e = H_e * 1.155; ec = ec + np.array([0.0, 0.04])
        A = ec + np.array([0, H_e * 2 / 3]); B = ec + np.array([-W_e / 2, -H_e / 3]); C = ec + np.array([W_e / 2, -H_e / 3])
        mid = lambda p, q: (p + q) / 2
        for tri in ((A, mid(A, B), mid(A, C)), (mid(A, B), B, mid(B, C)), (mid(A, C), mid(B, C), C)):
            tc = sum(tri) / 3; tri = [tc + (p - tc) * 0.86 for p in tri]
            t_, _ = prism(tri, tri); bme.faces.new(t_)
        emb_desc = "three-part triangle (v7.0), emissive bright copper, real geometry"
    bme.normal_update()
    for f in bme.faces:                                                 # outward: away from the emblem's own centre / off the glass
        c = f.calc_center_median(); out = (c - P3(ec[0], ec[1], 0.0)); out = out - PN * out.dot(PN)
        want = PN if abs(f.normal.dot(PN)) > 0.7 else out
        if f.normal.dot(want) < 0:
            f.normal_flip()
    emb = new_obj("Emblem", bme, [M_EMBF if SPEC["face"] == "flat" else M_EMB]); smooth_by_angle(emb.data, 30)
    if SPEC["face"] == "flat" and SPEC["accent_lines"]:          # a few grey accent lines: an inset outline and two bars beside the haft
        bml_ = bmesh.new(); hz = 0.006
        def strip(loop_a, loop_b, closed=True):
            A_ = [bml_.verts.new(P3(p_[0], p_[1], hz)) for p_ in loop_a]; B_ = [bml_.verts.new(P3(p_[0], p_[1], hz)) for p_ in loop_b]
            k_ = len(A_)
            for i in range(k_ if closed else k_ - 1):
                bml_.faces.new((A_[i], A_[(i + 1) % k_], B_[(i + 1) % k_], B_[i]))
        strip(offset_poly(glass2, -0.11), offset_poly(glass2, -0.16))
        yb = ec[1] - SPEC["sigil_h"] * 0.33
        for sx in (1, -1):
            x0, x1 = ec[0] + sx * 0.3, ec[0] + sx * 0.78
            strip([(x0, yb), (x1, yb)], [(x0, yb - 0.06), (x1, yb - 0.06)], closed=False)
            strip([(x0, yb - 0.13), (x1 - sx * 0.12, yb - 0.13)], [(x0, yb - 0.19), (x1 - sx * 0.12, yb - 0.19)], closed=False)
        bml_.normal_update()
        for f in bml_.faces:
            if f.normal.dot(PN) < 0:
                f.normal_flip()
        acc = new_obj("FaceAccents", bml_, [M_GREY]); smooth_by_angle(acc.data, 179)
        parts.append(("FaceAccents", "modelled", "-", "grey accent lines on the face: an inset outline and two bars each side of the haft"))
    parts.append(("Emblem", "modelled", "-", emb_desc))


# ------------------------------------------------------------------ figure-8 cannon housings + twin barrels (right side; mirrored)
def eight_outline(R, d, rf, k=22, kf=6):
    """CCW outline in (f, u): circles at (0, +d) and (0, -d), radius R, waist filleted with radius rf"""
    h = math.sqrt((R + rf) ** 2 - d ** 2); g = math.atan2(d, h); pts = []
    for t in np.linspace(-g, math.pi + g, k):                                  # top circle, over the top
        pts.append((R * math.cos(t), d + R * math.sin(t)))
    for t in np.linspace(g, -g, kf)[1:-1]:                                     # left fillet (concave)
        pts.append((-h + rf * math.cos(t), rf * math.sin(t)))
    for t in np.linspace(math.pi - g, 2 * math.pi + g, k):                     # bottom circle, under the bottom
        pts.append((R * math.cos(t), -d + R * math.sin(t)))
    for t in np.linspace(math.pi + g, math.pi - g, kf)[1:-1]:                  # right fillet
        pts.append((h + rf * math.cos(t), rf * math.sin(t)))
    return pts


def cyl(bm, p0, axis, r0, r1, L, seg, cap=True):
    """cone/cylinder from p0 along axis (unit), radius r0 -> r1"""
    rot = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
    M = Matrix.Translation(p0 + axis * (L / 2)) @ rot
    return bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=L, matrix=M)


R, d = SPEC["c8_R"], SPEC["c8_R"] * SPEC["c8_spacing"] / 2
zc, yc = SPEC["c8_z"], SPEC["c8_y"]
outline = eight_outline(R, d, SPEC["fillet_r"], k=SPEC["outline_k"], kf=SPEC["outline_kf"])
# side plane: fit to hull hits over the outline area (right side, rays towards -x)
sh = []
for f_, u_ in outline + [(0, d), (0, -d), (0, 0)]:
    h = bvh.ray_cast(Vector((9, yc - f_, zc + u_)), Vector((-1, 0, 0)))
    if h[0]:
        sh.append(np.array(h[0]))
sh = np.array(sh); sc_ = sh.mean(0); _, _, vt = np.linalg.svd(sh - sc_); N8 = Vector(vt[2])
if N8.x < 0:
    N8 = -N8
U8 = (Vector((0, 0, 1)) - N8 * N8.z).normalized(); F8 = N8.cross(U8)            # F8 ~ -y (forward)
O8 = Vector((0, yc, zc)); O8 = O8 + N8 * (max((Vector(p) - O8).dot(N8) for p in sh) - 0.02)
depth_back = max((Vector(p) - O8).dot(N8) for p in sh) - min((Vector(p) - O8).dot(N8) for p in sh) + 0.25
print("figure-8 plane normal", [round(x, 2) for x in N8], "back depth", round(depth_back, 2), flush=True)
W8 = lambda f_, u_, h_: O8 + F8 * f_ + U8 * u_ + N8 * h_
t8 = SPEC["c8_t"]
bm8 = bmesh.new(); k = len(outline)
lo = [bm8.verts.new(W8(f_, u_, -depth_back)) for f_, u_ in outline]
hi = [bm8.verts.new(W8(f_, u_, t8)) for f_, u_ in outline]
for i in range(k):
    bm8.faces.new((lo[i], lo[(i + 1) % k], hi[(i + 1) % k], hi[i]))
topf = bm8.faces.new(hi)
bm8.normal_update()
if topf.normal.dot(N8) < 0:
    for f in bm8.faces:
        f.normal_flip()
outer_top_edges = list(topf.edges)
ins = bmesh.ops.inset_region(bm8, faces=[topf], thickness=SPEC["c8_rim"], depth=0.0, use_even_offset=True)
rim_faces = ins["faces"]
inner = topf
for v in inner.verts:
    v.co -= N8 * SPEC["c8_recess"]
ins2 = bmesh.ops.inset_region(bm8, faces=[inner], thickness=0.04, depth=0.0, use_even_offset=True)   # step wall
bm8.normal_update()
for f in rim_faces:                                      # materials BEFORE the bevel (it rebuilds the faces next to the edges)
    f.material_index = 1                                 # copper rim
inner.material_index = 2                                 # dark recessed centre
bmesh.ops.bevel(bm8, geom=outer_top_edges, offset=0.04, segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
# breech drums and barrels
for cu in (d, -d):
    c0 = W8(0, cu, t8 - SPEC["c8_recess"])
    r = cyl(bm8, c0, N8, R * SPEC["drum_r"], R * SPEC["drum_r"] * 0.94, SPEC["drum_h"], SPEC["seg_drum"])
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = 4 if SPEC["steel"] else 0          # breech drum: brushed steel
    bc = c0 + N8 * (SPEC["drum_h"] * 0.55)                  # barrel axis height above the plate
    rb, Lb = SPEC["barrel_r"], SPEC["barrel_len"]
    cl = max(0.32, R * SPEC["drum_r"] + 0.08)                # collar reaches just out of the drum
    sb = SPEC["seg_barrel"]
    parts_ = [cyl(bm8, bc, F8, rb * 1.2, rb * 1.2, cl, sb),                                  # collar at the drum
              cyl(bm8, bc + F8 * cl, F8, rb, rb * 0.95, Lb - cl - SPEC["sleeve_len"], sb),   # tube
              cyl(bm8, bc + F8 * (Lb - SPEC["sleeve_len"]), F8, rb * 1.18, rb * 1.12, SPEC["sleeve_len"], sb)]  # muzzle sleeve
    for k_, p_ in enumerate(parts_):
        for f in {f for v in p_["verts"] for f in v.link_faces}:
            f.material_index = 4 if (SPEC["steel"] and k_ == 0) else 0   # collar = breech: brushed steel
    # bore: the muzzle cap becomes a dark recess
    tipc = bc + F8 * Lb
    cap = min((f for v in parts_[2]["verts"] for f in v.link_faces if len(f.verts) > 4), key=lambda f: (f.calc_center_median() - tipc).length)
    ib = bmesh.ops.inset_region(bm8, faces=[cap], thickness=rb * 0.35, depth=-SPEC["muzzle_depth"])   # v7.5: shallow = a solid cannon
    cap.material_index = 3
    for f in ib["faces"]:
        f.material_index = 3
bm8.normal_update()
eight = new_obj("Cannon8_R", bm8, [M_GUN, M_CU, M_OX if V71 else M_GUN_D, M_MUZZLE if SPEC["muzzle_depth"] < 0.1 else M_BORE, M_STEEL]); smooth_by_angle(eight.data, 40)
eight_l = mirror_obj(eight, "Cannon8_L")
parts += [("Cannon8_R", "modelled", "-", "figure-8 housing (bronze rim, oxblood recess), 2 breech drums, 2 short barrels"),
          ("Cannon8_L", "modelled", "-", "mirror of Cannon8_R")]

# ------------------------------------------------------------------ blue lights: round lens in a gunmetal rim, flush on the lower front
bml = bmesh.new()
for lx, lz in SPEC["lights"]:
    for side in (1, -1):
        h = bvh.ray_cast(Vector((side * lx, -20, lz)), Vector((0, 1, 0)))
        if not h[0]:
            continue
        p, nn = h[0], h[1]
        if nn.y > 0:
            nn = -nn
        nn = (nn * 0.35 + Vector((0, -1, 0)) * 0.65).normalized()   # face forward mostly: one sideways chin facet turned a lens sideways (v7.4)
        rl = SPEC["light_r"]
        rim = cyl(bml, p - nn * 0.12, nn, rl * 1.3, rl * 1.22, 0.2, SPEC["seg_light"])
        lens = cyl(bml, p - nn * 0.05, nn, rl, rl * 0.8, 0.2, SPEC["seg_light"])
        for f in {f for v in lens["verts"] for f in v.link_faces}:
            f.material_index = 1
lights = new_obj("Lights", bml, [M_STEEL if SPEC["steel"] else M_GUN, M_BLUE]); smooth_by_angle(lights.data, 40)
parts.append(("Lights", "modelled", "-", f"round {SPEC['light_colour']} lenses in gunmetal rims (replace the Overlord light plates)"))
parts.append(("Hull", "concept", "side + front silhouettes", f"{NR} plates, copper plates {sorted(copper)}, soft bevels on seams only"))


# ------------------------------------------------------------------ v7.3 emblem placement (owner compares a / b / c / d)
#   top   : a flat dark deck panel on the crest top carrying the copper hammer sigil (the Kraken's deck-panel emblem)
#   badge : a raised bright-copper block on the crest's front corner (the corner the game camera sees) with the sigil on top (the Cronos's gold block)
#   flank : small dark sigils on the copper flank plates, behind each figure-8 (the Overlord's small side emblem)
#   none  : no emblem (Altar, Monument, Folder Relay)
from shapely.geometry import Point as _Pt, Polygon as _Poly
from mathutils.geometry import tessellate_polygon
hme = hull.data; hpid = hme.attributes["plate_id"]


def load_sigil():
    import importlib.util
    sp_ = importlib.util.spec_from_file_location("sigil", os.path.join(HERE, "46_sigil.py")); m_ = importlib.util.module_from_spec(sp_)
    sp_.loader.exec_module(m_)
    return m_.sigil(SPEC["sigil_style"]).simplify(SPEC.get("sigil_simplify", 0.006))


def frame_of(N, up_hint):
    N = N.normalized(); U = (up_hint - N * up_hint.dot(N)).normalized(); return N, U, U.cross(N)     # right = up x normal


def hull_range(O, N, U, Rt, hw, hh, n=9):
    """lowest and highest hull point (height along N) over a hw x hh half-size rectangle around O"""
    hs = []
    for a_ in np.linspace(-1, 1, n):
        for b_ in np.linspace(-1, 1, n):
            p_ = O + Rt * float(a_ * hw) + U * float(b_ * hh)
            h_ = bvh.ray_cast(p_ + N * 4.0, -N)
            if h_[0] is not None:
                hs.append((h_[0] - O).dot(N))
    return (min(hs), max(hs)) if hs else (0.0, 0.0)


def solid(bm_, poly, O, N, U, Rt, h_top, h_bot):
    """extrude a shapely polygon (metres, in the (Rt, U) frame around O) from h_bot to h_top along N; top tessellated; outward normals"""
    for g in (list(poly.geoms) if hasattr(poly, "geoms") else [poly]):
        loops = [list(g.exterior.coords)[:-1]] + [list(h_.coords)[:-1] for h_ in g.interiors]
        tops = []
        for lp in loops:
            t_ = [bm_.verts.new(O + Rt * float(x) + U * float(y) + N * h_top) for x, y in lp]
            b_ = [bm_.verts.new(O + Rt * float(x) + U * float(y) + N * h_bot) for x, y in lp]
            k = len(t_)
            for i in range(k):
                f_ = bm_.faces.new((b_[i], b_[(i + 1) % k], t_[(i + 1) % k], t_[i])); f_.normal_update()
                c_ = f_.calc_center_median() + f_.normal * 0.004 - O
                if g.buffer(1e-4).contains(_Pt(c_.dot(Rt), c_.dot(U))):
                    f_.normal_flip()
            tops += t_
        for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in lp] for lp in loops]):
            try:
                f_ = bm_.faces.new([tops[k] for k in tri]); f_.normal_update()
                if f_.normal.dot(N) < 0:
                    f_.normal_flip()
            except ValueError:
                pass


def octagon(w, h, c):
    return _Poly([(-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2),
                  (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c)])


M_SIG_CU = material("SigilCopper", COPPER, metal=0.6, rough=0.4)
M_SIG_DK = material("SigilDark", GUN_D, metal=0.4, rough=0.5)
crest_faces = [p_ for p_ in hme.polygons if hpid.data[p_.index].value in crest]
place = SPEC["emblem_place"]
if place in ("top", "badge") and not crest_faces:
    raise SystemExit("emblem_place needs crest plates")
if crest_faces:
    Cc = sum((p_.center * p_.area for p_ in crest_faces), Vector()) / sum(p_.area for p_ in crest_faces)
    Nc = sum((p_.normal * p_.area for p_ in crest_faces), Vector()).normalized()
if place == "inlay":                                           # copper sigil flush in the flattened crest facet (no deck panel)
    from shapely import affinity as _aff
    SIG = load_sigil(); hh = SPEC["inlay_h"]; ww = hh * 0.86
    FC, FN = INLAY; N, U, Rt = frame_of(FN, Vector((0, 1, 0)))
    lo, hi = hull_range(FC, N, U, Rt, ww / 2, hh / 2)
    print("inlay facet flatness over the sigil: lo", round(lo, 3), "hi", round(hi, 3), flush=True)
    bms = bmesh.new(); solid(bms, _aff.scale(SIG, hh, hh, origin=(0, 0)), FC, N, U, Rt, hi + SPEC["inlay_raise"], lo - 0.01)
    sg = new_obj("Emblem", bms, [M_SIG_CU]); smooth_by_angle(sg.data, 30)
    parts.append(("Emblem", "modelled", "-", "copper hammer sigil inlaid flush in a flattened crest facet (46_sigil.py 'simple')"))
elif place == "top":
    SIG = load_sigil(); hh = SPEC["deck_h"]; ww = hh * 0.86
    N, U, Rt = frame_of(Nc, Vector((0, 1, 0)))                       # sigil "up" = towards the stern: upright to a camera in front
    lo, hi = hull_range(Cc, N, U, Rt, ww / 2 + 0.15, hh / 2 + 0.15)
    bmd = bmesh.new(); solid(bmd, octagon(ww + 0.3, hh + 0.3, 0.35), Cc, N, U, Rt, hi + 0.08, lo - 0.05)
    deck = new_obj("DeckPanel", bmd, [M_GUN_D]); smooth_by_angle(deck.data, 30)
    from shapely import affinity as _aff
    bms = bmesh.new(); solid(bms, _aff.scale(SIG, hh * 0.82, hh * 0.82, origin=(0, 0)), Cc, N, U, Rt, hi + 0.095, hi + 0.07)
    sg = new_obj("Emblem", bms, [M_SIG_CU]); smooth_by_angle(sg.data, 30)
    parts += [("DeckPanel", "modelled", "-", "flat dark gunmetal deck panel on the crest top"),
              ("Emblem", "modelled", "-", "copper hammer sigil on the deck panel (46_sigil.py 'simple')")]
elif place == "badge":
    SIG = load_sigil(); bb = SPEC["badge"]
    vs_ = [hme.vertices[i].co for p_ in crest_faces for i in p_.vertices]
    corner = max(vs_, key=lambda v: v.x - v.y)                       # front (-y) corner on the +x side: the one the game camera faces
    to_c = Vector((Cc.x - corner.x, Cc.y - corner.y, 0.0)).normalized()
    P = corner + to_c * (bb * 1.35)                                  # far enough in that it sits on the crest top, not on its sloped front
    h_ = bvh.ray_cast(Vector((P.x, P.y, 30.0)), Vector((0, 0, -1))); O = h_[0] if h_[0] is not None else P
    N, U, Rt = frame_of(Vector((0, 0, 1)), Vector((0, 1, 0)))
    lo, hi = hull_range(O, N, U, Rt, bb / 2, bb / 2)
    bmk = bmesh.new(); solid(bmk, octagon(bb, bb, 0.12), O, N, U, Rt, hi + 0.3, lo - 0.05)
    blk = new_obj("BadgeBlock", bmk, [M_CU]); smooth_by_angle(blk.data, 30)
    from shapely import affinity as _aff
    bms = bmesh.new(); solid(bms, _aff.scale(SIG, bb * 0.72, bb * 0.72, origin=(0, 0)), O, N, U, Rt, hi + 0.315, hi + 0.29)
    sg = new_obj("Emblem", bms, [M_SIG_DK]); smooth_by_angle(sg.data, 30)
    parts += [("BadgeBlock", "modelled", "-", "raised bright-copper badge block on the crest's front corner"),
              ("Emblem", "modelled", "-", "dark hammer sigil on the badge block")]
elif place == "flank":
    SIG = load_sigil(); fh = SPEC["flank_sigil_h"]; fw = fh * 0.86
    from shapely import affinity as _aff
    yc_ = SPEC["c8_y"] + SPEC["c8_R"] + 0.22 + fw / 2                # just behind the figure-8, at its waist height
    bms = bmesh.new(); bmq = bmesh.new(); onplate = []
    for sx in (1, -1):
        pts_ = []
        for dy in np.linspace(-fw / 2, fw / 2, 5):
            for dz in np.linspace(-fh / 2, fh / 2, 5):
                h_ = bvh.ray_cast(Vector((9 * sx, yc_ + dy, SPEC["c8_z"] + dz)), Vector((-sx, 0, 0)))
                if h_[0] is not None:
                    pts_.append(np.array(h_[0])); onplate.append(hpid.data[h_[2]].value in copper)
        pts_ = np.array(pts_); c_ = Vector(pts_.mean(0)); _, _, vt_ = np.linalg.svd(pts_ - pts_.mean(0)); Nf = Vector(vt_[2])
        if Nf.x * sx < 0:
            Nf = -Nf
        N, U, Rt = frame_of(Nf, Vector((0, 0, 1)))
        lo, hi = hull_range(c_, N, U, Rt, fw / 2 + 0.12, fh / 2 + 0.12, n=7)
        solid(bmq, octagon(fw + 0.24, fh + 0.24, 0.12), c_, N, U, Rt, hi + 0.05, lo - 0.04)     # small copper plaque (no copper hull here)
        solid(bms, _aff.scale(SIG, fh, fh, origin=(0, 0)), c_, N, U, Rt, hi + 0.065, hi + 0.04)
    plq = new_obj("FlankPlaques", bmq, [M_CU]); smooth_by_angle(plq.data, 30)
    sg = new_obj("Emblem", bms, [M_SIG_DK]); smooth_by_angle(sg.data, 30)
    print("flank sigils: share of their area on copper plates", round(sum(onplate) / max(len(onplate), 1), 2), flush=True)
    parts += [("FlankPlaques", "modelled", "-", "two small bright-copper plaques behind the figure-8s"),
              ("Emblem", "modelled", "-", "two small dark hammer sigils on the plaques")]
print("emblem placement:", place, flush=True)


# ------------------------------------------------------------------ v7.5 components: a few big parts, each in one material
# suspensor (hover unit): a short wide drum stack under the cut chin, with a softly glowing ember ring
bml2 = bmesh.new()                                         # v7.7: front ember lights carried by the lower component (A-C: the chin is gone)


def add_light(bm_, p, n, r):
    """an ember lens in a steel rim, facing n (material 0 rim, 1 lens)"""
    cyl(bm_, p - n * 0.1, n, r * 1.3, r * 1.22, 0.16, SPEC["seg_light"])
    le_ = cyl(bm_, p - n * 0.04, n, r, r * 0.8, 0.16, SPEC["seg_light"])
    for f in {f for v in le_["verts"] for f in v.link_faces}:
        f.material_index = 1


def oct_prism(bm_, cx, cy, z0, z1, hx0, hy0, hx1, hy1, ch, mi):
    """octagon-section frustum: bottom z0 (half sizes hx0, hy0) to top z1 (hx1, hy1), corners chamfered by ch x the smaller half size"""
    def ring(z, hx, hy):
        c = ch * min(hx, hy)
        pts = [(hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy), (hx - c, -hy), (hx, -hy + c)]
        return [bm_.verts.new((cx + x, cy + y, z)) for x, y in pts]
    b_ = ring(z0, hx0, hy0); t_ = ring(z1, hx1, hy1); fs = [bm_.faces.new(t_), bm_.faces.new(b_)]
    for i in range(8):
        fs.append(bm_.faces.new((b_[i], b_[(i + 1) % 8], t_[(i + 1) % 8], t_[i])))
    bm_.normal_update(); cc_ = Vector((cx, cy, (z0 + z1) / 2))
    for f in fs:
        f.material_index = mi
        if f.normal.dot(f.calc_center_median() - cc_) < 0:
            f.normal_flip()
    return fs


if HOVER and SPEC["lower"] in ("drum", "short"):
    cxh, cyh, hz, rr_ = HOVER[:4]; seg = SPEC["seg_drum"] + 4; up = Vector((0, 0, 1))
    if SPEC["lower"] == "drum":
        Rh = SPEC["hover_r"]
        stack = [  # (height, r_top, r_bottom, material index)  top to bottom; the first drum starts inside the hull
            (0.40, Rh * 0.94, Rh, 0),                       # upper drum, gunmetal (a plain round drum: the chin is a long wedge, so it is not sized from it)
            (0.10, Rh * 1.06, Rh * 1.06, 1),                # steel collar
            (0.12, Rh * 1.08, Rh * 1.08, 2),                # ember suspensor ring (emissive)
            (0.10, Rh * 1.06, Rh * 1.06, 1),                # steel collar
            (0.30, Rh * 0.92, Rh * 0.86, 3),                # lower drum, dark gunmetal
            (0.10, Rh * 0.58, Rh * 0.52, 1)]                # steel foot cap
    else:                                                   # A: a wide drum directly under the main body, no shaft
        Rh = SPEC["short_r"]
        stack = [(0.90, Rh * 0.97, Rh, 0), (0.12, Rh * 1.04, Rh * 1.04, 1), (0.16, Rh * 1.06, Rh * 1.06, 2), (0.12, Rh * 1.04, Rh * 1.04, 1),
                 (0.85, Rh * 0.95, Rh * 0.85, 3), (0.40, Rh * 0.62, Rh * 0.52, 1)]
        for a_ in (-0.5, 0.5):                              # front ember lights on the upper drum
            n_ = Vector((math.sin(a_), -math.cos(a_), 0.0)); add_light(bml2, Vector((cxh, cyh, hz - 0.3)) + n_ * (Rh * 0.985), n_, 0.2)
    bmh_ = bmesh.new(); z_ = hz + 0.15
    for hgt, r0_, r1_, mi in stack:
        # cyl grows along +axis from p0: build downwards by starting at the bottom and pointing up
        res_ = cyl(bmh_, Vector((cxh, cyh, z_ - hgt)), up, r1_, r0_, hgt, seg)
        for f in {f for v in res_["verts"] for f in v.link_faces}:
            f.material_index = mi
        z_ -= hgt
    hov = new_obj("Suspensor", bmh_, [M_GUN, M_STEEL if SPEC["steel"] else M_GUN, M_RING, M_GUN_D]); smooth_by_angle(hov.data, 40)
    parts.append(("Suspensor", "modelled", "-", ("A: wide drum stack under the main body" if SPEC["lower"] == "short" else "hover unit: stacked drums")
                  + " (gunmetal, steel collars, dark lower drum, steel foot) with an ember ring"))


def grille_obj(name, O, N, U, Rt, w, h, lohi=None):
    """a dark vent plate, slightly proud, slats painted (attribute 'gril' = position along its length in slat pitches)"""
    lo, hi = lohi if lohi else hull_range(O, N, U, Rt, w / 2, h / 2, n=7)
    bmg_ = bmesh.new(); solid(bmg_, octagon(w, h, 0.03), O, N, U, Rt, hi + 0.02, lo - 0.03)
    g_ = new_obj(name, bmg_, [M_GRILLE]); smooth_by_angle(g_.data, 30)
    at_ = g_.data.color_attributes.new("gril", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(g_.data.vertices):
        q = v.co - O; at_.data[i].color = (q.dot(Rt) / 0.085, q.dot(U) / h + 0.5, 0.0, 1.0)
    return g_


gnt_ = M_GRILLE.node_tree; gb_ = gnt_.nodes["Principled BSDF"]
ga_ = gnt_.nodes.new("ShaderNodeAttribute"); ga_.attribute_name = "gril"; gs_ = gnt_.nodes.new("ShaderNodeSeparateColor")
gnt_.links.new(ga_.outputs["Color"], gs_.inputs[0])
gf_ = gnt_.nodes.new("ShaderNodeMath"); gf_.operation = "FRACT"; gnt_.links.new(gs_.outputs["Red"], gf_.inputs[0])
gt_ = gnt_.nodes.new("ShaderNodeMath"); gt_.operation = "GREATER_THAN"; gt_.inputs[1].default_value = 0.5; gnt_.links.new(gf_.outputs[0], gt_.inputs[0])
gm_ = gnt_.nodes.new("ShaderNodeMix"); gm_.data_type = "RGBA"; gnt_.links.new(gt_.outputs[0], gm_.inputs["Factor"])
gm_.inputs["A"].default_value = (0.006, 0.006, 0.006, 1); gm_.inputs["B"].default_value = (0.05, 0.048, 0.045, 1)   # slot / slat
gnt_.links.new(gm_.outputs["Result"], gb_.inputs["Base Color"]); gb_.inputs["Metallic"].default_value = 0.5; gb_.inputs["Roughness"].default_value = 0.55
ngr = 0
if HOVER and SPEC["lower"] == "block":                      # B: a brushed-steel machinery block, big side and rear grilles, ember band at its base
    cxh, cyh, hz, rr_, hxs, hys = HOVER; hx_ = max(1.35, hxs * 1.15); hy_ = max(1.5, hys * 0.9); bh = SPEC["block_h"]
    bmk = bmesh.new(); zt_ = hz + 0.15; zb_ = zt_ - bh
    oct_prism(bmk, cxh, cyh, zb_, zt_, hx_, hy_, hx_, hy_, 0.28, 0)                                       # the block (steel)
    oct_prism(bmk, cxh, cyh, zb_ - 0.17, zb_, hx_ * 1.04, hy_ * 1.03, hx_ * 1.04, hy_ * 1.03, 0.28, 1)    # ember band
    oct_prism(bmk, cxh, cyh, zb_ - 0.6, zb_ - 0.17, hx_ * 0.66, hy_ * 0.66, hx_ * 0.8, hy_ * 0.8, 0.28, 2)  # dark foot
    blk_ = new_obj("MachineryBlock", bmk, [M_STEEL if SPEC["steel"] else M_GUN, M_RING, M_GUN_D]); smooth_by_angle(blk_.data, 40)
    zg = zb_ + bh * 0.45
    for sx in (1, -1):                                       # two big grilles per side
        for k_, dy in enumerate((-0.42, 0.42)):
            N, U, Rt = frame_of(Vector((sx, 0, 0)), Vector((0, 0, 1)))
            grille_obj(f"BlockGrille_{'R' if sx > 0 else 'L'}{k_}", Vector((cxh + sx * hx_, cyh + dy * hy_, zg)), N, U, Rt, hy_ * 0.62, bh * 0.42, (0.0, 0.0)); ngr += 1
    N, U, Rt = frame_of(Vector((0, 1, 0)), Vector((0, 0, 1)))                                               # one on the rear
    grille_obj("BlockGrille_Rear", Vector((cxh, cyh + hy_, zg)), N, U, Rt, hx_ * 0.9, bh * 0.42, (0.0, 0.0)); ngr += 1
    for sx in (1, -1):                                       # front ember lights, low at the corners (the front stays plain)
        add_light(bml2, Vector((cxh + sx * (hx_ - 0.45), cyh - hy_, zb_ + 0.35)), Vector((0, -1, 0)), 0.2)
    parts.append(("MachineryBlock", "modelled", "-", "B: brushed-steel machinery block under the body, 5 big grilles (sides, rear), ember band at its base, dark foot"))
if HOVER and SPEC["lower"] == "pods":                       # C: four squared armoured suspensor pods set out from the hull on steel struts
    cxh, cyh, hz, rr_, hxs, hys = HOVER; pw, pd, ph = SPEC["pod_size"]
    bmp_ = bmesh.new(); zt_ = hz + SPEC["pod_raise"]; zb_ = zt_ - ph       # pods sit beside the body's lower edge, not under it (hung below they read as legs)
    xs_ = hxs + 0.4 + pw / 2
    for sx in (1, -1):
        for k_, py in enumerate((cyh - hys * 0.72, cyh + hys * 1.2)):     # in front of and behind the guns, clear of the figure-8s
            px = cxh + sx * xs_
            oct_prism(bmp_, px, py, zb_ + 0.45, zt_ - 0.2, pw / 2 * 0.92, pd / 2 * 0.92, pw / 2, pd / 2, 0.22, 0)           # armour shell
            oct_prism(bmp_, px, py, zt_ - 0.2, zt_, pw / 2 * 0.98, pd / 2 * 0.98, pw / 2 * 0.86, pd / 2 * 0.86, 0.22, 1)   # steel cap
            oct_prism(bmp_, px, py, zb_ + 0.3, zb_ + 0.45, pw / 2 * 0.98, pd / 2 * 0.98, pw / 2 * 0.98, pd / 2 * 0.98, 0.22, 2)  # ember band
            oct_prism(bmp_, px, py, zb_, zb_ + 0.3, pw / 2 * 0.7, pd / 2 * 0.7, pw / 2 * 0.86, pd / 2 * 0.86, 0.22, 3)        # dark foot
            # strut: a steel bar from the pod's inner face into the hull, just above the cut
            xi = px - sx * pw / 2; xo = cxh + sx * max(0.3, hxs - 0.6)            # into the hull above the cut, so it is attached
            ys_ = min(max(py, cyh - hys * 0.7), cyh + hys * 0.7)    # the strut meets the pod where the hull is (rear pods stand behind the hull)
            x0, x1 = sorted((xi, xo)); oct_prism(bmp_, (x0 + x1) / 2, ys_, hz + 0.05, hz + 0.5, (x1 - x0) / 2 + 0.05, 0.26, (x1 - x0) / 2 + 0.05, 0.26, 0.2, 1)
            if k_ == 0:
                add_light(bml2, Vector((px, py - pd / 2, zb_ + ph * 0.62)), Vector((0, -1, 0)), 0.18)      # front ember light on each front pod
    pods_ = new_obj("SuspensorPods", bmp_, [M_GUN, M_STEEL if SPEC["steel"] else M_GUN, M_RING, M_GUN_D]); smooth_by_angle(pods_.data, 40)
    parts.append(("SuspensorPods", "modelled", "-", "C: four squared armoured pods on steel struts, steel caps, ember bands, dark feet"))
if len(bml2.verts):
    ll_ = new_obj("LowerLights", bml2, [M_STEEL if SPEC["steel"] else M_GUN, M_BLUE]); smooth_by_angle(ll_.data, 40)
    parts.append(("LowerLights", "modelled", "-", "front ember lights on the lower component"))
else:
    bml2.free()
if SPEC.get("crest_grilles"):                                 # crest side band only: a row per side, none on the top or the front
    bfaces = [p_ for p_ in hme.polygons if hpid.data[p_.index].value in band]
    yr_ = []
    for sx in (1, -1):                                        # the y range both sides share, so the grilles mirror
        sv = [p_ for p_ in bfaces if p_.normal.x * sx > 0.55 and abs(p_.normal.y) < 0.4 and abs(p_.normal.z) < 0.3]
        if sv:
            ys_ = [hme.vertices[i].co.y for p_ in sv for i in p_.vertices]; yr_.append((min(ys_), max(ys_)))
    Y0, Y1 = (max(r[0] for r in yr_) + 0.45, min(r[1] for r in yr_) - 0.45) if yr_ else (0.0, 0.0)
    for sx in (1, -1):
        sf = [p_ for p_ in bfaces if p_.normal.x * sx > 0.55 and abs(p_.normal.z) < 0.35]   # near-vertical side faces (not the crest's underside)
        if not sf:
            continue
        zc_ = sum(p_.center.z * p_.area for p_ in sf) / sum(p_.area for p_ in sf)
        y0, y1 = Y0, Y1
        n_ = SPEC["crest_grilles"]; L_ = SPEC["grille_len"]
        for k in range(n_):
            yk = y0 + (y1 - y0) * (k + 0.5) / n_
            h_ = (None,)
            for zt_ in np.linspace(9.6, 7.4, 23):                 # highest spot where the surface is near-vertical and faces outwards
                hh_ = bvh.ray_cast(Vector((9 * sx, yk, float(zt_))), Vector((-sx, 0, 0)))
                if hh_[0] is not None and abs(hh_[1].z) < 0.3 and abs(hh_[1].y) < 0.4 and hh_[1].x * sx > 0.6 and hpid.data[hh_[2]].value in band:
                    h_ = hh_; break
            if h_[0] is None:
                print("crest grille", sx, k, "skipped: no near-vertical band surface", flush=True); continue
            Nn = h_[1] if h_[1].x * sx > 0 else -h_[1]                       # lie on the band's own slope (standing them up made them stick out)
            N, U, Rt = frame_of(Nn, Vector((0, 0, 1)))
            grille_obj(f"CrestGrille_{'R' if sx > 0 else 'L'}{k}", h_[0], N, U, Rt, L_, SPEC["grille_h"]); ngr += 1
            print("crest grille", sx, k, "at", [round(c, 2) for c in h_[0]], "normal", [round(c, 2) for c in N],
                  "band z", round(min(p_.center.z for p_ in sf), 2), "-", round(max(p_.center.z for p_ in sf), 2), flush=True)
if SPEC.get("rear_grille"):                                   # the stern: one grille and two small ember lights
    w_, hh_, zr = SPEC["rear_grille"]
    h_ = bvh.ray_cast(Vector((0, 20, zr)), Vector((0, -1, 0)))
    if h_[0] is not None:
        Nn = h_[1] if h_[1].y > 0 else -h_[1]; Nn = (Nn * 0.3 + Vector((0, 1, 0)) * 0.7).normalized()
        N, U, Rt = frame_of(Nn, Vector((0, 0, 1)))
        grille_obj("RearGrille", h_[0], N, U, Rt, w_, hh_); ngr += 1
    bmr = bmesh.new()
    for lx, lz in SPEC.get("rear_lights", []):
        for side in (1, -1):
            h_ = bvh.ray_cast(Vector((side * lx, 20, lz)), Vector((0, -1, 0)))
            if h_[0] is None:
                continue
            nn = h_[1] if h_[1].y > 0 else -h_[1]; nn = (nn * 0.35 + Vector((0, 1, 0)) * 0.65).normalized(); rl = SPEC["rear_light_r"]
            cyl(bmr, h_[0] - nn * 0.1, nn, rl * 1.3, rl * 1.22, 0.16, SPEC["seg_light"])
            le_ = cyl(bmr, h_[0] - nn * 0.04, nn, rl, rl * 0.8, 0.16, SPEC["seg_light"])
            for f in {f for v in le_["verts"] for f in v.link_faces}:
                f.material_index = 1
    if len(bmr.verts):
        rlo = new_obj("RearLights", bmr, [M_STEEL if SPEC["steel"] else M_GUN, M_BLUE]); smooth_by_angle(rlo.data, 40)
        parts.append(("RearLights", "modelled", "-", "two small ember lights on the stern"))
    else:
        bmr.free()
ntile = 0
if SPEC["front"] == "panels":                               # v7.6: a handful of brushed-steel inset tiles (a dark border makes them read inset)
    bmt = bmesh.new(); bmtb = bmesh.new()
    for where, a_, zt_, tw, th in SPEC.get("steel_tiles", []):
        hits = []
        if where == "front":
            h_ = bvh.ray_cast(Vector((a_, -20, zt_)), Vector((0, 1, 0)))
            if h_[0] is not None:
                n_ = h_[1] if h_[1].y < 0 else -h_[1]; hits.append((h_[0], (n_ * 0.5 + Vector((0, -1, 0)) * 0.5).normalized()))
        else:
            for sx in (1, -1):
                h_ = bvh.ray_cast(Vector((9 * sx, a_, zt_)), Vector((-sx, 0, 0)))
                if h_[0] is not None:
                    n_ = h_[1] if h_[1].x * sx > 0 else -h_[1]; hits.append((h_[0], n_))
        for O_, N_ in hits:
            N, U, Rt = frame_of(N_, Vector((0, 0, 1)))
            lo, hi = hull_range(O_, N, U, Rt, tw / 2 + 0.04, th / 2 + 0.04, n=5)
            solid(bmtb, octagon(tw + 0.07, th + 0.07, 0.03), O_, N, U, Rt, hi + 0.006, lo - 0.03)   # dark border
            solid(bmt, octagon(tw, th, 0.02), O_, N, U, Rt, hi + 0.012, hi - 0.01)                # the steel tile
            ntile += 1
    if ntile:
        tb_ = new_obj("TileBorders", bmtb, [M_GUN_D]); smooth_by_angle(tb_.data, 30)
        tl_ = new_obj("SteelTiles", bmt, [M_STEEL]); smooth_by_angle(tl_.data, 30)
        parts.append(("SteelTiles", "modelled", "-", f"{ntile} brushed-steel inset tiles (row of three low on the front, one per flank)"))
    else:
        bmt.free(); bmtb.free()
print("v7.6 steel tiles:", ntile, flush=True)
if ngr:
    parts.append(("Grilles", "modelled", "-", f"{ngr} dark vent grilles (crest sides, stern); slats painted, not modelled"))
print("v7.5 components: hover", bool(HOVER), "grilles", ngr, flush=True)


# ------------------------------------------------------------------ v7.5 hand-painted layer on every non-glowing material (baked into the albedo)
def paint(m):
    nt_ = m.node_tree; b_ = next(n for n in nt_.nodes if n.type == "BSDF_PRINCIPLED")
    if b_.inputs["Emission Strength"].default_value > 0 or any(l.to_socket == b_.inputs["Emission Strength"] for l in nt_.links):
        return False
    lk = next((l for l in nt_.links if l.to_socket == b_.inputs["Base Color"]), None)
    if lk:
        src = lk.from_socket; nt_.links.remove(lk)
    else:
        rgb = nt_.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = tuple(b_.inputs["Base Color"].default_value); src = rgb.outputs[0]
    N_ = lambda t: nt_.nodes.new(t)
    def mr(sock, a, b, c, d, clamp=True):
        n = N_("ShaderNodeMapRange"); n.clamp = clamp; nt_.links.new(sock, n.inputs["Value"])
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value, n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = a, b, c, d
        return n.outputs[0]
    def math_(op, a, b):
        n = N_("ShaderNodeMath"); n.operation = op; n.use_clamp = op in ("MULTIPLY", "ADD")
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                nt_.links.new(x, n.inputs[i])
        return n.outputs[0]
    def noise(scale, detail=3.0):
        tc = N_("ShaderNodeTexCoord"); n = N_("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
        nt_.links.new(tc.outputs["Object"], n.inputs["Vector"]); return n.outputs["Fac"]
    def mix(fac, a, b, mode="MIX"):
        n = N_("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = mode; n.clamp_result = True
        if isinstance(fac, (int, float)):
            n.inputs["Factor"].default_value = fac
        else:
            nt_.links.new(fac, n.inputs["Factor"])
        for sock, x in ((n.inputs["A"], a), (n.inputs["B"], b)):
            if isinstance(x, tuple):
                sock.default_value = x
            else:
                nt_.links.new(x, sock)
        return n.outputs["Result"]
    geo = N_("ShaderNodeNewGeometry"); px = N_("ShaderNodeSeparateXYZ"); nt_.links.new(geo.outputs["Position"], px.inputs[0])
    nx = N_("ShaderNodeSeparateXYZ"); nt_.links.new(geo.outputs["Normal"], nx.inputs[0])
    # 1. lighter top, darker underside (height and facing), plus a soft painted mottle
    light = math_("MULTIPLY", mr(px.outputs["Z"], 0.5, HH * 1.0, 0.72, 1.15, True), mr(nx.outputs["Z"], -1.0, 1.0, 0.78, 1.12))
    light = math_("MULTIPLY", light, mr(noise(0.9), 0.3, 0.7, 0.84, 1.14))            # broad painted mottle
    light = math_("MULTIPLY", light, mr(noise(3.5, 5.0), 0.35, 0.65, 0.92, 1.07))      # and a finer one
    lv = N_("ShaderNodeCombineColor")
    for c in ("Red", "Green", "Blue"):
        nt_.links.new(light, lv.inputs[c])
    col = mix(1.0, src, lv.outputs[0], "MULTIPLY")
    # 2. edges: a bevel-normal probe finds plate edges and band lips; AO splits them into convex (worn, lighter) and concave (seam, darker)
    bev = N_("ShaderNodeBevel"); bev.samples = 8; bev.inputs["Radius"].default_value = 0.1
    dp = N_("ShaderNodeVectorMath"); dp.operation = "DOT_PRODUCT"; nt_.links.new(bev.outputs["Normal"], dp.inputs[0]); nt_.links.new(geo.outputs["Normal"], dp.inputs[1])
    edge = mr(dp.outputs["Value"], 0.995, 0.9, 0.0, 1.0)
    ao = N_("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.6
    convex = math_("MULTIPLY", edge, mr(ao.outputs["AO"], 0.7, 0.95, 0.0, 1.0))
    wear = math_("MULTIPLY", convex, mr(noise(7.0, 4.0), 0.3, 0.6, 0.35, 1.0))
    col = mix(math_("MULTIPLY", wear, SPEC["wear"]), col, (0.42, 0.40, 0.37, 1.0), "SCREEN")
    seam = math_("MULTIPLY", edge, mr(ao.outputs["AO"], 0.8, 0.45, 0.0, 1.0))
    col = mix(math_("MULTIPLY", seam, 0.65), col, (0.3, 0.28, 0.27, 1.0), "MULTIPLY")
    # 3. a little grime low down and in crevices
    low = mr(px.outputs["Z"], 0.3, 4.2, 1.0, 0.0)
    g = math_("ADD", math_("MULTIPLY", math_("MULTIPLY", low, mr(noise(2.2, 4.0), 0.4, 0.7, 0.0, 1.0)), SPEC["grime"]),
              mr(ao.outputs["AO"], 0.75, 0.3, 0.0, 0.25))
    col = mix(g, col, tuple(GRIME) + (1.0,))
    nt_.links.new(col, b_.inputs["Base Color"])
    return True


HH = max((o.matrix_world @ v.co).z for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices)
if SPEC.get("paint"):
    # brushed steel: fine streaks along the object's z (painted, not modelled), before the shared layer
    snt = M_STEEL.node_tree; sb_ = snt.nodes["Principled BSDF"]
    stc = snt.nodes.new("ShaderNodeTexCoord"); smp = snt.nodes.new("ShaderNodeMapping"); smp.inputs["Scale"].default_value = (40.0, 40.0, 1.5)
    snt.links.new(stc.outputs["Object"], smp.inputs["Vector"]); snz = snt.nodes.new("ShaderNodeTexNoise"); snz.inputs["Scale"].default_value = 3.0
    snt.links.new(smp.outputs["Vector"], snz.inputs["Vector"])
    smr = snt.nodes.new("ShaderNodeMapRange"); smr.inputs["From Min"].default_value = 0.3; smr.inputs["From Max"].default_value = 0.7
    smr.inputs["To Min"].default_value = 0.85; smr.inputs["To Max"].default_value = 1.12; snt.links.new(snz.outputs["Fac"], smr.inputs["Value"])
    scc = snt.nodes.new("ShaderNodeCombineColor")
    for c in ("Red", "Green", "Blue"):
        snt.links.new(smr.outputs[0], scc.inputs[c])
    smx = snt.nodes.new("ShaderNodeMix"); smx.data_type = "RGBA"; smx.blend_type = "MULTIPLY"; smx.inputs["Factor"].default_value = 1.0
    smx.inputs["A"].default_value = tuple(STEEL) + (1.0,); snt.links.new(scc.outputs[0], smx.inputs["B"]); snt.links.new(smx.outputs["Result"], sb_.inputs["Base Color"])
    done_ = set()
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m and m.name not in done_:
                done_.add(m.name); paint(m)
    print("painted materials:", sorted(m for m in done_ if bpy.data.materials[m].node_tree.nodes.get("Bevel")), flush=True)

# ------------------------------------------------------------------ ground, report
objs = [o for o in bpy.data.objects if o.type == "MESH"]
zmin = min((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
for o in objs:
    o.data.transform(Matrix.Translation((0, 0, -zmin)))
for n_ in SEAM_NODES:                                        # painted seams follow the grounding shift
    n_.inputs[1].default_value -= zmin
pts = [(o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
info = {"size_xyz_m": [round(v, 2) for v in (mx - mn)], "tris": tris, "emblem_place": SPEC["emblem_place"], "front": SPEC["front"], "objects": len(objs), "plates": NR,
        "copper_plates": sorted(copper), "colours": {"copper_0xB26E3C_linear": [round(c, 4) for c in COPPER],
        "gunmetal_0x2B2721_linear": [round(c, 4) for c in GUN], "gunmetal_0x23201C_linear": [round(c, 4) for c in GUN_D]},
        "parts": parts}
bpy.ops.wm.save_as_mainfile(filepath=OUT)
json.dump(info, open(OUT.replace(".blend", ".json"), "w"), indent=1)
print("BUILD_OK", json.dumps({k: v for k, v in info.items() if k != "parts"}))
