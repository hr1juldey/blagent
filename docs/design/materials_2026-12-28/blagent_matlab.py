"""blagent_matlab: layer-stack JSON -> procedural PBR node groups (Blender 5.3).

The model never writes nodes. It fills schema(); compile_material() does the rest.
  analyze()        photo crop -> numbers (palette, coverage, feature period, grain)
  schema()         JSON schema for grammar-constrained decoding
  validate()       short, fixable error strings
  compile_material()  spec -> material (one BSDF, one bump, shared fields, cost budget)
  add_masks()      Geometry Nodes edge/cavity attributes for any mesh
  fit()            render under white light, correct albedo toward a target
"""
import json, math, os, tempfile
import bpy
import numpy as np

BUDGET = 40                       # cost units, about one noise octave each
CAUSES = ["none", "edge", "cavity", "up", "low"]
KINDS = ["noise", "cells", "rings", "bricks"]

# Units, not materials. size/relief/thick: metres, mm, mm. level = how much it fills what is below.
def _p(color, rough, metal=0, kind="noise", size=0.2, detail=2, relief=0.0, thick=0.0,
       level=0.0, coat=0.0, coverage=1.0, cause="none", bias=0.0, rvar=0.1, opacity=1.0,
       stretch=(1, 1, 1), soft=0.15):
    return dict(color=list(color), rough=rough, metal=metal,
                field=dict(kind=kind, size=size, detail=detail, stretch=list(stretch)),
                relief=relief, thick=thick, level=level, coat=coat, coverage=coverage,
                cause=cause, bias=bias, rvar=rvar, soft=soft, opacity=opacity)

PRESETS = {
    "steel":     _p(("#8f8d8a", "#a3a19d"), .35, 1, size=.05, relief=.02),
    "brushed":   _p(("#b4b5b6", "#c6c7c8"), .30, 1, size=.004, stretch=(40, 1, 1), relief=.01),
    "copper":    _p(("#f0b9a0", "#e8a98c"), .30, 1, size=.1),
    "gold":      _p(("#ffe29b", "#f7d27e"), .25, 1, size=.1),
    "paint":     _p(("#7a1f1c", "#8a2a22"), .40, size=.3, relief=.03, thick=.15, level=.8),
    "plastic":   _p(("#2b2d31", "#313338"), .45, size=.002, relief=.02, rvar=.05),
    "concrete":  _p(("#8c8a85", "#a5a29c"), .85, size=.25, detail=4, relief=1.5),
    "pores":     _p(("#55524e", "#6a6762"), .95, kind="cells", size=.015, detail=0,
                    relief=-.8, coverage=.12, soft=.05),
    "wood":      _p(("#6b4526", "#a87a4a"), .55, kind="rings", size=.012, relief=.15,
                    stretch=(1, 1, 8)),
    "brick":     _p(("#8a4a35", "#a05a40"), .85, kind="bricks", size=.075, relief=.5),
    "mortar":    _p(("#9a958c", "#aba69d"), .95, kind="bricks", size=.075, relief=1.0,
                    thick=-4.0, level=1.0, coverage=.2, soft=.05),
    "rust":      _p(("#5a2a14", "#9c5424"), .90, size=.08, detail=4, relief=.6, thick=.1,
                    coverage=.3, cause="edge", bias=.15, soft=.08),
    "grime":     _p(("#2a241c", "#3a3228"), .80, size=.15, detail=3, coverage=.2,
                    cause="cavity", bias=.5, opacity=.75),
    "dust":      _p(("#a89c88", "#b8ad99"), .97, size=.2, thick=.05, coverage=.15,
                    cause="up", bias=.1, soft=.25, opacity=.4),
    "moss":      _p(("#26310c", "#59661c"), .9, size=.09, detail=4, relief=2.5, thick=1.5,
                    coverage=.2, cause="low", bias=.35, soft=.25),
    "streaks":   _p(("#2c2a1f", "#4a4530"), .75, size=.07, detail=3, stretch=(1, 1, 14),
                    coverage=.3, soft=.45, opacity=.55),
    "lichen":    _p(("#8f9478", "#b9bba6"), .9, size=.05, detail=4, relief=.6, thick=.3,
                    coverage=.08, soft=.15, opacity=.5),
    "stone":     _p(("#3c3a36", "#8b857a"), .65, size=.09, detail=4, relief=.8, rvar=.25),
    "speckle":   _p(("#b9b4a8", "#d6d2c8"), .5, kind="cells", size=.006, detail=0,
                    coverage=.15, soft=.05, opacity=.7),
    # neutral units: every number comes from measurement (blagent_see)
    "dielectric": _p(("#808080", "#909090"), .6),
    "metal":      _p(("#b0b0b0", "#c0c0c0"), .35, 1),
    "clearcoat": _p(("#808080", "#808080"), .08, coat=1.0, thick=.05, level=1.0, rvar=0),
}
TINTLESS = {"clearcoat"}          # keeps the colour below it
LOCKED = {"steel", "brushed", "copper", "gold", "clearcoat"}   # measured reflectance; fit() leaves it

