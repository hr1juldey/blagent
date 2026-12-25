"""mat_net: the fit as a network (docs/research/MATERIAL_PHYSICS_2026-12-24.md, section 10).

The slider vector is the input layer, the node graph the hidden layers (noise fields are fixed random features, ramps
are piecewise-linear activations with their knots, mixes are gated sums), the BSDF maps A(x) and R(x) the output
layer, the renderer a fixed operator. The loss is on the reference photo only. Runs inside Blender (bpy in the
sketch-bpy venv), on the CPU: the GPU is Chintak's.

Per iteration: write theta into the sockets, render with Cycles' light passes, read the graph's fields back from four
feature renders, backprop through the numpy twin (forward mode), take the renderer's Jacobian from the passes
(I = A . D + S, so dI/dA = D), finite-difference the rest (roughness, field scales, the light) by SPSA, Adam, clip.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import math
import os
import time

import numpy as np
import OpenEXR
from PIL import Image
from scipy.ndimage import gaussian_filter

import bpy
from blagent.scene import mat_groups, mat_metrics, mat_render
from blagent.scene.mat_scene_tune import REGION_OBJECT, WHITE_REGIONS, linear_to_srgb, set_sky, srgb_to_linear
try:
    import torch
    from blagent.scene import mat_net_torch as mnt
except ImportError:                                                               # the card's half is optional
    torch = None

# The class comes from the object's name, never from a material name (owner, 25 Dec 2026: the fit starts from the
# reference, not from the earlier casual material authoring). First match wins.
NAME_RULES = [
    ("roof_sheet", "metal"), ("ibeam", "metal"), ("cleat", "metal"), ("room_beam", "metal"), ("pipes_run", "metal"), ("_bail", "metal"),
    ("socket", "metal"), ("coil", "metal"), ("_lid", "metal"),
    ("bottle_", "glass"), ("jar_tall_body", "glass"), ("jar_wide_body", "glass"), ("bulb_bulb", "glass"),
    ("broom_band", "rubber"), ("hose_hose", "rubber"), ("hose_nozzle_collar", "rubber"),
    ("broom_bristles", "cloth"), ("RAG_", "cloth"), ("papers_stack", "cloth"),
    ("clip_half", "wood"), ("door_frame", "wood"), ("lower_door", "wood"), ("yellow_door", "wood"), ("niche_frame", "wood"),
    ("rack", "wood"), ("shelf", "wood"), ("slat", "wood"), ("window_frame", "wood"), ("stool_top", "wood"), ("table_top", "wood"), ("broom_handle", "wood"),
    ("niche_tiles", "tile"), ("tile_", "tile"),
    ("bricks_", "concrete"), ("rubble_", "concrete"), ("room_", "concrete"),
]
ANALYTIC = ("weight_m", "weight_cm", "fade", "var_amount", "grime", "grunge_fine", "grunge_med", "grunge_large",
            "dust", "halo", "edge_wear", "wear_lighten", "scratches")                 # the colour chain, exact in the twin
SPSA = ("var_scale", "scale_fine", "scale_med", "scale_large", "edge_width", "dust_distance", "scratch_scale",
        "bump_mm", "bump_med", "weight_mm", "gloss_loss", "roughness_base")           # fields and roughness: finite differences
LIGHT = {"elevation": (4.0, 60.0, 35.0), "rotation": (0.0, 360.0, 315.0), "strength": (0.3, 3.0, 1.0), "bulb": (0.0, 200.0, 25.0), "kelvin": (1800.0, 6500.0, 3200.0)}


def blackbody_rgb(kelvin):
    """A blackbody's linear RGB at kelvin, normalised to unit luminance (Tanner Helland's fit, then the sRGB curve
    undone). The bulb's colour is the artist's warm cast (25 Dec 2026: the reference is a professional's render, not a
    phone photo; there is no camera white balance to undo, the cast IS the light)."""
    t = float(np.clip(kelvin, 1000.0, 40000.0)) / 100.0
    if t <= 66: r = 255.0; g = 99.4708025861 * math.log(t) - 161.1195681661
    else: r = 329.698727446 * ((t - 60) ** -0.1332047592); g = 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    srgb = np.clip(np.array([r, g, b]) / 255.0, 0.0, 1.0)
    lin = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return lin / max(float(lin @ LUMW), 1e-6)
LUMW = np.array([0.2126, 0.7152, 0.0722])
Q, K = 24, 96                                                                         # 24 quantile blocks of 96 samples
DOGS, DERIV = (1.0, 2.0, 4.0, 8.0, 16.0), (1.5, 3.0, 6.0, 12.0)
CHUNK = 16000                                                                         # pixels per twin pass (memory)


def family_of_name(name):
    for key, fam in NAME_RULES:
        if key in name:
            return fam
    return "plastic_drum"


def diffuse_twin(mat, name):
    """A copy of the material whose Principled is swapped for a pure Diffuse BSDF fed by the same colour chain:
    its render divided by its Diffuse Color pass is the diffuse light D per pixel (direct and indirect, the room's
    real colour bleeding included). Links must stay inside one node tree, so the material is copied, not rebuilt."""
    old = bpy.data.materials.get(name)
    if old is not None:
        bpy.data.materials.remove(old)
    tw = mat.copy(); tw.name = name; nt = tw.node_tree
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bs is not None:
        src = bs.inputs["Base Color"].links[0].from_socket if bs.inputs["Base Color"].links else None
        col = tuple(bs.inputs["Base Color"].default_value)
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.nodes.remove(bs)
        dif = nt.nodes.new("ShaderNodeBsdfDiffuse"); dif.inputs["Roughness"].default_value = 0.0
        if src is not None:
            nt.links.new(src, dif.inputs["Color"])
        else:
            dif.inputs["Color"].default_value = col
        nt.links.new(dif.outputs[0], out.inputs["Surface"])
    return tw


# ---------------------------------------------------------------- the loss: distributions, not pixels
def bands_of(disp):
    """Linear features of a display image: the three channels, luminance, centre-surround at five scales, four
    orientations of the derivative at four scales (GramStatTexNet 2026: pyramid statistics, no network)."""
    L = disp @ LUMW
    out = {"R": disp[..., 0], "G": disp[..., 1], "B": disp[..., 2], "L": L}
    for s in DOGS:
        out["dog%g" % s] = gaussian_filter(L, s, mode="wrap") - gaussian_filter(L, 2 * s, mode="wrap")
    for s in DERIV:
        gx = gaussian_filter(L, s, order=(0, 1), mode="wrap"); gy = gaussian_filter(L, s, order=(1, 0), mode="wrap")
        out["dx%g" % s], out["dy%g" % s] = gx, gy
        out["d45_%g" % s], out["d135_%g" % s] = (gx + gy) / math.sqrt(2), (gx - gy) / math.sqrt(2)
    return out


def _G(w, s, order=(0, 0)):
    return gaussian_filter(w, s, order=order, mode="wrap")


def adjoint(name, w):
    """d(band)/d(display image) transposed: the same filters, mirrored (wrap boundaries: an exact adjoint)."""
    if name in ("R", "G", "B"):
        g = np.zeros(w.shape + (3,)); g[..., "RGB".index(name)] = w; return g
    if name == "L":
        return w[..., None] * LUMW
    if name.startswith("dog"):
        s = float(name[3:]); return (_G(w, s) - _G(w, 2 * s))[..., None] * LUMW
    kind = "dx" if name.startswith("dx") else "dy" if name.startswith("dy") else "d45_" if name.startswith("d45") else "d135_"
    s = float(name[len(kind):])
    gx, gy = _G(w, s, (0, 1)), _G(w, s, (1, 0))
    a = {"dx": -gx, "dy": -gy, "d45_": -(gx + gy) / math.sqrt(2), "d135_": -(gx - gy) / math.sqrt(2)}[kind]
    return a[..., None] * LUMW


def sw_blocks(rv, q_ref, scale):
    """The sliced Wasserstein distance in one slice: the sorted samples' block means against the reference's (Heitz
    et al. 2021, the slices here being the bands). Returns the loss and the per-sample weight, in rv's own order."""
    n = Q * K
    idx = np.argsort(rv)
    q = rv[idx].reshape(Q, K).mean(1)
    diff = q - q_ref
    w = np.empty(n); w[idx] = np.repeat(2 * diff / (Q * K * scale ** 2), K)
    return float(np.mean(diff ** 2) / scale ** 2), w


# ---------------------------------------------------------------- the twin: forward mode through the layers
def _red(g, shape):
    g = np.asarray(g, float)
    while g.ndim > len(shape):
        g = g.sum(0)
    for i, s in enumerate(shape):
        if s == 1 and g.shape[i] != 1:
            g = g.sum(i, keepdims=True)
    return g


class D:
    """A value and its partials: dict name -> array of the value's shape."""
    def __init__(self, v, d=None):
        self.v = np.asarray(v, float); self.d = d or {}


def const(v):
    return D(v)


def _bc(x, shape):
    return np.broadcast_to(x, shape)


def dadd(a, b):
    shape = np.broadcast_shapes(a.v.shape, b.v.shape); d = {}
    for k in set(a.d) | set(b.d):
        g = 0.0
        if k in a.d: g = g + _bc(a.d[k], shape)
        if k in b.d: g = g + _bc(b.d[k], shape)
        d[k] = g
    return D(a.v + b.v, d)


def dneg(a):
    return D(-a.v, {k: -v for k, v in a.d.items()})


def dsub(a, b):
    return dadd(a, dneg(b))


def dmul(a, b):
    shape = np.broadcast_shapes(a.v.shape, b.v.shape); d = {}
    for k in set(a.d) | set(b.d):
        g = 0.0
        if k in a.d: g = g + _bc(a.d[k] * b.v, shape)
        if k in b.d: g = g + _bc(b.d[k] * a.v, shape)
        d[k] = g
    return D(a.v * b.v, d)


def dlerp(a, b, f):
    """a * (1 - f) + b * f, f clamped to [0, 1] as the Mix node clamps it."""
    shape = np.broadcast_shapes(a.v.shape, b.v.shape, f.v.shape)
    fc = D(np.clip(f.v, 0, 1), {k: _bc(v * ((f.v > 0) & (f.v < 1)), shape) for k, v in f.d.items()})
    return dadd(dmul(a, dsub(const(np.ones(shape)), fc)), dmul(b, fc))


def _dminmax(a, b, is_min):
    shape = np.broadcast_shapes(a.v.shape, b.v.shape)
    m = _bc(a.v <= b.v, shape) if is_min else _bc(a.v >= b.v, shape)
    d = {}
    for k in set(a.d) | set(b.d):
        g = 0.0
        if k in a.d: g = g + _bc(a.d[k] * m, shape)
        if k in b.d: g = g + _bc(b.d[k] * ~m, shape)
        d[k] = g
    return D(np.minimum(a.v, b.v) if is_min else np.maximum(a.v, b.v), d)


def dmin(a, b):
    return _dminmax(a, b, True)


def dmax(a, b):
    return _dminmax(a, b, False)


