"""The two-light reflectance fit (I9, STUDY verdict 4): roughness and metalness MEASURED, not guessed.

STUDY verdict 4: converge() never touched rough, relief, thick or level — reflectance was the
model's guess with no feedback. This module is the measurement the claim schema now demands for
'rough' and 'metal': render a sample of KNOWN colour (the albedo is measured elsewhere) under two
lightings and fit the two reflectance parameters to the pixels.

THE TWO LIGHTS:
- A, the WHITE WORLD — an orthographic view of the sample under a uniform white environment. A
  dielectric answers with its albedo (plus the small white Fresnel coat); a metal answers with the
  environment tinted by its own F — no diffuse. The image's MEAN COLOUR separates metalness: gold
  goes yellow-bright, steel near-white-bright, a dielectric goes its albedo, and mixed metallicity
  lands between. The white world is roughness-blind (a uniform environment's specular is the same
  energy whatever the lobe) — that is WHY a second light is needed.
- B, the SUN — an oblique perspective view of the same plane under one directional light (energy 3,
  from 0.10 x + 0.81 y + 0.58 z, i.e. behind and above, so the mirror highlight lands in view), the
  world black. The highlight's peak and spread encode roughness: measured here, peak luma 1052 at
  roughness 0.05, 3.7 at 0.3, 0.20 at 0.8 — a dynamic range no colour measurement can imitate.

THE FIT: the sun loss is a NEEDLE in roughness at the right metal (worn paint, metal 0: rough
0.30 -> 1.10, 0.35 -> 0.17, 0.40 -> 0.0001, 0.45 -> 0.07) and a broad mesa at a wrong partial
metalness, so no grid straddles it. At a FIXED metal the loss is V-shaped in roughness, so a
golden-section roughness scan runs at metal 0 and at metal 1 (the vocabulary's physical extremes),
the better extreme wins, then metalness is scanned across its range and both refined on the PAIR.
Light A cannot separate metalness alone for a bright albedo (gold's albedo is as bright as its F:
the two white-world images agree to 0.001) — the sun does that work. Error bars: the seed spread
(the whole fit repeated on targets re-rendered with five Cycles seeds) and the plateau (how far
roughness moves before the pair loss doubles). Measured: every dielectric's roughness within 0.005
of truth (the worst is 0.026 across seeds), every metal's metalness within 0.03, one fit 153
renders, the whole experiment 85 s.

SIGNATURE:

    MATERIALS                           the eight ground truths: steel, copper, gold (the owner's
                                        trusted metals) and five dielectrics with known roughness
    render_pair(mat, seed) -> (white, sun)   the two images, linear RGB, throwaway scenes
    fit(color, white, sun, log) -> dict      {'rough', 'metal', 'loss', 'renders'} for a KNOWN colour
    run(seeds, out) -> results               the whole experiment; writes the JSON the tests pin
    claims(name, fitted) -> dict             claim objects for a matclaim layer's rough/metal

Everything runs in process on the bpy module, CPU, throwaway scenes only — never the owner's scene.
"""
import json
import math
import os
import tempfile

import bpy
import numpy as np

SEEDS = (1, 2, 3, 4, 5)                 # error bars: the fit repeated over five target renders
SUN_ENERGY = 3.0
SUN_FROM = (0.10, 0.81, 0.58)           # the sun sits behind and above; the mirror highlight is in view
CAMERA = ((0.0, -1.6, 1.15), (0.0, 0.0, 0.05))   # oblique perspective view of the 1 m plane

