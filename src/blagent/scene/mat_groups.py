"""Blender's own nodes, composed into the eight material node groups of docs/research/MATERIAL_REALISM_2026-12-23.md
(section 6), and one builder per family that wires a Principled BSDF from a profile's slider values. Procedural only:
no image texture is ever created. bpy 5.x socket names throughout. Everything here runs inside Blender (the bpy
module in sketch-bpy's venv), never in a plain Python."""
from __future__ import annotations

import colorsys
import math

# The profile: families, their sliders (name -> [lo, hi, start]) and the node groups each one uses.
FAMILIES = {
    # one family per material CLASS (docs/research/MATERIAL_PHYSICS_2026-12-24.md, section 5): the class fixes the
    # lobes (principled overrides below), the loop fits the sliders. `rough_scale` multiplies the roughness story
    # where the class's lobe lives elsewhere (tile glossier, glass much glossier, concrete rougher).
    "plastic_drum": {
        "groups": ["MR_MultiScaleBreakup", "MR_RoughnessStory"], "class": "dielectric plastic",
        "params": {
            "hue": [0.0, 1.0, 0.60], "sat": [0.0, 1.0, 0.85], "value": [0.3, 1.0, 1.0],   # base colour inside the photo's range; v above 1 is clipped by the material (dead)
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
            "hue": [0.0, 1.0, 0.08], "sat": [0.0, 1.0, 0.4], "value": [0.2, 1.0, 0.6],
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
            "hue": [0.0, 1.0, 0.12], "sat": [0.0, 1.0, 0.3], "value": [0.3, 1.0, 0.7],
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
            "hue": [0.0, 1.0, 0.1], "sat": [0.0, 1.0, 0.1], "value": [0.5, 1.0, 1.0],   # the tint of the glass
            "weight_m": [0.0, 1.0, 0.2], "weight_cm": [0.0, 1.0, 0.3], "weight_mm": [0.0, 1.0, 0.2],
            "roughness_base": [0.03, 0.6, 0.15], "gloss_loss": [0.0, 0.5, 0.1],      # fingerprints and oils in roughness only
            "grime": [0.0, 1.0, 0.2], "fade": [0.0, 1.0, 0.0], "dust": [0.0, 1.0, 0.1],
            "bump_mm": [0.0, 0.3, 0.0], "seed": [0.0, 1000.0, 31.0],
        },
    },
}

# ------------------------------------------------------------------ v2 sliders (the procedural photoreal stack)
# Added to every family: the layers the five human videos build by hand and the Technouveau grime shader, with no
# image texture anywhere (owner, 25 Dec 2026: "everything procedurally and computationally"). Each layer is a noise,
# a Voronoi field, a bevel or an ambient-occlusion mask in object space, and its amount and its spatial scale are
# sliders the loops fit against the photo's statistics at three scales (band_2 the millimetre, band_16 the
# centimetre, band_128 the metre).
V2_COMMON = {
    "var_amount": [0.0, 1.0, 0.25], "var_scale": [0.5, 20.0, 3.0],                 # large-scale colour variation, desaturated
    "grunge_fine": [0.0, 1.0, 0.2], "grunge_med": [0.0, 1.0, 0.2], "grunge_large": [0.0, 1.0, 0.2],   # darkening grime at three scales
    "scale_fine": [50.0, 2000.0, 400.0], "scale_med": [5.0, 200.0, 40.0], "scale_large": [0.5, 20.0, 3.0],   # per metre
    "edge_wear": [0.0, 1.0, 0.1], "edge_width": [0.001, 0.03, 0.006], "halo": [0.0, 1.0, 0.1], "wear_lighten": [0.0, 1.0, 0.3],
    "dust_distance": [0.02, 0.5, 0.15],                                            # the AO reach of the crevice dust
    "scratches": [0.0, 1.0, 0.1], "scratch_scale": [5.0, 200.0, 30.0],
    "bump_med": [0.0, 0.6, 0.1],                                                   # centimetre relief under the millimetre bump
}
V2_CLASS = {
    "plastic_drum": {"edge_wear": [0.0, 1.0, 0.15], "halo": [0.0, 1.0, 0.1], "wear_lighten": [0.0, 1.0, 0.3], "scratches": [0.0, 1.0, 0.1]},
    "metal": {"edge_wear": [0.0, 1.0, 0.3], "halo": [0.0, 1.0, 0.2], "wear_lighten": [0.0, 1.0, 0.2], "scratches": [0.0, 1.0, 0.25],
              "scale_fine": [50.0, 2000.0, 300.0], "grunge_fine": [0.0, 1.0, 0.25], "grunge_med": [0.0, 1.0, 0.25], "bump_med": [0.0, 0.6, 0.08]},
    "rubber": {"edge_wear": [0.0, 1.0, 0.05], "scratches": [0.0, 1.0, 0.0], "grunge_med": [0.0, 1.0, 0.2]},
    "cloth": {"edge_wear": [0.0, 1.0, 0.0], "halo": [0.0, 1.0, 0.0], "scratches": [0.0, 1.0, 0.0], "var_amount": [0.0, 1.0, 0.2]},
    "wood": {"edge_wear": [0.0, 1.0, 0.2], "edge_width": [0.001, 0.03, 0.004], "halo": [0.0, 1.0, 0.15], "wear_lighten": [0.0, 1.0, 0.4],
             "scratches": [0.0, 1.0, 0.15], "var_amount": [0.0, 1.0, 0.3], "scale_large": [0.5, 20.0, 1.5], "bump_med": [0.0, 0.6, 0.15]},
    "concrete": {"edge_wear": [0.0, 1.0, 0.1], "halo": [0.0, 1.0, 0.05], "scratches": [0.0, 1.0, 0.0], "grunge_fine": [0.0, 1.0, 0.3],
                 "grunge_med": [0.0, 1.0, 0.3], "grunge_large": [0.0, 1.0, 0.3], "scale_large": [0.5, 20.0, 2.0], "bump_med": [0.0, 0.6, 0.25],
                 "dust_distance": [0.02, 0.5, 0.25]},
    "tile": {"edge_wear": [0.0, 1.0, 0.1], "edge_width": [0.001, 0.03, 0.003], "halo": [0.0, 1.0, 0.05], "wear_lighten": [0.0, 1.0, 0.5],
             "scratches": [0.0, 1.0, 0.1], "grunge_med": [0.0, 1.0, 0.25]},
    "glass": {"edge_wear": [0.0, 1.0, 0.0], "halo": [0.0, 1.0, 0.0], "scratches": [0.0, 1.0, 0.15], "grunge_fine": [0.0, 1.0, 0.1],
              "grunge_med": [0.0, 1.0, 0.1], "grunge_large": [0.0, 1.0, 0.1], "bump_med": [0.0, 0.6, 0.0]},
}
for _f, _p in FAMILIES.items():
    _p["params"].update(V2_COMMON)
    _p["params"].update(V2_CLASS.get(_f, {}))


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


