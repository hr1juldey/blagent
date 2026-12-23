"""The scene-wide material loop: every family converged IN CONTEXT, under the sky lighting the owner will see.

The photo and the scene are semantically the same room, not the same pixels (the owner, 24 Dec 2026). So nothing
here compares pixel positions: SAM masks (sketch-assets/sam_masks.py) give each named region's pixels in the photo,
an emission-colour mask render gives each object's pixels in the scene render from the photo-side camera, and the
judge compares the REGION STATISTICS (the ten pixel bands) of each region against its object. One full-scene
render per iteration; every family moves one slider per iteration; instances without a photo region inherit the
family's sliders and keep their measured colour.

Lighting: the world is a Sky Texture (Nishita: physical sky and sun). Its knobs are calibrated ONCE on the room's
big surfaces (floor, both side walls) against the photo: the shadow-to-highlight spread and which side of the
room is brighter. Then frozen. Exposure is solved in numpy per iteration (it belongs to the scene).

Run inside the bpy venv:
  PYTHONPATH=<blagent>/src taskset -c 0-7 <venv>/python mat_scene_tune.py --base scenes/agent_work.blend
      --blend scenes/stairwell_full_scene_v1_mats.blend --photo <jpg> --masks <assets dir> --out out/mat_scene
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time

import numpy as np
from PIL import Image, ImageDraw

from blagent.scene import mat_groups, mat_metrics, mat_render

# SAM region (photo) -> the scene object that IS it (prefix; the body, not the bails and lugs)
REGION_OBJECT = {
    "blue drum": "blue_drum", "pink bucket": "pink_bucket", "white bucket": "white_bucket", "broom bucket": "broom_bucket",
    "white basin": "white_basin", "pink tray": "pink_tray", "jerry can": "jerry_can_walls", "crocs": "crocs_body",
    "floor": "room_floor", "left wall": "room_left_wall", "right wall": "room_right_wall", "back wall": "room_back_wall",
    "roof": "room_roof_sheet", "stairs": "room_stairs_flight", "bulb": "bulb_bulb", "cloths line": "clothes_line_line",
    "stool": "stool_top", "jars": "jar_tall_body", "block": "block", "shoes": "sandals", "door": "room_yellow_door",
}
# objects whose pipeline material name lies about their class
OBJECT_FAMILY = {"room_roof_sheet": "metal", "room_ibeam": "metal", "room_cleat": "metal", "bricks_brick": "concrete",
                 "rubble_0": "concrete", "room_beam": "metal", "pipes_run": "metal",
                 "room_floor": "concrete", "room_left_wall": "concrete", "room_right_wall": "concrete", "room_back_wall": "concrete",
                 "room_rack": "wood", "room_slat": "wood", "room_door_frame": "wood", "room_shelf": "wood", "room_window_frame": "wood",
                 "room_lower_door": "wood", "room_niche_frame": "wood", "room_niche_ledge": "concrete", "room_niche_tiles": "tile"}
NEUTRAL_REGIONS = ("floor", "left wall", "right wall")     # the big surfaces the sky rig is calibrated on


def srgb_to_linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def with_exposure(img_lin_srgb: Image.Image, ev: float) -> Image.Image:
    """Blender's Standard view with the exposure dial: linear times 2^ev, then the sRGB OETF (clipped at display)."""
    a = np.asarray(img_lin_srgb).astype(float) / 255.0
    lin = srgb_to_linear(a) * (2.0 ** ev)
    return Image.fromarray(np.asarray(linear_to_srgb(lin) * 255 + 0.5, dtype=np.uint8))


CONTEXT_BANDS = ("lum_p50", "mean_sat", "mean_hue", "band_2", "band_16", "band_128")
# judged in context: the object's brightness, colour and texture. Not judged here: lum_p5, lum_p95, hi_frac, lo_frac,
# the shadow structure, which the sky rig and the (semantically similar, not identical) geometry own; and spec_frac,
# the highlight's area, which under a sky-lit room has no sharp lobe to measure (roughness stays at the class prior
# here and is identified by the key-rig loop on the objects where it matters). A material must not be bent to
# imitate a shadow the room does not cast (owner, 24 Dec 2026).
WHITE_REGIONS = ("white bucket", "white basin")                  # the photo's known neutrals: the white balance reference