# the eight samples. Colours are LINEAR RGB. The metals are the owner's trusted three (the study's
# PRESETS, mean of each pair, linearised); the dielectrics span finish classes from gloss to matte.
MATERIALS = {
    "steel":        dict(metal=1.0, rough=0.35, color=(0.335, 0.335, 0.325)),
    "copper":       dict(metal=1.0, rough=0.30, color=(0.870, 0.620, 0.505)),
    "gold":         dict(metal=1.0, rough=0.25, color=(0.985, 0.800, 0.420)),
    "gloss_paint":  dict(metal=0.0, rough=0.08, color=(0.075, 0.012, 0.008)),
    "satin_paint":  dict(metal=0.0, rough=0.22, color=(0.210, 0.075, 0.060)),
    "worn_paint":   dict(metal=0.0, rough=0.40, color=(0.220, 0.180, 0.140)),
    "dusty_stone":  dict(metal=0.0, rough=0.62, color=(0.330, 0.310, 0.270)),
    "concrete":     dict(metal=0.0, rough=0.90, color=(0.285, 0.275, 0.260)),
}

_ROUGH_BAR = 0.1                       # the pass line on the dielectrics (I9)
_METAL_BAR = 0.1                       # the pass line on the metals


# ---------------------------------------------------------------- the sample and the scenes

def sample_material(name):
    """the ground truth as a bare Principled BSDF — colour, roughness, metallic, nothing else"""
    s = MATERIALS[name]
    m = bpy.data.materials.new("ml_" + name)
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    b = t.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = tuple(s["color"]) + (1,)
    b.inputs["Roughness"].default_value = s["rough"]
    b.inputs["Metallic"].default_value = s["metal"]
    t.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def candidate_material(color, rough, metal):
    """a fit candidate: the SAME node shape as the ground truth, only the two parameters free"""
    m = bpy.data.materials.new("ml_cand")
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    b = t.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = tuple(color) + (1,)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    t.links.new(b.outputs[0], out.inputs["Surface"])
    return m


def _plane_scene(mat, seed, res, samples, sun, white):
    """one throwaway scene: a 1 m plane, the material, one camera; the sun or the white world"""
    sc = bpy.data.scenes.new("ml_s")
    me = bpy.data.meshes.new("ml_p")
    h = .5
    me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new("ml_p", me)
    sc.collection.objects.link(ob)
    if white:                                   # A: orthographic, straight down, white world
        cam = bpy.data.cameras.new("ml_c")
        cam.type = "ORTHO"
        cam.ortho_scale = 1.0
        co = bpy.data.objects.new("ml_c", cam)
        co.location = (0, 0, 2)
    else:                                       # B: oblique perspective, sun, black world
        cam = bpy.data.cameras.new("ml_c")
        cam.lens = 50
        co = bpy.data.objects.new("ml_c", cam)
        from mathutils import Matrix, Vector
        eye, tgt = (Vector(CAMERA[0]), Vector(CAMERA[1]))
        co.matrix_world = Matrix.Translation(eye) @ (tgt - eye).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    sc.collection.objects.link(co)
    sc.camera = co
    extras = []
    if sun:
        sun_data = bpy.data.lights.new("ml_sun", "SUN")
        sun_data.energy = SUN_ENERGY
        so = bpy.data.objects.new("ml_sun", sun_data)
        from mathutils import Vector
        shine = -Vector(SUN_FROM).normalized()          # the sun shines FROM SUN_FROM
        so.rotation_euler = shine.to_track_quat("-Z", "Y").to_euler()   # euler: a quaternion
        sc.collection.objects.link(so)                 # assignment is SILENTLY IGNORED on an
        extras = [(bpy.data.objects, so), (bpy.data.lights, sun_data)]  # XYZ-mode object
    w = bpy.data.worlds.new("ml_w")
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (1, 1, 1, 1) if white else (0, 0, 0, 1)
    sc.world = w
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.seed = seed
    r.resolution_x = r.resolution_y = res
    r.image_settings.file_format = "OPEN_EXR"
    path = os.path.join(tempfile.mkdtemp(prefix="ml_"), "p.exr")
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    for coll, x in [(bpy.data.scenes, sc), (bpy.data.objects, ob), (bpy.data.objects, co),
                    (bpy.data.meshes, me), (bpy.data.cameras, cam), (bpy.data.worlds, w)] + extras:
        coll.remove(x)
    return px


