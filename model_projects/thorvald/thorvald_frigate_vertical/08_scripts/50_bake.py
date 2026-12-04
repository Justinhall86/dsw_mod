"""Bake the built frigate into ONE mesh with ONE material and a vanilla-style texture set, then export FBX.

    <bpy python> 50_bake.py -- <built.blend> <out.blend> [size=1024] [variant out dir]

Writes 04_textures/Thorvald_FrigateV_{Albedo,MetallicGlossAOEmiss,Normal}.png (vanilla frigate layout: MGAO = R metallic,
G gloss, B ambient occlusion, A emissive mask), the baked .blend (textures packed), 05_fbx_export/Thorvald_FrigateV.fbx
(static, unrigged: rig 15 / Kraken comes later) and a json with sizes and counts. Cycles CPU.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1]); SIZE = int(argv[2]) if len(argv) > 2 else 1024
import bpy

bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 32
sc.render.bake.margin = 8
# optional 4th argument: an output folder for a variant (textures, FBX and nothing else go there instead of 04_textures / 05_fbx_export)
VAR = os.path.abspath(argv[3]) if len(argv) > 3 else None
TEX = os.path.join(VAR, "textures") if VAR else os.path.join(PROJ, "04_textures"); os.makedirs(TEX, exist_ok=True)

# 1) every image texture in a donor material reads that donor's own UVs explicitly (the join merges UV layers)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
for o in objs:
    own = [uv.name for uv in o.data.uv_layers if uv.name != "proj_front"]
    for sl in o.material_slots:
        m = sl.material
        if m is None or m.get("_uv_fixed"):
            continue
        for n in list(m.node_tree.nodes):
            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].is_linked and own:
                uvn = m.node_tree.nodes.new("ShaderNodeUVMap"); uvn.uv_map = own[0]
                m.node_tree.links.new(uvn.outputs["UV"], n.inputs["Vector"])
        m["_uv_fixed"] = True
# all donor UV layers to one name, so they survive the join as one layer
for o in objs:
    for uv in o.data.uv_layers:
        if uv.name != "proj_front":
            uv.name = "donorUV"
for m in bpy.data.materials:
    for n in m.node_tree.nodes if m.use_nodes else []:
        if n.type == "UV_MAP" and n.uv_map not in ("proj_front", ""):
            n.uv_map = "donorUV"

# 2) join, new bake UVs
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
ship = bpy.context.view_layer.objects.active; ship.name = "Thorvald_FrigateV"
bake_uv = ship.data.uv_layers.new(name="UVMap")
ship.data.uv_layers.active = bake_uv
bake_uv.active_render = True
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
bpy.ops.uv.pack_islands(rotate=True, margin=0.004)          # tighter packing: more texels per metre
bpy.ops.object.mode_set(mode="OBJECT")


def new_img(name, alpha=False, noncolor=False):
    img = bpy.data.images.new(name, SIZE, SIZE, alpha=alpha, float_buffer=False)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def set_target(img):
    for sl in ship.material_slots:
        nt = sl.material.node_tree
        n = nt.nodes.get("_bake_target") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "_bake_target"; n.image = img
        nt.nodes.active = n


def emit_bake(img, socket_name, scalar_fn=None):
    """Route a Principled input (its link or its value) into an Emission shader and bake EMIT."""
    saved = []
    for sl in ship.material_slots:
        nt = sl.material.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        old = [l.from_socket for l in nt.links if l.to_node == out and l.to_socket.name == "Surface"]
        em = nt.nodes.new("ShaderNodeEmission"); em.name = "_bake_em"
        inp = b.inputs[socket_name]
        src = next((l.from_socket for l in nt.links if l.to_socket == inp), None)
        if scalar_fn:
            src = scalar_fn(nt, b, src, inp)
        if src is not None:
            nt.links.new(src, em.inputs["Color"])
        else:
            v = inp.default_value
            em.inputs["Color"].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        saved.append((nt, out, old, em))
    set_target(img)
    bpy.ops.object.bake(type="EMIT")
    for nt, out, old, em in saved:
        nt.nodes.remove(em)
        if old:
            nt.links.new(old[0], out.inputs["Surface"])


def as_value(nt, b, src, inp):
    if src is None:
        return None
    return src                                        # a float output connects to Color as grey


def emission_mask(nt, b, src, inp):
    """Glow mask for MGAO alpha = clamp(strength x 0.6) x clamp(brightness (HSV value) of the emission colour x 2).
    Fixed 2026-12-02 (v7): the first Math node's second input was never set (default 0.5), so the mask came out as the
    colour's luminance and low-luminance glows (copper) nearly vanished."""
    es = b.inputs["Emission Strength"]; ec = b.inputs["Emission Color"]
    s_src = next((l.from_socket for l in nt.links if l.to_socket == es), None)
    c_src = next((l.from_socket for l in nt.links if l.to_socket == ec), None)
    m = nt.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY"; m.use_clamp = True; m.inputs[1].default_value = 0.6
    if s_src: nt.links.new(s_src, m.inputs[0])
    else: m.inputs[0].default_value = es.default_value
    hsv = nt.nodes.new("ShaderNodeSeparateColor"); hsv.mode = "HSV"
    if c_src: nt.links.new(c_src, hsv.inputs[0])
    else: hsv.inputs[0].default_value = ec.default_value
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.use_clamp = True; m2.inputs[1].default_value = 2.0
    nt.links.new(hsv.outputs["Blue"], m2.inputs[0])
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"; m3.use_clamp = True
    nt.links.new(m.outputs[0], m3.inputs[0]); nt.links.new(m2.outputs[0], m3.inputs[1])
    return m3.outputs[0]