def group_roughness_v2(tree):
    """MR_RoughnessStoryV2: base + gloss_loss on the worn (cm) mask + the three-scale grime (rougher) + dust (rougher)
    - the worn edges (glossier where the paint is gone or the surface is rubbed), clamped to [0.03, Range]."""
    for n in ("Base", "Gloss_loss", "Wear", "Worn", "Grunge", "Dust", "Range"):
        tree.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    gi, go = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    a = tree.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"   # wear * gloss_loss + base
    tree.links.new(gi.outputs["Wear"], a.inputs[0]); tree.links.new(gi.outputs["Gloss_loss"], a.inputs[1]); tree.links.new(gi.outputs["Base"], a.inputs[2])
    g = tree.nodes.new("ShaderNodeMath"); g.operation = "MULTIPLY_ADD"   # grunge * 0.2 + (above)
    tree.links.new(gi.outputs["Grunge"], g.inputs[0]); g.inputs[1].default_value = 0.2; tree.links.new(a.outputs[0], g.inputs[2])
    d = tree.nodes.new("ShaderNodeMath"); d.operation = "MULTIPLY_ADD"   # dust * 0.1 + (above)
    tree.links.new(gi.outputs["Dust"], d.inputs[0]); d.inputs[1].default_value = 0.1; tree.links.new(g.outputs[0], d.inputs[2])
    w = tree.nodes.new("ShaderNodeMath"); w.operation = "MULTIPLY_ADD"   # worn * -0.4 + (above)
    tree.links.new(gi.outputs["Worn"], w.inputs[0]); w.inputs[1].default_value = -0.4; tree.links.new(d.outputs[0], w.inputs[2])
    r = tree.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = 0.0; r.inputs["From Max"].default_value = 1.0
    r.inputs["To Min"].default_value = 0.03; r.inputs["To Max"].default_value = 1.0; r.clamp = True
    tree.links.new(gi.outputs["Range"], r.inputs["To Max"])
    tree.links.new(w.outputs[0], r.inputs["Value"])
    tree.links.new(r.outputs["Result"], go.inputs["Roughness"])
    return tree


# ------------------------------------------------------------------ small node helpers (v2)
def _math(nt, loc, op, a=None, b=None, av=None, bv=None):
    m = nt.nodes.new("ShaderNodeMath"); m.operation = op; m.location = loc
    if a is not None:
        nt.links.new(a, m.inputs[0])
    elif av is not None:
        m.inputs[0].default_value = av
    if b is not None:
        nt.links.new(b, m.inputs[1])
    elif bv is not None:
        m.inputs[1].default_value = bv
    return m


def _ramp(nt, loc, p0, p1, c0=(0, 0, 0, 1), c1=(1, 1, 1, 1)):
    r = nt.nodes.new("ShaderNodeValToRGB"); r.location = loc
    r.color_ramp.elements[0].position = p0; r.color_ramp.elements[0].color = c0
    r.color_ramp.elements[1].position = p1; r.color_ramp.elements[1].color = c1
    return r