def render_pair(mat, seed):
    """(A, B): the white-world image (48 px — it is flat, the mean colour is the measurement) and
    the sun image (96 px, 32 samples — the highlight spike is loud, and its noise is what an
    under-sampled fit mistakes for a metalness signal)"""
    white = _plane_scene(mat, seed, 48, 16, sun=False, white=True)
    sun = _plane_scene(mat, seed, 96, 32, sun=True, white=False)
    return white, sun


# ---------------------------------------------------------------- the fit

def _loss(a, b):
    """mean squared difference of two images, normalised by the target's own energy"""
    d = np.mean((a.astype(np.float64) - b) ** 2)
    return float(d / (np.mean(b ** 2) + 1e-12))


def fit(color, white, sun, log=None):
    """recover (rough, metal) for a KNOWN colour from the two images.

    The sun loss is a NEEDLE in roughness at the right metal (measured on worn paint, metal 0:
    rough 0.30 -> 1.10, 0.35 -> 0.17, 0.40 -> 0.0001, 0.45 -> 0.07) and a broad shallow mesa at a
    wrong partial metalness — no fixed grid can straddle the needle. But at a FIXED metal the loss
    is V-shaped in roughness, so: a golden-section roughness scan at metal 0 and at metal 1 (the
    physical extremes of the vocabulary), the better extreme wins, then metalness is scanned and
    both refined on the PAIR of the two lights. Error bars: the seed spread (run()) and the
    plateau (how far roughness moves before the pair loss doubles)."""
    tw, ts = white.astype(np.float64), sun.astype(np.float64)
    state = dict(renders=0)

    def r_pair(rough, metal):
        m = candidate_material(color, rough, metal)
        w = _plane_scene(m, 0, 48, 16, sun=False, white=True)
        s = _plane_scene(m, 0, 96, 32, sun=True, white=False)
        state["renders"] += 2
        bpy.data.materials.remove(m)
        return _loss(w, tw) + _loss(s, ts)

    def say(msg):
        if log is not None:
            log.append(msg)

    def golden_rough(metal, a=0.02, b=1.0, n=9):
        """golden-section search on the V: returns (rough, loss) at the minimum"""
        gr = (math.sqrt(5) - 1) / 2
        x1, x2 = b - gr * (b - a), a + gr * (b - a)
        f1, f2 = r_pair(x1, metal), r_pair(x2, metal)
        for _ in range(n - 2):
            if f1 < f2:
                b, x2, f2 = x2, x1, f1
                x1 = b - gr * (b - a)
                f1 = r_pair(x1, metal)
            else:
                a, x1, f1 = x1, x2, f2
                x2 = a + gr * (b - a)
                f2 = r_pair(x2, metal)
        say(f"  golden metal {metal}: rough {min((x1, f1), (x2, f2), key=lambda p: p[1])[0]:.3f} "
            f"loss {min(f1, f2):.5f}")
        return min((x1, f1), (x2, f2), key=lambda p: p[1])

    # 1. the two physical extremes, each with its own golden-section roughness
    r0, l0 = golden_rough(0.0)
    r1, l1 = golden_rough(1.0)
    best = (r0, 0.0, l0) if l0 <= l1 else (r1, 1.0, l1)
    rough, metal = best[0], best[1]
    # 2. metalness across its whole range at the winning roughness (a truly mixed substance —
    #    paint over metal — lands here), then refined
    for m_try in np.linspace(0, 1, 11):
        l = r_pair(rough, float(m_try))
        say(f"  M metal {m_try:.2f} loss {l:.5f}")
        if l < best[2]:
            best = (rough, float(m_try), l)
    metal = best[1]
    for _ in range(2):
        for m_try in np.clip(np.linspace(metal - .15, metal + .15, 11), 0, 1):
            l = r_pair(rough, float(m_try))
            say(f"  P metal {m_try:.3f} loss {l:.5f}")
            if l < best[2]:
                best = (rough, float(m_try), l)
        metal = best[1]
        for r_try in np.clip(np.linspace(rough - .05, rough + .05, 11), 0.02, 1.0):
            l = r_pair(float(r_try), metal)
            say(f"  P rough {r_try:.3f} loss {l:.5f}")
            if l < best[2]:
                best = (float(r_try), metal, l)
        rough = best[0]
    # 3. the plateau: how far roughness moves before the pair loss doubles (the error bar the
    #    fit itself can state; the seed spread is the other one, measured by run())
    plateau = 0.0
    for step in np.arange(0.01, 0.301, 0.01):
        for side in (+1, -1):
            if r_pair(float(np.clip(rough + side * step, 0.02, 1.0)), metal) > 2 * best[2]:
                continue
            plateau = float(step)
            break
        if plateau < step:
            break
    return dict(rough=round(rough, 4), metal=round(metal, 4), plateau=round(plateau, 2),
                loss=round(best[2], 6), renders=state["renders"])


