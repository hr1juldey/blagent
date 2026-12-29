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
"coverage 0.3" covers 30 percent), 'attribute' — the mesh's own named attribute, read by an Attribute
node, no probe render (the attribute is its own calibration: its values are measured on the mesh, so
coverage thresholds the scaled attribute directly) — and 'planks', the pattern OPERATOR of STUDY 4.5
(planks, shingles, seams, tiles as code, never presets): a tab lattice whose every size is a claim in
metres — width (the tab PITCH, centre to centre), exposure (the course step), joint (the gap between
tabs across the width), seam (the gap at each course boundary), stagger (each course's lateral
offset), on two named object-space axes ('axis' the width runs along, 'run' the courses advance
along). The visible tab is width - joint; the joint fractions ARE the coverage — a planks layer's
'coverage' number is inert (the pattern sets it), like bricks. The cost of one planks field is 2.
The attribute vocabulary is the harness's meshes: the wood of W2/W2b (ring_phase, ring_radius,
earlywood, end_grain, log_rho, wood_disp, grain_dir) and the terrain of C2/C3 (terrain_mask,
terrain_curv, terrain_wild, terrain_height, terrain_slope).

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
    mask_group() / add_masks(obj, cell)   BL_Masks: bl_edge/bl_cavity (intensity) and bl_edge_dist/
                                        bl_cavity_dist (METRES to the nearest sharp edge) on POINT;
                                        the subdivision is sized by 'Cell' in metres, never a level
    from_patch(patch_box, frac, src)     height_in_patch + the camera-solved patch box -> a world-z claim
    quantiles(field)                    the coverage calibration (procedural kinds only), probe-rendered
    probe_render(mat, res, width)       the calibration probe: orthographic plane, white world, EXR back;
                                        res_y/device/threads extend it to a 1080p CPU/GPU benchmark, and
                                        RENDER_SECONDS[0] carries the last render op's own duration
    planks field                        the pattern operator: {'kind':'planks','width','exposure','joint',
                                        'seam','stagger' (all claims, metres), 'axis','run' ('x'|'y'|'z')}

Placement: a layer may carry 'placement' {'axis': 'x'|'y'|'z', 'lo', 'hi'} in WORLD metres (STUDY 3.3:
placement in world terms) — the layer appears above lo and is full from hi; the audit names every layer
placed where measured. from_patch() turns the photo measurement's height_in_patch (0 = the patch's top,
see.measure S 109) plus the camera-solved patch box into those world-metre claims.

CAUSES IN WORLD TERMS (I8, STUDY verdicts 4, 8, 9 — a band that scales with the object is the fault
being fixed, never a feature):
- 'low' — cause_lo / cause_hi: world z of the band's bottom and top. Moss on a 3 m wall with lo 0, hi 0.5
  lives in the lowest 0.5 m; the same claim on a 10 cm sill at 1 m is a 5 cm band at 1 m. Never a
  fraction of the object's own box (the old Generated-coordinates 'Low').
- 'edge' / 'cavity' — cause_lo / cause_hi in METRES of distance to the nearest sharp edge: full strength
  to cause_lo from the edge, gone beyond cause_hi. Reads bl_edge_dist / bl_cavity_dist, the true metric
  distance BL_Masks writes via geometry proximity — never a subdivision level (the old band was one
  subdivision cell: 1.5 m on a 3 m wall, 2.5 cm on a plank). A 2 cm band is 2 cm on a plank and on a
  wall alike.
- 'under' — a RELATION to a named part: cause_part names an anchor in the claim's 'anchors' (each anchor
  is a measured box in world metres); the streak starts at that part's underside (its z_lo) and reaches
  cause_lo metres down, inside the part's footprint. 'under a ledge' is expressed as the ledge's name and
  its measured box, not as a coordinate the author guesses.
