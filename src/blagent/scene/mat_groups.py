"""Blender's own nodes, composed into the eight material node groups of docs/research/MATERIAL_REALISM_2026-12-23.md
(section 6), and one builder per family that wires a Principled BSDF from a profile's slider values. Procedural only:
no image texture is ever created. bpy 5.x socket names throughout. Everything here runs inside Blender (the bpy
module in sketch-bpy's venv), never in a plain Python."""
from __future__ import annotations

import colorsys

# The profile: families, their sliders (name -> [lo, hi, start]) and the node groups each one uses.
FAMILIES = {
    # one family per material CLASS (docs/research/MATERIAL_PHYSICS_2026-12-24.md, section 5): the class fixes the
    # lobes (principled overrides below), the loop fits the sliders. `rough_scale` multiplies the roughness story
    # where the class's lobe lives elsewhere (tile glossier, glass much glossier, concrete rougher).
    "plastic_drum": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric plastic",
        "params": {
            "hue": [0.0, 1.0, 0.60], "sat": [0.0, 1.0, 0.85], "value": [0.3, 1.5, 1.0],   # base colour inside the photo's range
            "weight_m": [0.0, 1.0, 0.3], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.3],
            "roughness_base": [0.05, 0.9, 0.3], "gloss_loss": [0.0, 0.6, 0.15],       # roughness added where worn
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.1], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.05], "seed": [0.0, 1000.0, 7.0],
        },
    },
    "metal": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "conductor (brushed steel, zinc, iron)",
        "principled": {"Metallic": 1.0},                                            # F_0 is the measured colour itself
        "params": {
            "hue": [0.0, 1.0, 0.58], "sat": [0.0, 0.3, 0.05], "value": [0.3, 0.95, 0.56],   # zinc 0.56 to 0.68, steel grey
            "weight_m": [0.0, 1.0, 0.3], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.3],
            "roughness_base": [0.15, 0.8, 0.4], "gloss_loss": [0.0, 0.6, 0.15],
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.05], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.05], "seed": [0.0, 1000.0, 11.0],
        },
    },
    "rubber": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric, dark, no highlight",
        "params": {
            "hue": [0.0, 1.0, 0.08], "sat": [0.0, 1.0, 0.3], "value": [0.05, 0.5, 0.15],
            "weight_m": [0.0, 1.0, 0.3], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.3],
            "roughness_base": [0.5, 0.98, 0.8], "gloss_loss": [0.0, 0.5, 0.1],
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.05], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.05], "seed": [0.0, 1000.0, 13.0],
        },
    },
    "cloth": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric with a fuzz (sheen) layer",
        "params": {
            "hue": [0.0, 1.0, 0.08], "sat": [0.0, 1.0, 0.4], "value": [0.2, 1.2, 0.6],
            "weight_m": [0.0, 1.0, 0.3], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.3],
            "roughness_base": [0.5, 0.98, 0.8], "gloss_loss": [0.0, 0.5, 0.0],
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.1], "dust": [0.0, 1.0, 0.05],
            "sheen": [0.0, 1.0, 0.5],                                   # the fuzz layer's weight, constant, not dust
            "bump_mm": [0.0, 0.3, 0.05], "seed": [0.0, 1000.0, 17.0],
        },
    },
    "wood": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric, grain along one axis",
        "params": {
            "hue": [0.0, 1.0, 0.08], "sat": [0.0, 1.0, 0.4], "value": [0.2, 1.0, 0.5],
            "weight_m": [0.0, 1.0, 0.2], "weight_cm": [0.0, 1.0, 0.4], "weight_mm": [0.0, 1.0, 0.3],
            "roughness_base": [0.2, 0.9, 0.5], "gloss_loss": [0.0, 0.6, 0.1],
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.1], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.08], "seed": [0.0, 1000.0, 19.0],
        },
    },
    "concrete": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric, Oren-Nayar, nearly no highlight",
        "principled": {"Diffuse Roughness": 0.4},
        "params": {
            "hue": [0.0, 1.0, 0.08], "sat": [0.0, 0.6, 0.1], "value": [0.2, 0.9, 0.4],
            "weight_m": [0.0, 1.0, 0.5], "weight_cm": [0.0, 1.0, 0.5], "weight_mm": [0.0, 1.0, 0.5],
            "roughness_base": [0.6, 1.0, 0.85], "gloss_loss": [0.0, 0.4, 0.05],
            "grime": [0.0, 1.0, 0.3], "fade": [0.0, 1.0, 0.1], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.15], "seed": [0.0, 1000.0, 23.0],
        },
    },
    "tile": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric, glazed: a tight white highlight",
        "params": {
            "hue": [0.0, 1.0, 0.12], "sat": [0.0, 1.0, 0.3], "value": [0.3, 1.2, 0.7],
            "weight_m": [0.0, 1.0, 0.2], "weight_cm": [0.0, 1.0, 0.2], "weight_mm": [0.0, 1.0, 0.2],
            "roughness_base": [0.03, 0.6, 0.2], "gloss_loss": [0.0, 0.5, 0.1],
            "grime": [0.0, 1.0, 0.3], "fade": [0.0, 1.0, 0.05], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.02], "seed": [0.0, 1000.0, 29.0],
        },
    },
    "glass": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric with transmission (jars, bottles, bulbs)",
        "principled": {"Transmission Weight": 1.0, "IOR": 1.45}, "rough_scale": 0.3,
        "params": {
            "hue": [0.0, 1.0, 0.1], "sat": [0.0, 1.0, 0.1], "value": [0.5, 1.5, 1.0],   # the tint of the glass
            "weight_m": [0.0, 1.0, 0.2], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.2],
            "roughness_base": [0.03, 0.6, 0.15], "gloss_loss": [0.0, 0.5, 0.1],      # fingerprints and oils in roughness only
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.0], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.0], "seed": [0.0, 1000.0, 31.0],
        },
    },
}


