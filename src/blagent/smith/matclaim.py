"""The material claim (rooms M, I7 and I6): a material is DATA, not a datablock.

STUDY.md verdicts 1, 5 and 6 keep the library parts of Claude's blagent_matlab.py (the BL_Layer blend
group, the BL_Masks edge/cavity attributes, the quantile calibration, the 40-unit cost budget) and drop
its failures: the spec carried no provenance, the material lived only on the datablock (mat['bl_spec']),
and the field model had no 'attribute' kind, so a plank's material re-noised instead of reading the grain
the mesh already carries (room W2/W2b) or the terrain's own fields (C2, C3).

A CLAIM is a JSON object in which every number is {'v': value, 'tag': tag, 'src': source} with the tag
one of measured / adopted / assumed / derived. A bare number is an assembler error ("a number without a
source"); a measured number without a source is an audit refusal. Omitted numbers fall back to the
library defaults, tagged adopted with src 'matclaim default' — they are counted in the audit line, never
silent. The claim lives in a FILE (the state-document rule): the file is the truth, the datablock a
cache; compile_material stores the claim on the material for read-back, and rebuild(path) re-derives the
material from the file alone after the datablock is gone, digest for digest.

The FIELD KINDS are noise, cells, rings, bricks (procedural: object-space, quantile-calibrated so
"coverage 0.3" covers 30 percent) and 'attribute' — the mesh's own named attribute, read by an Attribute
node, no probe render (the attribute is its own calibration: its values are measured on the mesh, so
coverage thresholds the scaled attribute directly). The attribute vocabulary is the harness's meshes:
the wood of W2/W2b (ring_phase, ring_radius, earlywood, end_grain, log_rho, wood_disp, grain_dir) and
the terrain of C2/C3 (terrain_mask, terrain_curv, terrain_wild, terrain_height, terrain_slope).

SIGNATURE (the library part's whole public surface):

    validate(claim) -> [str]            structural errors, fixable strings, empty = safe to compile
    audit(claim) -> dict                {'ok', 'line', 'faults'}: one line per material — cost, the
                                        attributes read, the layers placed where measured; a measured
                                        number without a source makes ok False (the refusal)
    cost(claim) -> int                  cost units against BUDGET (40): one noise octave each
    resolve(claim) -> claim             every default filled in as a claim (adopted, 'matclaim default')
    compile_material(claim) -> material refuses invalid, over-budget and audit-failed claims; stores the
                                        claim on the material as 'bl_claim' and the cost as 'bl_cost'
    save(claim, path) / load(path)      canonical JSON (sorted keys, fixed indent): round-trips exactly
    read_claim(material) -> claim       the cache copy on the datablock
    rebuild(path) -> material           a fresh compile from the file, the old datablock removed first
    digest(material) -> hex             structural hash of the node tree (no pointer properties)
    layer_group() -> BL_Layer           the blend group: five PBR channels, height in mm with a level
    mask_group() / add_masks(obj, subdiv)   BL_Masks: bl_edge (convex) and bl_cavity (concave) on POINT
    quantiles(field)                    the coverage calibration (procedural kinds only), probe-rendered
    probe_render(mat, res, width)       the calibration probe: orthographic plane, white world, EXR back

Placement: a layer may carry 'placement' {'axis': 'x'|'y'|'z', 'lo', 'hi'} in WORLD metres (STUDY 3.3:
placement in world terms) — the layer appears above lo and is full from hi; the audit names every layer
placed where measured. Cause 'low' needs cause_lo / cause_hi in world metres (STUDY 2.8: never a
fraction of the object's own box); 'edge' and 'cavity' read bl_edge / bl_cavity from BL_Masks.

Relief from the measured geometry: a layer may carry 'height_field' {'kind': 'attribute', 'name',
'scale'} — the Height channel passes the stored attribute straight through (scaled, plus thick), so a
plank's bump is the displacement the Wood stage already applied (wood_disp, metres; scale 1000 to the
height channel's millimetres), not a pattern re-derived from the colour field.
"""
import hashlib
import json
import math
import os
import tempfile

import bpy
import numpy as np

BUDGET = 40                                   # cost units, about one noise octave each
TAGS = ("measured", "adopted", "assumed", "derived")
KINDS = ("noise", "cells", "rings", "bricks", "attribute")
PROCEDURAL = ("noise", "cells", "rings", "bricks")
CAUSES = ("none", "edge", "cavity", "up", "low")

# the attribute vocabulary: the harness's meshes carry exactly these (rooms W2/W2b and C2/C3); a claim
# asking for any other name is refused with the list. grain_dir is a VECTOR: the layer model reads FLOAT.
ATTRS = {
    "ring_phase": "FLOAT", "ring_radius": "FLOAT", "earlywood": "FLOAT", "end_grain": "FLOAT",
    "log_rho": "FLOAT", "wood_disp": "FLOAT", "grain_dir": "FLOAT_VECTOR",
    "terrain_mask": "FLOAT", "terrain_curv": "FLOAT", "terrain_wild": "FLOAT",
    "terrain_height": "FLOAT", "terrain_slope": "FLOAT",
}