def gloss(nt, b, src, inp):
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    if src: nt.links.new(src, inv.inputs[1])
    else: inv.inputs[1].default_value = inp.default_value
    return inv.outputs[0]


albedo = new_img("Thorvald_FrigateV_Albedo")
sc.cycles.samples = 128                               # v7.5: the painted layer (AO and bevel probes) needs more samples than a flat colour
emit_bake(albedo, "Base Color")
sc.cycles.samples = 32
metal = new_img("bake_metal", noncolor=True); emit_bake(metal, "Metallic", as_value)
gl = new_img("bake_gloss", noncolor=True); emit_bake(gl, "Roughness", gloss)
emis = new_img("bake_emis", noncolor=True); emit_bake(emis, "Emission Strength", emission_mask)
ao = new_img("bake_ao", noncolor=True); set_target(ao)
sc.cycles.samples = 64
bpy.ops.object.bake(type="AO")
normal = new_img("Thorvald_FrigateV_Normal", noncolor=True); set_target(normal)
bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")

# 3) pack MGAO (R metal, G gloss, B AO, A emissive) and save PNGs
import numpy as np
def px(img):
    return np.array(img.pixels[:], dtype=np.float32).reshape(SIZE, SIZE, 4)
mg = np.stack([px(metal)[..., 0], px(gl)[..., 0], px(ao)[..., 0], px(emis)[..., 0]], axis=-1)
mgao = new_img("Thorvald_FrigateV_MetallicGlossAOEmiss", alpha=True, noncolor=True)
mgao.pixels[:] = mg.ravel()
paths = {}
for img in (albedo, mgao, normal):
    p = os.path.join(TEX, img.name + ".png"); img.filepath_raw = p; img.file_format = "PNG"; img.save(); paths[img.name] = p

# 4) one material, one UV map
for uv in [u for u in ship.data.uv_layers if u.name != "UVMap"]:
    ship.data.uv_layers.remove(uv)
mat = bpy.data.materials.new("Thorvald_FrigateV"); nt = mat.node_tree; b = nt.nodes["Principled BSDF"]
def tex(img, cs):
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = img; img.colorspace_settings.name = cs; return n
ta, tm, tn = tex(albedo, "sRGB"), tex(mgao, "Non-Color"), tex(normal, "Non-Color")
nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tm.outputs["Color"], sep.inputs[0])
nt.links.new(sep.outputs["Red"], b.inputs["Metallic"])
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
nt.links.new(sep.outputs["Green"], inv.inputs[1]); nt.links.new(inv.outputs[0], b.inputs["Roughness"])
nmn = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tn.outputs["Color"], nmn.inputs["Color"]); nt.links.new(nmn.outputs["Normal"], b.inputs["Normal"])
em = nt.nodes.new("ShaderNodeMix"); em.data_type = "RGBA"; em.blend_type = "MULTIPLY"; em.inputs["Factor"].default_value = 1.0
nt.links.new(ta.outputs["Color"], em.inputs["A"]); nt.links.new(tm.outputs["Alpha"], em.inputs["B"])
nt.links.new(em.outputs["Result"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.5
ship.data.materials.clear(); ship.data.materials.append(mat)
for p in ship.data.polygons:
    p.material_index = 0
for m in [m for m in bpy.data.materials if m != mat and m.users == 0]:
    bpy.data.materials.remove(m)
for img in [i for i in bpy.data.images if i.name.startswith("bake_")]:
    bpy.data.images.remove(img)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
fbx = os.path.join(VAR, "fbx", "Thorvald_FrigateV.fbx") if VAR else os.path.join(PROJ, "05_fbx_export", "Thorvald_FrigateV.fbx"); os.makedirs(os.path.dirname(fbx), exist_ok=True)
bpy.ops.object.select_all(action="DESELECT"); ship.select_set(True)
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_unit_scale=True, path_mode="COPY", embed_textures=False)
vs = [v.co for v in ship.data.vertices]
size = [round(max(v[i] for v in vs) - min(v[i] for v in vs), 2) for i in range(3)]
info = {"size_xyz_m": size, "tris": sum(len(p.vertices) - 2 for p in ship.data.polygons), "verts": len(vs), "materials": 1,
        "textures": {k: os.path.relpath(v, PROJ) for k, v in paths.items()}, "texture_size": SIZE, "fbx": os.path.relpath(fbx, PROJ)}
json.dump(info, open(OUT.replace(".blend", ".json"), "w"), indent=1)
print("BAKE_OK", json.dumps(info))
