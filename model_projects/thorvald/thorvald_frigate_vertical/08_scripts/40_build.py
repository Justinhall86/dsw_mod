"""Build the vertical Thorvald frigate: concept-shaped hull + vanilla parts, repainted. Live materials (bake is 50_bake.py).

    FRIG_WORK=<scratch with fbx/> <bpy python> 40_build.py -- <out.blend> [spec.json]

Axes: x = width, y = length (nose / front face to -Y), z = up, bottom at z = 0, metres at in-game size.
Every part placement is in SPEC below (or a spec.json that overrides keys), so passes are easy to compare.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import donors as DN

PROJ = os.path.dirname(HERE)
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0])
SPEC = {
    "hull_obj": os.path.join(PROJ, "03_blender", "hull", "body_hull.obj"),
    "hull_tris": 1400, "planar_deg": 12,
    # v6: plates, crest overhang, side backplates, chin rib (0 / None switches each off)
    "plate_inset": 0.13, "plate_raise": 0.06, "plate_min_area": 0.3, "rim_value": 4.2, "edge_amount": 0.2,
    "crest_back": 0.7, "crest_up": 0.2, "crest_from_z": 7.3,
    "backplate_island": 11, "backplate_scale": 2.1, "backplate_out": -0.22,
    "rib_island": 8, "rib_thick": 1.3, "rib_out": 0.06,                 # decimate target: big facets like the concept
    "hull_scale": [1.0, 1.0, 1.0],
    # palette (linear RGB): dark neutral hull, light value range; accents
    "hull_dark": [0.028, 0.031, 0.036], "hull_light": [0.20, 0.21, 0.23],
    "teal": [0.05, 0.75, 0.62], "blue": [0.10, 0.45, 1.0],
    # housings: two Monument rings per side, stacked ("8"), caps inside
    "ring_island": 5, "ring_scale": 1.1, "cap_island": 7, "cap_scale": 0.9,
    "housing_z": [6.05, 4.85], "housing_y": 0.15, "housing_out": 0.42,
    # cannons: Overlord round barrels, pointing forward from each ring
    "cannon_islands": [2, 3, 4, 2], "cannon_scale": 0.55, "cannon_forward": 0.55,
    # panel: Kraken hex top plateau, on the upper front face
    "panel_z": 8.05, "panel_width": 2.0, "panel_push": 0.04,
    # lights: Overlord plates with a round light (red -> blue)
    "light_islands": [9, 10], "light_scale": 0.55, "lights": [[1.15, 2.55, "front-side"]],
    # chin: Monument cone under the tapering lower body
    "chin_island": 3, "chin_scale": 0.75,
}
if len(argv) > 1:
    SPEC.update(json.load(open(argv[1])))


# ------------------------------------------------------------------ helpers
def lin(c):
    return (c[0], c[1], c[2], 1.0)


def recolour(mat, kind="hull"):
    """Repaint a donor material in place: luminance of its albedo -> dark neutral ramp; red/green/gold hues are gone.
    kind 'light': saturated red pixels become an emissive blue light."""
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    link = next((l for l in nt.links if l.to_node == b and l.to_socket.name == "Base Color"), None)
    if link is None:
        return
    src = link.from_socket
    bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(src, bw.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.02; ramp.color_ramp.elements[0].color = lin(SPEC["hull_dark"])
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = lin(SPEC["hull_light"])
    nt.links.new(bw.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.35
    if kind == "light":
        sep = nt.nodes.new("ShaderNodeSeparateColor"); sep.mode = "HSV"
        nt.links.new(link.from_socket if link.from_socket.node.type == "TEX_IMAGE" else src, sep.inputs[0])
        # red light: saturation high and value high
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
        nt.links.new(sep.outputs["Green"], m1.inputs[0]); nt.links.new(sep.outputs["Blue"], m1.inputs[1])
        g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = 0.35
        nt.links.new(m1.outputs[0], g.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        nt.links.new(g.outputs[0], mix.inputs["Factor"]); nt.links.new(ramp.outputs[0], mix.inputs["A"])
        mix.inputs["B"].default_value = lin(SPEC["blue"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        nt.links.new(mix.outputs["Result"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.0
        em = nt.nodes.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 4.0
        nt.links.new(g.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], b.inputs["Emission Strength"])
    # donor emission (Monument/Overlord MGAO alpha) would glow in faction colours: switch it off
    if kind != "light":
        el = next((l for l in nt.links if l.to_node == b and l.to_socket.name == "Emission Color"), None)
        if el:
            nt.links.remove(el)
        b.inputs["Emission Strength"].default_value = 0.0


def normalise(o):
    """Bake transforms, centre the part at the origin. Returns its size."""
    o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)
    vs = [v.co for v in o.data.vertices]
    mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)])
    o.data.transform(Matrix.Translation(-(mn + mx) / 2))
    return mx - mn


def place(o, scale=1.0, rot=(0, 0, 0), at=(0, 0, 0), mirror_x=False):
    M = Matrix.Translation(Vector(at)) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") \
        @ Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Scale(scale, 4)
    o.data.transform(M)
    if mirror_x:
        o.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
        o.data.flip_normals()


def dup(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name
    bpy.context.scene.collection.objects.link(n)
    return n


def tip_axis(o, axis):
    """+1 if the narrow end of a long part is at +axis, -1 if at -axis (cross-section spread at each end)."""
    vs = [v.co for v in o.data.vertices]
    a = [v[axis] for v in vs]; lo, hi = min(a), max(a); L = hi - lo
    def spread(sel):
        pts = [v for v in vs if sel(v[axis])]
        if not pts:
            return 0
        others = [i for i in range(3) if i != axis]
        return sum(max(p[i] for p in pts) - min(p[i] for p in pts) for i in others)
    return 1 if spread(lambda x: x > hi - 0.15 * L) < spread(lambda x: x < lo + 0.15 * L) else -1


# ------------------------------------------------------------------ hull
DN.SH.reset()
bpy.ops.wm.obj_import(filepath=SPEC["hull_obj"], forward_axis="Y", up_axis="Z")
hull = bpy.context.selected_objects[0]; hull.name = "Hull"
hull.data.transform(Matrix.Diagonal(Vector(SPEC["hull_scale"] + [1])))
bpy.context.view_layer.objects.active = hull
sm = hull.modifiers.new("smooth", "LAPLACIANSMOOTH"); sm.lambda_factor = 0.6; sm.iterations = 6
bpy.ops.object.modifier_apply(modifier=sm.name)
if SPEC.get("crest_back", 0):                          # crest overhang: shear the upper rear back (and a little up)
    z0, top = SPEC.get("crest_from_z", 7.3), max(v.co.z for v in hull.data.vertices)
    for v in hull.data.vertices:
        t = max(0.0, (v.co.z - z0) / max(top - z0, 1e-3))
        w = min(1.0, max(0.0, (v.co.y + 0.6) / 2.2))   # rear half only (nose is -y), front face keeps its slope
        v.co.y += SPEC["crest_back"] * (t ** 1.5) * w
        v.co.z += SPEC.get("crest_up", 0.0) * (t ** 1.5) * w
n0 = len(hull.data.polygons)
dec = hull.modifiers.new("dec", "DECIMATE"); dec.ratio = SPEC["hull_tris"] / n0
bpy.ops.object.modifier_apply(modifier=dec.name)
if SPEC.get("planar_deg", 0):                          # merge nearly coplanar facets into big flat plates, then re-triangulate
    pl = hull.modifiers.new("planar", "DECIMATE"); pl.decimate_type = "DISSOLVE"; pl.angle_limit = math.radians(SPEC["planar_deg"])
    bpy.ops.object.modifier_apply(modifier=pl.name)
    if SPEC.get("plate_inset", 0):                     # big facets become raised plates with a bevelled rim (the concept's armour)
        bmh = bmesh.new(); bmh.from_mesh(hull.data)
        bmesh.ops.connect_verts_concave(bmh, faces=list(bmh.faces))      # concave facets -> convex pieces (insettable)
        bmesh.ops.connect_verts_nonplanar(bmh, angle_limit=math.radians(4), faces=list(bmh.faces))
        def convex_ok(f):
            """Insetting a concave or tiny-edged n-gon throws vertices far out (spikes): only convex faces whose
            centre is at least 3 rim widths from every edge."""
            n = f.normal; vs_ = [l.vert.co for l in f.loops]; k = len(vs_)
            for i in range(k):
                if (vs_[i] - vs_[i - 1]).cross(vs_[(i + 1) % k] - vs_[i]).dot(n) < -1e-6:
                    return False
            c = f.calc_center_median()
            for i in range(k):
                e = vs_[(i + 1) % k] - vs_[i]
                if e.length < 1e-6:
                    return False
                if (c - vs_[i]).cross(e).length / e.length < 3 * SPEC["plate_inset"]:
                    return False
            return True
        _hj = json.load(open(os.path.join(os.path.dirname(SPEC["hull_obj"]), "body_hull.json")))
        _pb = _hj["panel_box_uv"]; _ph = _hj["height_m"]; _pw = _hj["width_m"]
        def on_panel(f):
            """front-facing facets inside the glowing panel's box: no plate rim may cross the panel"""
            c = f.calc_center_median()
            u, v = c.x / _pw + 0.5, 1 - c.z / _ph
            return f.normal.y < -0.25 and _pb[0] - 0.06 < u < _pb[2] + 0.06 and _pb[1] - 0.04 < v < _pb[3] + 0.04
        big = [f for f in bmh.faces if f.calc_area() > SPEC.get("plate_min_area", 0.35) and convex_ok(f) and not on_panel(f)]
        bmh.faces.index_update()
        big_idx = {f.index for f in big}                 # indices now: adding a layer invalidates every BMFace reference
        rim_layer = bmh.faces.layers.int.new("rim")
        bmh.faces.ensure_lookup_table()
        big = [bmh.faces[i] for i in sorted(big_idx)]
        for f in bmh.faces:
            f[rim_layer] = 0
        res = bmesh.ops.inset_individual(bmh, faces=big, thickness=SPEC["plate_inset"], depth=SPEC.get("plate_raise", 0.05),
                                         use_even_offset=False, use_relative_offset=False)
        for f in res["faces"]:                           # the faces the inset created = the rims
            f[rim_layer] = 1
        print("plates inset:", len(big), "rim faces:", len(res["faces"]), "of", len(bmh.faces), flush=True)
        bmh.to_mesh(hull.data); bmh.free()
    tr = hull.modifiers.new("tri", "TRIANGULATE"); bpy.ops.object.modifier_apply(modifier=tr.name)
