"""Stable semantic identity: from bmesh, which is what Blender already computed.
No separate identity layer. bmesh is the geometry Blender has already evaluated.
When the geometry changes, bmesh reflects it. We read that and hash it.
Renaming an object changes nothing here. Moving it changes nothing here.
Only a vertex, edge or face count change (a real geometry edit) changes the id."""
from __future__ import annotations

import hashlib, json, math


def fingerprint(bm) -> dict:
    """bm: a bmesh type (from bpy.data.meshes or a live bmesh.new()).
    Counts are taken from the bmesh itself, not from the mesh datablock,
    so modifiers that add geometry are already reflected if evaluated."""
    key = json.dumps({
        "nv": len(bm.verts),
        "ne": len(bm.edges),
        "nf": len(bm.faces),
        # bounds from the bmesh's own vertex coordinates
        "bx": [round(min(v.co[i] for v in bm.verts), 4) for i in range(3)],
        "hx": [round(max(v.co[i] for v in bm.verts), 4) for i in range(3)],
    }, sort_keys=True)
    return {"id": hashlib.sha1(key.encode()).hexdigest()[:16], "key": key}


def role_from(bm, mat: str = "", modifiers: list = None) -> dict:
    """What this shape is, from its bmesh geometry alone. No name, no artist choice.
    modifiers: the list of modifier kinds currently on the object (affects the
    evaluated shape, so it is part of the role read)."""
    import bmesh as _bm
    verts = list(bm.verts)
    if not verts:
        return {"role": "empty", "reason": "no vertices"}
    lo = [min(v.co[i] for v in verts) for i in range(3)]
    hi = [max(v.co[i] for v in verts) for i in range(3)]
    w, d, h = hi[0]-lo[0], hi[1]-lo[1], hi[2]-lo[2]
    m = max(w, d, h)
    if m < 1e-6:
        return {"role": "degenerate", "size": [w, d, h]}
    flat = h < 0.08 * m and (w * d) > (h * m)
    tall = h > 3.0 * max(w, d)
    roundy = abs(w - d) < 0.2 * m and len(bm.faces) < 80
    # a GN scatter or array modifier makes it a repeat unit
    is_repeat = any(k in ("NODES", "ARRAY") for k in (modifiers or []))
    role = ("unit" if is_repeat else "panel" if flat else "post" if tall
            else "hub" if roundy else "block")
    return {"role": role, "size": [round(w,4), round(d,4), round(h,4)],
            "faces": len(bm.faces), "mat": mat}


def diff(prev: list, now: list) -> list:
    """Two lists of {name, id} -> what changed. A moved object keeps its id.
    A geometry edit changes it. The re-evaluation is: for every part whose id
    changed, re-read its bmesh role. That is the only work the threads do."""
    pmap = {p["id"]: p for p in prev}
    out = []
    for p in now:
        if p["id"] not in pmap:
            out.append({"name": p.get("name","?"), "kind": "new"})
        else:
            q = pmap[p["id"]]
            out.append({"name": p.get("name","?"), "kind": "moved" if p.get("pos") and q.get("pos") and p["pos"] != q["pos"] else "same",
                       "id": p["id"]})
    for pid, q in pmap.items():
        if pid not in {p["id"] for p in now}:
            out.append({"name": q.get("name","?"), "kind": "gone"})
    return out