def _noise(nt, loc, scale, detail, rough=0.55, vec=None, w=None):
    n = nt.nodes.new("ShaderNodeTexNoise"); n.location = loc; n.noise_dimensions = "4D"
    n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    if w is not None:
        nt.links.new(w, n.inputs["W"])
    return n


def _edge_mask(nt, geo, radius, ramp_hi, loc):
    """The bevel's normal against the true normal: where they differ, it is an edge. A ramp's colour socket out."""
    bv_ = nt.nodes.new("ShaderNodeBevel"); bv_.location = loc; bv_.samples = 2
    bv_.inputs["Radius"].default_value = radius
    dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.location = (loc[0] + 180, loc[1])
    nt.links.new(bv_.outputs["Normal"], dot.inputs[0]); nt.links.new(geo.outputs["Normal"], dot.inputs[1])
    dev = _math(nt, (loc[0] + 360, loc[1]), "SUBTRACT", av=1.0, b=dot.outputs["Value"])
    rmp = _ramp(nt, (loc[0] + 540, loc[1]), 0.0, ramp_hi)
    nt.links.new(dev.outputs[0], rmp.inputs["Factor"])
    return rmp.outputs["Color"]


def _field_nodes(nt, params, obj, wsock, geo):
    """The random features of the v2 graph: every field the numpy twin (mat_net) reads back from Blender. One place,
    so the material and its feature renders share them exactly."""
    f = {}
    f["nv"] = _noise(nt, (-1300, 500), params["var_scale"], 2.0, 0.5, obj, wsock)
    f["ngf"] = _noise(nt, (-1300, 150), params["scale_fine"], 5.0, 0.6, obj, wsock)
    f["ngm"] = _noise(nt, (-1300, 0), params["scale_med"], 3.0, 0.55, obj, wsock)
    f["ngl"] = _noise(nt, (-1300, -150), params["scale_large"], 2.0, 0.5, obj, wsock)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.location = (-1300, -400)
    ao.inputs["Distance"].default_value = params["dust_distance"]; ao.samples = 4   # 4: the loop renders hundreds of frames
    if hasattr(ao, "inside"):
        ao.inside = False
    if hasattr(ao, "only_local"):
        ao.only_local = False
    f["ao"] = ao.outputs["AO"]
    f["em"] = _edge_mask(nt, geo, params["edge_width"], 0.2, (-1300, -800))
    f["hm"] = _edge_mask(nt, geo, params["edge_width"] * 2.5, 0.25, (-1300, -1000))
    mp = nt.nodes.new("ShaderNodeMapping"); mp.location = (-1300, -1250)
    mp.inputs["Scale"].default_value = (params["scratch_scale"], params["scratch_scale"] * 20.0, params["scratch_scale"])
    nt.links.new(obj, mp.inputs["Vector"])
    f["ns"] = _noise(nt, (-1100, -1250), 1.0, 1.0, 0.5, mp.outputs["Vector"], wsock)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-1300, -1500)
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    f["nz"] = sep.outputs["Z"]
    return f


FEATURE_CHANNELS = (("nm", "nc", "nmm"), ("nv", "ngf", "ngl"), ("ao", "em", "hm"), ("ns", "nz", "ngm"), ("ocx", "ocy", "ocz"))


def cosine_atoms(nt, obj_co, box, axes, K, loc=(-2700, -1500)):
    """The localized basis (25 Dec 2026, docs/design/TEXTURE_BASIS_PLAN): the object's own box, its two widest axes
    mapped to [0, 1], atoms cos(pi k u) cos(pi l v), k, l in 0..K. box = ((lo, hi), (lo, hi)) for axes; axes = index
    into XYZ. Returns {(k, l): float socket}. The twin builds the same atoms from the ocx/ocy/ocz feature render."""
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = loc
    nt.links.new(obj_co, sep.inputs["Vector"])
    us = []
    for i, ax in enumerate(axes):
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = (loc[0] + 180, loc[1] - 140 * i)
        mr.inputs["From Min"].default_value = float(box[i][0]); mr.inputs["From Max"].default_value = float(box[i][1])
        mr.clamp = False
        nt.links.new(sep.outputs[ax], mr.inputs["Value"]); us.append(mr.outputs["Result"])
    cos = []
    for i in range(2):
        cs = []
        for k in range(K + 1):
            m = _math(nt, (loc[0] + 360, loc[1] - 140 * i), "MULTIPLY", us[i], bv=math.pi * k)
            cs.append(_math(nt, (loc[0] + 500, loc[1] - 140 * i), "COSINE", m.outputs[0]).outputs[0])
        cos.append(cs)
    atoms = {}
    for k in range(K + 1):
        for l in range(K + 1):
            atoms[(k, l)] = _math(nt, (loc[0] + 640, loc[1] - 100 * (k * (K + 1) + l) % 12), "MULTIPLY", cos[0][k], cos[1][l]).outputs[0]
    return atoms