def doverlay(a, b):
    """Blender's OVERLAY per channel: 2ab below 0.5, 1 - 2(1-a)(1-b) above."""
    shape = np.broadcast_shapes(a.v.shape, b.v.shape)
    lo = _bc(a.v < 0.5, shape)
    v = np.where(lo, 2 * a.v * b.v, 1 - 2 * (1 - a.v) * (1 - b.v))
    da = np.where(lo, 2 * b.v, 2 * (1 - b.v)); db = np.where(lo, 2 * a.v, 2 * (1 - a.v))
    d = {}
    for k in set(a.d) | set(b.d):
        g = 0.0
        if k in a.d: g = g + _bc(a.d[k] * da, shape)
        if k in b.d: g = g + _bc(b.d[k] * db, shape)
        d[k] = g
    return D(v, d)


def ramp(x, p0, p1):
    return np.clip((x - p0) / (p1 - p0), 0.0, 1.0)


def ramp3(x, stops):
    """A colour ramp with stops [(pos, colour)]: constant outside, linear between."""
    v = np.zeros(x.shape + (3,))
    xs = np.clip(x, stops[0][0], stops[-1][0])
    for (pa, ca), (pb, cb) in zip(stops[:-1], stops[1:]):
        t = np.clip((xs - pa) / (pb - pa), 0, 1)[..., None]
        v = np.where(((xs >= pa) & (xs <= pb))[..., None], np.array(ca) * (1 - t) + np.array(cb) * t, v)
    v = np.where((x < stops[0][0])[..., None], np.array(stops[0][1]), v)
    return np.where((x > stops[-1][0])[..., None], np.array(stops[-1][1]), v)


def twin(p, h, s, v, Fd):
    """The v2 colour chain in numpy on the fields Fd (dict name -> (P,) arrays read back from Blender), with
    forward-mode partials w.r.t. the analytic sliders and the object's own hue, sat and value."""
    P = Fd["nm"].shape[0]
    one = np.ones((P, 1))
    eps = 1e-4
    vv = min(max(v, 0.0), 1.0)                                                   # the material clips v (mat_groups._rgb): so does the twin
    base = np.array(colorsys.hsv_to_rgb(h % 1.0, s, vv))

    def hsv_at(hh, ss, vv_):
        return np.array(colorsys.hsv_to_rgb(hh % 1.0, float(np.clip(ss, 0, 1)), float(np.clip(vv_, 0, 1))))
    dbase = {"hue": (hsv_at(h + eps, s, v) - hsv_at(h - eps, s, v)) / (2 * eps),
             "sat": (hsv_at(h, s + eps, v) - hsv_at(h, s - eps, v)) / (2 * eps) if 0 < s < 1 else np.zeros(3),
             "value": (hsv_at(h, s, v + eps) - hsv_at(h, s, v - eps)) / (2 * eps)}
    B = D(np.broadcast_to(base, (P, 3)).copy(), {k: np.broadcast_to(g, (P, 3)).astype(float) for k, g in dbase.items()})

    def S(name):
        return D(one * p[name], {name: one * 1.0})                                  # a family slider with its unit partial
    dark = dmul(B, const(0.72)); light = dmin(dmul(B, const(1.12)), const(1.0))
    facm_raw = dmul(const(Fd["nm"][:, None]), S("weight_m"))
    c1 = dlerp(dark, light, facm_raw)
    fv = dmul(const(ramp(Fd["nv"], 0.4, 0.6)[:, None]), S("var_amount"))
    lum = np.sum(c1.v * LUMW, 1, keepdims=True)
    dlum = {k: np.sum(g * LUMW, 1, keepdims=True) for k, g in c1.d.items()}
    cv = dlerp(c1, dmul(dlerp(c1, D(lum, dlum), const(0.5)), const(0.85)), fv)
    facc_raw = dmul(const(Fd["nc"][:, None]), S("weight_cm"))
    c2 = dlerp(cv, dadd(dmul(B, const(0.6)), const(0.3)), dmul(facc_raw, S("fade")))
    rf, rm, rl = (ramp(Fd[k], a_, b_)[:, None] for k, a_, b_ in (("ngf", 0.45, 0.75), ("ngm", 0.45, 0.75), ("ngl", 0.4, 0.7)))
    g_ = p["grime"]; grime_col = np.array([0.25 + 0.45 * (1 - g_), 0.22 + 0.42 * (1 - g_), 0.19 + 0.40 * (1 - g_)])
    grunge = dmin(dadd(dadd(dmul(const(rf), S("grunge_fine")), dmul(const(rm), S("grunge_med"))), dmul(const(rl), S("grunge_large"))), const(1.0))
    cg = dlerp(c2, dmul(c2, const(grime_col)), grunge)
    nz = np.maximum(Fd["nz"], 0)[:, None]
    c4 = dlerp(cg, const((0.5, 0.48, 0.45)), dmul(dmul(const(nz), facm_raw), S("dust")))
    invao = (1.0 - Fd["ao"])[:, None]
    cd = dlerp(c4, doverlay(c4, const(ramp3(1 - Fd["ao"], [(0.25, (0.55, 0.42, 0.30)), (0.6, (0.45, 0.50, 0.62)), (0.7, (1.0, 1.0, 1.0))]))),
               dmul(const(invao), S("dust")))
    aor = ramp(Fd["ao"], 0.5, 0.9)
    wear = dmul(const((Fd["em"] * aor)[:, None]), S("edge_wear"))
    halo = dmul(const((Fd["hm"] * aor)[:, None]), S("halo"))
    ch = dlerp(cd, dmin(cd, const((0.12, 0.08, 0.06))), halo)
    wl = dmin(dadd(dmul(B, dadd(const(1.0), S("wear_lighten"))), dmul(const(0.05), S("wear_lighten"))), const(1.0))
    cw = dlerp(ch, dmax(ch, wl), wear)
    scr = dmul(const((ramp(Fd["ns"], 0.47, 0.53) * ramp(Fd["nc"] * p["weight_cm"], 0.4, 0.6))[:, None]), S("scratches"))
    scol = dmin(dadd(dmul(B, const(1.5)), const(0.1)), const(1.0))
    return dlerp(cw, dmax(cw, scol), scr)