def family_of_material(name: str) -> str:
    """The class of one of the pipeline's material names (`plastic #hex`, `brushed_steel #hex`, `oak`, `fabric`,
    `Plastic Translucent Blue`, `rag_...`, and the `metallic=`/`opacity=`/`roughness=` modifiers)."""
    n = (name or "").lower()
    if "brushed_steel" in n or "metallic=" in n:
        return "metal"
    if "opacity=" in n or "glass" in n:
        return "glass"
    if "rubber" in n:
        return "rubber"
    if n.startswith("fabric") or n.startswith("rag"):
        return "cloth"
    if "oak" in n or "wood" in n:
        return "wood"
    if "concrete" in n or "rubble" in n or "cement" in n or "plaster" in n:
        return "concrete"
    if "roughness=" in n or "tile" in n:
        return "tile"
    if n.startswith("glossy_plastic"):
        return "tile"                                                    # lacquered plastic: the tight-lobe class
    return "plastic_drum"


def ranges(family):
    return {k: (v[0], v[1]) for k, v in FAMILIES[family]["params"].items()}


def start(family):
    return {k: v[2] for k, v in FAMILIES[family]["params"].items()}


def _rgb(h, s, v):
    return colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))


# ------------------------------------------------------------------ node groups
def _fill_multiscale(tree):
    tree.interface.new_socket("Weight_m", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Weight_cm", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Weight_mm", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Distortion", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Fac", in_out="OUTPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Fac_m", in_out="OUTPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Fac_cm", in_out="OUTPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Fac_mm", in_out="OUTPUT", socket_type="NodeSocketFloat")
    gi, go = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    tc = tree.nodes.new("ShaderNodeTexCoord")
    nz = {}
    for tag, scale in (("m", 1.0), ("cm", 100.0), ("mm", 1000.0)):
        n = tree.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 4.0 if tag != "mm" else 2.0
        n.inputs["Roughness"].default_value = 0.55
        tree.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nz[tag] = n
    # distortion: the metre noise warps the finer two so bands are not isotropic blobs
    vm = tree.nodes.new("ShaderNodeVectorMath"); vm.operation = "SCALE"
    tree.links.new(nz["m"].outputs["Color"], vm.inputs[0])
    tree.links.new(gi.outputs["Distortion"], vm.inputs["Scale"])
    add = tree.nodes.new("ShaderNodeVectorMath"); add.operation = "ADD"
    tree.links.new(tc.outputs["Object"], add.inputs[0]); tree.links.new(vm.outputs["Vector"], add.inputs[1])
    tree.links.new(add.outputs["Vector"], nz["cm"].inputs["Vector"]); tree.links.new(add.outputs["Vector"], nz["mm"].inputs["Vector"])
    # seed drives W on all three
    w = tree.nodes.new("ShaderNodeMath"); w.operation = "MULTIPLY"; w.inputs[1].default_value = 0.013
    tree.links.new(gi.outputs["Seed"], w.inputs[0])
    for n in nz.values():
        tree.links.new(w.outputs[0], n.inputs["W"])
    outs = {}
    for tag in ("m", "cm", "mm"):
        m = tree.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY"
        tree.links.new(nz[tag].outputs["Fac"], m.inputs[0]); tree.links.new(gi.outputs["Weight_" + tag], m.inputs[1])
        outs[tag] = m
    s1 = tree.nodes.new("ShaderNodeMath"); s1.operation = "ADD"
    tree.links.new(outs["m"].outputs[0], s1.inputs[0]); tree.links.new(outs["cm"].outputs[0], s1.inputs[1])
    s2 = tree.nodes.new("ShaderNodeMath"); s2.operation = "ADD"
    tree.links.new(s1.outputs[0], s2.inputs[0]); tree.links.new(outs["mm"].outputs[0], s2.inputs[1])
    ws = tree.nodes.new("ShaderNodeMath"); ws.operation = "ADD"
    tree.links.new(gi.outputs["Weight_m"], ws.inputs[0]); tree.links.new(gi.outputs["Weight_cm"], ws.inputs[1])
    ws2 = tree.nodes.new("ShaderNodeMath"); ws2.operation = "ADD"
    tree.links.new(ws.outputs[0], ws2.inputs[0]); tree.links.new(gi.outputs["Weight_mm"], ws2.inputs[1])
    mx = tree.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; mx.inputs[1].default_value = 1e-4
    tree.links.new(ws2.outputs[0], mx.inputs[0])
    dv = tree.nodes.new("ShaderNodeMath"); dv.operation = "DIVIDE"
    tree.links.new(s2.outputs[0], dv.inputs[0]); tree.links.new(mx.outputs[0], dv.inputs[1])
    tree.links.new(dv.outputs[0], go.inputs["Fac"])
    for tag in ("m", "cm", "mm"):
        tree.links.new(outs[tag].outputs[0], go.inputs["Fac_" + tag])
    return tree


