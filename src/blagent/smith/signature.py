"""Geometry signature, ported from scene_harness v0.4 blender/geometry_signature.py (153 lines; nothing of theirs ran
in Blender, so the port is proved by tests/smith/test_signature.py). One sha256 per object over its EVALUATED geometry:
world-space vertex positions rounded to `digits`, edges, loops, faces, the material index histogram and the named
attribute payload; one sha256 over the scene. Material slots, shader graphs, lights and render settings are excluded,
so a material-only iteration is not reported as geometry drift.

Difference from v0.4, which hashes the mesh in index order ("index-order sensitive"): bpy 5.3.1's EXACT boolean
does not keep the element order of its result stable, so two identical stairs builds came out with 14 of 70381
vertices permuted (positions and attributes equal as multisets) and v0.4's digest called them different. The
signature here is CANONICAL-order: vertices sorted by rounded position then attribute values, edges and faces remapped
to that order, each edge and face written from its smallest vertex and sorted, so it reads geometry, topology and
attribute values and ignores the order the evaluator emitted them in."""
from __future__ import annotations

import hashlib
import json
from typing import Any

import bpy
import numpy as np

SCHEMA_VERSION = 1
DIGITS = 6                                              # 1e-6 m: below the stairs' 2 mm chips, above float noise
_SKIP_TYPES = {"EMPTY", "LIGHT", "CAMERA", "SPEAKER"}  # no geometry to sign
_ATTRIBUTE_ACCESSORS = {                                # the property foreach_get reads per attribute data type (bpy 5.3.1)
    "FLOAT": "value",
    "INT": "value",
    "BOOLEAN": "value",
    "FLOAT_VECTOR": "vector",
    "FLOAT2": "vector",
    "FLOAT_COLOR": "color",
    "BYTE_COLOR": "color",
    "STRING": "value",
}
_IGNORED_ATTRIBUTES = {"material_index"}                # enters as the histogram, never as a face list
_LOOP_INDEX_ATTRIBUTES = {".corner_vert": "vertex", ".corner_edge": "edge"}   # builtin indices, remapped below


def stable_fingerprint(payload: Any) -> str:
    """sha256 over the canonical json (sorted keys, no spaces); v0.4's core/signatures.stable_fingerprint"""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
                         default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _width(data_type: str) -> int:
    return 1 if data_type in {"FLOAT", "INT", "BOOLEAN", "STRING"} else (
        2 if data_type == "FLOAT2" else 3 if data_type == "FLOAT_VECTOR" else 4)


def _read_attributes(mesh: bpy.types.Mesh) -> dict[str, dict[str, Any]]:
    """every named attribute as a rounded float array (rows = elements) in the mesh's own element order; a type that
    does not read through its accessor (v0.4's fallback) is recorded by size only"""
    out: dict[str, dict[str, Any]] = {}
    for a in mesh.attributes:
        if a.name in _IGNORED_ATTRIBUTES:
            continue
        rec: dict[str, Any] = {"data_type": a.data_type, "domain": a.domain}
        out[a.name] = rec
        accessor = _ATTRIBUTE_ACCESSORS.get(a.data_type)
        if accessor is None:
            rec.update(size=len(a.data), values_captured=False)
            continue
        try:
            v = np.empty(len(a.data) * _width(a.data_type), dtype=np.float64)
            a.data.foreach_get(accessor, v)
        except (AttributeError, TypeError, RuntimeError, ValueError):
            rec.update(size=len(a.data), values_captured=False)
            continue
        rec["values"] = v.reshape(-1, _width(a.data_type)) if _width(a.data_type) > 1 else v
    return out


def _material_index_histogram(mesh: bpy.types.Mesh) -> dict[str, int]:
    """faces per material slot index, keys ascending; the slots' materials are NOT part of the signature"""
    idx = np.empty(len(mesh.polygons), dtype=np.int64)
    mesh.polygons.foreach_get("material_index", idx)
    keys, counts = np.unique(idx, return_counts=True)
    return {str(int(k)): int(c) for k, c in zip(keys, counts)}