- coverage + cause + bias: a layer with coverage < 1 and a cause is PATCHY inside the cause's region:
  coverage is the share of the region covered, bias is how tightly the patches keep to the cause
  (0 = the cause is ignored, the patches are uniform; 1 = only inside the cause; between = a share leaks
  everywhere). coverage = 1 with a cause fills the whole region (a band, the band edge is the cause's).

Relief from the measured geometry: a layer may carry 'height_field' {'kind': 'attribute', 'name',
'scale'} — the Height channel passes the stored attribute straight through (scaled, plus thick), so a
plank's bump is the displacement the Wood stage already applied (wood_disp, metres; scale 1000 to the
height channel's millimetres), not a pattern re-derived from the colour field.

REFLECTANCE IS NEVER A SILENT GUESS (I9, STUDY verdict 4): every layer must carry 'rough' and 'metal'
as claims with a source — measured (matlight's two-light fit: a white world and a sun recover
roughness and metalness with error bars) or assumed with the assumption named (e.g. "finish class
satin, one photo cannot give roughness"). There is no default for them: a layer without a sourced
rough/metal is refused, the same refusal a bare number gets.
"""
import hashlib
import json
import math
import os
import tempfile
import time

import bpy
import numpy as np

BUDGET = 64                                   # cost units, about one noise octave each (was 40: the detail 6..8
                                              # angle of the 28 Dec consult costs 7..9 a field)
TAGS = ("measured", "adopted", "assumed", "derived")
KINDS = ("noise", "cells", "rings", "bricks", "blocks", "attribute", "planks", "cracks")
PROCEDURAL = ("noise", "cells", "rings", "bricks", "blocks", "cracks")
CAUSES = ("none", "edge", "cavity", "up", "low", "under", "facing", "corner", "walllow")
_CAUSE_METRES = ("low", "edge", "cavity", "under", "walllow")  # causes whose lo/hi are metres (walllow: above the wall's own base)
_BOX = ("x_lo", "x_hi", "y_lo", "y_hi", "z_lo", "z_hi")  # an anchor part's box, world metres

# the planks operator's numbers (I11, STUDY 4.5): metre sizes and joint widths, never presets.
# width is the tab PITCH (centre to centre, so the visible tab is width - joint); exposure the
# course step; joint the side gap between tabs; seam the gap at each course boundary; stagger the
# lateral offset each course advances by. Defaults are a deck plank's (gn_planks: 0.16 + 0.012).
_PLANK = {
    "width": (0.01, 10.0, 0.172), "exposure": (0.01, 60.0, 6.5),
    "joint": (0.0, 0.05, 0.012), "seam": (0.0, 0.05, 0.012), "stagger": (0.0, 10.0, 0.0),
}

# the attribute vocabulary: the harness's meshes carry exactly these (rooms W2/W2b and C2/C3); a claim
# asking for any other name is refused with the list. grain_dir is a VECTOR: the layer model reads FLOAT.
ATTRS = {
    "ring_phase": "FLOAT", "ring_radius": "FLOAT", "earlywood": "FLOAT", "end_grain": "FLOAT",
    "log_rho": "FLOAT", "wood_disp": "FLOAT", "grain_dir": "FLOAT_VECTOR",
    "terrain_mask": "FLOAT", "terrain_curv": "FLOAT", "terrain_wild": "FLOAT",
    "terrain_height": "FLOAT", "terrain_slope": "FLOAT",
    # room C6's erosion masks and readings (28 Dec): the terrain's material reads the erosion's own numbers
    "terrain_wear": "FLOAT", "terrain_deposit": "FLOAT", "terrain_flow": "FLOAT", "terrain_joint": "FLOAT",
    "terrain_thermal": "FLOAT", "terrain_windex": "FLOAT", "terrain_sediment": "FLOAT", "terrain_bedrock": "FLOAT",
    "terrain_wetness": "FLOAT", "terrain_crack": "FLOAT", "terrain_incision": "FLOAT", "terrain_veg": "FLOAT",
    # per-wall local frame written by BL_PanelLocal (28 Dec, consult fault 4): wall_z = metres above the wall's own base
    "wall_z": "FLOAT", "wall_h": "FLOAT",
}

# every optional number: (lo, hi, default) — the default enters as a claim tagged adopted,
# src 'matclaim default', and the audit counts it. Never a silent number.
_NUM = {
    "macro": (0.0, 1.0, 0.4), "micro": (0.0, 2.0, 0.6), "grain": (0.0, 4.0, 0.0),
    "warp": (0.0, 1.0, 0.4), "vary": (0.0, 1.0, 0.0),          # spec level
    "sheen": (0.0, 1.0, 0.0), "sheen_rough": (0.0, 1.0, 0.85), "coat_rough": (0.0, 1.0, 0.08),  # spec level
    "rough": (0.02, 1.0, 0.6), "metal": (0.0, 1.0, 0.0), "relief": (-25.0, 25.0, 0.0),
    "thick": (-25.0, 25.0, 0.0), "level": (0.0, 1.0, 0.0), "coat": (0.0, 1.0, 0.0),
    "coverage": (0.0, 1.0, 1.0), "bias": (-1.0, 1.0, 0.0), "rvar": (0.0, 0.4, 0.1),
    "soft": (0.002, 0.5, 0.15), "opacity": (0.0, 1.0, 1.0),    # layer level
    "size": (0.0005, 10.0, 0.2), "scale": (0.0001, 100000.0, 1.0),  # field level
    "gain": (1.0, 6.0, 1.0),      # a field's patch contrast: stretches its own spread (noise Fac sigma ~0.1) to fill 0..1
}
_INT = {"detail": (0, 8, 2)}
_STRETCH = (0.1, 100.0, 1.0)
_WIDTH = (0.0005, 0.2, 0.004)      # a cracks field's line width, metres (default: a hairline)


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
    elif kind == "planks":
        for k in ("name", "scale", "size", "detail", "stretch"):
            if k in f:
                e.append(f"{where}.{k}: a planks field carries width/exposure/joint/seam/stagger "
                         f"(metres) and axis/run, not {k}")
        for k, (lo, hi, d) in _PLANK.items():
            if k in f:
                v, ee = _claim(f"{where}.{k}", f[k], lo, hi)
                e += ee
                if v is not None:
                    flat[k] = v
        for k, dflt in (("axis", "x"), ("run", "y")):
            a = f.get(k, dflt)
            if not isinstance(a, str) or a not in ("x", "y", "z"):
                e.append(f"{where}.{k}: 'x'|'y'|'z' (the object-space axis the "
                         f"{'width runs' if k == 'axis' else 'courses advance'} along)")
            else:
                flat[k] = a
        if flat.get("axis") == flat.get("run"):
            e.append(f"{where}: axis and run are the same axis {flat.get('axis')!r}; "
                     "width and courses need two different axes")
        if isinstance(flat.get("joint"), (int, float)) and isinstance(flat.get("width"), (int, float)) \
                and flat["joint"] >= flat["width"]:
            e.append(f"{where}: joint {flat['joint']} >= width {flat['width']} (no tab would be left)")
        if isinstance(flat.get("seam"), (int, float)) and isinstance(flat.get("exposure"), (int, float)) \
                and flat["seam"] >= flat["exposure"]:
            e.append(f"{where}: seam {flat['seam']} >= exposure {flat['exposure']} (no tab would be left)")
    else:
        for k in ("name", "scale"):
            if k in f:
                e.append(f"{where}.{k}: name/scale are for the 'attribute' kind only")
        for k, (lo, hi, d) in list(_NUM.items()) + list(_INT.items()):
            if k in ("size", "scale", "detail", "gain") and k in f:
                v, ee = _claim(f"{where}.{k}", f[k], lo, hi, integer=(k in _INT))
                e += ee
                if v is not None:
                    flat[k] = v
        if f.get("kind") == "cracks" and "width" in f:
            v, ee = _claim(f"{where}.width", f["width"], _WIDTH[0], _WIDTH[1])
            e += ee
            if v is not None:
                flat["width"] = v
        elif "width" in f:
            e.append(f"{where}.width: only a cracks field has a width (metres)")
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
    if not isinstance(claim.get("layers"), list) or not 1 <= len(claim.get("layers", [])) <= 8:
        e.append("layers: 1 to 8 layers")
        return e
    known = {"name", "layers"} | set(_NUM) - {"size", "scale", "detail"} | {"wet_below", "anchors"}
    for k in claim:
        if k not in known:
            e.append(f"{k}: unknown key (the spec is {sorted(known)})")
    if "anchors" in claim:
        if not isinstance(claim["anchors"], dict) or not claim["anchors"]:
            e.append("anchors: a map of part name -> its measured box (I8, the 'under' relation)")
        else:
            for part, a in claim["anchors"].items():
                if not isinstance(a, dict):
                    e.append(f"anchors.{part}: must be an object ({_BOX}, world metres)")
                    continue
                for k in _BOX:
                    if k not in a:
                        e.append(f"anchors.{part}.{k}: a part's box is 6 world-metre claims {_BOX}")
                    else:
                        _, ee = _claim(f"anchors.{part}.{k}", a[k])
                        e += ee
                vs = [a[k]["v"] for k in _BOX if k in a and isinstance(a[k], dict)
                      and isinstance(a[k].get("v"), (int, float))]
                if len(vs) == 6 and (vs[0] > vs[1] or vs[2] > vs[3] or vs[4] > vs[5]):
                    e.append(f"anchors.{part}: each lo must sit below its hi")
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
        known = {"name", "color", "field", "height_field", "placement", "cause", "cause_lo", "cause_hi",
                 "cause_part", "face"} \
            | {k for k in _NUM if k not in ("size", "scale", "detail", "macro", "micro", "grain", "warp", "vary",
                                           "sheen", "sheen_rough", "coat_rough")}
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
            if not isinstance(p, dict) or p.get("axis") not in ("x", "y", "z", "wallz"):
                e.append(f"{w}.placement: {{'axis': 'x'|'y'|'z'|'wallz', 'lo', 'hi'}} in metres (wallz: above the wall's own base)")
            else:
                lo, ee1 = _claim(f"{w}.placement.lo", p.get("lo"))
                hi, ee2 = _claim(f"{w}.placement.hi", p.get("hi"))
                e += ee1 + ee2
                if lo is not None and hi is not None and lo > hi:
                    e.append(f"{w}.placement: lo {lo} above hi {hi}")
        cause = l.get("cause", "none")
        if cause not in CAUSES:
            e.append(f"{w}.cause: {cause!r} not in {list(CAUSES)}")
        if cause == "corner":
            for k in ("cause_lo", "cause_hi"):
                _, ee = _claim(f"{w}.{k}", l.get(k))
                e += ee
        if cause == "facing":
            fc = l.get("face")
            if not (isinstance(fc, list) and len(fc) == 3):
                e.append(f"{w}.face: a facing cause needs face [dx, dy, dz] claims (the world direction the surface faces)")
            else:
                for j, c in enumerate(fc):
                    _, ee = _claim(f"{w}.face[{j}]", c)
                    e += ee
            for k in ("cause_lo", "cause_hi"):
                _, ee = _claim(f"{w}.{k}", l.get(k))
                e += ee
        if cause in _CAUSE_METRES:
            for k in ("cause_lo", "cause_hi"):
                if k not in l:
                    what = {"low": "heights above the ground", "edge": "distance from the edge",
                            "cavity": "distance from the concave edge", "under": "depth below the part"}[cause]
                    e.append(f"{w}.{k}: cause {cause!r} is placed in WORLD metres ({what}; I8: never "
                             "a fraction of the object's box or a subdivision level)")
                else:
                    _, ee = _claim(f"{w}.{k}", l[k])
                    e += ee
        if cause == "under":
            part = l.get("cause_part")
            if not isinstance(part, str) or not part:
                e.append(f"{w}.cause_part: cause 'under' names the part it sits under (an anchor)")
            elif part not in claim.get("anchors", {}):
                e.append(f"{w}.cause_part: {part!r} is not among the claim's anchors "
                         f"{sorted(claim.get('anchors', {}))}")
        for k in ("rough", "metal"):          # I9: reflectance is never a silent default
            if k not in l:
                e.append(f"{w}.{k}: reflectance is never a default — measured (matlight's two-light "
                         "fit) or assumed with the assumption named (STUDY 2.4: one photo cannot "
                         "give roughness)")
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
    for k in ("macro", "micro", "grain", "warp", "vary", "sheen", "sheen_rough", "coat_rough"):
        out[k] = num(claim.get(k), k)
    layers = []
    for l in claim["layers"]:
        r = dict(l)
        # 'rough' and 'metal' are NOT defaulted (I9): reflectance is measured (matlight's two-light
        # fit) or assumed with a source — validate() refuses a layer that lacks them.
        for k in ("relief", "thick", "level", "coat", "coverage", "bias",
                  "rvar", "soft", "opacity"):
            if k not in r:
                r[k] = {"v": _NUM[k][2], "tag": "adopted", "src": "matclaim default"}
        f = dict(l["field"])
        if f["kind"] == "attribute":
            f.setdefault("scale", {"v": 1.0, "tag": "adopted", "src": "matclaim default"})
        elif f["kind"] == "planks":
            for k, (lo, hi, d) in _PLANK.items():
                if k not in f:
                    f[k] = {"v": d, "tag": "adopted", "src": "matclaim default"}
            f.setdefault("axis", "x")
            f.setdefault("run", "y")
        else:
            for k in ("size", "scale"):
                if k in ("size",) and k not in f:
                    f[k] = {"v": _NUM[k][2], "tag": "adopted", "src": "matclaim default"}
            if "detail" not in f:
                f["detail"] = {"v": _INT["detail"][2], "tag": "adopted", "src": "matclaim default"}
            f.setdefault("stretch", [{"v": _STRETCH[2], "tag": "adopted", "src": "matclaim default"}] * 3)
            if f["kind"] == "cracks" and "width" not in f:
                f["width"] = {"v": _WIDTH[2], "tag": "adopted", "src": "matclaim default"}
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
           "rings": lambda f: f["detail"]["v"] + 2, "bricks": lambda f: 2, "blocks": lambda f: 2,
           "attribute": lambda f: 1, "planks": lambda f: 2, "cracks": lambda f: 8}
    def _gc(f):
        g = f.get("gain", {"v": 1.0}); return 1 if (g["v"] if isinstance(g, dict) else g) > 1.0 else 0
    r = resolve(claim)
    fields = {}
    for l in r["layers"]:
        fields[_canon(l["field"])] = l["field"]
        if "height_field" in l:
            fields[_canon(l["height_field"])] = l["height_field"]
    return sum(per[f["kind"]](f) + _gc(f) for f in fields.values()) + len(r["layers"]) + 6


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
    for k in ("macro", "micro", "grain", "warp", "vary", "sheen", "sheen_rough", "coat_rough", "wet_below"):
        if k in r:
            one(k, r[k])
    if "anchors" in r:
        one("anchors", r["anchors"])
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
            attrs.add("bl_edge_dist")
        if l.get("cause") == "cavity":
            attrs.add("bl_cavity_dist")
    nums = _walk(r)
    n = {}
    for _, tag, _, _ in nums:
        n[tag] = n.get(tag, 0) + 1
    census = ", ".join(f"{v} {k}" for k, v in sorted(n.items())) + f" ({sum(1 for x in nums if x[3])} defaults)"
    placed = []
    for i, l in enumerate(r["layers"]):
        nm = l.get("name", f"layer {i}")
        where = ""
        c = l.get("cause", "none")
        if c == "low":
            where = f", low {l['cause_lo']['v']}..{l['cause_hi']['v']} m"
        elif c in ("edge", "cavity"):
            where = f", {c} {l['cause_lo']['v']}..{l['cause_hi']['v']} m of the edge"
        elif c == "under":
            a = r["anchors"][l["cause_part"]]
            where = (f", under {l['cause_part']} (underside {a['z_lo']['v']} m, "
                     f"{l['cause_lo']['v']} m deep)")
        if "placement" in l:
            p = l["placement"]
            placed.append(f"{nm} placed {p['axis']} {p['lo']['v']}..{p['hi']['v']} m "
                          f"({p['lo'].get('tag')}){where}")
        else:
            cover = ('everywhere' if l['coverage']['v'] >= 1 and c == "none"
                     else 'fills its band' if l['coverage']['v'] >= 1
                     else str(l['coverage']['v']) + ' coverage')
            placed.append(f"{nm} {cover}{where}")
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
    """one scalar field in object space; a procedural field with gain > 1 has its own spread stretched
    around .5 (clamp 0..1): a thin wash shows its substrate in broad patches, which is a coverage fact,
    not a wider palette. attribute/planks/cracks/rings fields are returned untouched."""
    v = _field_raw(t, coord, f)
    g = f.get("gain", 1.0)
    g = g["v"] if isinstance(g, dict) else g
    if f["kind"] in ("noise", "cells", "bricks", "blocks") and abs(g - 1.0) > 1e-9:
        return _clamp01(t, _math(t, "ADD", .5, _math(t, "MULTIPLY", _math(t, "SUBTRACT", v, .5), g)))
    return v


def _field_raw(t, coord, f):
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
    if f["kind"] == "cracks":
        # a Voronoi DISTANCE_TO_EDGE lattice: 1 on the crack lines, 0 between them; size = the
        # cell pitch in metres, width = the crack's own width in metres (a hairline by default),
        # stretch an anisotropic squeeze of the lattice
        mc = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY")
        t.links.new(coord, mc.inputs[0])
        mc.inputs[1].default_value = [1 / (f["size"] * s_) for s_ in f["stretch"]]
        vn = _n(t, "ShaderNodeTexVoronoi"); vn.feature = "DISTANCE_TO_EDGE"
        vn.inputs["Scale"].default_value = 1.0
        t.links.new(mc.outputs[0], vn.inputs["Vector"])
        mr = _n(t, "ShaderNodeMapRange"); mr.clamp = True
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = max(1e-6, f.get("width", _WIDTH[2]) / (2 * f["size"]))
        mr.inputs["To Min"].default_value = 1.0; mr.inputs["To Max"].default_value = 0.0
        t.links.new(vn.outputs["Distance"], mr.inputs["Value"])
        return mr.outputs["Result"]
    if f["kind"] == "planks":
        # the pattern operator (I11): a tab lattice in object space, every size a metre number —
        # width the pitch, exposure the course step, joint/seam the gaps, stagger the per-course
        # offset. fac is 1 inside a tab, 0 in the joints: the mask, like bricks, is the pattern.
        # coord is UNWARPED (compile passes it exact): joints must stay straight.
        sep = _n(t, "ShaderNodeSeparateXYZ")
        t.links.new(coord, sep.inputs[0])
        i = {"x": 0, "y": 1, "z": 2}
        u, v = sep.outputs[i[f["axis"]]], sep.outputs[i[f["run"]]]
        vc = _math(t, "DIVIDE", v, f["exposure"])               # v / exposure
        course = _math(t, "FLOOR", vc)                           # the course index
        u2 = _math(t, "ADD", u, _math(t, "MULTIPLY", course, f["stagger"]))
        fu = _math(t, "FRACT", _math(t, "DIVIDE", u2, f["width"]))
        fv = _math(t, "FRACT", vc)
        side = _math(t, "GREATER_THAN", fu, f["joint"] / f["width"])
        across = _math(t, "GREATER_THAN", fv, f["seam"] / f["exposure"])
        return _math(t, "MULTIPLY", side, across)
    m = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY")
    t.links.new(coord, m.inputs[0])
    m.inputs[1].default_value = [1 / (f["size"] * s) for s in f["stretch"]]
    v, kind = m.outputs[0], f["kind"]
    if kind == "cells":
        n = _n(t, "ShaderNodeTexVoronoi")
    elif kind == "blocks":
        # per-block value (29 Dec): a Voronoi cell's Colour output is a continuous random 0..1 per cell and the
        # cells are irregular polygons (rubble); size = the cell pitch in metres. The mortar joints are a 'cracks'
        # field at the same size (its distance-to-edge lattice IS the cell border). The Brick node's Colour output
        # measured bimodal (0 or 1 by the offset pattern), so it was not a per-block value.
        vn = _n(t, "ShaderNodeTexVoronoi"); vn.feature = "F1"
        vn.inputs["Scale"].default_value = 1.0; vn.inputs["Randomness"].default_value = 1.0
        t.links.new(v, vn.inputs["Vector"])
        bw = _n(t, "ShaderNodeRGBToBW"); t.links.new(vn.outputs["Color"], bw.inputs[0])
        return bw.outputs[0]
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
    if kind == "noise":
        n.inputs["Roughness"].default_value = f.get("rough", 0.5)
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

RENDER_SECONDS = [0.0]       # the LAST render op's own duration (the I10 benchmark reads it)


def probe_render(mat, res=96, width=1.0, point=False, wall=False, res_y=None, device=None, threads=None):
    """the calibration probe: an orthographic view of a plane under a WHITE world; returns linear RGB
    pixels. A throwaway scene, so nothing of the caller's is touched. res_y renders a non-square image
    (a 1080p benchmark is res=1920, res_y=1080; the array comes back (res_y, res, 3)); device 'GPU'
    renders on the Cycles devices enabled in the preferences (the caller sets compute_device_type);
    threads fixes the CPU thread count (the owner's 8-of-16 law). RENDER_SECONDS[0] carries the
    render OPERATOR's own duration, so a benchmark times the render, not the EXR write and read."""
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
    r.resolution_x = res
    r.resolution_y = res_y if res_y else res
    if threads:                       # the owner's law: CPU jobs keep 8 of 16 threads
        r.threads_mode = "FIXED"
        r.threads = threads
    if device:
        sc.cycles.device = device
    if point:                             # no pixel averaging, or the measured spread shrinks
        r.filter_size = .01
        sc.cycles.samples = 1
    r.image_settings.file_format = "OPEN_EXR"
    path = os.path.join(tempfile.mkdtemp(), "p.exr")
    r.filepath = path
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True, scene=sc.name)
    RENDER_SECONDS[0] = time.perf_counter() - t0
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res_y if res_y else res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    for coll, x in ((bpy.data.scenes, sc), (bpy.data.objects, ob), (bpy.data.objects, co),
                    (bpy.data.meshes, me), (bpy.data.cameras, cam), (bpy.data.worlds, w)):
        coll.remove(x)
    return px


def quantiles(f):
    """the measured distribution of a PROCEDURAL field, so 'coverage 0.3' really covers 30 percent.
    Attribute fields never come here: their calibration is the mesh they are read on."""
    key = (f["kind"], f["detail"])
    if f["kind"] == "cracks":
        key = key + (round(float(f.get("width", _WIDTH[2])) / float(f["size"]), 6),)
    if key not in _CDF:
        probe = dict(f, size=1.0, stretch=[1, 1, 1])
        if f["kind"] == "cracks":          # size 1: keep the line's share of the cell the same
            probe["width"] = float(f.get("width", _WIDTH[2])) / float(f["size"])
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

    anchors = {k: {b: v["v"] for b, v in a.items()} for k, a in claim.get("anchors", {}).items()}

    def cause(kind, l):
        key = (kind, l["cause_part"]) if kind == "under" else kind   # two 'under' layers may name
        if key not in causes:                                        # different parts
            geo = _n(t, "ShaderNodeNewGeometry").outputs["Position"]
            if kind == "low":        # world metres above the ground, never the object's own box
                # MapRange cannot take From Min > From Max (measured: the band inverts), so the
                # ramp runs lo..hi and is subtracted from 1: full below lo, gone above hi
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(geo, sep.inputs[0])
                causes[key] = _math(t, "SUBTRACT", 1,
                                    _smooth(t, sep.outputs[2], l["cause_lo"]["v"], l["cause_hi"]["v"]))
            elif kind in ("edge", "cavity"):
                # I8: the band is METRES from the edge — bl_edge_dist / bl_cavity_dist, the true
                # metric distance BL_Masks writes. Full strength to cause_lo, gone beyond cause_hi;
                # never a subdivision level (the old one-cell band, STUDY 3.9).
                a = _n(t, "ShaderNodeAttribute", attribute_name="bl_" + kind + "_dist")
                causes[key] = _math(t, "SUBTRACT", 1,
                                    _smooth(t, a.outputs["Fac"], l["cause_lo"]["v"], l["cause_hi"]["v"]))
            elif kind == "under":
                # I8: a relation to a NAMED part. The streak starts at that part's underside
                # (the anchor's z_lo) and reaches cause_lo metres down, inside its footprint.
                # The z ramp runs upward (From Min below From Max): 0 deep, 1 at the underside.
                an = anchors[l["cause_part"]]
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(geo, sep.inputs[0])
                z_top = an["z_lo"]
                m = _smooth(t, sep.outputs[2], z_top - l["cause_lo"]["v"], z_top - l["cause_hi"]["v"])
                edge = .25 * (l["cause_lo"]["v"] - l["cause_hi"]["v"])   # a quarter of the depth
                for ax, lo, hi in ((0, an["x_lo"], an["x_hi"]), (1, an["y_lo"], an["y_hi"])):
                    f_in = _smooth(t, sep.outputs[ax], lo - edge, lo + edge)
                    f_out = _smooth(t, sep.outputs[ax], hi - edge, hi + edge)
                    m = _math(t, "MULTIPLY", m, _math(t, "MULTIPLY", f_in,
                                                      _math(t, "SUBTRACT", 1, f_out)))
                causes[key] = m
            elif kind == "corner":
                # curvature: 1 where the bevel normal differs from the true normal (Sharp edges and
                # corners); cause_lo/cause_hi = the dot bounds (1 = flat). A Bevel node of radius
                # 0.04 m gives the smoothed normal; no attribute or mask layer needed.
                bv = _n(t, "ShaderNodeBevel"); bv.samples = 4; bv.inputs["Radius"].default_value = 0.04
                dt = _n(t, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Normal"], dt.inputs[0])
                t.links.new(bv.outputs["Normal"], dt.inputs[1])
                causes[key] = _clamp01(t, _math(t, "SUBTRACT", 1.0, _smooth(t, dt.outputs["Value"], l["cause_lo"]["v"], l["cause_hi"]["v"])))
            elif kind == "walllow":
                # metres above the WALL'S OWN base (attribute wall_z, written by BL_PanelLocal): the
                # consult's fault 4: world z is blind to a stilted upper storey
                at = _n(t, "ShaderNodeAttribute", attribute_name="wall_z")
                causes[key] = _math(t, "SUBTRACT", 1, _smooth(t, at.outputs["Fac"], l["cause_lo"]["v"], l["cause_hi"]["v"]))
            elif kind == "facing":
                # world normal . (-face direction): 1 on the windward side, 0 on the lee
                fd = _n(t, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Normal"], fd.inputs[0])
                d = [c["v"] for c in l["face"]]
                ln = (d[0] ** 2 + d[1] ** 2 + d[2] ** 2) ** 0.5 or 1.0
                fd.inputs[1].default_value = [-x / ln for x in d]
                causes[key] = _clamp01(t, _smooth(t, fd.outputs["Value"], l["cause_lo"]["v"], l["cause_hi"]["v"]))
            elif kind == "up":
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
                causes[key] = _smooth(t, sep.outputs[2], .3, 1.0)
        return causes[key]

    def field_node(f):
        key = _canon(f)
        if key not in fields:
            exact = f["kind"] in ("bricks", "attribute", "planks")  # an attribute is the mesh's own: no warp;
            # planks joints must stay straight, so the lattice too reads the unwarpED coordinate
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
        if kind == "planks" and l.get("cause", "none") == "none":
            mask = f             # the lattice IS the mask: the under layer shows in the joints, so
            # a planks layer's joint/seam metres are its coverage (a 6 mm joint of a 172 mm pitch
            # is 3.5 percent); the 'coverage' number is inert without a cause, like bricks'
        elif cov >= 1 and l.get("cause", "none") == "none":
            mask = 1.0
        elif cov >= 1 and l.get("cause", "none") != "none":
            # I8: coverage 1 WITH a cause means the layer fills its cause's own region — the band
            # IS the cause's metres. The threshold path below cannot say this: it puts the cutoff
            # below the field's minimum, where cause 0 still passes (measured: moss at a constant
            # 60 percent over a whole 3 m wall, the band gone). 'bias' is inert here.
            mask = cause(l["cause"], l)
        elif kind in ("bricks", "cracks") and l.get("cause", "none") == "none":
            mask = f             # joint mask is already 0/1 (bricks) or 1 on the lattice lines (cracks: rubble joints); coverage is set by the pattern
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
            # the patche pattern comes from the FIELD alone (coverage is calibrated on the field), then
            # the cause GATES it: bias 0 = the cause is ignored (uniform patches), bias 1 = patches only
            # inside the cause's region, between = a share leaks everywhere. (Before this, bias>0 moved
            # the field's threshold: the cause boosted coverage inside its region but the same patches
            # stayed everywhere else, and bias 0 left the cause dead — v22's wall painted its daub core
            # over 65 percent of the whole surface, the owner's 'damage happens uniformly'.)
            mask = _smooth(t, f, thr - half, thr + half)
            if l.get("cause", "none") != "none" and l["bias"]["v"] > 0:
                gate = _mix(t, l["bias"]["v"], 1.0, cause(l["cause"], l))
                mask = _math(t, "MULTIPLY", mask, gate)
        if l["opacity"]["v"] < 1:
            mask = _math(t, "MULTIPLY", mask, l["opacity"]["v"])
        if "placement" in l:                 # world metres: the layer appears above lo, full from hi
            p = l["placement"]
            sep = _n(t, "ShaderNodeSeparateXYZ")
            t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
            if p["axis"] == "wallz":
                ax = _n(t, "ShaderNodeAttribute", attribute_name="wall_z").outputs["Fac"]
            else:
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

    def noise(scale, detail, rough=0.5):
        n = _n(t, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        t.links.new(coord, n.inputs["Vector"])
        return _math(t, "SUBTRACT", n.outputs[0], .5)

    def scale_color(c, f):
        m = _n(t, "ShaderNodeVectorMath", operation="SCALE")
        t.links.new(c, m.inputs[0])
        _set(t, m.inputs["Scale"], f)
        return m.outputs[0]

    # two band-limited micro octaves that survive a 960 px view (consult 28 Dec: 260/m sat above the
    # 138/m pixel Nyquist and the denoiser erased it): 45/m (22 mm) and 110/m (9 mm), both detail 5/3
    # at persistence 0.65, carried by a SECOND Bump chained onto the meso bump's normal
    big, mid, fine = noise(1.3, 3), noise(45.0, 5, 0.65), noise(110.0, 3, 0.65)
    coarse = noise(22.0, 3, 0.60)
    acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", big, 1.6 * r["macro"]["v"])))
    acc[1] = _math(t, "ADD", acc[1], _math(t, "ADD", _math(t, "MULTIPLY", big, .35), _math(t, "MULTIPLY", fine, .3)))
    if r["grain"]["v"]:         # albedo speckle: 22 mm + 9 mm band, strong enough to survive 960 px + OIDN
        gsp = _math(t, "ADD", _math(t, "MULTIPLY", mid, .65), _math(t, "MULTIPLY", fine, .35))
        acc[0] = scale_color(acc[0], _math(t, "MAXIMUM", _math(t, "ADD", 1, _math(t, "MULTIPLY", gsp, 2.4 * r["grain"]["v"])), .05))
    if r["vary"]["v"]:          # differs per object AND per geometry-nodes instance
        rnd = _math(t, "SUBTRACT", _n(t, "ShaderNodeObjectInfo").outputs["Random"], .5)
        acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", rnd, 1.6 * r["vary"]["v"])))
    if "wet_below" in claim:          # world-space waterline, darkened and glossy
        sep = _n(t, "ShaderNodeSeparateXYZ")
        t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
        z = _math(t, "ADD", sep.outputs[2], _math(t, "MULTIPLY", big, .08))
        # wet BELOW the line: the ramp runs up and is subtracted (MapRange inverts on From Min >
        # From Max — the same measured fault the 'low' cause had)
        wet = _math(t, "SUBTRACT", 1,
                    _smooth(t, z, claim["wet_below"]["v"] - .01, claim["wet_below"]["v"] + .03))
        acc[0] = scale_color(acc[0], _mix(t, wet, 1.0, .45))
        acc[1] = _mix(t, wet, acc[1], .07)
        acc[4] = _mix(t, wet, acc[4], .6)

    bump = _n(t, "ShaderNodeBump")                    # meso: layer heights are in mm, Distance .001 m -> 1 unit = 1 mm
    bump.inputs["Distance"].default_value = .001
    bump.inputs["Strength"].default_value = 1.0
    _set(t, bump.inputs["Height"], acc[3])
    micro = _n(t, "ShaderNodeBump")                   # micro: the physically sampled band only (PHYSICS_DERIVATION 2026-12-28):
    # pixel pitch 3.65 mm -> 2 px = 7.3 mm Nyquist wavelength; features shorter than that cannot shade this view.
    # octaves 22/m (45 mm, w .45), 45/m (22 mm, w .35), 110/m (9 mm, w .20); Distance .010 m at micro 1.0 (calibrated below).
    micro.inputs["Strength"].default_value = 1.0 * min(r["micro"]["v"], 1.0)
    # CALIBRATED 29 Dec on the Cycles Normal pass of the 2.5 m close view (scripts/qa_normal_v32.py, inlier tilt std):
    # the geometry alone reads 1.24 deg; the micro adds 1.47 deg at Distance .010 m (nothing at .0045), and tilt is linear
    # in Distance, .038 read 4.15 total (3.96 micro: sub-linear, the pixel footprint averages the 9 mm octave), so the band's
    # mid (5.7 total) needs .052 m. The node's Height has a Fac sigma of ~.006 in this band: .052 x .006 = sigma_h ~.3 mm,
    # the derived .26..0.44 mm at the 22/m octave.
    # 29 Dec, DECIDED BY THE JUDGE (v37/v38 vs v39a): Distance .052 (the derived 4.2..7.2 deg band) read as sandpaper; the same
    # face at .010 (about 1.0 deg of micro tilt on the Normal pass) passed as smooth hand-troweled limewash. micro 1.0 = .010 m.
    micro.inputs["Distance"].default_value = .010 * r["micro"]["v"]
    # weights .60/.30/.10 (29 Dec, v37): the tilt band belongs to the 45 and 22 mm trowel waves; the 9 mm wave at .20
    # read as uniform sandpaper (v36 close) and a limewash face carries little power there
    mh = _math(t, "ADD", .5, _math(t, "ADD", _math(t, "MULTIPLY", coarse, .70),
                                  _math(t, "ADD", _math(t, "MULTIPLY", mid, .25), _math(t, "MULTIPLY", fine, .05))))
    _set(t, micro.inputs["Height"], mh)
    t.links.new(bump.outputs[0], micro.inputs["Normal"])
    for name, v in (("Base Color", acc[0]), ("Roughness", acc[1]), ("Metallic", acc[2]), ("Coat Weight", acc[4])):
        _set(t, bsdf.inputs[name], v)
    bsdf.inputs["Coat Roughness"].default_value = r["coat_rough"]["v"]
    bsdf.inputs["Sheen Weight"].default_value = r["sheen"]["v"]
    bsdf.inputs["Sheen Roughness"].default_value = r["sheen_rough"]["v"]
    bsdf.inputs["Sheen Tint"].default_value = (0.85, 0.82, 0.75, 1.0)
    t.links.new(micro.outputs[0], bsdf.inputs["Normal"])
    t.links.new(bsdf.outputs[0], out.inputs["Surface"])
    mat["bl_claim"] = _dump(claim)
    mat["bl_cost"] = c
    return mat


# ---------------------------------------------------------------- the file, the cache, the rebuild

def from_patch(patch_box, frac, src, tag="measured"):
    """the photo measurement's height_in_patch (see.measure S 109: 0 at the PATCH'S TOP, 1 at its
    bottom) + the camera-solved patch box in world metres -> the world height as a claim, ready for
    a placement or a cause_lo / cause_hi. This is the bridge I8 asks for: pixels say WHERE IN THE
    PATCH, the camera solve says WHERE IN THE WORLD, and the claim records both in its source."""
    z_top, z_bot = max(patch_box[2]), min(patch_box[2])
    z = z_top - float(frac) * (z_top - z_bot)
    return {"v": round(z, 6), "tag": tag, "src": src}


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
    """BL_Masks: writes bl_edge (convex) and bl_cavity (concave) plus bl_edge_dist and bl_cavity_dist —
    the DISTANCE IN METRES to the nearest sharp convex / concave edge — as GN attributes on POINT.

    I8 (STUDY verdict 9): the wear band's width is a metre number read from bl_*_dist, never a
    subdivision level. The group still subdivides, but by a METRES-SIZED cell: the level is derived
    inside the group from the mesh's own bounding box and the 'Cell' input (ceil(log2(size / cell)),
    clamped 0..6), so the interpolated distance field is accurate to about one cell everywhere —
    on a flat face the linear interpolation of the distance is exact whatever the cell."""
    g = bpy.data.node_groups.get("BL_Masks")
    if g:
        return g
    g = bpy.data.node_groups.new("BL_Masks", "GeometryNodeTree")
    g.description = ("Writes bl_edge/bl_cavity (intensity) and bl_edge_dist/bl_cavity_dist (metres to "
                     "the nearest sharp edge) for BL materials. The subdivision is sized by 'Cell' in "
                     "metres, never by a level (I8).")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    cell = g.interface.new_socket("Cell", in_out="INPUT", socket_type="NodeSocketFloat")
    cell.default_value, cell.min_value, cell.max_value = .05, .002, 1.0
    sh = g.interface.new_socket("Sharp Angle", in_out="INPUT", socket_type="NodeSocketFloat")
    sh.default_value, sh.min_value = .8, .05
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    i = _n(g, "NodeGroupInput").outputs

    # the level FROM THE METRES CELL: ceil(log2(max dimension / cell)), clamped 0..6
    bb = _n(g, "GeometryNodeBoundBox")
    g.links.new(i["Geometry"], bb.inputs["Geometry"])
    size = _n(g, "ShaderNodeVectorMath", operation="SUBTRACT")
    g.links.new(bb.outputs["Max"], size.inputs[0])
    g.links.new(bb.outputs["Min"], size.inputs[1])
    sep = _n(g, "ShaderNodeSeparateXYZ")
    g.links.new(size.outputs[0], sep.inputs[0])
    mx = _math(g, "MAXIMUM", sep.outputs["X"], _math(g, "MAXIMUM", sep.outputs["Y"], sep.outputs["Z"]))
    ratio = _math(g, "DIVIDE", mx, i["Cell"])
    lv = _math(g, "CEIL", _math(g, "LOGARITHM", ratio, 2))
    lv = _math(g, "MAXIMUM", _math(g, "MINIMUM", lv, 6), 0)     # clamp 0..6 (memory: no level 7)

    sub = _n(g, "GeometryNodeSubdivideMesh")
    g.links.new(i["Geometry"], sub.inputs["Mesh"])
    g.links.new(lv, sub.inputs["Level"])
    signed = _n(g, "GeometryNodeInputMeshEdgeAngle").outputs["Signed Angle"]
    geo = sub.outputs[0]
    for name, sign in (("bl_edge", 1.0), ("bl_cavity", -1.0)):
        # the intensity attribute (STUDY 10: the signs are right, kept as they were)
        st = _n(g, "GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
        g.links.new(geo, st.inputs["Geometry"])
        st.inputs["Name"].default_value = name
        v = _math(g, "DIVIDE", _math(g, "MULTIPLY", signed, sign), i["Sharp Angle"])
        v.node.use_clamp = True
        g.links.new(v, st.inputs["Value"])
        geo = st.outputs["Geometry"]
        # the DISTANCE attribute (I8): metres to the nearest edge of this kind, via geometry
        # proximity — an edge counts when its intensity passes 0.1 (a real corner, not noise)
        sel = _math(g, "GREATER_THAN", v, 0.1)
        edges = _n(g, "GeometryNodeSeparateGeometry", domain="EDGE")
        g.links.new(geo, edges.inputs["Geometry"])
        g.links.new(sel, edges.inputs["Selection"])
        prox = _n(g, "GeometryNodeProximity", target_element="EDGES")
        g.links.new(edges.outputs["Selection"], prox.inputs["Geometry"])
        # an empty target (a box has no concave edge) would answer distance 0 — every point
        # "on" the edge; the node's Is Valid flags it, and we answer 1e6 instead
        big = _math(g, "MULTIPLY", _math(g, "SUBTRACT", 1, prox.outputs["Is Valid"]), 1e6)
        dist = _math(g, "MAXIMUM", prox.outputs["Distance"], big)
        st = _n(g, "GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
        g.links.new(geo, st.inputs["Geometry"])
        st.inputs["Name"].default_value = name + "_dist"
        g.links.new(dist, st.inputs["Value"])
        geo = st.outputs["Geometry"]
    g.links.new(geo, _n(g, "NodeGroupOutput").inputs["Geometry"])
    return g


def add_masks(obj, cell=0.05):
    """BL_Masks as a modifier on any object: the intensity and the METRE distance attributes the
    'edge' and 'cavity' causes read. cell: the target subdivision size in metres (the group derives
    the level from the object's own extent)."""
    mod = obj.modifiers.get("BL_Masks") or obj.modifiers.new("BL_Masks", "NODES")
    mod.node_group = mask_group()
    ident = next(s.identifier for s in mod.node_group.interface.items_tree
                 if s.name == "Cell")
    getattr(mod.properties.inputs, ident).value = cell
    return mod