# every optional number: (lo, hi, default) — the default enters as a claim tagged adopted,
# src 'matclaim default', and the audit counts it. Never a silent number.
_NUM = {
    "macro": (0.0, 1.0, 0.4), "micro": (0.0, 2.0, 0.6), "grain": (0.0, 4.0, 0.0),
    "warp": (0.0, 1.0, 0.4), "vary": (0.0, 1.0, 0.0),          # spec level
    "rough": (0.02, 1.0, 0.6), "metal": (0.0, 1.0, 0.0), "relief": (-5.0, 5.0, 0.0),
    "thick": (-10.0, 10.0, 0.0), "level": (0.0, 1.0, 0.0), "coat": (0.0, 1.0, 0.0),
    "coverage": (0.0, 1.0, 1.0), "bias": (-1.0, 1.0, 0.0), "rvar": (0.0, 0.4, 0.1),
    "soft": (0.01, 0.5, 0.15), "opacity": (0.0, 1.0, 1.0),     # layer level
    "size": (0.0005, 10.0, 0.2), "scale": (0.0001, 100000.0, 1.0),  # field level
}
_INT = {"detail": (0, 4, 2)}
_STRETCH = (0.1, 100.0, 1.0)


class MatClaimError(ValueError):
    """a refused claim: structural, provenance or budget; the message is fixable"""


def _claim(where, v, lo=None, hi=None, integer=False):
    """one numeric slot -> (value, [errors]); a bare number, a bad tag or a range fault is an error"""
    if not isinstance(v, dict) or "v" not in v or "tag" not in v:
        return None, [f"{where}: a bare number {v!r}; every number must be a claim "
                      "{'v': .., 'tag': .., 'src': ..}"]
    e = []
    if v.get("tag") not in TAGS:
        e.append(f"{where}: tag {v.get('tag')!r} not in {list(TAGS)}")
    if not isinstance(v.get("src"), str) or not v["src"].strip():
        if v.get("tag") == "measured":
            e.append(f"{where}: measured without a source")
        else:
            e.append(f"{where}: no source string (say where the {v.get('tag')} number came from)")
    x = v["v"]
    if integer:
        if not isinstance(x, int) or isinstance(x, bool):
            e.append(f"{where}: {x!r} must be an integer")
    elif not isinstance(x, (int, float)) or isinstance(x, bool):
        e.append(f"{where}: {x!r} must be a number")
    if isinstance(x, (int, float)) and not isinstance(x, bool) and lo is not None:
        if not lo <= x <= hi:
            e.append(f"{where}: {x} outside [{lo}, {hi}]")
    return x, e


