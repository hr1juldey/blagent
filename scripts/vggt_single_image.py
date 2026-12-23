#!/usr/bin/env python
"""VGGT on ONE image: focal length, depth, world points, a plan view, and a scale from one known width.

GPU only (a 3060 takes one portrait frame in a few seconds). Run with the vggt tool venv, never a project venv:

  ~/.hermes/tools/vggt/.venv/bin/python scripts/vggt_single_image.py IMAGE OUTDIR [--box x0,y0,x1,y1 --width MM]
      [--crop x0,y0,x1,y1]   # optional region of the image to solve (default: the whole image)

Writes OUTDIR/vggt_single.json: focal_px, lens_mm (36 mm sensor across the width), principal point, depth at the
image centre and the four quarter points, scale_mm_per_unit when --box/--width is given, and with it: the
distance to the box centre and the widths of the box in mm. Also depth.png (colour map), plan.png (points seen
from above, camera frame: x right, z forward; one unit = whatever the model chose), points.npz (world points
and depth arrays), depth_raw.npy.
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch
from PIL import Image

WEIGHTS = os.path.expanduser("~/.cache/vggt")


def load_model():
    from vggt.models.vggt import VGGT
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = VGGT.from_pretrained(WEIGHTS).to(device).eval()
    return model, device, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("outdir")
    ap.add_argument("--box", default="", help="x0,y0,x1,y1 in ORIGINAL image pixels of an object of known width")
    ap.add_argument("--width", type=float, default=0.0, help="that object's real width in mm")
    ap.add_argument("--crop", default="", help="x0,y0,x1,y1 region of the original image to solve")
    ap.add_argument("--max-side", type=int, default=896, help="longest side after resize (a multiple of 14 is kept); 896 needs ~7 GiB free, 630 about 5.5")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    im = Image.open(a.image).convert("RGB")
    W0, H0 = im.size
    ox = oy = 0
    if a.crop:
        ox, oy, x1, y1 = [int(v) for v in a.crop.split(",")]
        im = im.crop((ox, oy, x1, y1))
    # multiples of 14, aspect kept (the bundled 518 square crop cuts floor and ceiling: never use it)
    f = min(1.0, a.max_side / max(im.size))
    W = int(round(im.size[0] * f / 14) * 14)
    H = int(round(im.size[1] * f / 14) * 14)
    im = im.resize((W, H), Image.LANCZOS)
    kx, ky = W / (x1 - ox if a.crop else W0), H / (y1 - oy if a.crop else H0)

    t0 = time.time()
    model, device, _ = load_model()
    mean = torch.tensor([0.485, 0.456, 0.406], device=device).view(1, 3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225], device=device).view(1, 3, 1, 1)
    x = torch.from_numpy(np.asarray(im)).to(device).permute(2, 0, 1)[None].float() / 255.0
    x = (x - mean) / std
    t1 = time.time()
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16, cache_enabled=False):  # no fp16 weight cache: ~2.3 GiB less
        pred = model(x)
        from vggt.utils.pose_enc import pose_encoding_to_extri_intri
        extri, intri = pose_encoding_to_extri_intri(pred["pose_enc"][None], x.shape[-2:])
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    t2 = time.time()
    depth = pred["depth"][0].float().cpu().numpy().reshape(H, W)          # this vggt build gives (S,1,H,W)
    pts = pred["world_points"][0].float().cpu().numpy().reshape(H, W, 3)
    conf = pred["depth_conf"][0].float().cpu().numpy().reshape(H, W) if "depth_conf" in pred else None
    K = intri[0, 0].float().cpu().numpy()
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]

    out = {"image": os.path.abspath(a.image), "solved_size": [W, H], "focal_px": [float(fx), float(fy)],
           "principal_px": [float(cx), float(cy)], "lens_mm_36mm_sensor": float(fx * 36.0 / W),
           "hfov_deg": float(2 * np.degrees(np.arctan(W / 2.0 / fx))), "vfov_deg": float(2 * np.degrees(np.arctan(H / 2.0 / fy))),
           "load_s": round(t1 - t0, 1), "infer_s": round(t2 - t1, 1),
           "peak_vram_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None,
           "depth_centre": float(depth[H // 2, W // 2]),
           "depth_quarters": {"tl": float(depth[H // 4, W // 4]), "tr": float(depth[H // 4, 3 * W // 4]),
                              "bl": float(depth[3 * H // 4, W // 4]), "br": float(depth[3 * H // 4, 3 * W // 4])},
           "depth_conf_mean": float(conf.mean()) if conf is not None else None}

    if a.box and a.width:
        bx0, by0, bx1, by1 = [int(v) for v in a.box.split(",")]
        X0, Y0, X1, Y1 = int((bx0 - ox) * kx), int((by0 - oy) * ky), int((bx1 - ox) * kx), int((by1 - oy) * ky)
        ymid = (Y0 + Y1) // 2
        left = pts[ymid, X0:X0 + 6].mean(0)
        right = pts[ymid, X1 - 6:X1].mean(0)
        w_units = float(np.linalg.norm(right - left))
        s = a.width / w_units  # mm per model unit
        c = pts[(Y0 + Y1) // 2, (X0 + X1) // 2]
        out.update({"box": [bx0, by0, bx1, by1], "box_width_units": w_units, "scale_mm_per_unit": s,
                    "box_centre_units": c.tolist(), "box_centre_distance_mm": float(np.linalg.norm(c) * s),
                    "box_centre_distance_forward_mm": float(c[2] * s)})
        out["depth_centre_mm"] = out["depth_centre"] * s
        out["depth_quarters_mm"] = {k: v * s for k, v in out["depth_quarters"].items()}
        out["camera_height_mm"] = float(-np.percentile(pts[:, :, 1][pts[:, :, 2] > 0], 90) * s)  # floor sits at +y (down) in the camera frame
    json.dump(out, open(os.path.join(a.outdir, "vggt_single.json"), "w"), indent=1)

    np.save(os.path.join(a.outdir, "depth_raw.npy"), depth)
    np.savez_compressed(os.path.join(a.outdir, "points.npz"), points=pts.astype(np.float32), depth=depth.astype(np.float32), K=K)

    # depth picture
    d = depth.copy()
    lo, hi = np.percentile(d[d > 0], 2), np.percentile(d, 98)
    g = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    cm = plt_free_colormap(g)
    Image.fromarray(cm).save(os.path.join(a.outdir, "depth.png"))

    # plan view: x right, z forward (camera frame), y colour = height; y down means small y = high
    P = pts.reshape(-1, 3)
    ok = (P[:, 2] > 0) & np.isfinite(P).all(1)
    P = P[ok]
    xz = P[:, [0, 2]]
    lo_, hi_ = np.percentile(xz, 1, axis=0), np.percentile(xz, 99, axis=0)
    n = 600
    H_, _, _ = np.histogram2d(xz[:, 0], xz[:, 1], bins=n, range=[[lo_[0], hi_[0]], [lo_[1], hi_[1]]])
    ys = np.histogram2d(xz[:, 0], xz[:, 1], bins=n, range=[[lo_[0], hi_[0]], [lo_[1], hi_[1]]], weights=P[:, 1])[0]
    mean_y = np.where(H_ > 0, ys / np.maximum(H_, 1), np.nan)
    scale = out.get("scale_mm_per_unit")
    title = "PLAN from VGGT, camera at bottom centre, forward up. %s" % (
        "scaled: drum = %d mm, %.2f x %.2f m" % (a.width, (hi_[0] - lo_[0]) * scale / 1000, (hi_[1] - lo_[1]) * scale / 1000) if scale else "unscaled units")
    plan = render_plan(mean_y, title)
    plan.save(os.path.join(a.outdir, "plan.png"))
    print(json.dumps(out, indent=1))


def plt_free_colormap(g):
    # a simple turbo-like map without matplotlib
    r = np.clip(1.5 - abs(4 * g - 3), 0, 1)
    gr = np.clip(1.5 - abs(4 * g - 2), 0, 1)
    b = np.clip(1.5 - abs(4 * g - 1), 0, 1)
    return (np.stack([r, gr, b], -1) * 255).astype(np.uint8)


def render_plan(mean_y, title):
    from PIL import ImageDraw
    m = np.nan_to_num(mean_y, nan=np.nanmax(mean_y))
    lo, hi = np.nanpercentile(mean_y, 2), np.nanpercentile(mean_y, 98)
    g = np.clip((m - lo) / max(hi - lo, 1e-6), 0, 1)
    img = Image.fromarray(plt_free_colormap(1 - g)).transpose(Image.FLIP_TOP_BOTTOM)  # forward (z) up
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, img.size[0], 18], fill=(0, 0, 0))
    dr.text((4, 3), title, fill=(255, 255, 255))
    return img


if __name__ == "__main__":
    main()
