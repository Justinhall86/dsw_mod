"""Shared helpers: load a vanilla frigate (baked, textured, mesh units), find its geometry islands, copy islands out."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "gallery", "vehicles", "frigate_reference", "scripts"))
import bpy
import bmesh
import ships as SH

SHIP = {s["key"]: s for s in SH.SHIPS}


def load(key, name=None):
    """Baked, textured donor as ONE object (no yaw beyond ships.py's nose-to--Y, no cdb scale)."""
    s = SHIP[key]
    objs = SH.load_ship(s)
    SH.wire(objs, s, rough_floor=0.3)
    o = objs[0]
    if len(objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for x in objs: x.select_set(True)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.join()
    o.name = name or f"donor_{key}"
    return o


def islands(obj):
    """[[face indices], ...] largest first. Faces are joined when they share a vertex POSITION (HMD meshes are split at UV
    seams); the mesh itself is not touched, so the indices stay valid."""
    me = obj.data
    key = {}
    vid = []
    for v in me.vertices:
        k = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
        vid.append(key.setdefault(k, len(key)))
    parent = list(range(len(key)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for p in me.polygons:
        r0 = find(vid[p.vertices[0]])
        for vi in p.vertices[1:]:
            r = find(vid[vi])
            if r != r0:
                parent[r] = r0
    groups = {}
    for p in me.polygons:
        groups.setdefault(find(vid[p.vertices[0]]), []).append(p.index)
    return sorted(groups.values(), key=lambda g: -len(g))


def extract(obj, face_idx, name):
    """New object holding only these faces of obj (materials/UVs kept)."""
    new = obj.copy(); new.data = obj.data.copy(); new.name = name
    bpy.context.scene.collection.objects.link(new)
    keep = set(face_idx)
    bm = bmesh.new(); bm.from_mesh(new.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
    bm.to_mesh(new.data); bm.free()
    return new


def extract_where(obj, pred, name):
    """New object with the faces for which pred(face_centre, face_normal) is true."""
    idx = [p.index for p in obj.data.polygons if pred(p.center, p.normal)]
    return extract(obj, idx, name)