for p in hull.data.polygons:
    p.use_smooth = False
# ---- hull paint. Vanilla frigates are hand-painted: big plates, soft value gradients, lighter worn edges. So: a dark neutral
# base, highlights on convex facet edges (Cycles pointiness, baked later), a soft top-light gradient, a faint trace of the
# Kraken's plating, and the concept's glowing panel + emblem projected from the front (front_paint.png, R = panel, G = emblem).
hj = json.load(open(os.path.join(os.path.dirname(SPEC["hull_obj"]), "body_hull.json")))
HW, HH = hj["width_m"], hj["height_m"]
from PIL import Image as PImage, ImageDraw as PDraw
pm_img = PImage.open(os.path.join(os.path.dirname(SPEC["hull_obj"]), "panel_mask.png")).convert("L")
fp = PImage.new("RGB", pm_img.size, 0); fp.paste(PImage.merge("RGB", (pm_img, PImage.new("L", pm_img.size, 0), PImage.new("L", pm_img.size, 0))))
bx = hj["panel_box_uv"]; W_, H_ = pm_img.size
emb = PImage.open(os.path.join(PROJ, "04_textures", "emblem_mask.png")).convert("L")
ew = int((bx[2] - bx[0]) * W_ * SPEC.get("emblem_size", 0.95)); eh = ew
ex = int((bx[0] + bx[2]) / 2 * W_ - ew / 2); ey = int((bx[1] + bx[3]) / 2 * H_ - eh / 2 + SPEC.get("emblem_drop", 0.0) * H_)
r_, g_, b_ = fp.split(); g_.paste(emb.resize((ew, eh)), (ex, ey))
fp = PImage.merge("RGB", (r_, g_, b_)); fp_path = os.path.join(PROJ, "04_textures", "front_paint.png"); fp.save(fp_path)
uvp = hull.data.uv_layers.new(name="proj_front")
for poly in hull.data.polygons:
    for li in poly.loop_indices:
        co = hull.data.vertices[hull.data.loops[li].vertex_index].co
        uvp.data[li].uv = (co.x / HW + 0.5, co.z / HH)