def masked_bands(img: Image.Image, mask: np.ndarray) -> dict:
    """The ten bands over a region's pixels only (the texture bands on the region's box, outside filled with the
    region's median luminance so the box edges do not count as texture)."""
    a = np.asarray(img.convert("RGB")).astype(float) / 255.0
    lum = mat_metrics.LUM(a)
    sel = a[mask]
    if len(sel) < 40:
        return {}
    sel3 = sel[None, :, :]                                            # a one-row image of the region's pixels
    s_sat = mat_metrics._sat(sel3)[0]
    p5, p50, p95 = np.percentile(lum[mask], [5, 50, 95])
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    fill = float(np.median(lum[mask]))
    lum_f = np.full_like(lum, fill)
    lum_f[mask] = lum[mask]
    crop = lum_f[y0:y1, x0:x1]
    spec = (s_sat < 0.5 * float(np.median(s_sat))) * (lum[mask] > p50)
    return {
        "lum_p5": float(p5), "lum_p50": float(p50), "lum_p95": float(p95),
        "mean_sat": float(s_sat.mean()), "mean_hue": float(mat_metrics.mean_hue(sel3)),
        "hi_frac": float((lum[mask] > 0.95).mean()), "lo_frac": float((lum[mask] < 0.05).mean()),
        "band_2": mat_metrics._band_std(crop, 1), "band_16": mat_metrics._band_std(crop, 8), "band_128": mat_metrics._band_std(crop, 64),
        "spec_frac": float(spec.mean()), "px": int(mask.sum()),
    }