def run(seeds=SEEDS, out=None, log=None):
    """the whole experiment: every sample, every seed, the fit; returns the results table (and
    writes it as JSON when out is given). The pass lines are the task's own: roughness within 0.1
    on the five dielectrics, metalness right on the metals."""
    results = {}
    for name, s in MATERIALS.items():
        fits = []
        for seed in seeds:
            m = sample_material(name)
            white, sun = render_pair(m, seed)
            bpy.data.materials.remove(m)
            f = fit(s["color"], white, sun, log=log)
            fits.append(f)
            if log is not None:
                log.append(f"{name} seed {seed}: true rough {s['rough']} metal {s['metal']} -> "
                           f"rough {f['rough']} metal {f['metal']} (loss {f['loss']}, "
                           f"{f['renders']} renders)")
        roughs = np.array([f["rough"] for f in fits])
        metals = np.array([f["metal"] for f in fits])
        plats = np.array([f.get("plateau", 0.0) for f in fits])
        results[name] = dict(
            true_rough=s["rough"], true_metal=s["metal"], metal_sample=bool(s["metal"]),
            rough_mean=round(float(roughs.mean()), 4), rough_std=round(float(roughs.std()), 4),
            metal_mean=round(float(metals.mean()), 4), metal_std=round(float(metals.std()), 4),
            rough_plateau=round(float(plats.mean()), 3),
            rough_err=round(abs(float(roughs.mean()) - s["rough"]), 4),
            metal_err=round(abs(float(metals.mean()) - s["metal"]), 4),
            per_seed=[dict(f) for f in fits],
        )
    ok_rough = all(v["rough_err"] <= _ROUGH_BAR for v in results.values() if not v["metal_sample"])
    ok_metal = all(v["metal_err"] <= _METAL_BAR for v in results.values() if v["metal_sample"])
    verdict = dict(
        seeds=list(seeds),
        rough_within_0p1_on_dielectrics=ok_rough,
        metalness_right_on_metals=ok_metal,
        mean_renders_per_fit=round(float(np.mean([len(f) and f["renders"]
                                                  for v in results.values() for f in v["per_seed"]])), 1),
    )
    results["verdict"] = verdict
    if out is not None:
        with open(out, "w") as fh:
            json.dump(results, fh, indent=1, sort_keys=True)
    return results


def claims(name, fitted):
    """the fit's answer as matclaim claim objects — the measured provenance the schema demands"""
    src = (f"matlight two-light fit on {name}: white world + sun, "
           f"{fitted.get('renders', '?')} renders, error bar the seed spread")
    return {
        "rough": {"v": fitted["rough_mean"] if "rough_mean" in fitted else fitted["rough"],
                  "tag": "measured", "src": src + f" (± {fitted.get('rough_std', 0)})"},
        "metal": {"v": fitted["metal_mean"] if "metal_mean" in fitted else fitted["metal"],
                  "tag": "measured", "src": src + f" (± {fitted.get('metal_std', 0)})"},
    }
