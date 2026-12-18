"""rooms_vggt.py — measure each ROOM of a walkthrough with VGGT on GPU.

A phone walk is a sequence of rooms, not one global SfM problem: a
feed-forward model is locally exact but globally scale-free, so we
run it per room segment, scale each segment by its own floor and the
camera-height prior (or the ceiling when the camera looks up), turn
the cloud gravity-up, and read the room box: walls from the vertical
structure (PCA axis of the wall band, extents on both axes), height
from the ceiling plane. The layout (which room connects to which)
comes from the walkthrough, not from the solver.

Run with the vggt tool venv:
  ~/.hermes/tools/vggt/.venv/bin/python scripts/rooms_vggt.py VIDEO \
      --frames-dir DIR --segments seg.json --out report.json
segments: [{"name": "living", "frames": [7, 28]}, ...]  (seconds, inclusive)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sfm_vggt import (cam_centers, extract, floor_plane, load_images,  # noqa: E402
                      rotation_to_z, run_chunk)

PATCH = 14


def measure_room(model, paths, device, cam_h: float, ceil_h: float, H: int, W: int):
    import torch
    imgs = load_images(paths, H, W)
    r = run_chunk(model, imgs, device)
    c = cam_centers(r["extri"])
    P = r["pts"].reshape(-1, 3)
    cf = r["pts_conf"].reshape(-1)
    m = cf > np.quantile(cf, 0.4)
    P, c = P[m], c
    n, d, inl = floor_plane(P, c)
    out = {"frames": len(paths), "floor_inliers": inl}
    if n is None or inl < 0.15:
        # camera looking up: find the CEILING instead (plane above 80 % of
        # the cameras, normal near up) and scale by (ceil - cam) height
        n, d, inl = ceiling_plane(P, c)
        if n is None:
            out["error"] = "no floor or ceiling plane"
            return out
        dist = float(np.median(d - (c @ n)))       # cameras below the ceiling
        scale = (ceil_h - cam_h) / dist
        out["scaled_by"] = f"ceiling (inl {inl:.2f})"
    else:
        dist = float(np.median((c @ n) - d))       # cameras above the floor
        scale = cam_h / dist
        out["scaled_by"] = "floor"
    P, c = P * scale, c * scale
    Gz = rotation_to_z(n)
    P, c = P @ Gz.T, c @ Gz.T
    z0 = float(np.median(P[(np.abs(P[:, 2]) < np.percentile(np.abs(P[:, 2]), 0.05) + 1e-9), 2])) if len(P) else 0.0
    # floor offset: the plane's own d (n -> z), so floor = 0
    z0 = d * scale
    P[:, 2] -= z0
    c[:, 2] -= z0
    # only points within reach of the walk (doors leak the next room)
    reach = np.min(np.linalg.norm(P[:, None, :2] - c[None, :, :2], axis=2), axis=1)
    P = P[reach < 6.0]
    band = P[(P[:, 2] > 0.4) & (P[:, 2] < 2.2)]
    out["scale"] = scale
    out["cam_height_m"] = [float(np.percentile(c[:, 2], 10)), float(np.percentile(c[:, 2], 90))]
    ceil = P[P[:, 2] > 2.2]
    out["ceiling_m"] = float(np.percentile(ceil[:, 2], 50)) if len(ceil) > 50 else None
    if len(band) < 50:
        out["error"] = "too few wall points"
        return out
    # walls: principal axis of the wall band (rooms are rectangular)
    xy = band[:, :2] - band[:, :2].mean(0)
    cov = xy.T @ xy / len(xy)
    w, v = np.linalg.eigh(cov)
    ax = v[:, 1]                               # long axis
    ay = np.array([-ax[1], ax[0]])
    ua, ub = xy @ ax, xy @ ay
    # walls are the two outermost strong planes along each axis: a
    # 0.1 m histogram, peaks >= 10 % of the max, first and last peak
    def span(u):
        h, e = np.histogram(u, bins=np.arange(u.min(), u.max() + 0.1, 0.1))
        if len(h) == 0:
            return 0.0
        pk = np.where(h >= h.max() * 0.10)[0]
        return float(e[pk[-1] + 1] - e[pk[0]])
    out["trust"] = ("high" if abs(out["cam_height_m"][0] - 1.4) < 0.25
                    and abs(out["cam_height_m"][1] - 1.4) < 0.25
                    and out["scaled_by"] == "floor" else "low")
    out["long_m"] = span(ua)
    out["short_m"] = span(ub)
    out["axis_deg"] = float(np.degrees(np.arctan2(ax[1], ax[0])) % 180)
    # camera path inside the room box
    pa, pb = (c[:, :2] - band[:, :2].mean(0)) @ ax, (c[:, :2] - band[:, :2].mean(0)) @ ay
    out["path_m"] = float(np.linalg.norm(np.diff(c[:, :2], axis=0), axis=1).sum())
    out["cam_box_m"] = [float(pa.max() - pa.min()), float(pb.max() - pb.min())]
    out["cloud_points"] = int(len(P))
    # keep the scaled, gravity-up cloud + cameras for the plan drawing
    out["_P"] = P[::3].round(3).tolist()
    out["_c"] = c.round(3).tolist()
    out["_ax"] = ax.round(5).tolist()
    del imgs
    torch.cuda.empty_cache()
    return out


def ceiling_plane(points, cam_c, iters=400):
    rng = np.random.default_rng(2)
    ext = float(np.linalg.norm(points - points.mean(0), axis=1).max())
    best_n, best_d, best_in = None, 0.0, -1
    for _ in range(iters):
        q = points[rng.choice(len(points), 3, replace=False)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        up = np.array([0, -1.0, 0])
        if n @ up < 0:
            n = -n
        if n @ up < 0.8:
            continue
        d = (points - q[0]) @ n
        inl = int((np.abs(d) < 0.03 * ext).sum())
        if inl > best_in and ((cam_c - q[0]) @ n < 0).mean() > 0.8:
            best_in, best_n, best_d = inl, n, float(q[0] @ n)
    if best_n is None:
        return None, 0.0, 0.0
    return best_n, best_d, best_in / len(points)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--segments", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--height", type=int, default=588)
    ap.add_argument("--max-frames", type=int, default=24)
    ap.add_argument("--cam-height", type=float, default=1.4)
    ap.add_argument("--ceiling", type=float, default=2.8)
    ap.add_argument("--weights", default=os.path.expanduser("~/.cache/vggt"))
    a = ap.parse_args()
    import torch
    from vggt.models.vggt import VGGT
    from PIL import Image
    device = "cuda"
    allf = sorted(os.path.join(a.frames_dir, f) for f in os.listdir(a.frames_dir))
    w0, h0 = Image.open(allf[0]).size
    H = a.height - a.height % PATCH
    W = max(PATCH, int(round(H * w0 / h0 / PATCH)) * PATCH)
    model = VGGT.from_pretrained(a.weights).to(device).eval()
    segs = json.load(open(a.segments))
    report = {}
    for s in segs:
        idx = [int(round(t * a.fps)) for t in np.arange(s["frames"][0], s["frames"][1] + 1e-6, 1.0 / a.fps)]
        idx = [min(i, len(allf) - 1) for i in idx]
        paths = [allf[i] for i in idx]
        # a room is measured on its most informative frames; keep <= max
        if len(paths) > a.max_frames:
            sel = np.linspace(0, len(paths) - 1, a.max_frames).astype(int)
            paths = [paths[i] for i in sel]
        r = measure_room(model, paths, device, a.cam_height, a.ceiling, H, W)
        report[s["name"]] = r
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v)
                          for k, v in r.items() if not k.startswith("_")}), flush=True)
    json.dump(report, open(a.out, "w"))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
