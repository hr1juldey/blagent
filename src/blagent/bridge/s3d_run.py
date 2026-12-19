"""Run a sand3d program inside Blender and say what it built.

Runs under Blender's own Python (bpy only; no blagent imports), so the same
file serves the live bridge (script.run) and a fresh headless process
(``blender -b --python s3d_headless.py --``).

The digest follows sand3d's determinism harness: every object the program
made, hashed over its geometry, its placement, its named attributes and, once
a program sets one, its material. Two fresh processes with different hash
seeds must print the same digest; tests/test_s3d_golden.py holds it to the
recorded golden file.
"""
from __future__ import annotations

import hashlib
import math
import os
import sys

import bpy

#: Where sand3d lives on this machine; SAND3D_SRC overrides.
DEFAULT_SAND3D_SRC = os.path.expanduser("~/Documents/code/sand3d/src")


def _sand3d(src: str | None = None):
    src = src or os.environ.get("SAND3D_SRC", DEFAULT_SAND3D_SRC)
    if not os.path.isdir(os.path.join(src, "sand3d")):
        raise FileNotFoundError(f"sand3d source not found at {src} (set SAND3D_SRC)")
    if src not in sys.path:
        sys.path.insert(0, src)
    import sand3d  # noqa: E402
    return sand3d


def _r(values, nd=5):
    return [round(float(v), nd) for v in values]


def _object_digest(ob) -> str:
    h = hashlib.sha256()
    h.update(f"{ob.name}|{ob.type}".encode())
    h.update(str([_r(row) for row in ob.matrix_world]).encode())
    me = getattr(ob, "data", None)
    if ob.type == "MESH" and me is not None:
        h.update(str([tuple(_r(v.co)) for v in me.vertices]).encode())
        h.update(str([tuple(p.vertices) for p in me.polygons]).encode())
        h.update(str([tuple(e.vertices) for e in me.edges]).encode())
        for attr in sorted(me.attributes, key=lambda a: a.name):
            if attr.name.startswith(".") or attr.name == "position":   # bpy's own: no program writes them
                continue
            h.update(f"attr:{attr.name}:{attr.domain}:{attr.data_type}".encode())
            try:
                h.update(str([tuple(_r(d.values())) if hasattr(d, "values") else _r([d.value])[0] for d in attr.data]).encode())
            except Exception:  # noqa: BLE001 - an attribute shape bpy cannot list: its name still counts
                pass
        for mat in me.materials:  # only once a program sets a material: no other digest moves
            if mat is not None:
                h.update(f"material:{mat.get('s3d_material')}:{mat.name}".encode())
    if "s3d_material" in ob:
        h.update(f"tag:{ob['s3d_material']}".encode())
    if "s3d~joints" in ob:            # only once a program declares a joint; pose() writes here, not to the transform
        from sand3d.joints import digest_text
        h.update(f"joints:{digest_text(ob)}".encode())
    return h.hexdigest()


def digest(objects=None) -> str:
    """sha256 over every object given (default: the whole scene), 16 hex."""
    obs = list(bpy.data.objects) if objects is None else list(objects)
    h = hashlib.sha256("\n".join(sorted(_object_digest(o) for o in obs)).encode())
    return h.hexdigest()[:16]


def _mesh_health(ob) -> dict:
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonmanifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    volume = 0.0
    try:
        volume = bm.calc_volume(signed=True)
    except Exception:  # noqa: BLE001
        pass
    out = {"boundary_edges": boundary, "nonmanifold_edges": nonmanifold, "loose_verts": loose,
           "volume_mm3": round(volume, 3), "solid": boundary == 0 and nonmanifold == 0 and volume > 0.0}
    bm.free()
    return out


def run_program(path: str, call: str | None = None, src: str | None = None, keep: bool = True) -> dict:
    """Execute one function of a sand3d program file. Reports what it built.

    The program's head is `call`, else the function named like the file,
    else the last top-level def (a program is written detail-first, head last).
    """
    s3d = _sand3d(src)
    path = os.path.abspath(path)
    ns = {"__name__": os.path.splitext(os.path.basename(path))[0], "__file__": path}
    code = compile(open(path, encoding="utf-8").read(), path, "exec")
    before = set(bpy.data.objects)
    exec(code, ns)  # noqa: S102 - the program is the point of the call
    import types
    defs = [k for k, v in ns.items() if isinstance(v, types.FunctionType) and v.__module__ == ns["__name__"]]
    stem = os.path.splitext(os.path.basename(path))[0]
    if call is None:
        call = stem if stem in ns else defs[-1]
    returned = ns[call]()  # type: ignore[operator]  # the head function of the program
    made = [o for o in bpy.data.objects if o not in before]
    made.sort(key=lambda o: o.name)
    meshes = [o for o in made if o.type == "MESH"]
    out = {
        "program": os.path.relpath(path),
        "call": call,
        "sand3d": getattr(s3d, "__version__", "?"),
        "bpy": bpy.app.version_string,
        "digest": digest(made) if made else "error:nothing-built",
        "objects": [(o.name, o.type, len(o.data.vertices) if o.type == "MESH" else None) for o in made],
        "returned": getattr(returned, "name", None) if returned is not None else None,
        "health": {o.name: _mesh_health(o) for o in meshes},
    }
    out["solid"] = all(h["solid"] for h in out["health"].values()) if out["health"] else False
    if not keep:
        for o in made:
            bpy.data.objects.remove(o, do_unlink=True)
        out["removed"] = len(made)
    return out