def group_roughness(tree):
    """MR_RoughnessStory: the only place that writes Roughness. base + gloss_loss on the worn (cm) mask + dirt terms."""
    for n in ("Base", "Gloss_loss", "Wear", "Dirt", "Dust", "Range"):
        tree.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    gi, go = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    a = tree.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"   # wear * gloss_loss + base
    tree.links.new(gi.outputs["Wear"], a.inputs[0]); tree.links.new(gi.outputs["Gloss_loss"], a.inputs[1]); tree.links.new(gi.outputs["Base"], a.inputs[2])
    d = tree.nodes.new("ShaderNodeMath"); d.operation = "MULTIPLY_ADD"   # dirt * 0.15 + (above)
    tree.links.new(gi.outputs["Dirt"], d.inputs[0]); d.inputs[1].default_value = 0.15; tree.links.new(a.outputs[0], d.inputs[2])
    u = tree.nodes.new("ShaderNodeMath"); u.operation = "MULTIPLY_ADD"   # dust * 0.1 + (above)
    tree.links.new(gi.outputs["Dust"], u.inputs[0]); u.inputs[1].default_value = 0.1; tree.links.new(d.outputs[0], u.inputs[2])
    r = tree.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = 0.0; r.inputs["From Max"].default_value = 1.0
    r.inputs["To Min"].default_value = 0.03; r.inputs["To Max"].default_value = 1.0; r.clamp = True
    tree.links.new(gi.outputs["Range"], r.inputs["To Max"])
    tree.links.new(u.outputs[0], r.inputs["Value"])
    tree.links.new(r.outputs["Result"], go.inputs["Roughness"])
    return tree