# ---------------------------------------------------------------- Blender harness
def attach_projected(o, png, gain=(1.0, 1.0, 1.0)):
    """Mix the object's projected albedo image (UV map ProjUV, from scripts/albedo_project.py) over the family's
    colour chain: covered faces (attribute covered = 1) show the image times the object's colour gain, the others keep
    the chain. Idempotent."""
    mat = o.active_material
    if mat is None or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    for n in [n for n in nt.nodes if n.name.startswith("PROJ_")]:
        nt.nodes.remove(n)
    src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].links else None
    cov = nt.nodes.new("ShaderNodeAttribute"); cov.attribute_name = "covered"; cov.name = "PROJ_COV"
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "ProjUV"; uvn.name = "PROJ_UV"
    img = nt.nodes.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(png, check_existing=True); img.image.colorspace_settings.name = "sRGB"; img.name = "PROJ_IMG"; img.extension = "EXTEND"
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.name = "PROJ_GAIN"
    m_in = [s for s in mul.inputs if s.type == "RGBA"]; m_out = [s for s in mul.outputs if s.type == "RGBA"]
    mul.inputs[0].default_value = 1.0; m_in[1].default_value = (float(gain[0]), float(gain[1]), float(gain[2]), 1.0)
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.name = "PROJ_MIX"
    col_in = [s for s in mix.inputs if s.type == "RGBA"]; col_out = [s for s in mix.outputs if s.type == "RGBA"]
    nt.links.new(uvn.outputs["UV"], img.inputs["Vector"])
    nt.links.new(img.outputs["Color"], m_in[0])
    nt.links.new(m_out[0], col_in[1])
    nt.links.new(cov.outputs["Fac"], mix.inputs[0])
    if src is not None:
        nt.links.new(src, col_in[0])
    for l in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(l)
    nt.links.new(col_out[0], bsdf.inputs["Base Color"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--blend", required=True, help="the file to write the fitted scene to")
    ap.add_argument("--photo", required=True); ap.add_argument("--masks", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--camera", default="Camera.001"); ap.add_argument("--iters", type=int, default=60)
    ap.add_argument("--samples", type=int, default=32); ap.add_argument("--spsa-samples", type=int, default=16)
    ap.add_argument("--lr", type=float, default=0.02); ap.add_argument("--c", type=float, default=0.03, help="SPSA perturbation, normalised units")
    ap.add_argument("--no-spsa", action="store_true"); ap.add_argument("--no-torch", action="store_true")
    ap.add_argument("--freeze-light", action="store_true", help="the light is close enough (owner, 25 Dec 2026): no light gradients, no sun probes, no bulb-tint chase; only the materials move")
    ap.add_argument("--resume", default="", help="best_theta.json from an earlier run: continue from it")
    ap.add_argument("--workers", type=int, default=0, help="headless Blender workers evaluating SPSA directions in parallel")
    ap.add_argument("--worker", default="", help=argparse.SUPPRESS)                                 # a worker's spool dir
    ap.add_argument("--leader-pid", type=int, default=0, help=argparse.SUPPRESS)                      # a worker exits when its leader is gone
    ap.add_argument("--wb-identity", action="store_true", help="no camera white balance: the gains are 1,1,1 (25 Dec 2026: the reference is a professional's render, not a phone photo; its colour cast is the light's, and the light is fitted, the camera is not)")
    ap.add_argument("--projected", default="", help="a directory of <object>.png albedo crops (scripts/albedo_project.py): each object's projected texture over its colour chain")
    ap.add_argument("--warmup", type=int, default=8)                                                   # steps of linear lr ramp after a (re)start
    ap.add_argument("--stage", type=int, default=0)                                                    # 0 colours, 1 + the cosine colour layer, 2 + the roughness texture (the watcher advances it
    ap.add_argument("--freeze-wb", action="store_true", help="the camera stays put with the light (25 Dec 2026): white balance and exposure are solved ONCE on the first frame and held; no gains or exposure response in the gradients")   # when a stage saturates
    ap.add_argument("--colour-script", default="", help="per-scene colour_script.json (default: beside the masks): grey-card objects pinned neutral, and pins for objects without a photo region")
    ap.add_argument("--no-init-means", action="store_true", help="skip the step-0 mean-colour solve (each measured object's hsv set so its region mean matches the photo's, through the twin and the passes)")
    ap.add_argument("--tex-min-pix", type=int, default=400)                                            # an object gets the layer when the camera shows it on this many pixels
    ap.add_argument("--tex-probe", action="store_true")                                                # a test: random layer coefficients at step 0 so the twin check sees the layer
    ap.add_argument("--tex-probe-keep", action="store_true")                                            # the probe leaves sigma, kap and r0 at their starts (isolates the field from its render paths)
    a = ap.parse_args()
    FROZEN = {"wb": None, "ev": None}                                                              # --freeze-wb: the camera's one solution, held
    PROJ_GAIN = {}                                                                                 # --projected: each textured object's colour gain (red, green, blue), solved from the photo-to-render ratio
    os.makedirs(a.out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.base)
    sc = bpy.context.scene
    sc.camera = bpy.data.objects[a.camera]
    mat_render.gpu_setup(bpy, sc, samples=a.samples)
    sc.cycles.device = "GPU"; sc.render.threads_mode = "FIXED"; sc.render.threads = 8   # the card is free (25 Dec 2026)
    sc.cycles.seed = 11; sc.cycles.use_animated_seed = False                            # common random numbers: the SPSA pair shares its noise
    sc.render.use_persistent_data = True                                              # the geometry stays on the card between renders
    sc.cycles.use_denoising = True
    sc.render.use_sequencer = False; sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0
    photo = Image.open(a.photo).convert("RGB"); W, H = photo.size
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.frame_set(1)
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"; sc.render.image_settings.color_mode = "RGB"
    meshes = [o for o in sc.objects if o.type == "MESH" and o.data is not None]
    for o in meshes:                                                # collision shells never render in the judge
        if o.name.startswith("SHELL_") or any(c.name == "Collision" for c in o.users_collection):
            o.hide_render = True
    meshes = [o for o in meshes if not o.hide_render]
    idx = {o.name: i + 1 for i, o in enumerate(meshes)}
    bulb = next((o for o in sc.objects if o.type == "LIGHT" and o.data.type == "POINT" and o.name == "Point"), None)
    light_p = {k: v[2] for k, v in LIGHT.items()}
    bulb_tint = np.ones(3)                                       # the bulb's colour, learned from the white balance the whites demand

    def load_linear(path):
        im = bpy.data.images.load(path, check_existing=False)
        arr = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
        bpy.data.images.remove(im)
        return np.clip(arr, 0.0, None).astype(float)

    def render_exr(tag, samples):
        sc.cycles.samples = samples
        path = os.path.join(a.out, tag + ".exr"); sc.render.filepath = path
        t = time.time(); bpy.ops.render.render(write_still=True)
        return load_linear(path), time.time() - t

    # ---- passes through the compositor: albedo maps for the renderer's Jacobian (I = A . D + S). Blender 5 exposes
    # no indirect pass, so the shading D comes from a second render whose materials close into a pure Diffuse BSDF
    # with the same colour chain: Combined / Diffuse Color there is the diffuse light, real colour bleeding included.
    vl = sc.view_layers[0]
    PASS_UI = {"DiffCol": "Diffuse Color", "GlossCol": "Glossy Color", "GlossDir": "Glossy Direct", "Image": "Image"}
    if a.worker:                                                                      # a worker renders bare frames only
        pass_file = read_passes = None; PASS = ()
        sc.render.use_compositing = False
    else:
      for pnm in ("diffuse_color", "glossy_color", "glossy_direct"):
        setattr(vl, "use_pass_" + pnm, True)
      PASS = tuple(PASS_UI)
      if hasattr(sc, "compositing_node_group"):                                  # Blender 5: the compositor is a node group
        nt = bpy.data.node_groups.new("MRNET_COMP", "CompositorNodeTree"); sc.compositing_node_group = nt
      else:
        sc.use_nodes = True; nt = sc.node_tree; nt.nodes.clear()
      rl = nt.nodes.new("CompositorNodeRLayers"); fo = nt.nodes.new("CompositorNodeOutputFile")
      pass_dir = os.path.join(a.out, "passes"); os.makedirs(pass_dir, exist_ok=True)
      if hasattr(fo, "base_path"):                                               # 4.x
        fo.base_path = pass_dir
        while len(fo.file_slots) < len(PASS):
            fo.file_slots.new("x")
        for i, n in enumerate(PASS):
            fo.file_slots[i].path = n; nt.links.new(rl.outputs[PASS_UI[n]], fo.inputs[i])
        fo.file_format = "OPEN_EXR"; fo.format.color_depth = "16"; fo.format.color_mode = "RGB"
      else:                                                                      # 5.x: one file per item, each with its own format
        fo.directory = pass_dir + "/"; fo.file_name = "p"
        for n in PASS:
            item = fo.file_output_items.new("RGBA", name=n); item.save_as_render = False
            item.override_node_format = True; item.format.file_format = "OPEN_EXR"; item.format.color_depth = "16"; item.format.color_mode = "RGB"
            nt.links.new(rl.outputs[PASS_UI[n]], [i for i in fo.inputs if i.name == n][0])
      if hasattr(bpy.types, "CompositorNodeComposite"):
        comp = nt.nodes.new("CompositorNodeComposite"); nt.links.new(rl.outputs["Image"], comp.inputs["Image"])
      else:
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        gout = nt.nodes.new("NodeGroupOutput"); nt.links.new(rl.outputs["Image"], gout.inputs[0])
      sc.render.use_compositing = True

      def pass_file(name):
        cands = sorted((os.path.join(pass_dir, f) for f in os.listdir(pass_dir) if f.endswith(".exr")), key=os.path.getmtime)
        return cands[-1]

      _pass_cache = {}
      orient_checked = []

      def read_passes():
        """Blender 5 writes the File Output node as one multilayer EXR, one part per item, which Blender's own image
        loader reads as empty; OpenEXR reads it. Returns name -> (H, W, 3) in the render's row order (bottom row first,
        as bpy.pixels), the orientation checked once against the Combined frame. Waits for every part: the compositor
        flushes the file a moment after the render call returns."""
        out = {}; path = None
        for attempt in range(40):
            path = pass_file("")
            try:
                f = OpenEXR.File(path); out = {}
                for part in f.parts:
                    for name, ch in part.channels.items():
                        out[name] = np.array(ch.pixels[..., :3], dtype=float)
                if all(k in out for k in PASS):
                    break
            except Exception as e:                                     # a half-written file
                out = {}
            time.sleep(0.5)
        else:
            raise RuntimeError("pass file %s never carried %s (has %s)" % (path, PASS, list(out)))
        if out and not orient_checked:
            ref = load_linear(os.path.join(a.out, "frame.exr"))
            a0 = float(np.abs(out["Image"] - ref).mean()); a1 = float(np.abs(out["Image"][::-1] - ref).mean())
            orient_checked.append(a1 < a0)
            print("PASS orientation: flip =", orient_checked[0])
        flip = orient_checked[0] if orient_checked else True
        return {k: (v[::-1] if flip else v) for k, v in out.items()}

    lights_hidden = [(o, o.hide_render) for o in sc.objects if o.type == "LIGHT"]
    wnodes = [(n, n.inputs["Strength"].default_value) for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"] if sc.world and sc.world.use_nodes else []

    def with_lights_off(fn):
        for o, _ in lights_hidden: o.hide_render = True
        for n, _ in wnodes: n.inputs["Strength"].default_value = 0.0
        sc.render.use_compositing = False
        try:
            return fn()
        finally:
            for o, hr in lights_hidden: o.hide_render = hr
            for n, v_ in wnodes: n.inputs["Strength"].default_value = v_
            sc.render.use_compositing = True

    def swap_materials(mats_of):
        saved = [(o, [s.material for s in o.material_slots]) for o in meshes]
        for o in meshes:
            for s in o.material_slots:
                s.material = mats_of(o)
        return saved

    def restore(saved):
        for o, mats in saved:
            for s, m in zip(o.material_slots, mats): s.material = m

    # ---- index render (once)
    def idx_mat(o):
        m = bpy.data.materials.new("IDX_%d" % idx[o.name]); m.use_nodes = True; nt2 = m.node_tree
        for n in list(nt2.nodes): nt2.nodes.remove(n)
        em = nt2.nodes.new("ShaderNodeEmission"); outn = nt2.nodes.new("ShaderNodeOutputMaterial")
        v_ = idx[o.name] / 255.0; em.inputs["Color"].default_value = (v_, v_, v_, 1.0); nt2.links.new(em.outputs[0], outn.inputs[0])
        return m
    saved = swap_materials(idx_mat)
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"
    sc.cycles.samples = 1; sc.render.filepath = os.path.join(a.out, "index.png")
    with_lights_off(lambda: bpy.ops.render.render(write_still=True))
    restore(saved)
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"; sc.render.image_settings.color_mode = "RGB"
    idimg = np.asarray(Image.open(os.path.join(a.out, "index.png")).convert("RGB")).astype(float) / 255.0
    idx_arr = np.rint(srgb_to_linear(idimg[..., 0]) * 255.0).astype(int)
    pix_of = {o.name: np.argwhere(idx_arr == idx[o.name]) for o in meshes}   # fixed geometry: computed once

    # ---- regions, families, theta (from the reference and the class priors only)
    pa = np.asarray(photo); pa_lin = srgb_to_linear(pa.astype(float) / 255.0)
    regions = []
    for rname, prefix in REGION_OBJECT.items():
        mp = os.path.join(a.masks, rname.replace(" ", "_") + ".png")
        cands = [o for o in meshes if o.name.startswith(prefix)]
        if not os.path.exists(mp) or not cands:
            continue
        ob = max(cands, key=lambda o: int((idx_arr == idx[o.name]).sum()))
        m = np.asarray(Image.open(mp).convert("L")) > 127
        if m.shape != (H, W):
            m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 127
        if m.sum() < 40 or int((idx_arr == idx[ob.name]).sum()) < 40:
            continue
        regions.append({"name": rname, "obj": ob, "pmask": m, "ridx": idx[ob.name]})
    fam_of = {o.name: family_of_name(o.name) for o in meshes}
    colour_of = {}
    for o in meshes:                                               # first the objects the photo shows directly
        r = next((r for r in regions if r["obj"] == o), None)
        if r is not None:
            h, s, v = mat_metrics.hsv_median(Image.fromarray(pa[r["pmask"]][None, :]))
            colour_of[o.name] = [float(h), float(s), float(v)]
    for o in meshes:                                               # then the rest: the class's measured colour
        if o.name in colour_of:
            continue
        rs = [q for q in regions if fam_of[q["obj"].name] == fam_of[o.name] and q["obj"].name in colour_of]
        if rs:
            hs = np.array([colour_of[q["obj"].name] for q in rs]); ws = np.array([q["pmask"].sum() for q in rs], float); ws /= ws.sum()
            h = float(np.angle(np.mean(ws * np.exp(2j * np.pi * hs[:, 0]))) / (2 * np.pi)) % 1.0; s = float(ws @ hs[:, 1]); v = float(ws @ hs[:, 2])
        else:
            h, s, v = 0.0, 0.0, 0.5
        colour_of[o.name] = [h, s, v]
    fams = sorted(set(fam_of.values()))
    # the localized texture layer (25 Dec 2026, docs/design/TEXTURE_BASIS_PLAN): every object the camera sees well
    # gets a cosine basis in its own box (the two widest axes), K by size. Theta keys: ("t", obj, "a", k, l, c) the
    # colour coefficients (stage 1), ("t", obj, "m"/"t", k, l) the mask and roughness-field coefficients, and
    # ("t", obj, "s", r0/g/kap/sigma) the scalars (stage 2). The twin carries the colour exactly (mat_net_torch.twin).
    tex_objs = {}
    if a.stage > 0:
        for o in meshes:
            pix = pix_of.get(o.name)
            if o.type != "MESH" or pix is None or len(pix) < a.tex_min_pix: continue
            bb = np.array([list(c) for c in o.bound_box])             # local space, like the Object texture coordinate
            ext = bb.max(0) - bb.min(0); axes = tuple(int(x) for x in np.argsort(-ext)[:2])
            if ext[list(axes)].min() < 1e-4: continue
            Kt = 3 if ext.max() >= 1.2 else 2                             # (not K: K is the loss's block size, 96)
            tex_objs[o.name] = {"K": Kt, "box": [(float(bb.min(0)[ax]), float(bb.max(0)[ax])) for ax in axes], "axes": axes,
                                "atoms": [(k, l) for k in range(Kt + 1) for l in range(Kt + 1)]}
    measured = {r["obj"].name for r in regions}
    fam_col0 = {f: (float(mat_groups.start(f)["hue"]), float(mat_groups.start(f)["sat"])) for f in fams}   # the family's measured colour, for the objects t
    # ---- the colour script (owner, 25 Dec 2026: "inject those colours properly", and it must scale to the next image).
    # A per-scene file beside the masks. grey_card: the known neutrals, pinned (the white balance's anchor; with them fixed
    # the gains depend on the light alone, so no albedo chases them: the 25 Dec slide and the green compensations).
    # pins: objects without a photo region, each an explicit hsv albedo or a photo_box (fractions of the photo; albedo =
    # box median / the photo's grey-card white x value / shade). Pinned keys get a two-billionths range: frozen.
    PIN = {}
    cs_path = a.colour_script or os.path.join(os.path.abspath(a.masks).rstrip("/"), "colour_script.json")
    if os.path.exists(cs_path):
        cs = json.load(open(cs_path)); gc = cs.get("grey_card", {}); gv = float(gc.get("value", 0.85))
        for pn in gc.get("objects", []): PIN[pn] = tuple(float(x) for x in gc.get("hsv", [0.5, 0.0, gv]))[:2] + (gv,)
        if gc.get("objects"):                                                 # the white balance anchors on the grey card alone (one fixed neutral is enough and leaves no
            WHITE_REGIONS = tuple(pr["name"] for pr in regions if pr["obj"].name in gc["objects"])   # albedo-gain degeneracy); the other whites keep a neutral saturation, value free
        pins = cs.get("pins", {})
        white_lin = np.ones(3)
        if any("photo_box" in v or "region" in v for v in pins.values()):
            wmask = np.zeros(pa_lin.shape[:2], bool)
            for pr in regions:
                if pr["name"] in WHITE_REGIONS: wmask |= pr["pmask"]
            white_lin = np.median(pa_lin[wmask], axis=0) if wmask.any() else np.ones(3); H_p, W_p = pa_lin.shape[:2]
        for pn, spec in pins.items():
            if "hsv" in spec:                                                  # a null component stays free (the basin: neutral saturation, its brightness is the fit's)
                PIN[pn] = tuple((None if x is None else float(np.clip(x, 0.0, 1.0))) for x in spec["hsv"]); continue
            if "region" in spec:                                               # a measured object's own photo region fixes its hue and saturation (25 Dec 12:30, the owner:
                rg = next((pr for pr in regions if pr["name"] == spec["region"]), None)   # "why is the blue drum cyan?"); its brightness and texture stay the fit's
                if rg is not None:
                    alb_r = np.median(pa_lin[rg["pmask"]], axis=0) / np.maximum(white_lin, 1e-6) * float(spec.get("value", 0.85))
                    hh, ss, vv = colorsys.rgb_to_hsv(*np.clip(alb_r, 0.005, 1.0))
                    keep = spec.get("pin", ["hue", "sat"]); PIN[pn] = (hh if "hue" in keep else None, ss if "sat" in keep else None, None if "value" not in keep else vv)
                    continue
            fx0, fy0, fx1, fy1 = spec["photo_box"]
            box = pa_lin[int(fy0 * H_p):int(fy1 * H_p) + 1, int(fx0 * W_p):int(fx1 * W_p) + 1].reshape(-1, 3)
            alb = np.clip(np.median(box, axis=0) / np.maximum(white_lin, 1e-6) * float(spec.get("value", 0.85)) / float(spec.get("shade", 1.0)), 0.005, 1.0)
            PIN[pn] = tuple(float(x) for x in colorsys.rgb_to_hsv(*alb))
        names = {o.name for o in meshes}
        PIN = {pn: v for pn, v in PIN.items() if pn in names}
        print("COLOUR SCRIPT %s: grey card %s, %d pins" % (cs_path, [pn for pn in gc.get("objects", [])], len(PIN)), flush=True)
    print("TEXTURE LAYER stage", a.stage, "objects", len(tex_objs), "of", len(meshes), "atoms", sorted({len(t["atoms"]) for t in tex_objs.values()}), flush=True)
    with open(os.path.join(a.out, "runs.jsonl"), "a") as f_:                        # the experiment log the live page reads: one record per (re)launch
        f_.write(json.dumps({"start": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid(), "stage": a.stage, "freeze_light": a.freeze_light, "freeze_wb": a.freeze_wb,
                             "colour_script": cs_path if PIN else None, "pins": len(PIN), "init_means": not a.no_init_means, "resume": a.resume, "workers": a.workers,
                             "lr": a.lr, "samples": a.samples, "iters": a.iters}) + "\n")
    params = {f: mat_groups.start(f) for f in fams}
    rngs = {f: mat_groups.ranges(f) for f in fams}
    print("REGIONS", [(r["name"], r["obj"].name, fam_of[r["obj"].name]) for r in regions])
    print("FAMILIES", {f: sum(1 for o in meshes if fam_of[o.name] == f) for f in fams})

    def apply_all():
        for o in meshes:
            f = fam_of[o.name]; p = dict(params[f]); h, s, v = colour_of[o.name]
            lo, hi = rngs[f]["value"]; p["hue"], p["sat"], p["value"] = h, float(np.clip(s, 0, 1)), float(np.clip(v, lo, hi))
            tex = None
            if o.name in tex_objs:
                tx = tex_objs[o.name]; n_ = o.name
                def tv(kind, k, l=None, c=None, default=0.0):
                    key = ("t", n_, kind, str(k)) + ((str(l),) if l is not None else ()) + ((c,) if c is not None else ())
                    return float(theta.get(key, default))
                tex = {"stage": a.stage, "K": tx["K"], "box": tx["box"], "axes": tx["axes"], "atoms_list": True,
                       "a": {(k, l): tuple(tv("a", k, l, c) for c in "rgb") for (k, l) in tx["atoms"]},
                       "m": {(k, l): tv("m", k, l) for (k, l) in tx["atoms"]}, "t": {(k, l): tv("t", k, l) for (k, l) in tx["atoms"]},
                       "r0": tv("s", "r0", default=float(p["roughness_base"])), "g": tv("s", "g", default=0.3), "kap": tv("s", "kap", default=0.0),
                       "sigma": tv("s", "sigma", default=0.0), "lam": tv("s", "lam", default=0.0)}
            mat_groups.apply_to_object(bpy, o, f, p, mat_name="MR_%s_%s" % (f, o.name), tex=tex)
            if a.projected and os.path.exists(os.path.join(a.projected, o.name + ".png")):   # the model's albedo as the surface's texture (25 Dec 2026: the general road)
                attach_projected(o, os.path.join(a.projected, o.name + ".png"), PROJ_GAIN.get(o.name, [1.0, 1.0, 1.0]))
        set_sky(sc, elevation=light_p["elevation"], rotation=light_p["rotation"], sun_intensity=1.0, strength=light_p["strength"], disc=True)
        if bulb is not None:
            if "kelvin" in light_p: bulb_tint[...] = blackbody_rgb(light_p["kelvin"])
            bulb.data.energy = light_p["bulb"]; bulb.data.color = tuple(float(c) for c in bulb_tint)

    bulb_part = [None]                                                # the bulb's own frame: the white balance anchors on the sky-lit whites
    def white_balance(lin):
        """The camera's white balance: per channel the photo's whites over the render's. The bulb's warmth is not the
        camera's: a white the bulb lights is weighted down by its bulb share, else a brighter bulb drags the global gain
        and the sky-lit objects go blue (25 Dec 2026, the step-19 walk)."""
        num = np.zeros(3); den = np.zeros(3); wsum = 0.0
        for r in regions:
            if r["name"] not in WHITE_REGIONS: continue
            m = idx_arr == r["ridx"]
            w = float(r["pmask"].sum())
            if bulb_part[0] is not None:
                share = float(bulb_part[0][m].mean()) / max(float(lin[m].mean()), 1e-6)
                w *= math.exp(-6.0 * share)
            num += w * np.median(pa_lin[r["pmask"]], axis=0); den += w * np.median(lin[m], axis=0); wsum += w
        if wsum == 0: return lin, np.ones(3)
        gain = np.clip(num / np.maximum(den, 1e-6), 0.2, 5.0)
        return lin * gain[None, None, :], gain

    def exposure(lin):
        lr, lph = float(np.median(lin @ LUMW)), float(np.median(pa_lin @ LUMW))
        return float(np.clip(math.log2(max(lph, 1e-4) / max(lr, 1e-4)), -12, 12))

    # ---- reference descriptors
    rng = np.random.default_rng(7)
    pb = bands_of(pa.astype(float) / 255.0)
    for r in regions:
        pix = np.argwhere(r["pmask"]); sel = rng.choice(len(pix), Q * K, replace=len(pix) < Q * K); pix = pix[sel]
        r["p_q"] = {b: np.sort(pb[b][pix[:, 0], pix[:, 1]]).reshape(Q, K).mean(1) for b in pb}
        r["p_scale"] = {b: float(np.std(pb[b][r["pmask"]]) + (0.02 if b in ("R", "G", "B", "L") else 0.01)) for b in pb}
        r["p_mean"] = pa_lin[r["pmask"]].mean(0); r["p_mscale"] = pa_lin[r["pmask"]].std(0) + 0.02
        r["w"] = math.sqrt(float(r["pmask"].sum()))
    wsum = sum(r["w"] for r in regions)
    for r in regions: r["w"] /= wsum
    r_pix = {}
    r_pix_val = {}
    for r in regions:
        pix = pix_of[r["obj"].name]
        if len(pix):
            sel = np.random.default_rng(len(pix)).choice(len(pix), Q * K, replace=len(pix) < 2 * Q * K); r_pix[r["name"]] = pix[sel]
            sel2 = np.random.default_rng(len(pix) + 1).choice(len(pix), Q * K, replace=len(pix) < 2 * Q * K); r_pix_val[r["name"]] = pix[sel2]   # held out
    net = None
    if torch is not None and not a.no_torch:
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        nr = [{"name": r["name"], "ys": r_pix[r["name"]][:, 0], "xs": r_pix[r["name"]][:, 1],
               "ys_val": r_pix_val[r["name"]][:, 0], "xs_val": r_pix_val[r["name"]][:, 1], "p_q": r["p_q"], "p_scale": r["p_scale"],
               "p_mean": r["p_mean"], "p_mscale": r["p_mscale"], "w": r["w"]} for r in regions if r["name"] in r_pix]
        net = mnt.Net(dev, nr)
        metal_ids = torch.as_tensor([idx[o.name] for o in meshes if fam_of[o.name] == "metal"], device=dev)
        idx_t = torch.as_tensor(idx_arr, device=dev)
        print("TORCH on", dev)

    def loss_of(lin, want_grad):
        """The reference loss on a rendered frame (scene linear): white balance and exposure solved, the display
        image's bands against the photo's. Returns loss, per region, dL/d(linear frame), ev, wb."""
        if a.freeze_wb and FROZEN["wb"] is not None and FROZEN["ev"] is not None:
            wb = FROZEN["wb"]; ev = FROZEN["ev"]
        else:
            wb = np.ones(3) if a.wb_identity else white_balance(lin)[1]          # --wb-identity: no camera correction (the reference is a render; its cast is the light's)
            ev = exposure(lin * wb[None, None, :])
            if a.freeze_wb:
                FROZEN["wb"] = wb; FROZEN["ev"] = ev
                print("CAMERA frozen: wb %s ev %.4f (%s)" % (np.round(wb, 4).tolist(), ev, "identity, no white balance; exposure solved once on the first frame" if a.wb_identity else "solved once on the first frame; held for the run"), flush=True)
        if net is not None:
            L, per, disp, glin, val = net.loss(lin, wb, ev, want_grad)
            return L, per, glin, ev, wb, disp, val
        lin_wb = lin * wb[None, None, :]; x = lin_wb * (2.0 ** ev)
        disp = np.clip(linear_to_srgb(np.clip(x, 0, None)), 0, 1)
        rb = bands_of(disp)
        total = 0.0; per = {}
        gdisp = np.zeros_like(disp) if want_grad else None
        glin_mean = np.zeros_like(disp) if want_grad else None
        for r in regions:
            if r["name"] not in r_pix: continue
            pix = r_pix[r["name"]]; ys, xs = pix[:, 0], pix[:, 1]
            L_r = 0.0
            for b in rb:
                l, wgt = sw_blocks(rb[b][ys, xs], r["p_q"][b], r["p_scale"][b]); L_r += l
                if want_grad:
                    m = np.zeros(disp.shape[:2]); m[ys, xs] = wgt; gdisp += adjoint(b, m)
            dmean = x[ys, xs].mean(0) - r["p_mean"]
            L_r += float(np.sum((dmean / r["p_mscale"]) ** 2))
            if want_grad:
                glin_mean[ys, xs] = (2 * dmean / r["p_mscale"] ** 2 / len(ys))[None, :] * (wb * 2.0 ** ev)[None, :]
            per[r["name"]] = L_r; total += r["w"] * L_r
        glin = None
        if want_grad:
            dsrgb = np.where(x <= 0.0031308, 12.92, 0.4397 * np.maximum(x, 1e-6) ** (-0.5833))
            glin = gdisp * dsrgb * (wb * 2.0 ** ev)[None, None, :] + glin_mean
        return total, per, glin, ev, wb, disp, float("nan")

    # ---- theta: family sliders, per-object colours, the light; Adam in normalised units
    def flat():
        th = {}
        for f in fams:
            for k in params[f]: th[("f", f, k)] = params[f][k]
        for o in meshes:
            for i, k in enumerate(("hue", "sat", "value")): th[("c", o.name, k)] = colour_of[o.name][i]
        for k in light_p: th[("l", k)] = light_p[k]
        if a.projected:                                                           # the per-object colour gain over a projected texture (the model gives the pattern, the fit the colour)
            for o in meshes:
                if os.path.exists(os.path.join(a.projected, o.name + ".png")):
                    for c in "rgb": th[("p", o.name, c)] = 1.0
        for name, tx in tex_objs.items():                               # the texture layer's coefficients, by stage
            if a.stage >= 1:
                for (k, l) in tx["atoms"]:
                    for c in "rgb": th[("t", name, "a", str(k), str(l), c)] = 0.0
            if a.stage >= 2:
                for (k, l) in tx["atoms"]:
                    th[("t", name, "m", str(k), str(l))] = 0.0; th[("t", name, "t", str(k), str(l))] = 0.0
                th[("t", name, "s", "r0")] = float(params[fam_of[name]]["roughness_base"]); th[("t", name, "s", "g")] = 0.3
                th[("t", name, "s", "kap")] = 0.0; th[("t", name, "s", "sigma")] = 0.0; th[("t", name, "s", "lam")] = 0.0   # all three 0: stage 2 starts exactly where stage 1 ended (the story keeps the roughness, no dust, no bump, until the texture earns them)
        return th

    def rng_of(key):
        if key[0] == "f": return rngs[key[1]][key[2]]
        if key[0] == "t":                                               # the texture layer: colour coefficients a quarter of the albedo range, mask and field wider
            if key[2] == "a": return (-0.25, 0.25)
            if key[2] == "m": return (-1.0, 1.0)
            if key[2] == "t": return (-0.5, 0.5)
            return {"r0": (0.05, 1.0), "g": (0.0, 1.0), "kap": (0.0, 0.6), "sigma": (0.0, 1.0), "lam": (0.0, 1.0)}[key[3]]
        if key[0] == "c":
            if key[1] in PIN:                                                   # pinned by the colour script: frozen (Adam's clip holds it); a None component is free
                val = PIN[key[1]][("hue", "sat", "value").index(key[2])]
                if val is not None: return (max(0.0, val - 1e-9), min(1.0, val + 1e-9))
            if key[2] == "value": return rngs[fam_of[key[1]]]["value"]
            if key[1] not in measured:                                  # no photo region of its own (25 Dec 10:05, the owner: "why are the beams and
                fh, fs = fam_col0[fam_of[key[1]]]                       # the bristles red?"): a grey init has no hue gradient, so the hue sat at 0 (red)
                if key[2] == "hue": return (fh - 0.08, fh + 0.08)       # while the saturation grew; such an object stays near its family's measured colour
                return (0.0, min(1.0, fs + 0.25))
            return (0.0, 1.0)
        if key[0] == "p": return (0.2, 5.0)                                                     # a projected texture's colour gain
        return LIGHT[key[1]][:2]

    def write_back(th):
        for f in fams:
            for k in params[f]: params[f][k] = th[("f", f, k)]
        for o in meshes:
            colour_of[o.name] = [th[("c", o.name, k)] for k in ("hue", "sat", "value")]
            if ("p", o.name, "r") in th: PROJ_GAIN[o.name] = [th[("p", o.name, c)] for c in "rgb"]
        for k in light_p: light_p[k] = th[("l", k)]

    theta = flat(); m_ad = {k: 0.0 for k in theta}; v_ad = {k: 0.0 for k in theta}
    if a.resume:
        saved = json.load(open(a.resume))["theta"]
        for k in list(theta):
            key = "|".join(k)
            if key in saved:
                lo, hi = rng_of(k); x_ = lo + float(np.clip((saved[key] - lo) / (hi - lo), 0, 1)) * (hi - lo)
                if x_ >= hi - 1e-9 and k[0] == "c":                              # a colour slider saved on its bound sits in a one-sided-gradient corner: step inside
                    x_ = lo + 0.97 * (hi - lo)
                theta[k] = x_
        print("RESUMED from", a.resume, "loss", json.load(open(a.resume))["loss"])
    for n_, hsv in PIN.items():                                                 # the colour script's pins: the start state, whatever the resume held
        for k, pval in zip(("hue", "sat", "value"), hsv):
            if pval is not None and ("c", n_, k) in theta: theta[("c", n_, k)] = float(np.clip(pval, 0.0, 1.0))
    if a.tex_probe:                                                     # the layer's twin check needs the layer visible: random coefficients at step 0
        rng_p = np.random.default_rng(7)
        for k in list(theta):
            if k[0] == "t" and not (a.tex_probe_keep and k[2] == "s" and k[3] in ("sigma", "kap", "r0")):
                lo, hi = rng_of(k); theta[k] = float(rng_p.uniform(lo, hi) * 0.15)
    if a.worker:
        sc.render.threads = 1                                                     # six workers share the leader's eight cores
        spool = a.worker; os.makedirs(spool, exist_ok=True)
        log = None
        open(os.path.join(spool, "ready_%d" % os.getpid()), "w").close()
        print("WORKER ready", os.getpid(), spool, flush=True)
        polls = 0
        while True:
            polls += 1
            if a.leader_pid and polls % 40 == 0:                                 # an orphaned worker holds its CUDA context for nothing (25 Dec 2026: VRAM full, GPU idle)
                try:
                    os.kill(a.leader_pid, 0)
                    if open("/proc/%d/stat" % a.leader_pid).read().split(")")[-1].split()[0] == "Z": raise OSError("leader is a zombie")
                except OSError:
                    print("WORKER exit: leader %d gone" % a.leader_pid, flush=True); break
            reqs = sorted(f for f in os.listdir(spool) if f.startswith("req_") and f.endswith(".json") and not os.path.exists(os.path.join(spool, f[:-5] + ".done")))
            if not reqs:
                time.sleep(0.05); continue
            f = reqs[0]
            try:
                req = json.load(open(os.path.join(spool, f)))
            except json.JSONDecodeError:                                         # a request still being written
                time.sleep(0.05); continue
            th = dict(theta)
            for k in list(th):
                key = "|".join(k)
                if key in req["theta"]:
                    th[k] = req["theta"][key]
            write_back(th); bulb_tint[...] = np.array(req.get("bulb_tint", [1.0, 1.0, 1.0])); apply_all()
            if req.get("wb") is not None:                                             # the leader froze the camera (25 Dec 2026): every probe is judged under the same gains and exposure
                FROZEN["wb"] = np.array(req["wb"], float); FROZEN["ev"] = float(req["ev"])
            sc.cycles.samples = int(req.get("samples", a.spsa_samples))
            sc.render.filepath = os.path.join(spool, "resp_%s.exr" % req["id"])
            bpy.ops.render.render(write_still=True)
            H, W = sc.render.resolution_y, sc.render.resolution_x
            for _ in range(50):                                                  # Blender flushes the file a moment after the call returns
                try:
                    if load_linear(sc.render.filepath).shape[:2] == (H, W):
                        break
                except Exception:
                    pass
                time.sleep(0.2)
            open(os.path.join(spool, f[:-5] + ".done"), "w").close()
    if a.workers > 0:
        # ---- the leader spawns the workers and waits until each has its scene on the card
        spool = os.path.join(a.out, "spool"); os.makedirs(spool, exist_ok=True)
        for f in os.listdir(spool): os.remove(os.path.join(spool, f))
        import subprocess, sys as _sys
        worker_procs = []
        for w in range(a.workers):
            cmd = [_sys.executable, os.path.abspath(__file__), "--base", a.base, "--blend", os.path.join(a.out, "unused.blend"), "--photo", a.photo, "--masks", a.masks,
                   "--out", os.path.join(a.out, "worker%d" % w), "--camera", a.camera, "--samples", str(a.spsa_samples), "--no-torch", "--worker", spool, "--leader-pid", str(os.getpid())]
            worker_procs.append(subprocess.Popen(cmd, env=dict(os.environ, PYTHONPATH=os.environ.get("PYTHONPATH", "")), stdout=open(os.path.join(a.out, "worker%d.log" % w), "w"), stderr=subprocess.STDOUT))
        t_w = time.time()
        while len([f for f in os.listdir(spool) if f.startswith("ready_")]) < a.workers and time.time() - t_w < 600:
            time.sleep(0.5)
        print("WORKERS ready:", len([f for f in os.listdir(spool) if f.startswith("ready_")]), "of", a.workers, "in %.0fs" % (time.time() - t_w), flush=True)

    def worker_render(rid, th, samples):
        """Ask the spool for one frame of theta th; returns the scene-linear frame."""
        json.dump({"id": rid, "theta": {"|".join(k): v for k, v in th.items()}, "bulb_tint": [float(x) for x in bulb_tint], "samples": samples,
                   "wb": None if FROZEN["wb"] is None else [float(x) for x in FROZEN["wb"]], "ev": None if FROZEN["ev"] is None else float(FROZEN["ev"])},
                  open(os.path.join(spool, "req_%s.json" % rid), "w"))
        while not os.path.exists(os.path.join(spool, "req_%s.done" % rid)):
            time.sleep(0.05)
        return load_linear(os.path.join(spool, "resp_%s.exr" % rid))
    spsa_keys = [("f", f, k) for f in fams for k in SPSA if k in params[f]] + ([] if a.freeze_light else [("l", k) for k in ("elevation", "rotation")]) \
        + ([("t", n, "s", k) for n in tex_objs for k in ("sigma", "lam")] if a.stage >= 2 else [])   # the finite-difference set; the layer's bump strength and its roughness hand-over are render-only
    log = open(os.path.join(a.out, "net_fit.jsonl"), "a")

    def feature_fields():
        """Four one-sample renders in which every material emits three of its raw fields (Blender's own noise,
        AO and bevel per pixel)."""
        feats = {}
        for ci, chans in enumerate(mat_groups.FEATURE_CHANNELS):
            def mk(o, ci=ci, chans=chans):
                tx = tex_objs.get(o.name)
                return mat_groups.feature_material(bpy, "FEAT%d_%s" % (ci, o.name), fam_of[o.name], dict(params[fam_of[o.name]]), chans,
                                                   box=((tx["box"]), (tx["axes"])) if (tx is not None and ci == 4) else None)
            saved = swap_materials(mk)
            try:
                arr, _ = with_lights_off(lambda: render_exr("feat%d" % ci, 1))
            finally:
                restore(saved)
            for k, c in zip(chans, range(3)): feats[k] = arr[..., c]
        return feats

    best = (None, None); best_it = 0
    t_all = time.time()
    for it in range(a.iters + 1):
        t0 = time.time()
        write_back(theta); t_a = time.time(); apply_all(); t_apply = time.time() - t_a
        lr_t = a.lr * (0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * min(it, a.iters) / max(a.iters, 1))))   # cosine, floor lr/20
        lr_t *= min(1.0, (it + 1) / max(a.warmup, 1))                                                   # warmup: fresh Adam moments take a full lr step in EVERY parameter at the first steps (25 Dec 2026: each resume rose 0.03 to 0.08 over its first 3 to 5 steps and tripped the slope alarm; the moments need steps to learn the gradient's scale)
        spsa_ids = []
        if a.workers > 0 and not a.no_spsa and spsa_keys:                           # the probes go out first; they render while the leader works
            rng_d = np.random.default_rng(1000 + it)
            deltas = [{k: float(rng_d.choice([-1.0, 1.0])) for k in spsa_keys} for _ in range(a.workers)]
            for di, delta in enumerate(deltas):
                for sign, tag in ((+1, "p"), (-1, "m")):
                    rid = "%05d_%d_%s" % (it, di, tag); spsa_ids.append((di, sign, rid))
                    th = dict(theta)
                    for k in spsa_keys:
                        lo, hi = rng_of(k); width = hi - lo
                        th[k] = lo + float(np.clip((th[k] - lo) / width + sign * a.c * delta[k], 0, 1)) * width
                    json.dump({"id": rid, "theta": {"|".join(k): v for k, v in th.items()}, "bulb_tint": [float(x) for x in bulb_tint], "samples": a.spsa_samples,
                               "wb": None if FROZEN["wb"] is None else [float(x) for x in FROZEN["wb"]], "ev": None if FROZEN["ev"] is None else float(FROZEN["ev"])},
                              open(os.path.join(spool, "req_%s.tmp" % rid), "w"))
                    os.replace(os.path.join(spool, "req_%s.tmp" % rid), os.path.join(spool, "req_%s.json" % rid))   # atomic: a worker never reads a half-written request
        lin, sec = render_exr("frame", a.samples)
        # light-only renders first: the bulb's frame anchors the white balance and gives the two exact gradients
        bulb_part[0] = None; sky_part = None
        if a.freeze_light:
            pass                                                              # the light stays where the checkpoint put it
        elif bulb is not None and light_p["bulb"] > 1e-3:
            for n, _ in wnodes: n.inputs["Strength"].default_value = 0.0
            try:
                bulb_part[0], _ = render_exr("bulb_only", 4)                       # a smooth field: four samples suffice
            finally:
                for n, v_ in wnodes: n.inputs["Strength"].default_value = v_
        if bulb is not None and light_p["strength"] > 1e-3 and not a.freeze_light:
            # 25 Dec 09:45 alarm: under --freeze-light the sky-only render fed the one light gradient the freeze
            # never froze - strength marched a full Adam step every iteration (0.82 -> 0.74) on a net-zero gradient
            # (direct about minus wb, ev small) while the gains re-solved against it and the held-out rose +0.0165
            # a step. Frozen means NO sky render, so sky_part stays None and no strength gradient is computed (the
            # same path the bulb takes); the light stays exactly where the checkpoint put it.
            hr = bulb.hide_render; bulb.hide_render = True
            try:
                sky_part, _ = render_exr("sky_only", 4)
            finally:
                bulb.hide_render = hr
        L, per, glin, ev, wb, disp, val = loss_of(lin, True)
        want = np.clip(wb / max(float(wb.max()), 1e-6), 0.05, 1.0)          # the bulb learns the warmth the whites ask for
        if a.freeze_light:
            if it == 0: bulb_tint = want                                       # held at the warmth the checkpoint's whites ask for; nothing removed, only frozen
        else:
            bulb_tint = 0.5 * bulb_tint + 0.5 * want
        Image.fromarray((disp * 255 + 0.5).astype(np.uint8)).save(os.path.join(a.out, "it_%02d.png" % it))
        P_ = read_passes()
        # the diffuse-light render: every material's colour chain closed into a pure Diffuse BSDF
        saved = swap_materials(lambda o: diffuse_twin(bpy.data.materials["MR_%s_%s" % (fam_of[o.name], o.name)], "DT_%s" % o.name))
        try:
            lin_d, sec_d = render_exr("diffonly", 8)                                # a smooth field: eight samples suffice
        finally:
            restore(saved)
        Pd = read_passes()
        Acol = Pd["DiffCol"]
        Dmap_all = np.where(Acol > 2e-3, lin_d / np.maximum(Acol, 1e-6), 0.0)
        t1 = time.time(); feats = feature_fields(); t_feat = time.time() - t1
        grad = {}; twin_err = []
        if net is not None:
            # one graph for every object: the family sliders and the per-object colours are leaves, autograd does the rest
            leaves_f = {f: {k: torch.tensor(float(params[f][k]), dtype=torch.float64, device=net.dev, requires_grad=True) for k in ANALYTIC if k in params[f]} for f in fams}
            leaves_c = {o.name: [torch.tensor(float(colour_of[o.name][i]), dtype=torch.float64, device=net.dev, requires_grad=True) for i in range(3)] for o in meshes}
            feats_t = {k: torch.as_tensor(v, dtype=torch.float64, device=net.dev) for k, v in feats.items()}
            is_metal = torch.isin(idx_t, metal_ids)[..., None]
            D_t = torch.where(is_metal, torch.as_tensor(P_["GlossDir"], device=net.dev), torch.as_tensor(Dmap_all, device=net.dev))
            glin_t = torch.as_tensor(glin, dtype=torch.float64, device=net.dev)
            objs = []
            tex_of_torch = {}
            for o in meshes:
                pix = pix_of[o.name]
                if len(pix) < 16: continue
                fam = fam_of[o.name]; h, s, v = leaves_c[o.name]
                objs.append((o.name, fam, leaves_f[fam], h, s, v, torch.as_tensor(pix[:, 0], device=net.dev), torch.as_tensor(pix[:, 1], device=net.dev), fam == "metal"))
                if o.name in tex_objs:                                   # the layer's cosine atoms from the object-coordinate render, in the object's own box
                    tx = tex_objs[o.name]; n_ = o.name; ats = tx["atoms"]
                    co = np.stack([feats["ocx"][pix[:, 0], pix[:, 1]], feats["ocy"][pix[:, 0], pix[:, 1]], feats["ocz"][pix[:, 0], pix[:, 1]]], 1)
                    uv = [co[:, 0], co[:, 1]]                             # the render already normalised the two box axes to [0, 1] (feature_material, box=)
                    Phi = np.stack([np.cos(np.pi * k * uv[0]) * np.cos(np.pi * l * uv[1]) for (k, l) in ats], 1)
                    def tv(kind, k, l=None, c=None, default=0.0):
                        key = ("t", n_, kind, str(k)) + ((str(l),) if l is not None else ()) + ((c,) if c is not None else ())
                        return float(theta.get(key, default))
                    tex_of_torch[o.name] = {"Phi": Phi, "atoms": ats,
                                            "a": np.array([[tv("a", k, l, c) for c in "rgb"] for (k, l) in ats]),
                                            "m": np.array([tv("m", k, l) for (k, l) in ats]), "t": np.array([tv("t", k, l) for (k, l) in ats]),
                                            "r0": tv("s", "r0", default=float(params[fam]["roughness_base"])), "g": tv("s", "g", default=0.3),
                                            "kap": tv("s", "kap", default=0.0 if a.stage < 2 else 0.3)}
            # the white objects' albedo moves the re-solved gains AND, through them, the re-solved exposure: the material
            # gradients carry both responses (twin_grad, resp). dL_dg = dL/dg per channel; dL_dev = dL/dev / ln2; lr is
            # the exposure's own anchor (the white-balanced frame's median luminance, what exposure() re-solves against);
            # m_c is the per-channel frame median, the anchor's sensitivity to a channel's gain. 26 Dec 2026 alarm: with
            # only the gains response, darkening the whites was priced by its benefit to the gain-hungry colours and
            # never by its cost - the gains rose (R 3.94 -> 4.29, B 1.52 -> 1.86 in 4 steps), the gains lifted the
            # white-balanced median, ev slid -0.08 -> -0.26, every gain-anchored white darkened by 2^ev and its loss
            # climbed (white bucket +1.64, jars +0.80, basin +0.68, stool +0.51) while the colours improved: held-out
            # +0.019 a step into R8a with the light fully frozen.
            wm = np.isin(idx_arr, [r["ridx"] for r in regions if r["name"] in WHITE_REGIONS]).astype(float)
            wmed = np.median(lin[wm > 0], axis=0) if wm.sum() > 0 else np.ones(3)
            dL_dev_m = float(np.sum(glin * lin))                                      # same number the light terms use (mat_net.py:814)
            lr_ev = float(np.median((lin * wb[None, None, :]) @ LUMW))                 # the anchor exposure() re-solves on
            m_c = np.array([float(np.median(lin[..., c])) for c in range(3)])          # d(anchor)/d(gain_c) surrogate
            resp = None if a.freeze_wb else (np.sum(glin * lin, axis=(0, 1)), wm, wmed, dL_dev_m, lr_ev, m_c)   # frozen camera: no gains or exposure to respond to
            t2 = time.time(); grad, A_out = net.twin_grad(objs, glin_t, D_t, feats_t, ANALYTIC, resp=resp, tex_of=tex_of_torch); t_twin = time.time() - t2
            if it == 0:
                for name in ("room_floor", "blue_drum.003", "room_right_wall", "white_bucket.003"):
                    if name in A_out:
                        pix = pix_of[name]; ys, xs = pix[:, 0], pix[:, 1]
                        fam = fam_of[name]; Ac = P_["GlossCol"] if fam == "metal" else P_["DiffCol"]
                        twin_err.append((name, round(float(np.abs(Ac[ys, xs] - A_out[name].detach().cpu().numpy()).mean()), 4)))
        else:
          t_twin = 0.0
          for o in meshes:
            pix = pix_of[o.name]
            if len(pix) < 16: continue
            fam = fam_of[o.name]; p = params[fam]; h, s, v = colour_of[o.name]
            Dm = P_["GlossDir"] if fam == "metal" else Dmap_all
            Ac = P_["GlossCol"] if fam == "metal" else P_["DiffCol"]
            for c0 in range(0, len(pix), CHUNK):
                sub = pix[c0:c0 + CHUNK]; ys, xs = sub[:, 0], sub[:, 1]
                Fd = {k: arr[ys, xs] for k, arr in feats.items()}
                A = twin(p, h, s, v, Fd)
                G = glin[ys, xs] * Dm[ys, xs]                                   # dL/dA per pixel
                for k, dA in A.d.items():
                    key = ("f", fam, k) if k not in ("hue", "sat", "value") else ("c", o.name, k)
                    grad[key] = grad.get(key, 0.0) + float(np.sum(G * dA))
                if it == 0 and c0 == 0 and o.name in ("room_floor", "blue_drum.003", "room_right_wall", "white_bucket.003"):
                    twin_err.append((o.name, round(float(np.abs(Ac[ys, xs] - A.v).mean()), 4)))
        # SPSA on the fields, roughness, sun height and direction; the two linear light parameters (bulb energy, sky
        # strength) get exact gradients from the light-only renders above: I = sky_part * strength + bulb_part * energy.
        # The white balance is re-solved on every render, so a light change also moves the gains: the true gradient carries
        # that response, dL/dg_c = sum(dL/dlin_c * lin_c) and dg_c/dlight = -g_c * (light's share of the whites). Without
        # it the optimizer slides along bulb-up, gains-down (the 25 Dec walk: drum worse, basin better, loss up).
        dL_dg = np.sum(glin * lin, axis=(0, 1)) if glin is not None else np.zeros(3)   # dL/dg_c = sum(dL/dlin_wb_c . lin_c), dL/dlin_wb = glin / g
        dL_dev = float(np.sum(glin * lin)) if glin is not None else 0.0   # dL/dev = ln2 . sum(glin . lin) and dev/dE = -sh_ev/(E . ln2): the ln2 cancels, and glin already carries the wb gains (24 Dec 2026 alarm: the old ln2 . sum(glin . lin . wb) double-counted the gains and priced the linear share by ln2, making the light's ev response ~3x too strong and red-weighted, so light and gains slid together and the held-out loss rose)
        def wb_response(part, is_sky=False):
            """A light's change after the adaptations re-solve. sh_c: the light's share of the whites per channel (the gains
            move by minus that); the sky's share is one minus the bulb's, since the bulb-only render keeps the geometry
            while a sky-only render removes the bulb's occlusion and overstates it. sh_ev: the light's share of the
            white-balanced frame's median AFTER the gains moved (a global light change is absorbed by the gains and
            leaves the exposure nothing to do: measuring it on the raw frame double-counted it, 25 Dec 2026)."""
            num = np.zeros(3); den = np.zeros(3)
            for r in regions:
                if r["name"] not in WHITE_REGIONS: continue
                m = idx_arr == r["ridx"]; w = float(r["pmask"].sum())
                num += w * np.median(part[m], axis=0); den += w * np.median(lin[m], axis=0)
            sh_c = num / np.maximum(den, 1e-6)
            if is_sky and bulb_part[0] is not None:
                nb = np.zeros(3); db = np.zeros(3)
                for r in regions:
                    if r["name"] not in WHITE_REGIONS: continue
                    m = idx_arr == r["ridx"]; w = float(r["pmask"].sum())
                    nb += w * np.median(bulb_part[0][m], axis=0); db += w * np.median(lin[m], axis=0)
                sh_c = np.clip(1.0 - nb / np.maximum(db, 1e-6), 0.0, 1.0)
            comp = (part - lin * sh_c[None, None, :]) * wb[None, None, :]
            ref = (lin * wb[None, None, :])
            return sh_c, float(np.median(comp[..., 1])) / max(float(np.median(ref[..., 1])), 1e-6)
        gl_terms = {}                                                            # the light gradients' three terms, logged for attribution
        # 26 Dec R8a: --freeze-wb holds the camera (gains and exposure solved once; the flag's own contract, ~line 357:
        # "no gains or exposure response in the gradients" - the material side already honours it, resp=None at the
        # twin). The response terms below model adaptations that no longer answer a light change; their job is to
        # CANCEL a global light change's direct term, so under the freeze the surviving gradient was a near-zero,
        # arbitrarily-signed residual that Adam's scale-free step (m/sqrt(v) = +-1 for any consistent gradient, however
        # tiny) marched at full lr every iteration: bulb +12 percent of itself a step (1.74 -> 9.79 W), strength
        # 0.77 -> 0.52 against its own direct term (-10.22 by step 15), kelvin -45 K a step on a gradient rounding to
        # 0.000, the sky-lit saturated regions starving while the bulb-lit whites improved, held-out +0.0665 a step.
        # Held camera: the direct term alone is the gradient (t_wb and t_ev zeroed, logged as 0.0 so the jsonl shows it).
        cam_held = bool(a.freeze_wb)
        if bulb_part[0] is not None:
            sh_c, sh_ev = wb_response(bulb_part[0])
            t_direct = float(np.sum(glin * bulb_part[0]))
            t_wb = 0.0 if cam_held else float(np.sum(dL_dg * sh_c))
            t_ev = 0.0 if cam_held else dL_dev * sh_ev
            grad[("l", "bulb")] = (t_direct - t_wb - t_ev) / max(light_p["bulb"], 1e-3)
            gl_terms["bulb"] = [round(t_direct, 3), round(t_wb, 3), round(t_ev, 3), [round(float(x), 3) for x in sh_c], round(sh_ev, 3)]
            if "kelvin" in light_p:                                              # the bulb's colour: its frame scales per channel with the tint, so the chain rule is exact
                tint_ = np.array(bulb_tint, float); dk_ = 10.0
                dtint_ = (blackbody_rgb(light_p["kelvin"] + dk_) - blackbody_rgb(light_p["kelvin"] - dk_)) / (2 * dk_)
                grad[("l", "kelvin")] = float(np.sum(glin * bulb_part[0] / np.maximum(tint_, 1e-6) * dtint_))
                gl_terms["kelvin"] = round(grad[("l", "kelvin")], 3)
        if sky_part is not None:
            sh_c, sh_ev = wb_response(sky_part, is_sky=True)
            t_direct = float(np.sum(glin * sky_part))
            t_wb = 0.0 if cam_held else float(np.sum(dL_dg * sh_c))               # held camera: direct term only (see cam_held above)
            t_ev = 0.0 if cam_held else dL_dev * sh_ev
            grad[("l", "strength")] = (t_direct - t_wb - t_ev) / max(light_p["strength"], 1e-3)
            gl_terms["strength"] = [round(t_direct, 3), round(t_wb, 3), round(t_ev, 3), [round(float(x), 3) for x in sh_c], round(sh_ev, 3)]
        Lp = Lm = None
        if not a.no_spsa and spsa_keys:
            rng_d = np.random.default_rng(1000 + it)
            th0 = dict(theta)
            deltas = [{k: float(rng_d.choice([-1.0, 1.0])) for k in spsa_keys} for _ in range(max(a.workers, 1))]
            acc = {k: 0.0 for k in spsa_keys}

            def perturbed(delta, sign):
                th = dict(th0)
                for k in spsa_keys:
                    lo, hi = rng_of(k); width = hi - lo
                    th[k] = lo + float(np.clip((th[k] - lo) / width + sign * a.c * delta[k], 0, 1)) * width
                return th
            if a.workers > 0:
                # the frames were requested at the top of the iteration and rendered while the leader did its own
                losses = {}
                for di, sign, rid in spsa_ids:
                    while not os.path.exists(os.path.join(spool, "req_%s.done" % rid)):
                        time.sleep(0.05)
                    frame = None
                    for _ in range(50):                                          # the worker marks done once the file reads whole
                        try:
                            frame = load_linear(os.path.join(spool, "resp_%s.exr" % rid))
                            if frame.shape[0] > 0: break
                        except Exception:
                            pass
                        time.sleep(0.2)
                    losses[(di, sign)] = loss_of(frame, False)[0]
                    for f in ("req_%s.json" % rid, "req_%s.done" % rid, "resp_%s.exr" % rid):
                        os.remove(os.path.join(spool, f))
                for di, delta in enumerate(deltas):
                    dL = losses[(di, +1)] - losses[(di, -1)]
                    for k in spsa_keys:
                        lo, hi = rng_of(k); acc[k] += dL / (2 * a.c) * delta[k] / (hi - lo)
                Lp, Lm = losses[(0, +1)], losses[(0, -1)]
            else:
                def spsa_loss(sign):
                    write_back(perturbed(deltas[0], sign)); apply_all()
                    return loss_of(render_exr("spsa", a.spsa_samples)[0], False)[0]
                Lp, Lm = spsa_loss(+1), spsa_loss(-1)
                dL = Lp - Lm
                for k in spsa_keys:
                    lo, hi = rng_of(k); acc[k] += dL / (2 * a.c) * deltas[0][k] / (hi - lo)
                write_back(th0); apply_all()
            for k in spsa_keys:
                grad[k] = acc[k] / len(deltas)
        theta_eval = dict(theta)                                                # the state that produced this step's val (saved, not the post-step one)
        if it == 0 and not a.no_init_means and not a.worker:
            # ---- the mean-colour solve (owner, 25 Dec 2026: convergence must be faster now that the mechanism is known).
            # Each measured object's hue, sat and value set so its region's mean matches the photo's, through the twin and
            # the renderer's own passes (I = A.D + S, no new render): a coordinate descent of about thirty twin calls an
            # object. Adam then polishes the distribution shape; the colours no longer spend thirty steps finding their means.
            g_x = np.array(wb, float) * (2.0 ** ev); solved = {}
            for rr in regions:
                oname = rr["obj"].name
                msub = idx_arr == rr["ridx"]; ysub, xsub = np.nonzero(msub)
                if oname in PIN or len(ysub) < 16 or fam_of[oname] in ("metal", "glass"): continue   # a metal's look is its reflection and glass its transmission: no diffuse mean to match (dry run 25 Dec: roof 5 -> 12, jars 13 -> 23)
                fobj = fam_of[oname]; pfam = params[fobj]
                Fdf = {kk: arr[ysub, xsub] for kk, arr in feats.items()}
                Ac0 = P_["GlossCol"] if fobj == "metal" else P_["DiffCol"]; Df = P_["GlossDir"] if fobj == "metal" else Dmap_all
                S_ = lin[ysub, xsub] - Ac0[ysub, xsub] * Df[ysub, xsub]
                def term(h, s, v):
                    d = (((twin(pfam, h, s, v, Fdf).v * Df[ysub, xsub] + S_) * g_x[None, :]).mean(0) - rr["p_mean"]) / rr["p_mscale"]
                    return float((d * d).sum())
                h0, s0, v0 = [theta[("c", oname, ck)] for ck in ("hue", "sat", "value")]; vlo, vhi = rng_of(("c", oname, "value")); term0 = term(h0, s0, v0)
                bsol = (term0, h0, s0, v0)
                for rnd in range(3):
                    improved = False
                    for k_i, tries in ((0, (-0.08, -0.03, 0.03, 0.08)), (1, (-0.3, -0.12, 0.12, 0.3)), (2, (0.6, 0.8, 1.25, 1.6))):
                        for d_ in tries:
                            cand = list(bsol[1:])
                            if k_i == 0: cand[0] = (cand[0] + d_) % 1.0
                            elif k_i == 1: cand[1] = float(np.clip(cand[1] + d_, 0.0, 1.0))
                            else: cand[2] = float(np.clip(cand[2] * d_, vlo, vhi))
                            t_ = term(*cand)
                            if t_ < bsol[0] - 1e-9: bsol = (t_, cand[0], cand[1], cand[2]); improved = True
                    if not improved: break
                if bsol[0] < term0 - 1e-6:
                    for ck, cv in zip(("hue", "sat", "value"), bsol[1:]):
                        ckey = ("c", oname, ck); theta[ckey] = float(cv); grad[ckey] = 0.0; m_ad[ckey] = 0.0; v_ad[ckey] = 0.0
                    solved[oname] = (round(term0, 2), round(bsol[0], 2), [round(x, 3) for x in bsol[1:]])
            if solved:
                write_back(theta); apply_all()
                print("INIT MEANS: %d objects, mean term before -> after, hsv: %s" % (len(solved), solved), flush=True)
        if a.projected and it % 10 == 0 and not a.worker and any(k[0] == "p" for k in theta):
            # ---- the textured objects' colour gain: the photo's median over the region divided by the render's, per channel,
            # a closed form like the mean solve (the model's albedo carries the pattern; the light's colour and the model's
            # own colour errors are corrected here, 25 Dec 2026: the model called the door dark brown where the
            # reference shows cream under warm light). Re-solved every ten steps while the light moves.
            disp_here = lin * np.array(wb, float)[None, None, :] * (2.0 ** ev); gains = {}
            for rg_ in regions:
                on = rg_["obj"].name
                if ("p", on, "r") not in theta or rg_["pmask"].sum() < 30: continue
                ratio = np.median(pa_lin[rg_["pmask"]], axis=0) / np.maximum(np.median(disp_here[rg_["pmask"]], axis=0), 1e-5)
                for ci, c in enumerate("rgb"):
                    theta[("p", on, c)] = float(np.clip(theta[("p", on, c)] * np.clip(ratio[ci], 0.5, 2.0), 0.2, 5.0))
                gains[on] = [round(theta[("p", on, c)], 2) for c in "rgb"]
            if gains:
                write_back(theta); apply_all()
                print("INIT GAINS (projected textures): %s" % gains, flush=True)
        if a.projected:                                                           # a textured object's visible faces show the image: the colour chain no longer drives them, so its
            for k_ in list(grad):                                                  # gradient (from the twin, which does not know the image) would mislead; the gain and the light move instead
                if k_[0] == "c" and ("p", k_[1], "r") in theta: grad[k_] = 0.0
        for k in theta:                                                       # Adam, normalised units, clipped
            if k[0] == "f" and k[2] == "seed": continue
            if k in (("l", "bulb"), ("l", "strength")) and k not in grad: continue   # no light gradient this step (frozen light, or the light is off its >1e-3 guard): no momentum step either, a frozen or dead light must not be walked further
            lo, hi = rng_of(k); g_n = grad.get(k, 0.0) * (hi - lo)
            if not np.isfinite(g_n): continue
            m_ad[k] = 0.9 * m_ad[k] + 0.1 * g_n; v_ad[k] = 0.999 * v_ad[k] + 0.001 * g_n * g_n
            mh = m_ad[k] / (1 - 0.9 ** (it + 1)); vh = v_ad[k] / (1 - 0.999 ** (it + 1))
            step = lr_t * mh / (math.sqrt(vh) + 1e-8)
            if k in spsa_keys:                                               # a noisy estimate earns half a step
                step *= 0.5
            if k in (("l", "bulb"), ("l", "strength")) and k not in spsa_keys:
                # a linear light intensity's own scale is its VALUE, not its range (24 Dec 2026 alarm: bulb 0.84 at
                # 0.0042 of its [0, 200] range was floored at 0 in one lr-0.008 Adam step, and below 1e-3 its gradient
                # vanishes). The loss is ~linear in light energy, so a light moves at most 12% of itself a step,
                # 0.01 absolute: small lights are never teleported and a dark one can still be relit.
                rel = 0.12 * max(theta[k] - lo, 0.0) + 0.01
                step = float(np.clip(step, -rel / (hi - lo), rel / (hi - lo)))
            theta[k] = lo + float(np.clip((theta[k] - lo) / (hi - lo) - step, 0, 1)) * (hi - lo)
        rec = {"iter": it, "loss": round(L, 4), "per": {k: round(v_, 3) for k, v_ in per.items()}, "ev": round(ev, 2), "wb": [round(float(x), 3) for x in wb],
               "t": round(time.time(), 1), "seconds": round(time.time() - t0, 1), "render_s": round(sec + sec_d, 1), "features_s": round(t_feat, 1), "twin_s": round(t_twin, 2), "apply_s": round(t_apply, 1),
               "lr": round(lr_t, 5), "val": round(val, 4), "light": {k: round(v_, 2) for k, v_ in light_p.items()}, "spsa": None if Lp is None else round(Lp - Lm, 4)}
        if twin_err: rec["twin_check"] = twin_err
        if gl_terms: rec["glight"] = gl_terms
        log.write(json.dumps(rec) + "\n"); log.flush()
        print("ITER", it, "loss %.4f" % L, "val %.4f" % val, "per", rec["per"], "ev %.2f" % ev, "wb", rec["wb"], "%.0fs (render %.0f, fields %.0f, apply %.0f) lr %.4f" % (rec["seconds"], rec["render_s"], rec["features_s"], rec["apply_s"], lr_t),
              ("twin check %s" % twin_err) if twin_err else "", ("spsa dL %+.4f" % (Lp - Lm)) if Lp is not None else "")
        if best[0] is None or val < best[0] * (1 - 1e-4):                   # the held-out loss picks the state
            best = (val, dict(theta_eval)); best_it = it
            json.dump({"iter": it, "loss": L, "val": val, "theta": {"|".join(k): v for k, v in theta_eval.items()}},
                      open(os.path.join(a.out, "best_theta.json"), "w"), indent=0, default=float)
        if it - best_it >= 40 and it >= 60:                                     # no held-out gain in 40 steps: the photo's information is spent
            print("EARLY STOP at", it, "best val", best[0], "at", best_it); break
    # ---- the end: the best theta into the file, the white balance carried in the sky's link
    theta = best[1]; write_back(theta); apply_all()
    bulb_tint = np.clip(bulb_tint / max(float(bulb_tint.max()), 1e-6), 0.05, 1.0)
    if bulb is not None:
        bulb.data.color = tuple(float(c) for c in bulb_tint)
    lin, _ = render_exr("final", max(a.samples, 64))
    L, per, _, ev, wb, disp, _ = loss_of(lin, False)
    Image.fromarray((disp * 255 + 0.5).astype(np.uint8)).save(os.path.join(a.out, "final_exposed.png"))
    sc.view_settings.exposure = ev
    bg = next((n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        col = bg.inputs["Color"]; src = None
        for l in list(col.links): src = l.from_socket; sc.world.node_tree.links.remove(l)
        g_ = np.array(wb) / max(max(wb), 1e-6)
        if src is None:
            col.default_value = (float(g_[0]), float(g_[1]), float(g_[2]), 1.0)
        else:
            mul = sc.world.node_tree.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
            sc.world.node_tree.links.new(src, [i for i in mul.inputs if i.identifier == "A_Color"][0])
            [i for i in mul.inputs if i.identifier == "B_Color"][0].default_value = (float(g_[0]), float(g_[1]), float(g_[2]), 1.0)
            sc.world.node_tree.links.new([o for o in mul.outputs if o.type == "RGBA"][0], col)
    sc.render.use_compositing = False
    for pnm in ("diffuse_color", "glossy_color", "glossy_direct"):
        setattr(vl, "use_pass_" + pnm, False)
    json.dump({"best_val": best[0], "families": params, "colours": colour_of, "family_of": fam_of, "light": light_p, "ev": ev, "wb": list(wb)},
              open(os.path.join(a.out, "profiles.json"), "w"), indent=1, default=float)
    bpy.ops.wm.save_as_mainfile(filepath=a.blend)
    print("DONE best loss %.4f in %.0fs" % (best[0], time.time() - t_all), a.blend)


if __name__ == "__main__":
    main()