def _canonical_payload(mesh: bpy.types.Mesh, matrix: np.ndarray, digits: int) -> dict[str, Any]:
    """the evaluated mesh in canonical element order: see the module docstring"""
    nv, ne, nf, nl = len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops)
    co = np.empty(nv * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    world = np.round(co.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3], digits)
    attrs = _read_attributes(mesh)
    for r in attrs.values():
        if "values" in r:
            np.round(r["values"], digits, out=r["values"])
    # 1. vertices: sorted by rounded position, ties broken by the vertex's attribute values (x primary: lexsort
    #    reads its last key first, so the columns go in reversed order)
    point = [(name, r) for name, r in sorted(attrs.items()) if r["domain"] == "POINT" and "values" in r]
    key = np.column_stack([world] + [r["values"].reshape(nv, -1) for _, r in point]) if nv else np.zeros((0, 3))
    vorder = np.lexsort(key.T[::-1]) if nv else np.zeros(0, dtype=np.int64)
    vinv = np.empty(nv, dtype=np.int64)
    vinv[vorder] = np.arange(nv)
    for _, r in point:
        r["values"] = r["values"][vorder]
    # 2. edges: both ends in canonical vertex order, each written from its smaller end, sorted
    ev = np.empty(ne * 2, dtype=np.int64)
    mesh.edges.foreach_get("vertices", ev)
    edges = np.sort(vinv[ev].reshape(-1, 2), axis=1)
    eorder = np.lexsort((edges[:, 1], edges[:, 0])) if ne else np.zeros(0, dtype=np.int64)
    edges = edges[eorder]
    einv = np.empty(ne, dtype=np.int64)
    einv[eorder] = np.arange(ne)
    # 3. faces: loops in canonical vertex order, each face rotated to start at its smallest vertex, faces sorted;
    #    `loops` is the canonical loop order (the sorted faces, each rotated), corner attributes take it
    total = np.empty(nf, dtype=np.int64)
    mesh.polygons.foreach_get("loop_total", total)
    lv = np.empty(nl, dtype=np.int64)
    mesh.loops.foreach_get("vertex_index", lv)
    lv = vinv[lv]
    starts = np.concatenate(([0], np.cumsum(total)))
    loops = np.arange(nl, dtype=np.int64)
    if nl:
        face_of = np.repeat(np.arange(nf), total)
        local = np.arange(nl) - starts[face_of]
        first = np.minimum.reduceat(lv, starts[:-1])[face_of]          # each face's smallest vertex
        k = np.minimum.reduceat(np.where(lv == first, local, nl), starts[:-1])   # where it sits in the face
        newpos = starts[face_of] + (local - k[face_of]) % total[face_of]
        loops[newpos] = np.arange(nl)
        lv = lv[loops]
    forder = sorted(range(nf), key=lambda i: lv[starts[i]:starts[i + 1]].tolist()) if nf else []
    loops = loops[np.concatenate([np.arange(starts[i], starts[i + 1]) for i in forder])] if nf else loops
    # 4. the other domains in their canonical order
    for name, r in attrs.items():
        if "values" not in r:
            continue
        v = r["values"]
        if name in _LOOP_INDEX_ATTRIBUTES:                              # the builtin loop -> vertex / edge indices
            v = (vinv if _LOOP_INDEX_ATTRIBUTES[name] == "vertex" else einv)[v.astype(np.int64)]
        if r["domain"] == "EDGE":
            r["values"] = v[eorder]
        elif r["domain"] == "FACE":
            r["values"] = v[forder]
        elif r["domain"] != "POINT":
            r["values"] = v[loops]
    return {
        "geometry_available": True,
        "vertices_world": world[vorder].tolist(),
        "edges": edges.tolist(),
        "loop_count": nl,
        "faces": [lv[starts[i]:starts[i + 1]].tolist() for i in forder],
        "material_index_histogram": _material_index_histogram(mesh),
        "attributes": {name: {k: (val.tolist() if isinstance(val, np.ndarray) else val) for k, val in r.items()}
                       for name, r in attrs.items()},
    }