# ------------------------------------------------------------------ the family builder
def _mix(nt, loc):
    """A ShaderNodeMix in RGBA mode with the COLOUR sockets picked by identifier (bpy 5: A_Color, B_Color, Result[2])."""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.location = loc
    fac = [i for i in n.inputs if i.identifier == "Factor_Float"][0]
    a = [i for i in n.inputs if i.identifier == "A_Color"][0]
    b = [i for i in n.inputs if i.identifier == "B_Color"][0]
    out = [o for o in n.outputs if o.type == "RGBA"][0]
    return n, fac, a, b, out


def build_material(bpy, name, family, params, existing=None):
    """Creates (or rewires) the material `name` for `family` from the slider values in `params`. Returns the material.
    Rewiring an existing material keeps the object's assignment, so a tune loop never touches the object."""
    mat = existing if existing is not None else bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    if "MR_MultiScaleBreakup" not in bpy.data.node_groups:
        _fill_multiscale(bpy.data.node_groups.new("MR_MultiScaleBreakup", "ShaderNodeTree"))
    if "MR_RoughnessStory" not in bpy.data.node_groups:
        group_roughness(bpy.data.node_groups.new("MR_RoughnessStory", "ShaderNodeTree"))
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (600, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    base = _rgb(params["hue"], params["sat"], params["value"])
    ms = nt.nodes.new("ShaderNodeGroup"); ms.node_tree = bpy.data.node_groups["MR_MultiScaleBreakup"]; ms.location = (-900, 0)
    for k in ("Weight_m", "Weight_cm", "Weight_mm"):
        ms.inputs[k].default_value = params[k.lower()]
    ms.inputs["Distortion"].default_value = 0.08
    ms.inputs["Seed"].default_value = params["seed"]
    # colour: dark and light ends of the photo's range, mixed by the metre field; cm field chalks (fade); grime darkens the low cm
    dark = tuple(c * 0.72 for c in base) + (1,)
    light = tuple(min(1.0, c * 1.12) for c in base) + (1,)
    c1, c1f, c1a, c1b, c1o = _mix(nt, (-600, 200))
    c1a.default_value = dark; c1b.default_value = light
    nt.links.new(ms.outputs["Fac_m"], c1f)
    chalky = tuple(0.6 * c + 0.4 * 0.75 for c in base) + (1,)     # toward light grey, the chalked version of the hue
    c2, c2f, c2a, c2b, c2o = _mix(nt, (-350, 200))
    nt.links.new(c1o, c2a); c2b.default_value = chalky
    f2 = nt.nodes.new("ShaderNodeMath"); f2.operation = "MULTIPLY"
    nt.links.new(ms.outputs["Fac_cm"], f2.inputs[0]); f2.inputs[1].default_value = params["fade"]
    nt.links.new(f2.outputs[0], c2f)
    c3, c3f, c3a, c3b, c3o = _mix(nt, (-100, 200))
    nt.links.new(c2o, c3a); c3b.default_value = (0.05, 0.045, 0.04, 1)
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(ms.outputs["Fac_cm"], inv.inputs[1])
    f3 = nt.nodes.new("ShaderNodeMath"); f3.operation = "MULTIPLY"
    nt.links.new(inv.outputs[0], f3.inputs[0]); f3.inputs[1].default_value = params["grime"] * 0.8
    nt.links.new(f3.outputs[0], c3f)
    # dust: up-facing normals only, grey, with sheen
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    up = nt.nodes.new("ShaderNodeMath"); up.operation = "MAXIMUM"; up.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["Z"], up.inputs[0])
    du = nt.nodes.new("ShaderNodeMath"); du.operation = "MULTIPLY"
    nt.links.new(up.outputs[0], du.inputs[0]); nt.links.new(ms.outputs["Fac_m"], du.inputs[1])
    du2 = nt.nodes.new("ShaderNodeMath"); du2.operation = "MULTIPLY"
    nt.links.new(du.outputs[0], du2.inputs[0]); du2.inputs[1].default_value = params["dust"]
    c4, c4f, c4a, c4b, c4o = _mix(nt, (150, 200))
    nt.links.new(c3o, c4a); c4b.default_value = (0.5, 0.48, 0.45, 1)
    nt.links.new(du2.outputs[0], c4f)
    nt.links.new(c4o, bsdf.inputs["Base Color"])
    sh = nt.nodes.new("ShaderNodeMath"); sh.operation = "MULTIPLY"; sh.inputs[1].default_value = 0.4
    nt.links.new(du2.outputs[0], sh.inputs[0])
    if "sheen" in params:                                               # the cloth class: the fuzz layer is a slider, not dust
        sh.inputs[1].default_value = 1.0
        for l in list(nt.links):
            if l.to_node == sh and l.to_socket == sh.inputs[0]:
                nt.links.remove(l)
        sh.inputs[0].default_value = params["sheen"]
    nt.links.new(sh.outputs[0], bsdf.inputs["Sheen Weight"])
    # roughness: the one story
    rs = nt.nodes.new("ShaderNodeGroup"); rs.node_tree = bpy.data.node_groups["MR_RoughnessStory"]; rs.location = (300, -200)
    rs.inputs["Base"].default_value = params["roughness_base"]; rs.inputs["Gloss_loss"].default_value = params["gloss_loss"]
    rs.inputs["Range"].default_value = 1.0; rs.inputs["Dust"].default_value = params["dust"]
    gr = nt.nodes.new("ShaderNodeMath"); gr.operation = "MULTIPLY"; gr.inputs[1].default_value = 0.8
    nt.links.new(f3.outputs[0], gr.inputs[0]); nt.links.new(gr.outputs[0], rs.inputs["Dirt"])
    nt.links.new(ms.outputs["Fac_cm"], rs.inputs["Wear"])
    fam = FAMILIES[family]
    if fam.get("rough_scale", 1.0) != 1.0:                             # the class's lobe lives elsewhere: scale the story
        sc = nt.nodes.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = fam["rough_scale"]
        nt.links.new(rs.outputs["Roughness"], sc.inputs[0]); nt.links.new(sc.outputs[0], bsdf.inputs["Roughness"])
    else:
        nt.links.new(rs.outputs["Roughness"], bsdf.inputs["Roughness"])
    # micro bump from the mm field only
    bp = nt.nodes.new("ShaderNodeBump"); bp.location = (300, -450); bp.inputs["Strength"].default_value = params["bump_mm"]
    bp.inputs["Distance"].default_value = 0.001
    nt.links.new(ms.outputs["Fac_mm"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = 0.0
    for sock, val in fam.get("principled", {}).items():              # the class's fixed lobes: metallic, transmission, Oren-Nayar
        bsdf.inputs[sock].default_value = val
    return mat


def apply_to_object(bpy, obj, family, params, mat_name=None):
    """Assigns the family material to obj's mesh (all slots), building it if needed. Returns the material."""
    name = mat_name or ("MR_" + family + "_" + obj.name)
    mat = build_material(bpy, name, family, params)
    if obj.type == "MESH" and obj.data is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            for i in range(len(obj.data.materials)):
                obj.data.materials[i] = mat
    return mat