def _hexlin(hexc):
    c = np.array([int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- validate

def _field_err(f, where):
    """the field dict: kind + its own numbers; procedural kinds size/detail/stretch, attribute name/scale"""
    if not isinstance(f, dict):
        return [f"{where}: the field must be an object"], None
    kind = f.get("kind")
    if kind not in KINDS:
        return [f"{where}.kind: {kind!r} not in {list(KINDS)}"], None
    e, flat = [], dict(kind=kind)
    if kind == "attribute":
        name = f.get("name")
        if not isinstance(name, str) or not name:
            e.append(f"{where}.name: an attribute field needs the attribute's name")
        elif name not in ATTRS:
            e.append(f"{where}.name: unknown attribute {name!r}; the harness's meshes carry {sorted(ATTRS)}")
        elif ATTRS[name] != "FLOAT":
            e.append(f"{where}.name: {name} is {ATTRS[name]}, the layer model reads FLOAT attributes")
        else:
            flat["name"] = name
        for k in ("size", "detail", "stretch"):
            if k in f:
                e.append(f"{where}.{k}: size/detail/stretch are procedural; an attribute field IS the mesh's own")
    else:
        for k in ("name", "scale"):
            if k in f:
                e.append(f"{where}.{k}: name/scale are for the 'attribute' kind only")
        for k, (lo, hi, d) in list(_NUM.items()) + list(_INT.items()):
            if k in ("size", "scale", "detail") and k in f:
                v, ee = _claim(f"{where}.{k}", f[k], lo, hi, integer=(k in _INT))
                e += ee
                if v is not None:
                    flat[k] = v
        st = f.get("stretch")
        if st is not None:
            if not isinstance(st, list) or len(st) != 3:
                e.append(f"{where}.stretch: needs exactly 3 claims (the field's own axes)")
            else:
                flat["stretch"] = []
                for i, s in enumerate(st):
                    v, ee = _claim(f"{where}.stretch[{i}]", s, _STRETCH[0], _STRETCH[1])
                    e += ee
                    if v is not None:
                        flat["stretch"].append(v)
    return e, flat


def validate(claim):
    """structural errors, fixable strings; empty means safe to compile. Provenance is checked here too:
    a measured number without a source is an error the audit reports as its refusal."""
    if not isinstance(claim, dict):
        return ["claim: must be a JSON object"]
    e = []
    if not isinstance(claim.get("name"), str) or not claim["name"]:
        e.append("name: the material's name")
    if not isinstance(claim.get("layers"), list) or not 1 <= len(claim.get("layers", [])) <= 5:
        e.append("layers: 1 to 5 layers")
        return e
    known = {"name", "layers"} | set(_NUM) - {"size", "scale", "detail"} | {"wet_below"}
    for k in claim:
        if k not in known:
            e.append(f"{k}: unknown key (the spec is {sorted(known)})")
    for k, (lo, hi, d) in _NUM.items():
        if k in claim and k not in ("size", "scale", "detail"):
            _, ee = _claim(k, claim[k], lo, hi)
            e += ee
    if "wet_below" in claim:
        _, ee = _claim("wet_below", claim["wet_below"])
        e += ee
    for i, l in enumerate(claim["layers"]):
        w = "layers[%d]" % i
        if not isinstance(l, dict):
            e.append(f"{w}: must be an object")
            continue
        if "name" in l and not isinstance(l["name"], str):
            e.append(f"{w}.name: a layer's name is a string (the audit line uses it)")
        known = {"name", "color", "field", "height_field", "placement", "cause", "cause_lo", "cause_hi"} \
            | {k for k in _NUM if k not in ("size", "scale", "detail", "macro", "micro", "grain", "warp", "vary")}
        for k in l:
            if k not in known:
                e.append(f"{w}.{k}: unknown key (a layer is {sorted(known)})")
        col = l.get("color")
        if not isinstance(col, list) or len(col) != 2:
            e.append(f"{w}.color: exactly 2 hex colour claims (dark, light)")
        else:
            for j, c in enumerate(col):
                if not (isinstance(c, dict) and isinstance(c.get("v"), str)
                        and len(c["v"]) == 7 and c["v"][0] == "#"
                        and all(ch in "0123456789abcdefABCDEF" for ch in c["v"][1:])):
                    e.append(f"{w}.color[{j}]: {c!r} is not a #rrggbb colour claim")
                elif c.get("tag") not in TAGS:
                    e.append(f"{w}.color[{j}]: tag {c.get('tag')!r} not in {list(TAGS)}")
                elif not str(c.get("src", "")).strip() and c.get("tag") == "measured":
                    e.append(f"{w}.color[{j}]: measured without a source")
        if "field" not in l:
            e.append(f"{w}.field: every layer needs its field")
        else:
            ee, flat = _field_err(l["field"], f"{w}.field")
            e += ee
        if "height_field" in l:
            ee, flat = _field_err(l["height_field"], f"{w}.height_field")
            e += ee
            if flat and flat.get("kind") != "attribute":
                e.append(f"{w}.height_field: relief from the stored displacement is an 'attribute' field")
        if "placement" in l:
            p = l["placement"]
            if not isinstance(p, dict) or p.get("axis") not in ("x", "y", "z"):
                e.append(f"{w}.placement: {{'axis': 'x'|'y'|'z', 'lo', 'hi'}} in world metres")
            else:
                lo, ee1 = _claim(f"{w}.placement.lo", p.get("lo"))
                hi, ee2 = _claim(f"{w}.placement.hi", p.get("hi"))
                e += ee1 + ee2
                if lo is not None and hi is not None and lo > hi:
                    e.append(f"{w}.placement: lo {lo} above hi {hi}")
        cause = l.get("cause", "none")
        if cause not in CAUSES:
            e.append(f"{w}.cause: {cause!r} not in {list(CAUSES)}")
        if cause == "low":
            for k in ("cause_lo", "cause_hi"):
                if k not in l:
                    e.append(f"{w}.{k}: cause 'low' needs its world-metre heights (lo, hi)")
                else:
                    _, ee = _claim(f"{w}.{k}", l[k])
                    e += ee
        for k, (lo, hi, d) in _NUM.items():
            if k in l and k not in ("size", "scale", "detail"):
                _, ee = _claim(f"{w}.{k}", l[k], lo, hi)
                e += ee
    return e


def resolve(claim):
    """fill every default; returns the claim with all numbers present as claims (the defaults tagged
    adopted, src 'matclaim default'). The shape is unchanged — the audit and the compiler read the same."""
    out = dict(claim)

    def num(v, key):
        if v is None:
            lo, hi, d = _NUM[key] if key in _NUM else (_INT.get(key, (None, None, 0)))
            return {"v": d, "tag": "adopted", "src": "matclaim default"}
        return v
    for k in ("macro", "micro", "grain", "warp", "vary"):
        out[k] = num(claim.get(k), k)
    layers = []
    for l in claim["layers"]:
        r = dict(l)
        for k in ("rough", "metal", "relief", "thick", "level", "coat", "coverage", "bias",
                  "rvar", "soft", "opacity"):
            if k not in r:
                r[k] = {"v": _NUM[k][2], "tag": "adopted", "src": "matclaim default"}
        f = dict(l["field"])
        if f["kind"] == "attribute":
            f.setdefault("scale", {"v": 1.0, "tag": "adopted", "src": "matclaim default"})
        else:
            for k in ("size", "scale"):
                if k in ("size",) and k not in f:
                    f[k] = {"v": _NUM[k][2], "tag": "adopted", "src": "matclaim default"}
            if "detail" not in f:
                f["detail"] = {"v": _INT["detail"][2], "tag": "adopted", "src": "matclaim default"}
            f.setdefault("stretch", [{"v": _STRETCH[2], "tag": "adopted", "src": "matclaim default"}] * 3)
        r["field"] = f
        if "height_field" in l:
            hf = dict(l["height_field"])
            hf.setdefault("scale", {"v": 1.0, "tag": "adopted", "src": "matclaim default"})
            r["height_field"] = hf
        layers.append(r)
    out["layers"] = layers
    return out


def _canon(f):
    return json.dumps(f, sort_keys=True)


def cost(claim):
    """cost units against BUDGET: one noise octave each; fields shared between layers are counted once
    (the shared-field budget of STUDY 1); an attribute read costs 1; warp, macro and micro cost 6."""
    per = {"noise": lambda f: f["detail"]["v"] + 1, "cells": lambda f: 9 * (f["detail"]["v"] + 1),
           "rings": lambda f: f["detail"]["v"] + 2, "bricks": lambda f: 2, "attribute": lambda f: 1}
    r = resolve(claim)
    fields = {}
    for l in r["layers"]:
        fields[_canon(l["field"])] = l["field"]
        if "height_field" in l:
            fields[_canon(l["height_field"])] = l["height_field"]
    return sum(per[f["kind"]](f) for f in fields.values()) + len(r["layers"]) + 6


# ---------------------------------------------------------------- audit

def _walk(r):
    """every number of a resolved claim as (path, tag, src, is_default)"""
    out = []

    def one(path, v):
        if isinstance(v, dict) and "v" in v and "tag" in v:
            out.append((path, v.get("tag"), v.get("src", ""), v.get("src") == "matclaim default"))
        elif isinstance(v, dict):
            for k, x in v.items():
                one(f"{path}.{k}" if path else k, x)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                one(f"{path}[{i}]", x)
    for k in ("macro", "micro", "grain", "warp", "vary", "wet_below"):
        if k in r:
            one(k, r[k])
    for i, l in enumerate(r["layers"]):
        one(f"layers[{i}]", {k: v for k, v in l.items() if k not in ("field", "height_field", "placement")})
        one(f"layers[{i}].field", l["field"])
        if "height_field" in l:
            one(f"layers[{i}].height_field", l["height_field"])
        if "placement" in l:
            one(f"layers[{i}].placement", l["placement"])
    return out


def audit(claim):
    """the audit line per material: cost, the attributes read, the layers placed where measured — and the
    refusal: a spec whose measured fields carry no source is not a material (ok False, the fault named)."""
    faults = validate(claim)
    if faults:
        return dict(ok=False, line=None, faults=faults)
    r = resolve(claim)
    attrs = set()
    for l in r["layers"]:
        if l["field"]["kind"] == "attribute":
            attrs.add(l["field"]["name"])
        if "height_field" in l:
            attrs.add(l["height_field"]["name"])
        if l.get("cause") == "edge":
            attrs.add("bl_edge")
        if l.get("cause") == "cavity":
            attrs.add("bl_cavity")
    nums = _walk(r)
    n = {}
    for _, tag, _, _ in nums:
        n[tag] = n.get(tag, 0) + 1
    census = ", ".join(f"{v} {k}" for k, v in sorted(n.items())) + f" ({sum(1 for x in nums if x[3])} defaults)"
    placed = []
    for i, l in enumerate(r["layers"]):
        nm = l.get("name", f"layer {i}")
        if "placement" in l:
            p = l["placement"]
            placed.append(f"{nm} placed {p['axis']} {p['lo']['v']}..{p['hi']['v']} m "
                          f"({p['lo'].get('tag')})")
        else:
            placed.append(f"{nm} {'everywhere' if l['coverage']['v'] >= 1 else str(l['coverage']['v']) + ' coverage'}")
    c = cost(claim)
    line = (f"{claim['name']}: cost {c} of {BUDGET}; attributes read {', '.join(sorted(attrs)) or 'none'}; "
            f"numbers {census}; layers: " + "; ".join(placed))
    return dict(ok=True, line=line, faults=[])


# ---------------------------------------------------------------- node helpers (the port)

def _n(t, kind, **props):
    n = t.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _set(t, socket, v):
    if isinstance(v, bpy.types.NodeSocket):
        t.links.new(v, socket)
    else:
        socket.default_value = v


def _sock(seq, ident):
    return next(s for s in seq if s.identifier == ident)


def _math(t, op, a, b=0.0):
    n = _n(t, "ShaderNodeMath", operation=op)
    _set(t, n.inputs[0], a)
    _set(t, n.inputs[1], b)
    return n.outputs[0]


def _mix(t, f, a, b, color=False):
    n = _n(t, "ShaderNodeMix", data_type="RGBA" if color else "FLOAT")
    k = "Color" if color else "Float"
    for ident, v in (("Factor_Float", f), ("A_" + k, a), ("B_" + k, b)):
        _set(t, _sock(n.inputs, ident), v)
    return _sock(n.outputs, "Result_" + k)


def _smooth(t, x, lo, hi):
    n = _n(t, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    for name, v in (("Value", x), ("From Min", lo), ("From Max", hi)):
        _set(t, n.inputs[name], v)
    return n.outputs[0]


def _clamp01(t, x):
    return _math(t, "MAXIMUM", _math(t, "MINIMUM", x, 1.0), 0.0)


def _hex(lin):
    l = np.clip(lin, 0, 1)
    s = np.where(l <= .0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - .055)
    return "#" + "".join(f"{int(round(x * 255)):02x}" for x in s)


def _field(t, coord, f):
    """one scalar field in object space. Procedural kinds: Claude's node lines unchanged. 'attribute':
    the mesh's own named attribute (Attribute node), scaled by the claim — no noise, no warp."""
    if f["kind"] == "attribute":
        a = _n(t, "ShaderNodeAttribute", attribute_name=f["name"])
        v = a.outputs["Fac"]
        scale = f.get("scale", 1.0)
        if isinstance(scale, dict):
            scale = scale["v"]
        if abs(scale - 1.0) > 1e-12:
            v = _math(t, "MULTIPLY", v, scale)
        return v
    m = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY")
    t.links.new(coord, m.inputs[0])
    m.inputs[1].default_value = [1 / (f["size"] * s) for s in f["stretch"]]
    v, kind = m.outputs[0], f["kind"]
    if kind == "cells":
        n = _n(t, "ShaderNodeTexVoronoi")
    elif kind == "bricks":
        n = _n(t, "ShaderNodeTexBrick")
        # size = course height; 2D pattern: (x+y, z) on walls, (x, y) on floors
        sep = _n(t, "ShaderNodeSeparateXYZ")
        com = _n(t, "ShaderNodeCombineXYZ")
        t.links.new(v, sep.inputs[0])
        nz = _n(t, "ShaderNodeSeparateXYZ")
        t.links.new(_n(t, "ShaderNodeTexCoord").outputs["Normal"], nz.inputs[0])
        flat = _math(t, "GREATER_THAN", _math(t, "ABSOLUTE", nz.outputs[2]), .7)
        t.links.new(_mix(t, flat, _math(t, "ADD", sep.outputs[0], sep.outputs[1]), sep.outputs[0]), com.inputs[0])
        t.links.new(_mix(t, flat, sep.outputs[2], sep.outputs[1]), com.inputs[1])
        for name, val in (("Scale", 1), ("Brick Width", 3), ("Row Height", 1), ("Mortar Size", .07)):
            n.inputs[name].default_value = val
        t.links.new(com.outputs[0], n.inputs["Vector"])
        return n.outputs["Fac"]
    else:
        n = _n(t, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1
    n.inputs["Detail"].default_value = f["detail"]
    if kind == "rings":                      # growth rings around local Z, warped by noise
        n.inputs["Scale"].default_value = .15
        t.links.new(v, n.inputs["Vector"])
        sep = _n(t, "ShaderNodeSeparateXYZ")
        com = _n(t, "ShaderNodeCombineXYZ")
        t.links.new(v, sep.inputs[0])
        t.links.new(sep.outputs[0], com.inputs[0])
        t.links.new(sep.outputs[1], com.inputs[1])
        r = _n(t, "ShaderNodeVectorMath", operation="LENGTH")
        t.links.new(com.outputs[0], r.inputs[0])
        return _math(t, "FRACT", _math(t, "ADD", r.outputs["Value"], _math(t, "MULTIPLY", n.outputs[0], 2.5)))
    t.links.new(v, n.inputs["Vector"])
    # cells: invert distance so that "high" means round dots, not cell borders
    return _math(t, "SUBTRACT", 1, n.outputs[0]) if kind == "cells" else n.outputs[0]


# ---------------------------------------------------------------- calibration and probe render

_CDF = {}


def probe_render(mat, res=96, width=1.0, point=False, wall=False):
    """the calibration probe: an orthographic view of a plane under a WHITE world; returns linear RGB
    pixels. A throwaway scene, so nothing of the caller's is touched."""
    sc = bpy.data.scenes.new("_mc_probe")
    me = bpy.data.meshes.new("_mc_plane")
    h = width / 2
    uv = [(-h, -h), (h, -h), (h, h), (-h, h)]     # wall: XZ plane facing -Y, else XY facing +Z
    me.from_pydata([(u, 0, v) if wall else (u, v, 0) for u, v in uv], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new("_mc_plane", me)
    cam = bpy.data.cameras.new("_mc_cam")
    cam.type = "ORTHO"
    cam.ortho_scale = width
    co = bpy.data.objects.new("_mc_cam", cam)
    co.location = (0, -2, 0) if wall else (0, 0, 2)
    co.rotation_euler = (math.pi / 2, 0, 0) if wall else (0, 0, 0)
    w = bpy.data.worlds.new("_mc_w")
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (1, 1, 1, 1)
    sc.collection.objects.link(ob)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.world = w
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.samples = 8
    sc.cycles.use_denoising = False
    r.resolution_x = r.resolution_y = res
    if point:                             # no pixel averaging, or the measured spread shrinks
        r.filter_size = .01
        sc.cycles.samples = 1
    r.image_settings.file_format = "OPEN_EXR"
    path = os.path.join(tempfile.mkdtemp(), "p.exr")
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    for coll, x in ((bpy.data.scenes, sc), (bpy.data.objects, ob), (bpy.data.objects, co),
                    (bpy.data.meshes, me), (bpy.data.cameras, cam), (bpy.data.worlds, w)):
        coll.remove(x)
    return px


def quantiles(f):
    """the measured distribution of a PROCEDURAL field, so 'coverage 0.3' really covers 30 percent.
    Attribute fields never come here: their calibration is the mesh they are read on."""
    key = (f["kind"], f["detail"])
    if key not in _CDF:
        probe = dict(f, size=1.0, stretch=[1, 1, 1])
        m = bpy.data.materials.new("_mc_cdf")
        t = m.node_tree
        t.nodes.clear()
        out = _n(t, "ShaderNodeOutputMaterial")
        em = _n(t, "ShaderNodeEmission")
        tc = _n(t, "ShaderNodeTexCoord")
        rot = _n(t, "ShaderNodeVectorRotate")       # oblique slice avoids lattice planes
        t.links.new(tc.outputs["Object"], rot.inputs["Vector"])
        rot.inputs["Axis"].default_value = (1, .3, 0)
        rot.inputs["Angle"].default_value = .6
        coord = tc.outputs["Object"] if f["kind"] in ("rings", "bricks") else rot.outputs[0]
        t.links.new(_field(t, coord, probe), em.inputs["Color"])
        t.links.new(em.outputs[0], out.inputs["Surface"])
        px = probe_render(m, 128, 37.3, point=True)[..., 0]
        bpy.data.materials.remove(m)
        _CDF[key] = np.quantile(px, np.linspace(0, 1, 101))
    return _CDF[key]


# ---------------------------------------------------------------- the compiler

def layer_group():
    """BL_Layer: blends every PBR channel of 'over' onto 'under'. One per file, reused. Height in mm;
    Level: how much B fills A's relief."""
    g = bpy.data.node_groups.get("BL_Layer")
    if g:
        return g
    g = bpy.data.node_groups.new("BL_Layer", "ShaderNodeTree")
    g.description = "Mask 0..1 places layer B on A. Level: how much B fills A's relief. Height in mm."
    chans = [("Color", "NodeSocketColor"), ("Rough", "NodeSocketFloat"), ("Metal", "NodeSocketFloat"),
             ("Height", "NodeSocketFloat"), ("Coat", "NodeSocketFloat")]
    for name in ("Mask", "Level"):
        g.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
    for side in "AB":
        for name, st in chans:
            g.interface.new_socket(f"{name} {side}", in_out="INPUT", socket_type=st)
    for name, st in chans:
        g.interface.new_socket(name, in_out="OUTPUT", socket_type=st)
    i, o = _n(g, "NodeGroupInput").outputs, _n(g, "NodeGroupOutput").inputs
    for name, _ in chans:
        if name == "Height":
            keep = _math(g, "SUBTRACT", 1, _math(g, "MULTIPLY", i["Mask"], i["Level"]))
            r = _math(g, "MULTIPLY_ADD", i["Height A"], keep)
            g.links.new(_math(g, "MULTIPLY", i["Mask"], i["Height B"]), r.node.inputs[2])
        else:
            r = _mix(g, i["Mask"], i[name + " A"], i[name + " B"], name == "Color")
        g.links.new(r, o[name])
    return g


def _flat_field(f):
    """a field's claim objects flattened to values (size/detail/stretch/scale are claims in the spec)"""
    out = {}
    for k, v in f.items():
        if isinstance(v, dict) and "v" in v:
            out[k] = v["v"]
        elif isinstance(v, list):
            out[k] = [x["v"] if isinstance(x, dict) and "v" in x else x for x in v]
        else:
            out[k] = v
    return out


def compile_material(claim):
    """claim -> one material: one Principled BSDF, one Bump, the BL_Layer blend group per layer, fields
    shared between layers, causes, placement, macro/micro/grain/vary, an optional world-space waterline.
    Refuses (MatClaimError): a structurally invalid claim, an audit failure (a measured number with no
    source), or a cost over BUDGET. Stores the claim on the material as 'bl_claim' (the cache; the FILE
    stays the truth) and the cost as 'bl_cost'."""
    errors = validate(claim)
    if errors:
        raise MatClaimError("; ".join(errors))
    a = audit(claim)
    if not a["ok"]:
        raise MatClaimError("audit refusal: " + "; ".join(a["faults"]))
    c = cost(claim)
    if c > BUDGET:
        raise MatClaimError(f"cost {c} > {BUDGET}: lower detail, share a field, or drop a 'cells' layer")
    r = resolve(claim)
    layers = r["layers"]
    cdfs = [quantiles(_flat_field(l["field"])) if l["field"]["kind"] in PROCEDURAL else None for l in layers]
    mat = bpy.data.materials.new(claim["name"])
    t = mat.node_tree
    t.nodes.clear()
    out = _n(t, "ShaderNodeOutputMaterial")
    bsdf = _n(t, "ShaderNodeBsdfPrincipled")
    coord = _n(t, "ShaderNodeTexCoord").outputs["Object"]
    fields, causes, acc = {}, {}, None
    wn = _n(t, "ShaderNodeTexNoise")
    wn.inputs["Scale"].default_value = 6
    wn.inputs["Detail"].default_value = 1
    t.links.new(coord, wn.inputs["Vector"])
    off = _n(t, "ShaderNodeVectorMath", operation="SUBTRACT")
    t.links.new(wn.outputs["Color"], off.inputs[0])
    off.inputs[1].default_value = (.5, .5, .5)
    warped = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    t.links.new(off.outputs[0], warped.inputs[0])
    warped.inputs[1].default_value = [.12 * r["warp"]["v"]] * 3
    t.links.new(coord, warped.inputs[2])

    def cause(kind, l):
        if kind not in causes:
            if kind == "low":        # world metres above the ground, never the object's own box
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
                causes[kind] = _smooth(t, sep.outputs[2], l["cause_hi"]["v"], l["cause_lo"]["v"])
            elif kind == "up":
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
                causes[kind] = _smooth(t, sep.outputs[2], .3, 1.0)
            else:
                causes[kind] = _n(t, "ShaderNodeAttribute", attribute_name="bl_" + kind).outputs["Fac"]
        return causes[kind]

    def field_node(f):
        key = _canon(f)
        if key not in fields:
            exact = f["kind"] in ("bricks", "attribute")     # an attribute is the mesh's own: no warp
            fields[key] = _field(t, coord if exact else warped.outputs[0], _flat_field(f))
        return fields[key]

    for l, q in zip(layers, cdfs):
        f = field_node(l["field"])
        if q is not None:
            span = float(max(q[95] - q[5], 1e-3))
            unit = _smooth(t, f, float(q[5]), float(q[5]) + span)     # field remapped to 0..1
        else:                                                         # the attribute is its own calibration
            unit = _clamp01(t, f)
        c0, c1 = ([float(x) for x in _hexlin(c["v"])] for c in l["color"])
        lo, hi = (.2, 1.0) if l["metal"]["v"] else (.02, .9)           # PBR albedo limits
        c0, c1 = ([float(np.clip(x, lo, hi)) for x in c] + [1] for c in (c0, c1))
        color = _mix(t, unit, c0, c1, True)
        rough = _math(t, "MULTIPLY_ADD", _math(t, "SUBTRACT", unit, .5), l["rvar"]["v"])
        rough.node.inputs[2].default_value = l["rough"]["v"]
        if "height_field" in l:
            # relief from the STORED displacement: the height channel passes the attribute straight
            # through (scaled to mm), plus thick — the measured geometry, not a pattern re-derived
            height = _math(t, "ADD", field_node(l["height_field"]), l["thick"]["v"])
        else:
            height = _math(t, "MULTIPLY_ADD", _math(t, "SUBTRACT", unit, .5), l["relief"]["v"])
            height.node.inputs[2].default_value = l["thick"]["v"]
        if acc is None:
            acc = [color, rough, float(l["metal"]["v"]), height, float(l["coat"]["v"])]
            continue
        cov, soft, kind = l["coverage"]["v"], l["soft"]["v"], l["field"]["kind"]
        if cov >= 1 and l.get("cause", "none") == "none":
            mask = 1.0
        elif kind == "bricks" and l.get("cause", "none") == "none":
            mask = f                         # joint mask is already 0/1; coverage is set by the pattern
        else:
            if q is not None:
                thr = float(np.interp(1 - cov, np.linspace(0, 1, 101), q))
                if cov >= 1:
                    thr = float(q[0]) - span * soft
                if cov <= 0:
                    thr = float(q[100]) + span * soft
                half = span * soft / 2
                span_c = span
            else:
                # an attribute is its own calibration: coverage thresholds the scaled attribute directly
                thr = 1.0 - cov if 0 < cov < 1 else (-soft if cov >= 1 else 1.0 + soft)
                half = soft / 2
                span_c = 1.0
            sig = f
            if l.get("cause", "none") != "none":
                sig = _math(t, "MULTIPLY_ADD", cause(l["cause"], l), l["bias"]["v"] * span_c * 2)
                t.links.new(f, sig.node.inputs[2])
            mask = _smooth(t, sig, thr - half, thr + half)
        if l["opacity"]["v"] < 1:
            mask = _math(t, "MULTIPLY", mask, l["opacity"]["v"])
        if "placement" in l:                 # world metres: the layer appears above lo, full from hi
            p = l["placement"]
            sep = _n(t, "ShaderNodeSeparateXYZ")
            t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
            ax = {"x": sep.outputs[0], "y": sep.outputs[1], "z": sep.outputs[2]}[p["axis"]]
            mask = _math(t, "MULTIPLY", mask, _smooth(t, ax, p["lo"]["v"], p["hi"]["v"]))
        g = _n(t, "ShaderNodeGroup", node_tree=layer_group())
        g.label = l.get("name", l["field"]["kind"])
        for name, v in zip(("Color", "Rough", "Metal", "Height", "Coat"), acc):
            _set(t, g.inputs[name + " A"], v)
        over = [color, rough, l["metal"]["v"], height, float(l["coat"]["v"])]
        for name, v in zip(("Color", "Rough", "Metal", "Height", "Coat"), over):
            _set(t, g.inputs[name + " B"], v)
        _set(t, g.inputs["Mask"], mask)
        g.inputs["Level"].default_value = l["level"]["v"]
        acc = [g.outputs[n] for n in ("Color", "Rough", "Metal", "Height", "Coat")]

    def noise(scale, detail):
        n = _n(t, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        t.links.new(coord, n.inputs["Vector"])
        return _math(t, "SUBTRACT", n.outputs[0], .5)

    def scale_color(c, f):
        m = _n(t, "ShaderNodeVectorMath", operation="SCALE")
        t.links.new(c, m.inputs[0])
        _set(t, m.inputs["Scale"], f)
        return m.outputs[0]

    big, fine = noise(1.3, 3), noise(260, 2)
    acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", big, 1.6 * r["macro"]["v"])))
    acc[1] = _math(t, "ADD", acc[1], _math(t, "ADD", _math(t, "MULTIPLY", big, .35), _math(t, "MULTIPLY", fine, .3)))
    acc[3] = _math(t, "ADD", acc[3], _math(t, "MULTIPLY", fine, 1.2 * r["micro"]["v"]))
    if r["grain"]["v"]:         # albedo speckle, about 4 mm
        acc[0] = scale_color(acc[0], _math(t, "MAXIMUM", _math(t, "ADD", 1, _math(t, "MULTIPLY", fine, 2 * r["grain"]["v"])), .05))
    if r["vary"]["v"]:          # differs per object AND per geometry-nodes instance
        rnd = _math(t, "SUBTRACT", _n(t, "ShaderNodeObjectInfo").outputs["Random"], .5)
        acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", rnd, 1.6 * r["vary"]["v"])))
    if "wet_below" in claim:          # world-space waterline, darkened and glossy
        sep = _n(t, "ShaderNodeSeparateXYZ")
        t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
        z = _math(t, "ADD", sep.outputs[2], _math(t, "MULTIPLY", big, .08))
        wet = _smooth(t, z, claim["wet_below"]["v"] + .03, claim["wet_below"]["v"] - .01)
        acc[0] = scale_color(acc[0], _mix(t, wet, 1.0, .45))
        acc[1] = _mix(t, wet, acc[1], .07)
        acc[4] = _mix(t, wet, acc[4], .6)

    bump = _n(t, "ShaderNodeBump")
    bump.inputs["Distance"].default_value = .001      # height is in millimetres
    _set(t, bump.inputs["Height"], acc[3])
    for name, v in (("Base Color", acc[0]), ("Roughness", acc[1]), ("Metallic", acc[2]), ("Coat Weight", acc[4])):
        _set(t, bsdf.inputs[name], v)
    bsdf.inputs["Coat Roughness"].default_value = .08
    t.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    t.links.new(bsdf.outputs[0], out.inputs["Surface"])
    mat["bl_claim"] = _dump(claim)
    mat["bl_cost"] = c
    return mat


# ---------------------------------------------------------------- file, cache, rebuild

def _dump(claim):
    return json.dumps(claim, sort_keys=True, indent=1)


def save(claim, path):
    """the claim to its file, canonical JSON: the file is the truth the rebuild reads. A claim is saved
    BEFORE it is validated (the state-document rule: the claim lands in the file first, the compile
    refuses it there) — so a bad claim can be written, audited and refused from the file."""
    with open(path, "w") as f:
        f.write(_dump(claim))


def load(path):
    with open(path) as f:
        return json.load(f)


def read_claim(mat):
    """the cache copy on the datablock (the file stays the truth; rebuild re-derives from the file)"""
    return json.loads(mat["bl_claim"])


def rebuild(path):
    """the material re-derived from the FILE alone: the old datablock (if any) is removed first, so the
    build never reads what it is supposed to re-derive. digest(rebuild(p)) == digest(compile(load(p)))."""
    claim = load(path)
    old = bpy.data.materials.get(claim["name"])
    if old is not None:
        bpy.data.materials.remove(old)
    return compile_material(claim)


def digest(mat):
    """structural hash of the material's node tree: nodes in creation order with their non-pointer
    properties and unlinked socket defaults, links as (from node, from socket, to node, to socket),
    the group a group node points at by NAME. Pointer properties are excluded (their repr carries a
    memory address, so two identical builds would digest differently)."""
    h = hashlib.sha256()

    def rep(v):
        if isinstance(v, (bool, int, str)) or v is None:
            return repr(v)
        if isinstance(v, float):
            return format(v, ".9g")
        try:
            return "[" + ",".join(rep(x) for x in v) + "]"
        except TypeError:
            return str(type(v))
    t = mat.node_tree
    idx = {n: i for i, n in enumerate(t.nodes)}
    for i, n in enumerate(t.nodes):
        h.update(f"N{i}:{n.bl_idname}".encode())
        if getattr(n, "node_tree", None) is not None:
            h.update(f"G{n.node_tree.name}".encode())
        for p in n.bl_rna.properties:
            if p.type in ("POINTER", "COLLECTION") or p.identifier == "rna_type":
                continue
            try:
                h.update(f"P{p.identifier}={rep(getattr(n, p.identifier))}".encode())
            except (AttributeError, TypeError):
                continue
        for s in n.inputs:
            if not s.is_linked and hasattr(s, "default_value"):
                h.update(f"I{s.identifier}={rep(s.default_value)}".encode())
    for l in sorted(t.links, key=lambda l: (idx[l.from_node], l.from_socket.identifier,
                                            idx[l.to_node], l.to_socket.identifier)):
        h.update(f"L{idx[l.from_node]}.{l.from_socket.identifier}"
                 f"->{idx[l.to_node]}.{l.to_socket.identifier}".encode())
    return h.hexdigest()


# ---------------------------------------------------------------- geometry nodes: BL_Masks

def mask_group():
    """BL_Masks: writes bl_edge (convex) and bl_cavity (concave) for BL materials, as GN attributes on
    POINT. Raise Subdivide on low-poly meshes so wear stays near edges (the band is one subdivision
    cell wide — STUDY 3.9 — so the level, not a metre number, sets the wear band's width)."""
    g = bpy.data.node_groups.get("BL_Masks")
    if g:
        return g
    g = bpy.data.node_groups.new("BL_Masks", "GeometryNodeTree")
    g.description = ("Writes bl_edge (convex) and bl_cavity (concave) for BL materials. "
                     "Raise Subdivide on low-poly meshes so wear stays near edges.")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    lv = g.interface.new_socket("Subdivide", in_out="INPUT", socket_type="NodeSocketInt")
    lv.default_value, lv.min_value, lv.max_value = 3, 0, 6
    sh = g.interface.new_socket("Sharp Angle", in_out="INPUT", socket_type="NodeSocketFloat")
    sh.default_value, sh.min_value = .8, .05
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    i = _n(g, "NodeGroupInput").outputs
    sub = _n(g, "GeometryNodeSubdivideMesh")
    g.links.new(i["Geometry"], sub.inputs["Mesh"])
    g.links.new(i["Subdivide"], sub.inputs["Level"])
    signed = _n(g, "GeometryNodeInputMeshEdgeAngle").outputs["Signed Angle"]
    geo = sub.outputs[0]
    for name, sign in (("bl_edge", 1.0), ("bl_cavity", -1.0)):
        st = _n(g, "GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
        g.links.new(geo, st.inputs["Geometry"])
        st.inputs["Name"].default_value = name
        v = _math(g, "DIVIDE", _math(g, "MULTIPLY", signed, sign), i["Sharp Angle"])
        v.node.use_clamp = True
        g.links.new(v, st.inputs["Value"])
        geo = st.outputs["Geometry"]
    g.links.new(geo, _n(g, "NodeGroupOutput").inputs["Geometry"])
    return g


def add_masks(obj, subdivide=3):
    """BL_Masks as a modifier on any object: the edge and cavity attributes the 'edge' and 'cavity'
    causes read."""
    mod = obj.modifiers.get("BL_Masks") or obj.modifiers.new("BL_Masks", "NODES")
    mod.node_group = mask_group()
    ident = next(s.identifier for s in mod.node_group.interface.items_tree
                 if s.name == "Subdivide")
    getattr(mod.properties.inputs, ident).value = subdivide
    return mod