def object_geometry_signature(obj: bpy.types.Object, depsgraph=None, digits: int = DIGITS,
                              include_payload: bool = True) -> dict[str, Any]:
    """Fingerprint evaluated geometry in canonical element order (module docstring), including world-space position and
    named attributes; material slots, shader graphs, lights and render settings are excluded.
    `include_payload=False` keeps the record (digest, counts, histogram, sorted attribute names) and drops the hashed
    arrays: the stairs alone are 70k vertices, 2.5M attribute values."""
    depsgraph = depsgraph or bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = None
    try:
        # v0.4 passes preserve_all_data_layers=True: under bpy 5.3.1 that re-runs the object's modifiers on EVERY
        # call (the stairs: 16 s each time) and gives the same 22 attributes and the same digest as the plain call,
        # which hands back the already evaluated mesh in 0.0 s
        mesh = evaluated.to_mesh()
        if mesh is None:
            payload = {"object_type": obj.type, "geometry_available": False}
        else:
            payload = _canonical_payload(mesh, np.array(evaluated.matrix_world), digits)
            payload["object_type"] = obj.type
    finally:
        if mesh is not None:
            evaluated.to_mesh_clear()
    record = {
        "geometry_digest": stable_fingerprint(payload),
        "vertex_count": len(payload.get("vertices_world", [])),
        "edge_count": len(payload.get("edges", [])),
        "loop_count": payload.get("loop_count", 0),
        "face_count": len(payload.get("faces", [])),
        "material_index_histogram": payload.get("material_index_histogram", {}),
        "attribute_names": sorted(payload.get("attributes", {})),
    }
    if include_payload:
        record["payload"] = payload
    return record


def scene_geometry_signature(scene: bpy.types.Scene | None = None, object_names: list[str] | None = None,
                             digits: int = DIGITS, include_payload: bool = True) -> dict[str, Any]:
    """Capture evaluated geometry for all mesh-producing objects of the scene (the default scene when None) or a
    named subset. Foreign objects (the startup Cube, another file's data) are untagged: pass build.TAG's names."""
    if digits < 0 or digits > 12:
        raise ValueError("digits must be in [0, 12]")
    scene = scene or bpy.context.scene
    if object_names is not None:
        missing = sorted(set(object_names) - set(scene.objects.keys()))
        if missing:
            raise ValueError(f"Requested objects do not exist: {missing}")
        objects = [scene.objects[name] for name in object_names]
    else:
        objects = list(scene.objects)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    records: dict[str, Any] = {}
    for obj in sorted(objects, key=lambda item: item.name):
        if obj.type in _SKIP_TYPES:
            continue
        records[obj.name] = object_geometry_signature(obj, depsgraph, digits, include_payload)
    document = {
        "schema_version": SCHEMA_VERSION,
        "blender_version": bpy.app.version_string,
        "scene_name": scene.name,
        "quantization_digits": digits,
        "objects": records,
    }
    document["scene_geometry_digest"] = stable_fingerprint({
        name: record["geometry_digest"] for name, record in records.items()
    })
    return document


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare two scene documents object by object (v0.4's compare_geometry_documents): missing, added, changed and
    unchanged names by geometry_digest; `equivalent` when all three lists are empty."""
    b, a = before.get("objects", {}), after.get("objects", {})
    if not isinstance(b, dict) or not isinstance(a, dict):
        raise ValueError("Geometry signature documents require an objects mapping")
    missing = sorted(set(b) - set(a))
    added = sorted(set(a) - set(b))
    changed = sorted(name for name in set(b) & set(a)
                     if b[name].get("geometry_digest") != a[name].get("geometry_digest"))
    return {
        "equivalent": not (missing or added or changed),
        "missing_objects": missing,
        "added_objects": added,
        "changed_objects": changed,
        "unchanged_objects": sorted(set(b) & set(a) - set(changed)),
        "baseline_object_count": len(b),
        "candidate_object_count": len(a),
    }


def write_scene_geometry_signature(scene: bpy.types.Scene | None, filepath: str,
                                   object_names: list[str] | None = None, digits: int = DIGITS) -> dict[str, Any]:
    document = scene_geometry_signature(scene, object_names, digits)
    path = bpy.path.abspath(filepath)
    with open(path, "w", encoding="utf-8") as stream:
        json.dump(document, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    return document