def set_sky(sc, elevation=50.0, rotation=225.0, sun_intensity=1.0, sun_size=0.545, strength=0.05, dust=2.0, air=1.0, disc=True):
    w = sc.world or None
    if w is None:
        return None
    w.use_nodes = True
    nt = w.node_tree
    sky = next((n for n in nt.nodes if n.type == "TEX_SKY"), None)
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None)
    if sky is None:
        sky = nt.nodes.new("ShaderNodeTexSky")
        types = [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items]
        sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in types else ("NISHITA" if "NISHITA" in types else types[-1])
    # an existing sky keeps its type: the file's multiple-scattering sky is the owner's choice and the only 5.x type
    # with a sun direction; Hosek-Wilkie and Preetham ignore rotation and elevation, and every setting renders alike
    if bg is None:
        bg = nt.nodes.new("ShaderNodeBackground")
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputWorld")
    for l in list(nt.links):
        if l.to_node in (bg, out):
            nt.links.remove(l)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    for sock, val in (("Sun Elevation", elevation), ("Sun Rotation", rotation), ("Sun Intensity", sun_intensity),
                      ("Sun Size", sun_size), ("Altitude", 0.0), ("Air", air), ("Aerosol", dust), ("Dust", dust), ("Ozone", 1.0),
                      ("Intensity", 1.0)):
        if sock in sky.inputs:
            sky.inputs[sock].default_value = val
    # the 5.x sky node (multiple scattering) carries these as node properties in degrees/radians, not sockets
    for prop, val in (("sun_elevation", math.radians(elevation)), ("sun_rotation", math.radians(rotation)), ("sun_intensity", sun_intensity),
                      ("sun_size", math.radians(sun_size)), ("altitude", 0.0), ("air_density", air), ("aerosol_density", dust), ("ozone_density", 1.0)):
        if hasattr(sky, prop):
            setattr(sky, prop, val)
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = bool(disc)
    bg.inputs["Strength"].default_value = strength
    return sky


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="the working copy to start from")
    ap.add_argument("--blend", required=True, help="the file to write the converged scene to")
    ap.add_argument("--photo", required=True)
    ap.add_argument("--masks", required=True, help="SAM assets dir with <name>.png masks")
    ap.add_argument("--out", required=True)
    ap.add_argument("--camera", default="Camera.001")
    ap.add_argument("--iters", type=int, default=24)
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--no-calibrate", dest="calibrate", action="store_false")
    ap.add_argument("--sky", default="50,225,1.0,0.05", help="elevation,rotation,sun_intensity,strength when not calibrated")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    import bpy
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.base))
    sc = bpy.context.scene
    sc.camera = bpy.data.objects[a.camera]
    photo = Image.open(a.photo).convert("RGB")
    W, H = photo.size
    mat_render.gpu_setup(bpy, sc, samples=a.samples)
    sc.cycles.device = "CPU"; sc.render.threads_mode = "FIXED"; sc.render.threads = 8   # the GPU is Chintak's (compute law): 8 of 16 threads
    sc.render.use_compositing = False                             # the file's compositor writes the lane's id pass (alpha),
    sc.render.use_sequencer = False                                # not the beauty: judge renders bypass it
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.render.filepath = os.path.join(a.out, "frame.png")

    meshes = [o for o in sc.objects if o.type == "MESH" and o.data is not None]
    hidden = []
    for o in meshes:                                             # collision shells never render in the judge
        if o.name.startswith("SHELL_") or any(c.name == "Collision" for c in o.users_collection):
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    meshes = [o for o in meshes if not o.hide_render]
    idx = {o.name: i + 1 for i, o in enumerate(meshes)}

    # ---- 1. the object-index mask render (once: emission colours, one sample, no lights) ------------------
    t0 = time.time()
    lights_hidden = []
    originals = []
    for o in meshes:
        m = bpy.data.materials.new("IDX_%d" % idx[o.name])
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        em = nt.nodes.new("ShaderNodeEmission"); outn = nt.nodes.new("ShaderNodeOutputMaterial")
        v = idx[o.name] / 255.0
        em.inputs["Color"].default_value = (v, v, v, 1.0); em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs[0], outn.inputs[0])
        originals.append((o, [s.material for s in o.material_slots]))
        for s in o.material_slots:
            s.material = m
    for o in sc.objects:                                         # practical lights off for the mask render
        if o.type == "LIGHT":
            lights_hidden.append((o, o.hide_render))
            o.hide_render = True
    wnodes = []
    if sc.world and sc.world.use_nodes:
        for n in sc.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                wnodes.append((n, n.inputs["Strength"].default_value)); n.inputs["Strength"].default_value = 0.0
    sc.cycles.samples = 1
    sc.render.filepath = os.path.join(a.out, "index.png")
    bpy.ops.render.render(write_still=True)
    for o, mats in originals:
        for s, m in zip(o.material_slots, mats):
            s.material = m
    for o, hr in lights_hidden:
        o.hide_render = hr
    for n, v in wnodes:
        n.inputs["Strength"].default_value = v
    sc.cycles.samples = a.samples
    sc.render.filepath = os.path.join(a.out, "frame.png")
    # judge renders in half-float EXR (scene linear, no display transform): a bright sky clips an 8-bit PNG before
    # the exposure is solved, and the bands would read the clipping. Loaded back through bpy (pixels are row-major
    # from the bottom-left, so the array is flipped).
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"

    def load_linear(path):
        im = bpy.data.images.load(path, check_existing=False)
        arr = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
        bpy.data.images.remove(im)
        return np.clip(arr, 0.0, None)
    idimg = np.asarray(Image.open(os.path.join(a.out, "index.png")).convert("RGB")).astype(float) / 255.0
    idx_arr = np.rint(srgb_to_linear(idimg[..., 0]) * 255.0).astype(int)
    rev = {v: k for k, v in idx.items()}
    obj_px = {name: int((idx_arr == i).sum()) for name, i in idx.items()}
    print("MASK RENDER", "%.1fs" % (time.time() - t0), "objects visible:", sum(1 for v in obj_px.values() if v > 0), "of", len(meshes))

    # ---- 2. regions: SAM mask in the photo, object pixels in the render --------------------------------
    regions = []
    for rname, prefix in REGION_OBJECT.items():
        mp = os.path.join(a.masks, rname.replace(" ", "_") + ".png")
        if not os.path.exists(mp):
            continue
        cands = [o for o in meshes if o.name.startswith(prefix)]
        if not cands:
            print("REGION", rname, "no object for prefix", prefix)
            continue
        ob = max(cands, key=lambda o: obj_px.get(o.name, 0))
        m = np.asarray(Image.open(mp).convert("L")) > 127
        if m.shape != (H, W):
            m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 127
        if m.sum() < 40 or obj_px.get(ob.name, 0) < 40:
            print("REGION", rname, "too few pixels: photo", int(m.sum()), "render", obj_px.get(ob.name, 0))
            continue
        regions.append({"name": rname, "obj": ob, "prefix": prefix, "pmask": m, "rmask_idx": idx[ob.name]})
        print("REGION", rname, "->", ob.name, "photo px", int(m.sum()), "render px", obj_px[ob.name], "material", ob.material_slots[0].material.name if ob.material_slots else "-")

    # ---- 3. sky lighting, calibrated once on the room's big surfaces ----------------------------------
    neutral = [r for r in regions if r["name"] in NEUTRAL_REGIONS]
    pb_all = {r["name"]: masked_bands(photo, r["pmask"]) for r in regions}
    asym_photo = (np.asarray(photo).astype(float).mean(2))
    lp = [r for r in regions if r["name"] == "left wall"]; rp = [r for r in regions if r["name"] == "right wall"]
    photo_lr = (asym_photo[lp[0]["pmask"]].mean() - asym_photo[rp[0]["pmask"]].mean()) / 255.0 if lp and rp else 0.0

    def render_frame(tag="frame"):
        t = time.time()
        path = os.path.join(a.out, tag + ".exr")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return load_linear(path), time.time() - t

    def to_img(lin, ev):
        """The display image the bands read: scene linear times 2^ev through the sRGB OETF, clipped at display."""
        return Image.fromarray(np.asarray(linear_to_srgb(lin * (2.0 ** ev)) * 255 + 0.5, dtype=np.uint8))

    def solve_exposure(lin):
        """The scene's exposure: the frame's median against the photo's, in EV, solved on the whole frame (both are
        the same room). The median, not the mean: the sky through the openings would skew a mean."""
        a_p = srgb_to_linear(np.asarray(photo).astype(float) / 255.0)
        lr, lph = float(np.median(mat_metrics.LUM(lin))), float(np.median(mat_metrics.LUM(a_p)))
        return float(np.clip(math.log2(max(lph, 1e-4) / max(lr, 1e-4)), -12, 12))

    pa_lin = srgb_to_linear(np.asarray(photo).astype(float) / 255.0)

    def white_balance(lin):
        """The camera's white balance, which the sky does not know: per channel, the photo's whites over the render's
        whites (the two white objects), applied in linear. Without it every white in shade renders blue, and the
        hue slider is asked to repaint the albedo to compensate for the light (section 4.2 of the physics doc)."""
        num = np.zeros(3); den = np.zeros(3); wsum = 0.0
        for r in regions:
            if r["name"] not in WHITE_REGIONS:
                continue
            w = float(pb_all[r["name"]]["px"])
            num += w * np.median(pa_lin[r["pmask"]], axis=0)
            den += w * np.median(lin[idx_arr == r["rmask_idx"]], axis=0)
            wsum += w
        if wsum == 0:
            return lin, (1.0, 1.0, 1.0)
        gain = np.clip(num / np.maximum(den, 1e-6), 0.2, 5.0)
        return lin * gain[None, None, :], tuple(float(g) for g in gain)

    def region_bands(img):
        out = {}
        for r in regions:
            out[r["name"]] = masked_bands(img, idx_arr == r["rmask_idx"])
        return out

    if a.calibrate and neutral:
        best = None
        for disc in (True, False):                                     # the photo's daylight is diffuse: a sun disc that paints
            for el in ((4.0, 30.0, 55.0) if disc else (30.0,)):        # stripes the photo has not got must lose
                for rot in (135.0, 225.0, 315.0):
                    set_sky(sc, elevation=el, rotation=rot, sun_intensity=1.0, strength=1.0, disc=disc)   # the physical sky
                    lin, _ = render_frame("sky_%d_%d_%d" % (disc, el, rot))
                    lin, wb = white_balance(lin)
                    ev = solve_exposure(lin)
                    img = to_img(lin, ev)
                    rb = region_bands(img)
                    a_r = np.asarray(img).astype(float).mean(2)
                    lr = (a_r[idx_arr == lp[0]["rmask_idx"]].mean() - a_r[idx_arr == rp[0]["rmask_idx"]].mean()) / 255.0 if lp and rp else 0.0
                    score = sum(abs(rb[n]["lum_p5"] - pb_all[n]["lum_p5"]) / 0.05 + abs(rb[n]["lum_p95"] - pb_all[n]["lum_p95"]) / 0.05
                                + abs(rb[n]["mean_sat"] - pb_all[n]["mean_sat"]) / 0.05 + abs(rb[n]["hi_frac"] - pb_all[n]["hi_frac"]) / 0.01
                                for n in NEUTRAL_REGIONS if n in rb) / max(len(neutral), 1)
                    score += abs(lr - photo_lr) / 0.05                          # which side of the room is brighter
                    print("SKY", "disc %d elev %d rot %d" % (disc, el, rot), "ev %.2f" % ev, "wb %.2f %.2f %.2f" % wb, "left-right %+.3f (photo %+.3f)" % (lr, photo_lr),
                          "walls sat %.2f (photo %.2f)" % (rb["left wall"]["mean_sat"], pb_all["left wall"]["mean_sat"]), "clipped %.3f" % rb["floor"]["hi_frac"], "score %.2f" % score)
                    if best is None or score < best[0]:
                        best = (score, el, rot, disc)
        _, el, rot, disc = best
        print("SKY CHOSEN disc %d elevation %d rotation %d score %.2f" % (disc, el, rot, best[0]))
        set_sky(sc, elevation=el, rotation=rot, sun_intensity=1.0, strength=1.0, disc=disc)
    else:
        el, rot, sun, st = (float(v) for v in a.sky.split(","))
        disc = True
        set_sky(sc, elevation=el, rotation=rot, sun_intensity=sun, strength=st, disc=disc)
    sun = 1.0

    # ---- 4. families and colours: one profile per class, one measured colour per object ------------------
    def family_of(o):
        for k, v in OBJECT_FAMILY.items():
            if o.name.startswith(k):
                return v
        return mat_groups.family_of_material(o.material_slots[0].material.name if o.material_slots and o.material_slots[0].material else "")

    pa = np.asarray(photo)
    colour_of = {}
    for o in meshes:
        r = next((r for r in regions if r["obj"] == o), None)
        if r is not None:                                          # its own pixels in the photo, nothing else in the box
            h, s, v = mat_metrics.hsv_median(Image.fromarray(pa[r["pmask"]][None, :]))
        else:
            name = o.material_slots[0].material.name if o.material_slots and o.material_slots[0].material else ""
            h, s, v = _hex_hsv(name)
        colour_of[o.name] = (h, s, v)
    fam_objs = {}
    for o in meshes:
        fam_objs.setdefault(family_of(o), []).append(o)
    params = {f: mat_groups.start(f) for f in fam_objs}
    rngs = {f: mat_groups.ranges(f) for f in fam_objs}
    print("FAMILIES", {f: len(v) for f, v in fam_objs.items()})

    def apply_all():
        for f, objs in fam_objs.items():
            for o in objs:
                p = dict(params[f]); h, s, v = colour_of[o.name]
                p["hue"], p["sat"], p["value"] = h, float(np.clip(s, 0, 1)), float(np.clip(v, rngs[f]["value"][0], rngs[f]["value"][1]))
                mat_groups.apply_to_object(bpy, o, f, p, mat_name="MR_%s_%s" % (f, o.name))
    apply_all()

    # ---- 5. the loop: one render, every family one move ------------------------------------------------
    log = open(os.path.join(a.out, "scene_tune.jsonl"), "a")
    best = None
    gain = {f: 0.5 for f in fam_objs}
    stall = {f: 0 for f in fam_objs}
    history = []
    for it in range(a.iters + 1):
        lin, sec = render_frame()
        lin, wb = white_balance(lin)
        ev = solve_exposure(lin)
        img = to_img(lin, ev)
        img.save(os.path.join(a.out, "it_%02d.png" % it))
        clipped = {r["name"]: float((np.asarray(img).max(2)[idx_arr == r["rmask_idx"]] >= 250).mean()) for r in regions}
        rb = region_bands(img)
        fam_err = {}
        sunlit = []
        for f in fam_objs:
            rs = [r for r in regions if family_of(r["obj"]) == f and clipped[r["name"]] <= 0.5]   # a region the render's sun
            if not rs:                                                              # fills while the photo has it in shade is
                continue                                                            # the light's difference, not the material's
            sunlit += [r["name"] for r in regions if family_of(r["obj"]) == f and clipped[r["name"]] > 0.5]
            errs = []
            for r in rs:                                                  # hue of a near-neutral is noise: weigh it by the saturation
                e = mat_metrics.errors(pb_all[r["name"]], rb[r["name"]])
                if "mean_hue" in e:                                          # hue of a near-neutral is noise: weigh it by the
                    w_h = float(np.clip((pb_all[r["name"]]["mean_sat"] - 0.15) / 0.15, 0.0, 1.0))   # saturation, zero below 0.15
                    e["mean_hue"] *= w_h
                errs.append(e)
            wts = np.array([pb_all[r["name"]]["px"] for r in rs], float); wts /= wts.sum()
            fam_err[f] = {k: float(sum(w * e.get(k, 0.0) for w, e in zip(wts, errs))) for k in CONTEXT_BANDS if all(k in e for e in errs)}
        tot = sum(mat_metrics.total(e, CONTEXT_BANDS) for e in fam_err.values())
        rec = {"iter": it, "seconds": round(sec, 2), "ev": round(ev, 2), "wb": [round(v, 3) for v in wb], "total": round(tot, 3), "sunlit_excluded": sunlit,
               "families": {f: {"total": round(mat_metrics.total(e, CONTEXT_BANDS), 3), "worst": list(mat_metrics.worst(e)), "errors": {k: round(v, 2) for k, v in e.items()},
                                "params": {k: round(v, 3) for k, v in params[f].items()}} for f, e in fam_err.items()},
               "regions": {r["name"]: {"photo": {k: round(v, 3) for k, v in pb_all[r["name"]].items()}, "render": {k: round(v, 3) for k, v in rb[r["name"]].items()},
                                      "errors": {k: round(v, 2) for k, v in mat_metrics.errors(pb_all[r["name"]], rb[r["name"]]).items()}} for r in regions}}
        log.write(json.dumps(rec) + "\n"); log.flush()
        print("ITER", it, "total %.3f" % tot, "ev %.2f" % ev, "sec %.1f" % sec,
              {f: "%s %.2f" % (e["worst"][0], e["worst"][1]) for f, e in rec["families"].items()})
        if best is None or tot < best[0]:
            best = (tot, {f: dict(p) for f, p in params.items()}, dict(colour_of), rec)
            for f in fam_objs:
                stall[f] = 0
        else:
            for f in fam_objs:
                stall[f] += 1
                gain[f] = max(0.05, gain[f] * 0.6)
        history.append(os.path.join(a.out, "it_%02d.png" % it))
        if it == a.iters or tot == 0.0:
            break
        moved = False
        for f, e in fam_err.items():
            if mat_metrics.total(e) == 0.0:
                continue
            slider, new, band = mat_metrics.step(e, params[f], rngs[f], gain=gain[f])
            if slider is None:
                continue
            rs = [r for r in regions if family_of(r["obj"]) == f and clipped[r["name"]] <= 0.5]
            if slider in ("hue", "sat", "value") and rs:                # colour is per object: move the worst region's own colour
                worst_r = max(rs, key=lambda r: abs(mat_metrics.errors(pb_all[r["name"]], rb[r["name"]]).get(band, 0.0)))
                h, s, v = colour_of[worst_r["obj"].name]
                lo, hi = rngs[f][slider]
                mag = float(np.clip(gain[f] * abs(e[band]), 0.05, 0.3)) * (hi - lo)
                if slider == "hue":
                    mag = min(mag, 0.08 * (hi - lo))                       # a hue walks a tenth of the circle at most
                sign = dict(mat_metrics.BANDS[band][1]).get(slider, +1)
                cur = {"hue": h, "sat": s, "value": v}[slider]
                nv = float(np.clip(cur - np.sign(e[band]) * sign * mag, lo, hi))
                colour_of[worst_r["obj"].name] = {"hue": (nv, s, v), "sat": (h, nv, v), "value": (h, s, nv)}[slider]
                print("  MOVE", f, worst_r["name"], slider, "%.3f -> %.3f" % (cur, nv), "for", band)
                if abs(nv - cur) < 1e-6:
                    continue                                                            # pinned: nothing moved, nothing to re-render
            else:
                print("  MOVE", f, slider, "%.3f -> %.3f" % (params[f][slider], new), "for", band)
                params[f][slider] = new
            moved = True
        if not moved:
            break
        apply_all()

    # ---- 6. keep the best, save, report ------------------------------------------------------------
    tot, best_params, best_colour, rec = best
    for f in fam_objs:
        params[f] = dict(best_params[f])
    colour_of = dict(best_colour)
    apply_all()
    lin, sec = render_frame("final")
    lin, wb = white_balance(lin)
    ev = solve_exposure(lin)
    to_img(lin, ev).save(os.path.join(a.out, "final_exposed.png"))
    # the white balance lives in the file too: the sky's Background colour carries it (it multiplies the sky), so the
    # owner's render shows the same neutrals the judge measured; the exposure is the view setting
    bg = next((n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        g = np.array(wb) / max(max(wb), 1e-6)
        col = bg.inputs["Color"]
        src = None
        for l in list(col.links):                                          # the sky's link would override a default value: carry the
            src = l.from_socket                                             # balance as a multiply node in the link itself
            sc.world.node_tree.links.remove(l)
        if src is None:
            col.default_value = (float(g[0]), float(g[1]), float(g[2]), 1.0)
        else:
            mul = sc.world.node_tree.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1.0
            sc.world.node_tree.links.new(src, [i for i in mul.inputs if i.identifier == "A_Color"][0])
            [i for i in mul.inputs if i.identifier == "B_Color"][0].default_value = (float(g[0]), float(g[1]), float(g[2]), 1.0)
            sc.world.node_tree.links.new([o for o in mul.outputs if o.type == "RGBA"][0], col)
    profiles = {"families": {f: {k: round(v, 4) for k, v in p.items()} for f, p in params.items()},
                "colours": {o: [round(c[0], 4), round(c[1], 4), round(c[2], 4)] for o, c in colour_of.items()},
                "family_of": {o.name: family_of(o) for o in meshes}, "total": round(tot, 3), "ev": round(ev, 2), "wb": [round(v, 3) for v in wb],
                "sunlit_excluded": rec.get("sunlit_excluded", []),
                "regions": rec["regions"], "sky": {"elevation": el, "rotation": rot, "sun_intensity": sun, "strength": 1.0, "sun_disc": disc}}
    json.dump(profiles, open(os.path.join(a.out, "profiles.json"), "w"), indent=1)
    for o in hidden:
        o.hide_render = False
    sc.view_settings.exposure = ev
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    print("DONE", json.dumps({"total": round(tot, 3), "families": {f: rec["families"][f]["total"] for f in fam_err}, "blend": a.blend}))


def _box(m):
    ys, xs = np.nonzero(m)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def _hex_hsv(name):
    import colorsys, re
    mm = re.search(r"#([0-9a-fA-F]{6})", name or "")
    if not mm:
        return 0.6, 0.1, 0.6
    r, g, b = (int(mm.group(1)[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return colorsys.rgb_to_hsv(r, g, b)


if __name__ == "__main__":
    main()