import random as _r
_rng = _r.Random(11)
pa = hull.data.color_attributes.new("plate", "FLOAT_COLOR", "FACE")
rim_attr = hull.data.attributes.get("rim")
for i, poly in enumerate(hull.data.polygons):
    v = 1.0 + _rng.uniform(-1, 1) * SPEC.get("plate_variation", 0.22)
    if rim_attr is not None and rim_attr.data[i].value:
        v = SPEC.get("rim_value", 2.6)                 # bevelled rims: lighter, like worn plate edges
    pa.data[i].color = (v, v, v, 1)
hm = bpy.data.materials.new("HullPaint"); nt = hm.node_tree; b = nt.nodes["Principled BSDF"]
geo = nt.nodes.new("ShaderNodeNewGeometry")
pt = nt.nodes.new("ShaderNodeMapRange"); pt.inputs["From Min"].default_value = 0.53; pt.inputs["From Max"].default_value = 0.6
nt.links.new(geo.outputs["Pointiness"], pt.inputs["Value"])
grad = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], grad.inputs[0])
gz = nt.nodes.new("ShaderNodeMapRange"); gz.inputs["From Min"].default_value = 0.0; gz.inputs["From Max"].default_value = HH
nt.links.new(grad.outputs["Z"], gz.inputs["Value"])
base = nt.nodes.new("ShaderNodeMix"); base.data_type = "RGBA"
base.inputs["A"].default_value = lin(SPEC["hull_dark"]); base.inputs["B"].default_value = lin(SPEC.get("hull_mid", [0.06, 0.064, 0.072]))
nt.links.new(gz.outputs[0], base.inputs["Factor"])
attr = nt.nodes.new("ShaderNodeAttribute"); attr.attribute_name = "plate"
platev = nt.nodes.new("ShaderNodeMix"); platev.data_type = "RGBA"; platev.blend_type = "MULTIPLY"; platev.inputs["Factor"].default_value = 1.0
nt.links.new(base.outputs["Result"], platev.inputs["A"]); nt.links.new(attr.outputs["Color"], platev.inputs["B"])
# faint Kraken plating (luminance only) for panel lines
rec = DN.SH.hmd_materials(DN.SHIP["Kraken"])["Mat_Kraken"]
coord = nt.nodes.new("ShaderNodeTexCoord"); mapping = nt.nodes.new("ShaderNodeMapping")
mapping.inputs["Scale"].default_value = (SPEC.get("plating_scale", 0.16),) * 3
nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
def boxtex(path, cs):
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(DN.SH.game_tex(path), check_existing=True)
    t.image.colorspace_settings.name = cs; t.projection = "BOX"; t.projection_blend = 0.3; t.extension = "MIRROR"
    nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"]); return t