# ---------------------------------------------------------------- spec
def schema():
    hexc = {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
    num = lambda a, b: {"type": "number", "minimum": a, "maximum": b}
    field = {"type": "object", "additionalProperties": False, "properties": {
        "kind": {"enum": KINDS}, "size": num(.0005, 10), "detail": {"type": "integer", "minimum": 0, "maximum": 4},
        "stretch": {"type": "array", "items": num(.1, 100), "minItems": 3, "maxItems": 3}}}
    layer = {"type": "object", "additionalProperties": False, "required": ["preset"], "properties": {
        "preset": {"enum": list(PRESETS)}, "color": {"type": "array", "items": hexc, "minItems": 2, "maxItems": 2},
        "rough": num(.02, 1), "coverage": num(0, 1), "cause": {"enum": CAUSES}, "bias": num(-1, 1),
        "relief": num(-5, 5), "thick": num(-10, 10), "level": num(0, 1), "soft": num(.01, .5),
        "rvar": num(0, .4), "opacity": num(0, 1), "field": field}}
    return {"type": "object", "additionalProperties": False, "required": ["name", "layers"], "properties": {
        "name": {"type": "string"}, "macro": num(0, 1), "micro": num(0, 2), "grain": num(0, 4), "warp": num(0, 1),
        "vary": num(0, 1), "wet_below": num(-1000, 1000), "layers": {"type": "array", "items": layer, "minItems": 1, "maxItems": 5}}}

def validate(v, s=None, path="spec"):
    """Tiny subset of JSON Schema, enough for schema(). Returns a list of errors."""
    s = s or schema()
    if "enum" in s:
        return [] if v in s["enum"] else [f"{path}: '{v}' not in {s['enum']}"]
    t = s["type"]
    ok = {"object": dict, "array": list, "string": str, "number": (int, float), "integer": int}[t]
    if not isinstance(v, ok):
        return [f"{path}: expected {t}"]
    e = []
    if t == "object":
        e += [f"{path}: missing '{k}'" for k in s.get("required", []) if k not in v]
        for k, x in v.items():
            e += validate(x, s["properties"][k], f"{path}.{k}") if k in s["properties"] else [f"{path}: unknown key '{k}'"]
    elif t == "array":
        if not s.get("minItems", 0) <= len(v) <= s.get("maxItems", 99):
            e.append(f"{path}: wrong item count")
        for i, x in enumerate(v):
            e += validate(x, s["items"], f"{path}[{i}]")
    elif t in ("number", "integer") and not s.get("minimum", -1e30) <= v <= s.get("maximum", 1e30):
        e.append(f"{path}: {v} outside [{s.get('minimum')}, {s.get('maximum')}]")
    elif t == "string" and "pattern" in s:
        import re
        if not re.match(s["pattern"], v):
            e.append(f"{path}: not a #rrggbb colour")
    return e

def resolve(spec):
    out = []
    for l in spec["layers"]:
        r = json.loads(json.dumps(PRESETS[l["preset"]]))
        r["field"].update(l.get("field", {}))
        r.update({k: v for k, v in l.items() if k != "field"})
        out.append(r)
    out[0].update(coverage=1.0, cause="none")       # substrate is everywhere
    return out

def cost(layers):
    per = {"noise": lambda f: f["detail"] + 1, "cells": lambda f: 9 * (f["detail"] + 1),
           "rings": lambda f: f["detail"] + 2, "bricks": lambda f: 2}
    fields = {json.dumps(l["field"], sort_keys=True): l["field"] for l in layers}
    return sum(per[f["kind"]](f) for f in fields.values()) + len(layers) + 6   # warp, macro, micro

# ---------------------------------------------------------------- node helpers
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
    _set(t, n.inputs[0], a); _set(t, n.inputs[1], b)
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

def _linear(hexc):
    c = np.array([int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

def _hex(lin):
    l = np.clip(lin, 0, 1)
    s = np.where(l <= .0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - .055)
    return "#" + "".join(f"{int(round(x * 255)):02x}" for x in s)

def _field(t, coord, f):
    """One procedural scalar field in object space (no UVs, any mesh)."""
    m = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY")
    t.links.new(coord, m.inputs[0])
    m.inputs[1].default_value = [1 / (f["size"] * s) for s in f["stretch"]]
    v, kind = m.outputs[0], f["kind"]
    if kind == "cells":
        n = _n(t, "ShaderNodeTexVoronoi")
    elif kind == "bricks":
        n = _n(t, "ShaderNodeTexBrick")
        # size = course height; 2D pattern: (x+y, z) on walls, (x, y) on floors
        sep = _n(t, "ShaderNodeSeparateXYZ"); com = _n(t, "ShaderNodeCombineXYZ")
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
        sep = _n(t, "ShaderNodeSeparateXYZ"); com = _n(t, "ShaderNodeCombineXYZ")
        t.links.new(v, sep.inputs[0])
        t.links.new(sep.outputs[0], com.inputs[0]); t.links.new(sep.outputs[1], com.inputs[1])
        r = _n(t, "ShaderNodeVectorMath", operation="LENGTH")
        t.links.new(com.outputs[0], r.inputs[0])
        return _math(t, "FRACT", _math(t, "ADD", r.outputs["Value"], _math(t, "MULTIPLY", n.outputs[0], 2.5)))
    t.links.new(v, n.inputs["Vector"])
    # cells: invert distance so that "high" means round dots, not cell borders
    return _math(t, "SUBTRACT", 1, n.outputs[0]) if kind == "cells" else n.outputs[0]

# ---------------------------------------------------------------- calibration and preview
_CDF = {}

def _render(mat, res=96, width=1.0, point=False, wall=False):
    """Orthographic top view of a plane under a white world; returns linear RGB pixels.
    Uses a throwaway scene so the user's scene is untouched."""
    sc = bpy.data.scenes.new("_bl_probe")
    me = bpy.data.meshes.new("_bl_plane"); h = width / 2
    uv = [(-h, -h), (h, -h), (h, h), (-h, h)]     # wall: XZ plane facing -Y, else XY facing +Z
    me.from_pydata([(u, 0, v) if wall else (u, v, 0) for u, v in uv], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new("_bl_plane", me)
    cam = bpy.data.cameras.new("_bl_cam"); cam.type = "ORTHO"; cam.ortho_scale = width
    co = bpy.data.objects.new("_bl_cam", cam); co.location = (0, -2, 0) if wall else (0, 0, 2)
    co.rotation_euler = (math.pi / 2, 0, 0) if wall else (0, 0, 0)
    w = bpy.data.worlds.new("_bl_w")
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (1, 1, 1, 1)
    sc.collection.objects.link(ob); sc.collection.objects.link(co); sc.camera = co; sc.world = w
    r = sc.render
    r.engine = "CYCLES"; sc.cycles.samples = 8; sc.cycles.use_denoising = False
    r.resolution_x = r.resolution_y = res
    if point:                             # no pixel averaging, or the measured spread shrinks
        r.filter_size = .01; sc.cycles.samples = 1
    r.image_settings.file_format = "OPEN_EXR"
    path = os.path.join(tempfile.mkdtemp(), "p.exr"); r.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    for coll, x in ((bpy.data.scenes, sc), (bpy.data.objects, ob), (bpy.data.objects, co),
                    (bpy.data.meshes, me), (bpy.data.cameras, cam), (bpy.data.worlds, w)):
        coll.remove(x)
    return px

def quantiles(f):
    """Measured distribution of a field, so 'coverage 0.3' really covers 30%."""
    key = (f["kind"], f["detail"])
    if key not in _CDF:
        probe = dict(f, size=1.0, stretch=[1, 1, 1])
        m = bpy.data.materials.new("_bl_cdf"); t = m.node_tree; t.nodes.clear()
        out = _n(t, "ShaderNodeOutputMaterial"); em = _n(t, "ShaderNodeEmission")
        tc = _n(t, "ShaderNodeTexCoord")
        rot = _n(t, "ShaderNodeVectorRotate")       # oblique slice avoids lattice planes
        t.links.new(tc.outputs["Object"], rot.inputs["Vector"])
        rot.inputs["Axis"].default_value = (1, .3, 0); rot.inputs["Angle"].default_value = .6
        coord = tc.outputs["Object"] if f["kind"] in ("rings", "bricks") else rot.outputs[0]
        t.links.new(_field(t, coord, probe), em.inputs["Color"])
        t.links.new(em.outputs[0], out.inputs["Surface"])
        px = _render(m, 128, 37.3, point=True)[..., 0]
        bpy.data.materials.remove(m)
        _CDF[key] = np.quantile(px, np.linspace(0, 1, 101))
    return _CDF[key]

# ---------------------------------------------------------------- compiler
def layer_group():
    """BL_Layer: blends every PBR channel of 'over' onto 'under'. One per file, reused."""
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

def compile_material(spec):
    errors = validate(spec)
    if errors:
        raise ValueError("; ".join(errors))
    layers = resolve(spec)
    if cost(layers) > BUDGET:
        raise ValueError(f"cost {cost(layers)} > {BUDGET}: lower detail, share a field, or drop a 'cells' layer")
    cdfs = [quantiles(l["field"]) for l in layers]   # before building: it renders
    mat = bpy.data.materials.new(spec["name"]); t = mat.node_tree; t.nodes.clear()
    out = _n(t, "ShaderNodeOutputMaterial"); bsdf = _n(t, "ShaderNodeBsdfPrincipled")
    coord = _n(t, "ShaderNodeTexCoord").outputs["Object"]
    fields, causes, acc = {}, {}, None
    wn = _n(t, "ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 6; wn.inputs["Detail"].default_value = 1
    t.links.new(coord, wn.inputs["Vector"])
    off = _n(t, "ShaderNodeVectorMath", operation="SUBTRACT"); t.links.new(wn.outputs["Color"], off.inputs[0])
    off.inputs[1].default_value = (.5, .5, .5)
    warped = _n(t, "ShaderNodeVectorMath", operation="MULTIPLY_ADD"); t.links.new(off.outputs[0], warped.inputs[0])
    warped.inputs[1].default_value = [.12 * spec.get("warp", .4)] * 3
    t.links.new(coord, warped.inputs[2])

    def cause(kind):
        if kind not in causes:
            if kind == "low":
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(_n(t, "ShaderNodeTexCoord").outputs["Generated"], sep.inputs[0])
                causes[kind] = _smooth(t, sep.outputs[2], .65, 0.0)
            elif kind == "up":
                sep = _n(t, "ShaderNodeSeparateXYZ")
                t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Normal"], sep.inputs[0])
                causes[kind] = _smooth(t, sep.outputs[2], .3, 1.0)
            else:
                causes[kind] = _n(t, "ShaderNodeAttribute", attribute_name="bl_" + kind).outputs["Fac"]
        return causes[kind]

    for l, q in zip(layers, cdfs):
        key = json.dumps(l["field"], sort_keys=True)
        if key not in fields:
            exact = l["field"]["kind"] in ("bricks",)
            fields[key] = _field(t, coord if exact else warped.outputs[0], l["field"])
        f = fields[key]
        span = float(max(q[95] - q[5], 1e-3))
        unit = _smooth(t, f, float(q[5]), float(q[5]) + span)     # field remapped to 0..1
        c0, c1 = (list(_linear(c)) for c in l["color"])
        lo, hi = (.2, 1.0) if l["metal"] else (.02, .9)           # PBR albedo limits
        c0, c1 = ([float(np.clip(x, lo, hi)) for x in c] + [1] for c in (c0, c1))
        color = _mix(t, unit, c0, c1, True)
        rough = _math(t, "MULTIPLY_ADD", _math(t, "SUBTRACT", unit, .5), l["rvar"])
        rough.node.inputs[2].default_value = l["rough"]
        height = _math(t, "MULTIPLY_ADD", _math(t, "SUBTRACT", unit, .5), l["relief"])
        height.node.inputs[2].default_value = l["thick"]
        if acc is None:
            acc = [color, rough, float(l["metal"]), height, float(l["coat"])]
            continue
        if l["coverage"] >= 1 and l["cause"] == "none":
            mask = 1.0
        elif l["field"]["kind"] == "bricks" and l["cause"] == "none":
            mask = f                         # joint mask is already 0/1; coverage is set by the pattern
        else:
            thr = float(np.interp(1 - l["coverage"], np.linspace(0, 1, 101), q))
            if l["coverage"] >= 1: thr = float(q[0]) - span * l["soft"]
            if l["coverage"] <= 0: thr = float(q[100]) + span * l["soft"]
            sig = f
            if l["cause"] != "none":
                sig = _math(t, "MULTIPLY_ADD", cause(l["cause"]), l["bias"] * span * 2)
                t.links.new(f, sig.node.inputs[2])
            half = span * l["soft"] / 2
            mask = _smooth(t, sig, thr - half, thr + half)
        if l["opacity"] < 1:
            mask = _math(t, "MULTIPLY", mask, l["opacity"])
        g = _n(t, "ShaderNodeGroup", node_tree=layer_group()); g.label = l["preset"]
        if l["preset"] in TINTLESS:
            color, l["metal"] = acc[0], acc[2]
        for name, v in zip(("Color", "Rough", "Metal", "Height", "Coat"), acc):
            _set(t, g.inputs[name + " A"], v)
        over = [color, rough, l["metal"], height, float(l["coat"])]
        if l["preset"] in TINTLESS:       # coat only: base stays, coat lobe is added on top
            over[1], over[3] = acc[1], height
        for name, v in zip(("Color", "Rough", "Metal", "Height", "Coat"), over):
            _set(t, g.inputs[name + " B"], v)
        _set(t, g.inputs["Mask"], mask); g.inputs["Level"].default_value = l["level"]
        acc = [g.outputs[n] for n in ("Color", "Rough", "Metal", "Height", "Coat")]

    def noise(scale, detail):
        n = _n(t, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail; t.links.new(coord, n.inputs["Vector"])
        return _math(t, "SUBTRACT", n.outputs[0], .5)
    def scale_color(c, f):
        m = _n(t, "ShaderNodeVectorMath", operation="SCALE"); t.links.new(c, m.inputs[0])
        _set(t, m.inputs["Scale"], f); return m.outputs[0]
    big, fine = noise(1.3, 3), noise(260, 2)
    acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", big, 1.6 * spec.get("macro", .4))))
    acc[1] = _math(t, "ADD", acc[1], _math(t, "ADD", _math(t, "MULTIPLY", big, .35), _math(t, "MULTIPLY", fine, .3)))
    acc[3] = _math(t, "ADD", acc[3], _math(t, "MULTIPLY", fine, 1.2 * spec.get("micro", .6)))
    if spec.get("grain", 0):         # albedo speckle, about 4 mm
        acc[0] = scale_color(acc[0], _math(t, "MAXIMUM", _math(t, "ADD", 1, _math(t, "MULTIPLY", fine, 2 * spec["grain"])), .05))
    if spec.get("vary", 0):          # differs per object AND per geometry-nodes instance
        rnd = _math(t, "SUBTRACT", _n(t, "ShaderNodeObjectInfo").outputs["Random"], .5)
        acc[0] = scale_color(acc[0], _math(t, "ADD", 1, _math(t, "MULTIPLY", rnd, 1.6 * spec["vary"])))
    if "wet_below" in spec:          # world-space waterline, darkened and glossy
        sep = _n(t, "ShaderNodeSeparateXYZ")
        t.links.new(_n(t, "ShaderNodeNewGeometry").outputs["Position"], sep.inputs[0])
        z = _math(t, "ADD", sep.outputs[2], _math(t, "MULTIPLY", big, .08))
        wet = _smooth(t, z, spec["wet_below"] + .03, spec["wet_below"] - .01)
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
    mat["bl_spec"] = json.dumps(spec)
    mat["bl_cost"] = cost(layers)
    return mat

# ---------------------------------------------------------------- geometry nodes
def mask_group():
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
    g.links.new(i["Geometry"], sub.inputs["Mesh"]); g.links.new(i["Subdivide"], sub.inputs["Level"])
    signed = _n(g, "GeometryNodeInputMeshEdgeAngle").outputs["Signed Angle"]
    geo = sub.outputs[0]
    for name, sign in (("bl_edge", 1.0), ("bl_cavity", -1.0)):
        st = _n(g, "GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
        g.links.new(geo, st.inputs["Geometry"]); st.inputs["Name"].default_value = name
        v = _math(g, "DIVIDE", _math(g, "MULTIPLY", signed, sign), i["Sharp Angle"])
        v.node.use_clamp = True
        g.links.new(v, st.inputs["Value"])
        geo = st.outputs["Geometry"]
    g.links.new(geo, _n(g, "NodeGroupOutput").inputs["Geometry"])
    return g

def add_masks(obj, subdivide=3):
    mod = obj.modifiers.get("BL_Masks") or obj.modifiers.new("BL_Masks", "NODES")
    mod.node_group = mask_group()
    ident = next(s.identifier for s in mod.node_group.interface.items_tree
                 if s.name == "Subdivide")
    getattr(mod.properties.inputs, ident).value = subdivide
    return mod

# ---------------------------------------------------------------- reference image
def analyze(path, box=(0, 0, 1, 1), k=3, res=256):
    """box = (x0, y0, x1, y1) in 0..1 from the TOP-left, around one flat patch of one material."""
    img = bpy.data.images.load(path)
    w, h = img.size; ch = img.channels
    a = np.empty(w * h * ch, np.float32); img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(h, w, ch)[::-1, :, :3]
    a = a[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w)]
    side = min(a.shape[:2]); n = min(res, side)
    idx = (np.arange(n) * side / n).astype(int)
    a = a[:side, :side][np.ix_(idx, idx)]
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    lum = a @ np.array([.2126, .7152, .0722]) + 1e-4
    fy, fx = np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None, :]
    blur = np.fft.ifft2(np.fft.fft2(np.pad(lum, n // 2, "reflect")) * np.exp(
        -2 * (math.pi * n / 6) ** 2 * (np.fft.fftfreq(2 * n)[:, None] ** 2 + np.fft.fftfreq(2 * n)[None, :] ** 2))).real
    blur = blur[n // 2:n // 2 + n, n // 2:n // 2 + n]
    flat = a * (lum.mean() / np.maximum(blur, 1e-4))[..., None]     # remove lighting gradient
    pix = flat.reshape(-1, 3); feat = np.sqrt(np.clip(pix, 0, None))
    order = np.argsort(feat.sum(1))
    cen = feat[order[((np.arange(k) + .5) * len(order) / k).astype(int)]]
    for _ in range(15):
        lab = ((feat[:, None] - cen[None]) ** 2).sum(2).argmin(1)
        cen = np.array([feat[lab == j].mean(0) if (lab == j).any() else cen[j] for j in range(k)])
    share = np.bincount(lab, minlength=k) / len(lab)
    l2 = flat @ np.array([.2126, .7152, .0722]); l2 = l2 - l2.mean()
    P = np.abs(np.fft.fft2(l2 * np.outer(np.hanning(n), np.hanning(n)))) ** 2
    rad = np.rint(np.hypot(fx, fy) * n).astype(int)
    ring = np.bincount(rad.ravel(), P.ravel())[:n // 2]; ring[:2] = 0
    peak = max(int((ring * np.arange(len(ring)) ** .5).argmax()), 1)
    gy, gx = np.gradient(l2)
    J = np.array([[(gx * gx).sum(), (gx * gy).sum()], [(gx * gy).sum(), (gy * gy).sum()]])
    ev, vec = np.linalg.eigh(J)
    grain = vec[:, 0]                       # direction of least change (image y points down)
    return {"mean": _hex(pix.mean(0)),
            "palette": [{"color": _hex(cen[j] ** 2), "coverage": round(float(share[j]), 3)}
                        for j in np.argsort(-share)],
            "period_frac": round(1 / peak, 3),     # x real crop width in m = field size
            "stretch": round(float(np.sqrt((ev[1] + 1e-9) / (ev[0] + 1e-9))), 2),
            "grain_deg": round(math.degrees(math.atan2(-grain[1], grain[0])) % 180)}

# ---------------------------------------------------------------- convergence
def fit(spec, target_hex, iters=3, width=1.0):
    """Scale unlocked albedos until the flat render's mean matches target (linear RGB).
    Returns (new_spec, relative_error). Use only for one material under even light."""
    spec = json.loads(json.dumps(spec)); target = _linear(target_hex); err = None
    for step in range(iters + 1):
        mat = compile_material(spec)
        got = _render(mat, 64, width).reshape(-1, 3).mean(0)
        bpy.data.materials.remove(mat)
        err = float(np.abs(got - target).mean() / (target.mean() + 1e-6))
        if err < .05 or step == iters:
            break
        gain = np.clip(target / np.maximum(got, 1e-4), .5, 2)
        for l in spec["layers"]:
            if l["preset"] not in LOCKED:
                cols = l.get("color", PRESETS[l["preset"]]["color"])
                l["color"] = [_hex(_linear(c) * gain) for c in cols]
    return spec, round(err, 3)

# ---------------------------------------------------------------- water, rocks, scatter
def water_material(name="BL_Water", tint=(.45, .55, .25, 1), ripple=.012):
    """Refractive water with ripples. Use on a single surface above a modelled bed."""
    m = bpy.data.materials.new(name); t = m.node_tree; t.nodes.clear()
    out = _n(t, "ShaderNodeOutputMaterial"); b = _n(t, "ShaderNodeBsdfPrincipled")
    for k, v in (("Base Color", tint), ("Roughness", .03), ("IOR", 1.333), ("Transmission Weight", 1.0)):
        b.inputs[k].default_value = v
    c = _n(t, "ShaderNodeTexCoord").outputs["Object"]; bump = None
    for scale, amp in ((3.5, 1.0), (14.0, .25)):
        n = _n(t, "ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 2; t.links.new(c, n.inputs["Vector"])
        nb = _n(t, "ShaderNodeBump"); nb.inputs["Distance"].default_value = ripple * amp
        t.links.new(n.outputs[0], nb.inputs["Height"])
        if bump: t.links.new(bump.outputs[0], nb.inputs["Normal"])
        bump = nb
    t.links.new(bump.outputs[0], b.inputs["Normal"]); t.links.new(b.outputs[0], out.inputs["Surface"])
    return m

def rock_set(mat, count=6, seed=0, subdiv=4):
    """A hidden collection of unit-radius river stones to instance."""
    import bmesh
    from mathutils import Vector, noise
    rng = np.random.default_rng(seed); col = bpy.data.collections.new("BL_Rocks")
    for i in range(count):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1)
        off = Vector(rng.uniform(-50, 50, 3)); ax = rng.uniform((.8, .7, .4), (1.3, 1.1, .8))
        for v in bm.verts:
            d = 1 + .3 * noise.fractal(v.co * .8 + off, 1, 2, 3) + .025 * noise.noise(v.co * 4 + off)
            v.co = Vector([v.co[k] * d * ax[k] for k in range(3)])
        for f in bm.faces: f.smooth = True
        me = bpy.data.meshes.new(f"BL_rock{i}"); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        col.objects.link(bpy.data.objects.new(me.name, me))
    return col

def scatter_group():
    g = bpy.data.node_groups.get("BL_Scatter")
    if g:
        return g
    g = bpy.data.node_groups.new("BL_Scatter", "GeometryNodeTree"); g.is_modifier = True
    g.description = ("Instances a rock collection on the input faces (which are replaced). "
                     "Density per m2, sizes are radii in metres, Sink buries each stone.")
    f = "NodeSocketFloat"
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Rocks", in_out="INPUT", socket_type="NodeSocketCollection")
    for name, d in (("Density", 40.0), ("Min Size", .03), ("Max Size", .14), ("Sink", .3)):
        g.interface.new_socket(name, in_out="INPUT", socket_type=f).default_value = d
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    i = _n(g, "NodeGroupInput").outputs
    pts = _n(g, "GeometryNodeDistributePointsOnFaces")
    g.links.new(i["Geometry"], pts.inputs["Mesh"]); g.links.new(i["Density"], pts.inputs["Density"])
    ci = _n(g, "GeometryNodeCollectionInfo")
    g.links.new(i["Rocks"], ci.inputs["Collection"])
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    def rand(lo, hi, seed):
        n = _n(g, "FunctionNodeRandomValue", data_type="FLOAT")
        _set(g, n.inputs["Min"], lo); _set(g, n.inputs["Max"], hi)
        n.inputs["Seed"].default_value = seed
        return n.outputs["Value"]
    r = rand(0.0, 1.0, 1)
    size = _mix(g, _math(g, "POWER", r, 2.5), i["Min Size"], i["Max Size"])   # many small, few big
    inst = _n(g, "GeometryNodeInstanceOnPoints")
    g.links.new(pts.outputs["Points"], inst.inputs["Points"]); g.links.new(ci.outputs[0], inst.inputs["Instance"])
    inst.inputs["Pick Instance"].default_value = True
    g.links.new(size, inst.inputs["Scale"])
    rot = _n(g, "ShaderNodeCombineXYZ"); g.links.new(rand(0.0, 6.283, 2), rot.inputs[2])
    g.links.new(rot.outputs[0], inst.inputs["Rotation"])
    mv = _n(g, "GeometryNodeTranslateInstances")
    g.links.new(inst.outputs[0], mv.inputs["Instances"])
    down = _n(g, "ShaderNodeCombineXYZ")
    g.links.new(_math(g, "MULTIPLY", size, _math(g, "MULTIPLY", i["Sink"], -1)), down.inputs[2])
    g.links.new(down.outputs[0], mv.inputs["Translation"])
    mv.inputs["Local Space"].default_value = False
    g.links.new(mv.outputs[0], _n(g, "NodeGroupOutput").inputs["Geometry"])
    return g

def scatter(obj, rocks, **kw):
    mod = obj.modifiers.new("BL_Scatter", "NODES"); mod.node_group = scatter_group()
    ids = {s.name: s.identifier for s in mod.node_group.interface.items_tree}
    for name, v in dict(Rocks=rocks, **{k.replace("_", " "): v for k, v in kw.items()}).items():
        getattr(mod.properties.inputs, ids[name]).value = v
    return mod
