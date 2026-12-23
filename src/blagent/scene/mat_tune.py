"""The convergence loop, run INSIDE Blender's python (the bpy module): `python mat_tune.py --blend ... --object ...`.
Coordinate descent on the six bands (one slider each), with a shader-wall hill-climb round when the descent stalls.
Writes out/tune.jsonl (one line an iteration), out/sheet.png (photo crops beside every iteration's render crop,
for the one eye-look that is allowed after the numbers pass) and out/best.json. Never saves the .blend."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", required=True)
    ap.add_argument("--object", required=True, help="the mesh object")
    ap.add_argument("--family", default="plastic_drum")
    ap.add_argument("--photo", required=True)
    ap.add_argument("--box", required=True, help="x0,y0,x1,y1 of the object in the photo")
    ap.add_argument("--bands", default="0.02,0.32;0.72,0.99", help="vertical fractions of the box to judge, separated by ;")
    ap.add_argument("--iters", type=int, default=12)
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--no-calibrate", dest="calibrate", action="store_false", help="skip the neutral-drum rig calibration")
    ap.add_argument("--view", default="Standard", help="view transform of the judge render (AgX to judge the display look)")
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--yaw", type=float, default=-10.0)
    ap.add_argument("--pitch", type=float, default=12.0)
    ap.add_argument("--wall-every", type=int, default=4, help="after this many iterations without progress, one shader-wall round")
    ap.add_argument("--wall", type=int, default=49)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    import bpy
    from blagent.scene import mat_groups, mat_metrics, mat_render

    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    obj = bpy.data.objects.get(a.object)
    assert obj is not None and obj.type == "MESH", "no mesh named %s" % a.object
    x0, y0, x1, y1 = [int(v) for v in a.box.split(",")]
    pw, ph = x1 - x0, y1 - y0
    photo = Image.open(a.photo).convert("RGB")
    fr = [tuple(float(v) for v in b.split(",")) for b in a.bands.split(";")]
    pcrops = [photo.crop((x0, y0 + int(f0 * ph), x1, y0 + int(f1 * ph))) for f0, f1 in fr]
    pim = Image.new("RGB", (pw, sum(c.height for c in pcrops)))
    yy = 0
    for c in pcrops:
        pim.paste(c, (0, yy)); yy += c.height
    pb = mat_metrics.bands(pim)
    aspect = pw / ph
    params = mat_groups.start(a.family)
    rngs = mat_groups.ranges(a.family)
    h, s0, v0 = mat_metrics.hsv_median(pim)
    params["hue"], params["sat"], params["value"] = h, float(np.clip(s0, 0, 1)), float(np.clip(v0, 0.3, 1.5))
    print("COLOUR", "hue %.3f sat %.2f value %.2f (measured from the photo crop)" % (h, params["sat"], params["value"]))
    # the light's colour is identifiable only from a known white: the crop's bright unsaturated pixels (the label,
    # white paint, or the dielectric's own specular). The key carries it, so the albedo's hue is the drum's hue.
    key_rgb = mat_metrics.neutral_rgb(pim)
    print("KEY COLOUR", "measured from the crop's white: %.3f %.3f %.3f" % key_rgb if key_rgb else "KEY COLOUR assumed neutral (no white in the crop)")
    mat_groups.apply_to_object(bpy, obj, a.family, params, mat_name="MR_TUNE_" + obj.name)
    log = open(os.path.join(a.out, "tune.jsonl"), "a")
    shots = []

    def shoot(tag):
        path = os.path.join(a.out, "r_%s.png" % tag)
        _, (w, h), _, dev = mat_render.frame_object(bpy, obj, path, aspect=aspect, height_px=a.height, yaw=a.yaw, pitch=a.pitch, samples=a.samples)
        im = Image.open(path).convert("RGB")
        crops = [im.crop((0, int(f0 * h), w, int(f1 * h))) for f0, f1 in fr]
        rim = Image.new("RGB", (pw, pim.height))
        yy = 0
        for c in crops:
            hh = max(1, int(round(c.height * pw / w)))
            rim.paste(c.resize((pw, hh)), (0, yy)); yy += hh
        print("CROPS", tag, w, h, [c.size for c in crops], "rim", rim.size)
        shots.append((tag, rim))
        return rim, dev

    # 0. the rig is calibrated once on a NEUTRAL drum (grey 0.5, roughness 0.5): the key light's size and the
    #    key-to-ambient ratio are chosen so the lit side and the shadow side (p95, p5) match the photo's. Light and
    #    material are separated before any material slider moves; a hard key would otherwise be charged to gloss.
    dev = "CPU"
    if a.calibrate:
        neutral = {"hue": 0.0, "sat": 0.0, "value": 0.5, "weight_m": 0.0, "weight_cm": 0.0, "weight_mm": 0.0,
                   "roughness_base": 0.5, "gloss_loss": 0.0, "grime": 0.0, "fade": 0.0, "dust": 0.0, "bump_mm": 0.0, "seed": 0.0}
        mat_groups.apply_to_object(bpy, obj, a.family, neutral, mat_name="MR_TUNE_" + obj.name)
        judge = mat_render.judge_scene(bpy, obj)
        light = judge[1]
        if key_rgb:
            mat_render.set_rig(judge[0], light, color=key_rgb)      # the photo's white on the key, before anything is judged
        best_rig = None
        for size in (0.5, 1.5, 4.0):
            for amb in (0.05, 0.15, 0.4):
                mat_render.set_rig(judge[0], light, size=size, ambient=amb)
                bpy.context.scene.view_settings.exposure = 0.0
                for _ in range(5):                                   # exposure on p50 first, then the sides are comparable
                    rim, dev = shoot("rig")
                    rb = mat_metrics.bands(rim)
                    ratio = max(pb["lum_p50"], 1e-3) / max(rb["lum_p50"], 1e-3)
                    if abs(math.log2(ratio)) < 0.06:
                        break
                    bpy.context.scene.view_settings.exposure = float(np.clip(bpy.context.scene.view_settings.exposure + math.log2(ratio), -6, 6))
                score = abs(rb["lum_p95"] - pb["lum_p95"]) / 0.05 + abs(rb["lum_p5"] - pb["lum_p5"]) / 0.05
                print("RIG", "size %.1f amb %.2f" % (size, amb), "p5 %.2f p50 %.2f p95 %.2f" % (rb["lum_p5"], rb["lum_p50"], rb["lum_p95"]), "score %.2f" % score)
                if best_rig is None or score < best_rig[0]:
                    best_rig = (score, size, amb)
        mat_render.set_rig(judge[0], light, size=best_rig[1], ambient=best_rig[2])
        print("RIG CHOSEN size %.1f ambient %.2f score %.2f  (photo p5 %.2f p50 %.2f p95 %.2f)" % (best_rig[1], best_rig[2], best_rig[0], pb["lum_p5"], pb["lum_p50"], pb["lum_p95"]))
        mat_groups.apply_to_object(bpy, obj, a.family, params, mat_name="MR_TUNE_" + obj.name)
        del shots[:]
        bpy.context.scene.view_settings.exposure = 0.0

    # 1. exposure fixed from the whole crop, in 0.1 EV steps, before any slider moves
    for _ in range(4):
        rim, dev = shoot("exposure")
        rb = mat_metrics.bands(rim)
        ratio = max(pb["lum_p50"], 1e-3) / max(rb["lum_p50"], 1e-3)
        if abs(math.log2(ratio)) < 0.08:
            break
        bpy.context.scene.view_settings.exposure = float(np.clip(bpy.context.scene.view_settings.exposure + math.log2(ratio), -6, 6))
    exposure = bpy.context.scene.view_settings.exposure

    # 2. coordinate descent on the bands; the exposure is re-fixed first every iteration (it belongs to the scene)
    best = None
    stall = 0
    gain = 0.5
    for it in range(a.iters + 1):
        t0 = time.time()
        rim, dev = shoot("it%02d" % it)
        for _ in range(2):
            rb0 = mat_metrics.bands(rim)
            ratio = max(pb["lum_p50"], 1e-3) / max(rb0["lum_p50"], 1e-3)
            if abs(math.log2(ratio)) < 0.06:
                break
            bpy.context.scene.view_settings.exposure = float(np.clip(bpy.context.scene.view_settings.exposure + math.log2(ratio), -6, 6))
            exposure = bpy.context.scene.view_settings.exposure
            rim, dev = shoot("it%02d" % it)
        rb = mat_metrics.bands(rim)
        err = mat_metrics.errors(pb, rb)
        tot = mat_metrics.total(err)
        rec = {"iter": it, "device": dev, "seconds": round(time.time() - t0, 2), "exposure": round(exposure, 2), "params": params,
               "photo": {k: round(v, 4) for k, v in pb.items()}, "render": {k: round(v, 4) for k, v in rb.items()},
               "errors": {k: round(v, 3) for k, v in err.items()}, "total": round(tot, 3), "passed": mat_metrics.passed(err)}
        if best is None or tot < best[0] - 1e-6:
            best = (tot, dict(params), dict(err))
            stall = 0
            gain = min(gain * 1.25, 0.6)
        else:
            stall += 1
            params, gain, err = dict(best[1]), gain * 0.5, dict(best[2])   # trust region: back to the best, half the step
            mat_groups.apply_to_object(bpy, obj, a.family, params, mat_name="MR_TUNE_" + obj.name)
        log.write(json.dumps(rec) + "\n"); log.flush()
        print("ITER", it, "total", round(tot, 3), "passed", rec["passed"], "worst", mat_metrics.worst(err), "sec", rec["seconds"])
        if rec["passed"]:
            break
        if it == a.iters:
            break
        if stall >= a.wall_every:
            # 3. a hill-climb round on the shader wall: 49 candidates in one render, the best by total error
            cands = mat_metrics.candidates_hill(best[1], rngs, n=a.wall, seed=it)
            wall_path = os.path.join(a.out, "wall_%02d.png" % it)
            wp, cols, rows, tpx = mat_render.render_wall(bpy, a.family, cands, wall_path, samples=max(8, a.samples // 2))
            scored = []
            tbs = []
            cm_per_px = 45.0 / pw                                     # the photo's scale: 110 px for a 45 cm drum
            tw = max(16, int(round(20.0 / cm_per_px)))                # a 20 cm tile at the photo's pixels per cm
            for i, tile in enumerate(mat_render.tiles(wp, cols, rows, tpx)[:len(cands)]):
                tb = mat_metrics.bands(tile.resize((tw, tw), Image.LANCZOS))
                tbs.append(tb)
                scored.append((mat_metrics.total(mat_metrics.errors(pb, tb), mat_metrics.WALL_BANDS), i))
            scored.sort()
            coefs, blind = mat_metrics.sensitivity(cands, tbs, rngs)
            json.dump({"coefs": coefs, "blind": blind, "at_iter": it}, open(os.path.join(a.out, "sensitivity.json"), "w"), indent=1)
            print("SENS", it, "blind (no band sees them across their range):", blind)
            print("WALL", it, "best", round(scored[0][0], 3), "of", len(scored))
            params = dict(cands[scored[0][1]])
            mat_groups.apply_to_object(bpy, obj, a.family, params, mat_name="MR_TUNE_" + obj.name)
            stall = 0
            continue
        slider, new, band = mat_metrics.step(err, params, rngs, gain=max(gain, 0.05))
        if slider is None:
            break
        params[slider] = new
        mat_groups.apply_to_object(bpy, obj, a.family, params, mat_name="MR_TUNE_" + obj.name)
    json.dump({"best": best[1], "total": best[0], "exposure": exposure, "key_color": key_rgb,
               "errors": {k: round(v, 3) for k, v in best[2].items()}}, open(os.path.join(a.out, "best.json"), "w"), indent=1)
    be = best[2] if best else {}
    conflict = bool(be) and abs(be["lum_p95"]) > 1 and abs(be["spec_frac"]) > 1 and (be["lum_p95"] > 0) != (be["spec_frac"] < 0)
    print("ROUGH READ", "peak p95 %+.2f  area spec_frac %+.2f  ->  %s" % (be.get("lum_p95", 0), be.get("spec_frac", 0),
          "CONFLICT: the key's size is wrong, not the material" if conflict else "consistent"))
    # the sheet: photo first, then every shot
    sheet = Image.new("RGB", (pw * (1 + len(shots)), pim.height), (20, 20, 20))
    sheet.paste(pim, (0, 0))
    for i, (tag, im) in enumerate(shots):
        sheet.paste(im, (pw * (i + 1), 0))
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.LANCZOS)
    sheet.save(os.path.join(a.out, "sheet.png"))
    print("DONE", json.dumps({"best_total": round(best[0], 3), "exposure": round(exposure, 2), "shots": len(shots), "sheet": os.path.join(a.out, "sheet.png")}))


if __name__ == "__main__":
    main()