alb = boxtex(rec.diffuseTexture, "sRGB"); nrm = boxtex(rec.normalMap, "Non-Color")
bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(alb.outputs["Color"], bw.inputs[0])
det = nt.nodes.new("ShaderNodeMix"); det.data_type = "RGBA"; det.blend_type = "OVERLAY"
det.inputs["Factor"].default_value = SPEC.get("plating_amount", 0.18)
nt.links.new(platev.outputs["Result"], det.inputs["A"]); nt.links.new(bw.outputs[0], det.inputs["B"])
edge = nt.nodes.new("ShaderNodeMix"); edge.data_type = "RGBA"
edge.inputs["B"].default_value = lin(SPEC["hull_light"])
em_ = nt.nodes.new("ShaderNodeMath"); em_.operation = "MULTIPLY"; em_.inputs[1].default_value = SPEC.get("edge_amount", 0.8)
nt.links.new(pt.outputs[0], em_.inputs[0]); nt.links.new(em_.outputs[0], edge.inputs["Factor"])
nt.links.new(det.outputs["Result"], edge.inputs["A"])
# panel + emblem (front projection, only on front-facing faces)
uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "proj_front"
fimg = nt.nodes.new("ShaderNodeTexImage"); fimg.image = bpy.data.images.load(fp_path); fimg.image.colorspace_settings.name = "Non-Color"
fimg.extension = "CLIP"; nt.links.new(uvn.outputs["UV"], fimg.inputs["Vector"])
fsep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(fimg.outputs["Color"], fsep.inputs[0])
facing = nt.nodes.new("ShaderNodeMapRange"); facing.inputs["From Min"].default_value = -0.25; facing.inputs["From Max"].default_value = -0.55
nsep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["True Normal"], nsep.inputs[0])
nt.links.new(nsep.outputs["Y"], facing.inputs["Value"])
pmask = nt.nodes.new("ShaderNodeMath"); pmask.operation = "MULTIPLY"
nt.links.new(fsep.outputs["Red"], pmask.inputs[0]); nt.links.new(facing.outputs[0], pmask.inputs[1])
emask = nt.nodes.new("ShaderNodeMath"); emask.operation = "MULTIPLY"
nt.links.new(fsep.outputs["Green"], emask.inputs[0]); nt.links.new(facing.outputs[0], emask.inputs[1])
tealc = nt.nodes.new("ShaderNodeMix"); tealc.data_type = "RGBA"
tealc.inputs["A"].default_value = lin(SPEC["teal"]); tealc.inputs["B"].default_value = lin(SPEC.get("emblem_colour", [0.6, 1.0, 0.92]))
nt.links.new(emask.outputs[0], tealc.inputs["Factor"])
col = nt.nodes.new("ShaderNodeMix"); col.data_type = "RGBA"
nt.links.new(pmask.outputs[0], col.inputs["Factor"]); nt.links.new(edge.outputs["Result"], col.inputs["A"]); nt.links.new(tealc.outputs["Result"], col.inputs["B"])
nt.links.new(col.outputs["Result"], b.inputs["Base Color"])
nt.links.new(tealc.outputs["Result"], b.inputs["Emission Color"])
es = nt.nodes.new("ShaderNodeMath"); es.operation = "MULTIPLY"; es.inputs[1].default_value = SPEC.get("panel_glow", 1.4)
nt.links.new(pmask.outputs[0], es.inputs[0]); nt.links.new(es.outputs[0], b.inputs["Emission Strength"])
nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = SPEC.get("plating_normal", 0.5)
nt.links.new(nrm.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
mtl = nt.nodes.new("ShaderNodeMath"); mtl.operation = "SUBTRACT"; mtl.inputs[0].default_value = 0.3
nt.links.new(pmask.outputs[0], mtl.inputs[1]); nt.links.new(mtl.outputs[0], b.inputs["Metallic"])
b.inputs["Roughness"].default_value = 0.6
hull.data.materials.append(hm)
bvh = BVHTree.FromObject(hull, bpy.context.evaluated_depsgraph_get())


def surface(origin, direction):
    hit = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    return (hit[0], hit[1]) if hit[0] else (None, None)


parts = []                                            # (object name, donor, island, area) for the parts list

# ------------------------------------------------------------------ donors
mon = DN.load("Monument"); mon_isl = DN.islands(mon)
ovl = DN.load("Overlord"); ovl_isl = DN.islands(ovl)
krk = DN.load("Kraken")
# light plates: their own copy of the Overlord material, repainted with the light rule (red light -> blue)
light_mat = ovl.material_slots[0].material.copy(); light_mat.name = "LightPlate"
recolour(light_mat, "light")
for d in (mon, ovl, krk):
    for s in d.material_slots:
        recolour(s.material)

# housings + cannons, both sides
ring = DN.extract(mon, mon_isl[SPEC["ring_island"]], "ring_src"); rs = normalise(ring)
cap = DN.extract(mon, mon_isl[SPEC["cap_island"]], "cap_src"); normalise(cap)
ring_axis = min(range(3), key=lambda i: rs[i])         # thin axis = ring axis
for k, z in enumerate(SPEC["housing_z"]):
    # hull surface at this height, from the side
    hit, nrm_ = surface((6, SPEC["housing_y"], z), (-1, 0, 0))
    xs = (hit.x if hit else 1.5) + SPEC["housing_out"]
    for side in (1, -1):
        r = dup(ring, f"Housing_{k}_{'R' if side > 0 else 'L'}")
        rot = (0, 0, 90) if ring_axis == 1 else ((0, 90, 0) if ring_axis == 2 else (0, 0, 0))
        place(r, SPEC["ring_scale"], rot, (xs, SPEC["housing_y"], z), mirror_x=side < 0)
        c = dup(cap, f"HousingCap_{k}_{'R' if side > 0 else 'L'}")
        place(c, SPEC["cap_scale"] * SPEC["ring_scale"], rot, (xs - 0.05, SPEC["housing_y"], z), mirror_x=side < 0)
        parts += [(r.name, "Monument", SPEC["ring_island"], "cannon housing ring"), (c.name, "Monument", SPEC["cap_island"], "housing cap")]
        isl = SPEC["cannon_islands"][(k * 2 + (side > 0)) % len(SPEC["cannon_islands"])]
        g = DN.extract(ovl, ovl_isl[isl], f"Cannon_{k}_{'R' if side > 0 else 'L'}"); gs = normalise(g)
        long_ax = max(range(3), key=lambda i: gs[i])
        sgn = tip_axis(g, long_ax)
        # rotate so the narrow (muzzle) end points to -Y
        rot_c = {0: (0, 0, 90 if sgn > 0 else -90), 1: (0, 0, 0 if sgn < 0 else 180), 2: (-90 if sgn > 0 else 90, 0, 0)}[long_ax]
        L = gs[long_ax] * SPEC["cannon_scale"]
        place(g, SPEC["cannon_scale"], rot_c, (xs + 0.05, SPEC["housing_y"] - L / 2 + SPEC["cannon_forward"] * L * 0.2 - 0.1, z), mirror_x=side < 0)
        parts.append((g.name, "Overlord", isl, "twin cannon barrel"))
for o in (ring, cap):
    bpy.data.objects.remove(o, do_unlink=True)

parts.append(("Hull (front panel)", "concept", "front view, projected", "glowing panel + emblem painted where the concept has them"))
parts.append(("Hull (plating)", "Kraken", "albedo/normal, box-projected at low strength", "panel-line detail on the hull"))

# lights
lsrc = [DN.extract(ovl, ovl_isl[i], f"light_src{i}") for i in SPEC["light_islands"]]
for s in lsrc:
    normalise(s)
    s.data.materials.clear(); s.data.materials.append(light_mat)
for li, (lx, lz, _) in enumerate(SPEC["lights"]):
    for side in (1, -1):
        hit, nrm_ = surface((side * lx * 0.6, -8, lz), (0, 1, 0))
        o = dup(lsrc[li % len(lsrc)], f"Light_{li}_{'R' if side > 0 else 'L'}")
        yy = (hit.y if hit else -1) - 0.02
        place(o, SPEC["light_scale"], (0, 0, 90), (side * lx * 0.6, yy, lz))
        parts.append((o.name, "Overlord", SPEC["light_islands"][li % len(lsrc)], "blue light plate"))
for s in lsrc:
    bpy.data.objects.remove(s, do_unlink=True)

# side backplates behind each "8": Overlord curved plate, scaled up, facing outwards
if SPEC.get("backplate_island") is not None:
    bp_src = DN.extract(ovl, ovl_isl[SPEC["backplate_island"]], "bp_src"); bs_ = normalise(bp_src)
    thin = min(range(3), key=lambda i: bs_[i])
    zc = sum(SPEC["housing_z"]) / 2
    hit, _n = surface((6, SPEC["housing_y"], zc), (-1, 0, 0))
    xb = (hit.x if hit else 1.5) + SPEC.get("backplate_out", 0.04)
    for side in (1, -1):
        o = dup(bp_src, f"Backplate_{'R' if side > 0 else 'L'}")
        rot = (0, 0, 90) if thin == 1 else ((0, 90, 0) if thin == 2 else (0, 0, 0))
        place(o, SPEC.get("backplate_scale", 2.5), rot, (xb, SPEC["housing_y"], zc), mirror_x=side < 0)
        parts.append((o.name, "Overlord", SPEC["backplate_island"], "raised side plate behind the cannon housings"))
    bpy.data.objects.remove(bp_src, do_unlink=True)

# chin rib: Cronos dark bar(s) down the front centreline of the lower body, following the surface
if SPEC.get("rib_island") is not None:
    chr_ = DN.load("Chronos"); chr_isl = DN.islands(chr_)
    for s_ in chr_.material_slots:
        recolour(s_.material)
    rib_src = DN.extract(chr_, chr_isl[SPEC["rib_island"]], "rib_src"); rsz = normalise(rib_src)
    long_r = max(range(3), key=lambda i: rsz[i])
    segs = SPEC.get("rib_segments", [[0.9, 2.3], [2.3, 3.8]])
    for k, (za, zb) in enumerate(segs):
        pa_, _ = surface((0, -9, za), (0, 1, 0)); pb_, _ = surface((0, -9, zb), (0, 1, 0))
        if not (pa_ and pb_):
            continue
        d = (pb_ - pa_); L = d.length
        o = dup(rib_src, f"Rib_{k}")
        sc_ = [SPEC.get("rib_thick", 1.3)] * 3; sc_[long_r] = L / rsz[long_r] * 1.08
        o.data.transform(Matrix.Diagonal(Vector(sc_ + [1.0])))          # per-axis: length along the rib, thickness across
        axis = Vector([1.0 if i == long_r else 0.0 for i in range(3)])
        o.data.transform(axis.rotation_difference(d.normalized()).to_matrix().to_4x4())
        o.data.transform(Matrix.Translation((pa_ + pb_) / 2 + Vector((0, -SPEC.get("rib_out", 0.06), 0))))
        parts.append((o.name, "Chronos", SPEC["rib_island"], "chin rib down the front of the lower body"))
    bpy.data.objects.remove(rib_src, do_unlink=True); bpy.data.objects.remove(chr_, do_unlink=True)

# chin cone
chin = DN.extract(mon, mon_isl[SPEC["chin_island"]], "Chin"); cs_ = normalise(chin)
vs = [v.co for v in hull.data.vertices]; zmin = min(v.z for v in vs)
low = [v for v in vs if v.z < zmin + 0.6]
cy = sum(v.y for v in low) / len(low)
long_ax = max(range(3), key=lambda i: cs_[i]); sgn = tip_axis(chin, long_ax)
rot = {2: (0 if sgn < 0 else 180, 0, 0), 0: (0, 90 if sgn > 0 else -90, 0), 1: (90 if sgn > 0 else -90, 0, 0)}[long_ax]
place(chin, SPEC["chin_scale"], rot, (0, cy, zmin + cs_[long_ax] * SPEC["chin_scale"] * 0.25))
parts.append(("Chin", "Monument", SPEC["chin_island"], "tapering chin tip"))

for d in (mon, ovl, krk):
    bpy.data.objects.remove(d, do_unlink=True)

# housings, caps and barrels: their own lighter repaint (bare metal and rims), so the twin-cannon "8" reads on the dark hull
done = {}
for o in [o for o in bpy.data.objects if o.name.startswith(("Housing", "Cannon", "Backplate", "Rib"))]:
    for sl in o.material_slots:
        m = sl.material
        if m.name not in done:
            c = m.copy(); c.name = m.name + "_metal"
            for n in c.node_tree.nodes:
                if n.type == "VALTORGB":
                    n.color_ramp.elements[0].position = 0.0
                    n.color_ramp.elements[0].color = lin(SPEC.get("metal_dark", [0.11, 0.12, 0.13]))
                    n.color_ramp.elements[1].color = lin(SPEC.get("metal_light", [0.45, 0.47, 0.5]))
                    n.color_ramp.elements[1].position = 0.22
            done[m.name] = c
        sl.material = done[m.name]

# sit on z = 0, report
objs = [o for o in bpy.data.objects if o.type == "MESH"]
zmin = min((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
for o in objs:
    o.data.transform(Matrix.Translation((0, 0, -zmin)))
pts = [(o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
info = {"size_xyz_m": [round(v, 2) for v in (mx - mn)], "tris": tris, "objects": len(objs), "parts": parts}
bpy.ops.wm.save_as_mainfile(filepath=OUT)
json.dump(info, open(OUT.replace(".blend", ".json"), "w"), indent=1)
print("BUILD_OK", json.dumps({k: v for k, v in info.items() if k != "parts"}))