def _weighted_sum(nt, atoms, coefs, loc):
    """sum_k coefs[k] * atoms[k] as one float socket: Math MULTIPLY_ADD(value, multiplier, addend) chained."""
    items = [(k, float(v)) for k, v in coefs.items()]
    k0, v0 = items[0]
    acc = _math(nt, loc, "MULTIPLY", atoms[k0], bv=v0).outputs[0]
    for i, (k, v) in enumerate(items[1:]):
        n = _math(nt, (loc[0] + 110 * (i % 12), loc[1] - 70 * (i // 12)), "MULTIPLY_ADD", atoms[k], bv=v)
        nt.links.new(acc, n.inputs[2]); acc = n.outputs[0]
    return acc


def _vmath(nt, loc, op, a, b=None, scale=None):
    """Vector (colour) math: a and b are colour sockets or RGB tuples."""
    n = nt.nodes.new("ShaderNodeVectorMath"); n.operation = op; n.location = loc
    for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
        if val is None: continue
        if hasattr(val, "node"): nt.links.new(val, sock)
        else: sock.default_value = tuple(val) if len(tuple(val)) == 3 else tuple(val)[:3]
    if scale is not None: n.inputs["Scale"].default_value = float(scale)
    return n.outputs["Vector"]


def _clamp01(nt, loc, col):
    return _vmath(nt, (loc[0] + 40, loc[1]), "MINIMUM", _vmath(nt, loc, "MAXIMUM", col, (0, 0, 0)), (1, 1, 1))


def feature_material(bpy, name, family, params, channels, box=None):
    """A material that emits three of the graph's raw fields as colour channels (one sample, no light), so the numpy
    twin reads Blender's own noise, AO and bevel per pixel instead of reproducing them.
    ("ocx", "ocy", "ocz") emits the object-space position itself, normalised to [0, 1] over the object's two widest
    box axes when box = ((lo, hi), (lo, hi), (ax0, ax1)) is given: the localized texture layer's cosine atoms are read
    from this render by the twin (25 Dec 2026). Normalised because a render clamps negatives: a centred object's
    negative half would come back as zeros and the twin's atoms would not be the material's."""
    if tuple(channels) == ("ocx", "ocy", "ocz"):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
        em = nt.nodes.new("ShaderNodeEmission"); em.location = (400, 0)
        nt.links.new(em.outputs[0], out.inputs[0])
        co = nt.nodes.new("ShaderNodeTexCoord"); co.location = (0, 0)
        if box is None:
            nt.links.new(co.outputs["Object"], em.inputs["Color"])
        else:
            sep = nt.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (100, 0)
            nt.links.new(co.outputs["Object"], sep.inputs["Vector"])
            comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (250, 0)
            for sock, (lo, hi), ax in zip(("Red", "Green"), box[0], box[1]):
                mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = (150, -150 if sock == "Green" else 150)
                mr.inputs["From Min"].default_value = float(lo); mr.inputs["From Max"].default_value = float(hi); mr.clamp = False
                nt.links.new(sep.outputs[ax], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], comb.inputs[sock])
            nt.links.new(comb.outputs[0], em.inputs["Color"])
        return mat
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    if "MR_MultiScaleBreakup" not in bpy.data.node_groups:
        _fill_multiscale(bpy.data.node_groups.new("MR_MultiScaleBreakup", "ShaderNodeTree"))
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (400, 0)
    nt.links.new(em.outputs[0], out.inputs[0])
    obj_co = nt.nodes.new("ShaderNodeTexCoord"); obj_co.location = (-1500, -700)
    wsv = _math(nt, (-1500, -900), "MULTIPLY", av=params["seed"], bv=0.013)
    geo = nt.nodes.new("ShaderNodeNewGeometry"); geo.location = (-1500, -1100)
    f = _field_nodes(nt, params, obj_co.outputs["Object"], wsv.outputs[0], geo)
    ms = nt.nodes.new("ShaderNodeGroup"); ms.node_tree = bpy.data.node_groups["MR_MultiScaleBreakup"]; ms.location = (-900, -1700)
    for k in ("Weight_m", "Weight_cm", "Weight_mm"):
        ms.inputs[k].default_value = 1.0                                             # the raw fields: weights are the twin's
    ms.inputs["Distortion"].default_value = 0.08; ms.inputs["Seed"].default_value = params["seed"]
    f["nm"], f["nc"], f["nmm"] = ms.outputs["Fac_m"], ms.outputs["Fac_cm"], ms.outputs["Fac_mm"]
    comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (200, 0)
    def _sock(x):                                                              # nodes hand back their float output
        if hasattr(x, "node"):
            return x
        return x.outputs["Fac"] if "Fac" in x.outputs else x.outputs[0]
    for sock_name, key in zip(("Red", "Green", "Blue"), channels):
        nt.links.new(_sock(f[key]), comb.inputs[sock_name])
    nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    return mat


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


def build_material(bpy, name, family, params, existing=None, tex=None):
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
    obj_co = nt.nodes.new("ShaderNodeTexCoord"); obj_co.location = (-1500, -700)
    wsv = _math(nt, (-1500, -900), "MULTIPLY", av=params["seed"], bv=0.013)       # the seed as the 4D W of every new field
    wsock, obj = wsv.outputs[0], obj_co.outputs["Object"]
    geo = nt.nodes.new("ShaderNodeNewGeometry"); geo.location = (-1500, -1100)
    F = _field_nodes(nt, params, obj, wsock, geo)                   # the random features, shared with the feature renders
    # the localized texture layer (25 Dec 2026): stage 1 the cosine colour layer B_loc = clamp(base + sum a phi); the
    # derived colours (dark, light, chalky, worn, scratch) become sockets on it. Stage 2 adds the one scalar roughness
    # texture T (below, at the roughness story). The twin mirrors all of it (mat_net_torch.twin, tex=).
    B_loc = None
    if tex is not None and tex.get("stage", 0) >= 1 and tex.get("atoms_list"):
        atoms = cosine_atoms(nt, obj_co.outputs["Object"], tex["box"], tex["axes"], tex["K"])
        chans = [_weighted_sum(nt, atoms, {k: tex["a"][k][c] for k in atoms}, (-2000, 1700 - 320 * c)) for c in range(3)]
        comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (-1300, 1400)
        for sock, s_ in zip(("Red", "Green", "Blue"), chans): nt.links.new(s_, comb.inputs[sock])
        rgbn = nt.nodes.new("ShaderNodeRGB"); rgbn.location = (-1500, 1150); rgbn.outputs[0].default_value = tuple(base) + (1.0,)
        B_loc = _clamp01(nt, (-1150, 1150), _vmath(nt, (-1300, 1150), "ADD", rgbn.outputs[0], comb.outputs[0]))
        dark = _vmath(nt, (-950, 1500), "SCALE", B_loc, scale=0.72)
        light = _clamp01(nt, (-950, 1400), _vmath(nt, (-1100, 1400), "SCALE", B_loc, scale=1.12))
        chalky = _vmath(nt, (-950, 1300), "ADD", _vmath(nt, (-1100, 1300), "SCALE", B_loc, scale=0.6), (0.3, 0.3, 0.3))
        wl_ = params["wear_lighten"]
        wl = _clamp01(nt, (-950, 1200), _vmath(nt, (-1100, 1200), "ADD", _vmath(nt, (-1250, 1200), "SCALE", B_loc, scale=1.0 + wl_), (0.05 * wl_,) * 3))
        scol = _clamp01(nt, (-950, 1100), _vmath(nt, (-1100, 1100), "ADD", _vmath(nt, (-1250, 1100), "SCALE", B_loc, scale=1.5), (0.1, 0.1, 0.1)))
    else:
        dark = tuple(c * 0.72 for c in base) + (1,)
        light = tuple(min(1.0, c * 1.12) for c in base) + (1,)

    def _setcol(sock, val):                                           # a derived colour: a socket when the layer is on, a tuple otherwise
        if hasattr(val, "node"): nt.links.new(val, sock)
        else: sock.default_value = val
    c1, c1f, c1a, c1b, c1o = _mix(nt, (-600, 200))
    _setcol(c1a, dark); _setcol(c1b, light)
    nt.links.new(ms.outputs["Fac_m"], c1f)
    # v2 layer 1: large-scale colour variation, toward the desaturated, darker self (the videos' step 4). Desaturation
    # by luminance (RGB to BW), not the HSV node: the numpy twin of the graph (mat_net) backpropagates through this.
    nv = F["nv"]
    rv = _ramp(nt, (-1100, 500), 0.4, 0.6)
    nt.links.new(nv.outputs[0], rv.inputs["Factor"])
    fv = _math(nt, (-900, 500), "MULTIPLY", rv.outputs["Color"], bv=params["var_amount"])
    bw = nt.nodes.new("ShaderNodeRGBToBW"); bw.location = (-1100, 350)
    nt.links.new(c1o, bw.inputs["Color"])
    dsat, dsatf, dsata, dsatb, dsato = _mix(nt, (-900, 350)); dsat.inputs[0].default_value = 0.5
    nt.links.new(c1o, dsata); nt.links.new(bw.outputs["Val"], dsatb)
    dark85, dark85f, dark85a, dark85b, dark85o = _mix(nt, (-750, 350)); dark85.blend_type = "MULTIPLY"; dark85.inputs[0].default_value = 1.0
    nt.links.new(dsato, dark85a); dark85b.default_value = (0.85, 0.85, 0.85, 1)
    cv, cvf, cva, cvb, cvo = _mix(nt, (-700, 200))
    nt.links.new(c1o, cva); nt.links.new(dark85o, cvb); nt.links.new(fv.outputs[0], cvf)
    # chalk: the cm field chalks (fade)
    if B_loc is None:
        chalky = tuple(0.6 * c + 0.4 * 0.75 for c in base) + (1,)
    c2, c2f, c2a, c2b, c2o = _mix(nt, (-500, 200))
    nt.links.new(cvo, c2a); _setcol(c2b, chalky)
    f2 = nt.nodes.new("ShaderNodeMath"); f2.operation = "MULTIPLY"
    nt.links.new(ms.outputs["Fac_cm"], f2.inputs[0]); f2.inputs[1].default_value = params["fade"]
    nt.links.new(f2.outputs[0], c2f)
    # v2 layer 2: grime at three scales (Technouveau's darkening; a ramp per scale, summed and clamped)
    gf, gm, gl = F["ngf"], F["ngm"], F["ngl"]; rf = _ramp(nt, (-1100, 150), 0.45, 0.75)
    rm = _ramp(nt, (-1100, 0), 0.45, 0.75)
    rl = _ramp(nt, (-1100, -150), 0.4, 0.7)
    nt.links.new(gf.outputs[0], rf.inputs["Factor"]); nt.links.new(gm.outputs[0], rm.inputs["Factor"]); nt.links.new(gl.outputs[0], rl.inputs["Factor"])
    af = _math(nt, (-900, 150), "MULTIPLY", rf.outputs["Color"], bv=params["grunge_fine"])
    am = _math(nt, (-900, 0), "MULTIPLY", rm.outputs["Color"], bv=params["grunge_med"])
    al = _math(nt, (-900, -150), "MULTIPLY", rl.outputs["Color"], bv=params["grunge_large"])
    sg1 = _math(nt, (-750, 50), "ADD", af.outputs[0], am.outputs[0])
    sg2 = _math(nt, (-750, -50), "ADD", sg1.outputs[0], al.outputs[0])
    grunge = _math(nt, (-600, -50), "MINIMUM", sg2.outputs[0], bv=1.0)
    g = params["grime"]                                                       # `grime` is the darkness of the grime colour
    grime_col = (0.25 + 0.45 * (1 - g), 0.22 + 0.42 * (1 - g), 0.19 + 0.40 * (1 - g), 1)
    cg, cgf, cga, cgb, cgo = _mix(nt, (-300, 200)); cg.blend_type = "MULTIPLY"
    nt.links.new(c2o, cga); cgb.default_value = grime_col; nt.links.new(grunge.outputs[0], cgf)
    # dust on the up-facing surfaces: grey, with sheen (kept from the first cut)
    up = nt.nodes.new("ShaderNodeMath"); up.operation = "MAXIMUM"; up.inputs[1].default_value = 0.0
    nt.links.new(F["nz"], up.inputs[0])
    du = nt.nodes.new("ShaderNodeMath"); du.operation = "MULTIPLY"
    nt.links.new(up.outputs[0], du.inputs[0]); nt.links.new(ms.outputs["Fac_m"], du.inputs[1])
    du2 = nt.nodes.new("ShaderNodeMath"); du2.operation = "MULTIPLY"
    nt.links.new(du.outputs[0], du2.inputs[0]); du2.inputs[1].default_value = params["dust"]
    c4, c4f, c4a, c4b, c4o = _mix(nt, (-100, 200))
    nt.links.new(cgo, c4a); c4b.default_value = (0.5, 0.48, 0.45, 1)
    nt.links.new(du2.outputs[0], c4f)
    # v2 layer 3: crevice dust by ambient occlusion, overlaid, with the blue in the falloff (Technouveau 1:21-4:39)
    inv_ao = _math(nt, (-1100, -400), "SUBTRACT", av=1.0, b=F["ao"])
    rd = _ramp(nt, (-900, -400), 0.25, 0.7, c0=(0.55, 0.42, 0.30, 1.0), c1=(1.0, 1.0, 1.0, 1.0))
    e = rd.color_ramp.elements.new(0.6); e.color = (0.45, 0.50, 0.62, 1.0)   # the sun-damage blue in the falloff
    nt.links.new(inv_ao.outputs[0], rd.inputs["Factor"])
    fd = _math(nt, (-700, -400), "MULTIPLY", inv_ao.outputs[0], bv=params["dust"])
    cd, cdf, cda, cdb, cdo = _mix(nt, (50, 200)); cd.blend_type = "OVERLAY"
    nt.links.new(c4o, cda); nt.links.new(rd.outputs["Color"], cdb); nt.links.new(fd.outputs[0], cdf)
    # v2 layer 4: edge wear. A bevel's normal against the true normal marks the edge; the AO keeps wear out of the
    # crevices; the dark halo (darken) goes under the chips (lighten). Technouveau 6:58-14:40, 20:17-21:32.
    ao_r = _ramp(nt, (-1100, -600), 0.5, 0.9)
    nt.links.new(F["ao"], ao_r.inputs["Factor"])
    em, hm = F["em"], F["hm"]
    em_x = _math(nt, (-400, -800), "MULTIPLY", em, ao_r.outputs["Color"])
    hm_x = _math(nt, (-400, -1000), "MULTIPLY", hm, ao_r.outputs["Color"])
    wear = _math(nt, (-250, -800), "MULTIPLY", em_x.outputs[0], bv=params["edge_wear"])
    halo = _math(nt, (-250, -1000), "MULTIPLY", hm_x.outputs[0], bv=params["halo"])
    ch, chf, cha, chb, cho = _mix(nt, (150, 100)); ch.blend_type = "DARKEN"
    nt.links.new(cdo, cha); chb.default_value = (0.12, 0.08, 0.06, 1); nt.links.new(halo.outputs[0], chf)
    if B_loc is None:
        wl = tuple(min(1.0, c * (1.0 + params["wear_lighten"]) + 0.05 * params["wear_lighten"]) for c in base) + (1,)
    cw, cwf, cwa, cwb, cwo = _mix(nt, (250, 100)); cw.blend_type = "LIGHTEN"
    nt.links.new(cho, cwa); _setcol(cwb, wl); nt.links.new(wear.outputs[0], cwf)
    # v2 layer 5: scratches, a stretched noise switched on and off by the cm field (Technouveau 21:48-24:15)
    ns = F["ns"]
    rs_ = _ramp(nt, (-900, -1250), 0.47, 0.53)
    nt.links.new(ns.outputs[0], rs_.inputs["Factor"])
    rcm = _ramp(nt, (-900, -1400), 0.4, 0.6)
    nt.links.new(ms.outputs["Fac_cm"], rcm.inputs["Factor"])
    sc1 = _math(nt, (-700, -1300), "MULTIPLY", rs_.outputs["Color"], rcm.outputs["Color"])
    scr = _math(nt, (-550, -1300), "MULTIPLY", sc1.outputs[0], bv=params["scratches"])
    cs, csf, csa, csb, cso = _mix(nt, (350, 100)); cs.blend_type = "LIGHTEN"
    nt.links.new(cwo, csa)
    if B_loc is None:
        scol = tuple(min(1.0, c * 1.5 + 0.1) for c in base) + (1,)
    _setcol(csb, scol); nt.links.new(scr.outputs[0], csf)
    albedo = cso
    T = None
    if tex is not None and tex.get("stage", 0) >= 2 and B_loc is not None:
        # stage 2: the one scalar roughness texture, the owner's design (25 Dec): T = clamp(r0 + M (g nm + sum t phi)),
        # M = ramp(sum m phi + 0.5 nm, .4, .7). T is the roughness, the bump height (true relief under light) and the
        # dust coupling of the colour, all from one field.
        facm = ms.outputs["Fac_m"]
        m_raw = _weighted_sum(nt, atoms, tex["m"], (600, -1900))
        m_add = _math(nt, (800, -1900), "MULTIPLY_ADD", facm, bv=0.5); nt.links.new(m_raw, m_add.inputs[2])
        M = nt.nodes.new("ShaderNodeMapRange"); M.location = (950, -1900)
        M.inputs["From Min"].default_value = 0.4; M.inputs["From Max"].default_value = 0.7; M.clamp = True
        nt.links.new(m_add.outputs[0], M.inputs["Value"])
        t_raw = _weighted_sum(nt, atoms, tex["t"], (600, -2100))
        t_add = _math(nt, (800, -2100), "MULTIPLY_ADD", facm, bv=float(tex["g"])); nt.links.new(t_raw, t_add.inputs[2])
        TM = _math(nt, (950, -2100), "MULTIPLY", M.outputs["Result"], t_add.outputs[0])
        Tn = _math(nt, (1100, -2100), "MULTIPLY_ADD", TM.outputs[0], bv=1.0, av=None); Tn.inputs[2].default_value = float(tex["r0"])
        Tc = nt.nodes.new("ShaderNodeMapRange"); Tc.location = (1250, -2100)
        Tc.inputs["From Min"].default_value = 0.0; Tc.inputs["From Max"].default_value = 1.0; Tc.clamp = True
        nt.links.new(Tn.outputs[0], Tc.inputs["Value"]); T = Tc.outputs["Result"]
        kd = _math(nt, (1250, -2250), "MULTIPLY", T, bv=float(tex["kap"]))
        cfin, cfinf, cfina, cfinb, cfino = _mix(nt, (480, 100))
        nt.links.new(cso, cfina); cfinb.default_value = (0.5, 0.48, 0.45, 1); nt.links.new(kd.outputs[0], cfinf)
        albedo = cfino
    nt.links.new(albedo, bsdf.inputs["Base Color"])
    sh = nt.nodes.new("ShaderNodeMath"); sh.operation = "MULTIPLY"; sh.inputs[1].default_value = 0.4
    nt.links.new(du2.outputs[0], sh.inputs[0])
    if "sheen" in params:                                               # the cloth class: the fuzz layer is a slider, not dust
        sh.inputs[1].default_value = 1.0
        for l in list(nt.links):
            if l.to_node == sh and l.to_socket == sh.inputs[0]:
                nt.links.remove(l)
        sh.inputs[0].default_value = params["sheen"]
    nt.links.new(sh.outputs[0], bsdf.inputs["Sheen Weight"])
    # roughness: the one story, v2 (wear, grime and the worn edges all write here)
    if "MR_RoughnessStoryV2" not in bpy.data.node_groups:
        group_roughness_v2(bpy.data.node_groups.new("MR_RoughnessStoryV2", "ShaderNodeTree"))
    rs = nt.nodes.new("ShaderNodeGroup"); rs.node_tree = bpy.data.node_groups["MR_RoughnessStoryV2"]; rs.location = (300, -200)
    rs.inputs["Base"].default_value = params["roughness_base"]; rs.inputs["Gloss_loss"].default_value = params["gloss_loss"]
    rs.inputs["Range"].default_value = 1.0; rs.inputs["Dust"].default_value = params["dust"]
    nt.links.new(ms.outputs["Fac_cm"], rs.inputs["Wear"])
    nt.links.new(wear.outputs[0], rs.inputs["Worn"])
    nt.links.new(grunge.outputs[0], rs.inputs["Grunge"])
    fam = FAMILIES[family]
    if T is not None:                                                   # stage 2: the texture takes the roughness over from the story by lam (0 at the start: no cliff at the stage change)
        lm = float(tex.get("lam", 0.0))
        m1 = _math(nt, (500, -250), "MULTIPLY", rs.outputs["Roughness"], bv=1.0 - lm)
        m2 = _math(nt, (500, -350), "MULTIPLY", T, bv=lm)
        sc = _math(nt, (650, -300), "ADD", m1.outputs[0], m2.outputs[0])
        sc2 = nt.nodes.new("ShaderNodeMath"); sc2.operation = "MULTIPLY"; sc2.location = (800, -300); sc2.inputs[1].default_value = fam.get("rough_scale", 1.0)
        nt.links.new(sc.outputs[0], sc2.inputs[0]); nt.links.new(sc2.outputs[0], bsdf.inputs["Roughness"])
    elif fam.get("rough_scale", 1.0) != 1.0:                             # the class's lobe lives elsewhere: scale the story
        sc = nt.nodes.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = fam["rough_scale"]
        nt.links.new(rs.outputs["Roughness"], sc.inputs[0]); nt.links.new(sc.outputs[0], bsdf.inputs["Roughness"])
    else:
        nt.links.new(rs.outputs["Roughness"], bsdf.inputs["Roughness"])
    # relief: the millimetre bump over the centimetre bump, chained
    bp = nt.nodes.new("ShaderNodeBump"); bp.location = (300, -450); bp.inputs["Strength"].default_value = params["bump_mm"]
    bp.inputs["Distance"].default_value = 0.001
    nt.links.new(ms.outputs["Fac_mm"], bp.inputs["Height"])
    bp2 = nt.nodes.new("ShaderNodeBump"); bp2.location = (450, -450); bp2.inputs["Strength"].default_value = params["bump_med"]
    bp2.inputs["Distance"].default_value = 0.004
    nt.links.new(gm.outputs[0], bp2.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bp2.inputs["Normal"])
    last_normal = bp2.outputs["Normal"]
    if T is not None:                                                   # stage 2: the roughness texture is the relief (bump from the same field)
        bp3 = nt.nodes.new("ShaderNodeBump"); bp3.location = (600, -450); bp3.inputs["Strength"].default_value = float(tex["sigma"]); bp3.inputs["Distance"].default_value = 0.002
        nt.links.new(T, bp3.inputs["Height"]); nt.links.new(bp2.outputs["Normal"], bp3.inputs["Normal"]); last_normal = bp3.outputs["Normal"]
    nt.links.new(last_normal, bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = 0.0
    for sock, val in fam.get("principled", {}).items():              # the class's fixed lobes: metallic, transmission, Oren-Nayar
        bsdf.inputs[sock].default_value = val
    return mat


def apply_to_object(bpy, obj, family, params, mat_name=None, tex=None):
    """Assigns the family material to obj's mesh (all slots), building it if needed. Returns the material.
    tex: the object's localized texture layer (dict: stage, K, box, axes, atoms_list, a, m, t, r0, g, kap, sigma) or None."""
    name = mat_name or ("MR_" + family + "_" + obj.name)
    mat = build_material(bpy, name, family, params, tex=tex)
    if obj.type == "MESH" and obj.data is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            for i in range(len(obj.data.materials)):
                obj.data.materials[i] = mat
    return mat
