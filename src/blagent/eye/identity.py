"""Stable semantic identity: survives renaming, survives parent changes.
It only changes when the geometry itself changes (vertices, edges, modifiers,
collection membership), which is exactly when a re-evaluation is needed.

The identity is a content hash over the shape's structural fingerprint, not its name.
The threaded re-evaluation compares the current fingerprint against the stored one
and reports which parts changed and how."""
from __future__ import annotations

import hashlib, json, math

def fingerprint(mesh: dict) -> dict:
    """mesh: {'n_verts', 'n_edges', 'n_faces', 'bounds', 'modifier_kinds', 'material'}
    Returns a stable dict whose 'id' is the SHA-1 of its normalised JSON.
    Renaming the object, moving it, re-parenting it, none of these appear here.
    Only changing the actual geometry (vertex counts, bounds beyond scale,
    modifier types, material) changes the id."""
    key = json.dumps({
        "nv": mesh.get("n_verts", 0),
        "ne": mesh.get("n_edges", 0),
        "nf": mesh.get("n_faces", 0),
        "b": [round(x, 3) for x in mesh.get("bounds", [0.0] * 6)],
        "m": sorted(mesh.get("modifiers", [])),
        "mat": mesh.get("material", ""),
    }, sort_keys=True)
    return {"id": hashlib.sha1(key.encode()).hexdigest()[:16], "key": key}

def semantic_role(mesh: dict, context: dict) -> dict:
    """Guess what a part is from its geometry and surroundings, without trusting its name.
    context: {'floor_z', 'n_parts', 'siblings'}. Returns a small stable dict the
    digest can print next to the part. This is the 'what is this in real life' read."""
    b = mesh.get("bounds", [0.0] * 6)
    lo, hi = b[:3], b[3:6]
    w, d, h = hi[0]-lo[0], hi[1]-lo[1], hi[2]-lo[2]
    vol = w * d * h
    flat  = h < 0.1 * max(w, d) and vol > 0
    tall  = h > 3 * max(w, d)
    roundy = abs(w - d) < 0.15 * max(w, d) and mesh.get("n_faces", 0) < 60
    role = "panel" if flat else ("post" if tall else ("hub" if roundy else "block"))
    # where it sits relative to its siblings
    zs = [s.get("z_c", 0.0) for s in context.get("siblings", [])]
    z_c = (lo[2] + hi[2]) / 2
    rank = sum(1 for z in zs if z < z_c) / max(1, len(zs) - 1) if zs else 0.5
    return {"role": role, "size": [round(w, 3), round(d, 3), round(h, 3)],
            "height_rank": round(rank, 2)}

def diff(prev: dict, now: dict) -> list[dict]:
    """Two fingerprinted part lists -> what moved, what changed geometry, what is new/gone.
    A move changes no id; a geometry change does. The multi-threaded re-evaluation
    is: for every part whose id changed, re-run semantic_role and the digest for
    that branch only. The list here says exactly which branches those are."""
    prev_ids = {p["fp"]["id"]: p for p in prev}
    now_ids = {p["fp"]["id"]: p for p in now}
    out = []
    for i, p in enumerate(now):
        pid = p["fp"]["id"]
        if pid not in prev_ids:
            out.append({"i": i, "kind": "new", "name": p.get("name", "?")})
        else:
            moved = p.get("pos") and prev_ids[pid].get("pos") and p["pos"] != prev_ids[pid]["pos"]
            out.append({"i": i, "kind": "moved" if moved else "unchanged",
                       "name": p.get("name", "?"), "id": pid})
    for pid in prev_ids:
        if pid not in now_ids:
            out.append({"kind": "gone", "name": prev_ids[pid].get("name", "?"), "id": pid})
    return out
