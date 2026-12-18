"""sfm_vggt.py — GPU-only reconstruction of a walkthrough with VGGT.

No CPU bundle adjustment: every frame goes through the 3060 once and
VGGT returns camera poses, depth and a world point map directly.

Run with the vggt tool venv (vggt pins numpy<2):
  ~/.hermes/tools/vggt/.venv/bin/python scripts/sfm_vggt.py VIDEO --out DIR

Pipeline
  1. frames at --fps, portrait kept (height 756 = 54 patches, width
     multiples of 14) — no square crop, no distortion.
  2. chunks of --chunk frames with --overlap shared frames; fp16 autocast.
  3. chunks stitched by a similarity (Umeyama + RANSAC) fitted on the
     overlap frames' point maps (dense, well spread — camera centres
     alone are collinear while walking).
  4. gravity from a floor-plane RANSAC on the cloud; floor -> z = 0.
  5. metric scale from the camera-height prior (--cam-height 1.4 m).
Outputs: poses_world.json, cloud.ply, plan.png, report.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

import numpy as np

PATCH = 14


# ---------------------------------------------------------------- frames
def extract(video: str, frames_dir: str, fps: float) -> list[str]:
    os.makedirs(frames_dir, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video,
                    "-vf", f"fps={fps}", f"{frames_dir}/f%04d.png"],
                   check=True)
    return sorted(os.path.join(frames_dir, f) for f in os.listdir(frames_dir))


def load_images(paths: list[str], h: int, w: int) -> "np.ndarray":
    from PIL import Image
    out = []
    for p in paths:
        im = Image.open(p).convert("RGB").resize((w, h), Image.Resampling.BICUBIC)
        out.append(np.asarray(im, dtype=np.float32) / 255.0)
    return np.stack(out)  # (S, H, W, 3)


# ---------------------------------------------------------------- vggt
def run_chunk(model, imgs: "np.ndarray", device) -> dict:
    import torch
    x = torch.from_numpy(imgs).permute(0, 3, 1, 2).to(device)[None]  # 1,S,3,H,W
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        pred = model(x)
    pred = {k: (v[0].float().cpu() if isinstance(v, torch.Tensor) and v.ndim > 0 and v.shape[0] == 1 else v)
           for k, v in pred.items()}
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    pe = pred["pose_enc"]
    if pe.ndim == 2:          # decoder wants (B,S,9); unbatched reads as S batches of 9
        pe = pe[None]
    extri, intri = pose_encoding_to_extri_intri(pe, (imgs.shape[1], imgs.shape[2]))
    extri, intri = extri[0], intri[0]
    return {
        "extri": extri.float().cpu().numpy(),    # (S,3,4) world(chunk)->cam, OpenCV
        "intri": intri.float().cpu().numpy(),    # (S,3,3)
        "depth": pred["depth"].float().cpu().numpy(),            # (S,H,W,1)
        "conf": pred["depth_conf"].float().cpu().numpy(),        # (S,H,W)
        "pts": pred["world_points"].float().cpu().numpy(),       # (S,H,W,3)
        "pts_conf": pred["world_points_conf"].float().cpu().numpy(),
    }


def cam_centers(extri: "np.ndarray") -> "np.ndarray":
    R = extri[:, :, :3]
    t = extri[:, :, 3]
    return -np.einsum("sji,sj->si", R, t)


# ---------------------------------------------------------------- alignment
def umeyama(src: "np.ndarray", dst: "np.ndarray") -> tuple["np.ndarray", float, "np.ndarray"]:
    """Similarity dst ~ s R src + t (no reflection)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    S, D = src - mu_s, dst - mu_d
    cov = D.T @ S / len(src)
    U, sig, Vt = np.linalg.svd(cov)
    d = np.sign(np.linalg.det(U @ Vt))
    Dm = np.diag([1, 1, d])
    R = U @ Dm @ Vt
    s = float(np.trace(np.diag(sig) @ Dm) / max((S ** 2).sum() / len(src), 1e-12))
    t = mu_d - s * R @ mu_s
    return R, s, t


def ransac_similarity(src: "np.ndarray", dst: "np.ndarray", iters: int = 200, thr: float = 0.05):
    """src/dst: (N,3) pairs; thr in dst units (relative to scene extent)."""
    rng = np.random.default_rng(0)
    ext = float(np.linalg.norm(dst - dst.mean(0), axis=1).max())
    thr_abs = thr * ext
    best, best_err = None, -1
    for _ in range(iters):
        idx = rng.choice(len(src), 4, replace=False)
        R, s, t = umeyama(src[idx], dst[idx])
        err = np.linalg.norm((s * (R @ src.T).T + t) - dst, axis=1)
        inl = int((err < thr_abs).sum())
        if inl > best_err:
            best_err, best = inl, err < thr_abs
    R, s, t = umeyama(src[best], dst[best])
    err = np.linalg.norm((s * (R @ src.T).T + t) - dst, axis=1)
    return R, s, t, float((err < thr_abs).mean())


# ---------------------------------------------------------------- geometry
def align_from_cameras(extri_cur, extri_prev, dcur, dprev):
    """Similarity (R, s, t) with X_prev ~ s R X_cur from the SAME overlap
    frames' poses: rotation from orientations (R_prev = R_cur R^T... see
    below), scale from consecutive centre spacing, translation from the
    centroid. Works on textureless overlaps where point maps fail.
      R_cur = R_prev @ Rg  ->  Rg = R_prev^T @ R_cur   (per frame, averaged)
    """
    Rc, Rp = extri_cur[:, :, :3], extri_prev[:, :, :3]
    M = sum(Rp[i].T @ Rc[i] for i in range(len(Rc))) / len(Rc)
    U_, _, Vt = np.linalg.svd(M)
    Rg = U_ @ np.diag([1, 1, np.sign(np.linalg.det(U_ @ Vt))]) @ Vt
    cc, cp = cam_centers(extri_cur), cam_centers(extri_prev)
    # scale: ratio of per-frame median depth (same image, both chunk
    # frames); robust on static overlaps where centre spacing is noise
    ratios = [float(np.median(dprev[i]) / max(float(np.median(dcur[i])), 1e-9))
              for i in range(len(Rc))]
    sc = float(np.median(ratios))
    t = cp.mean(0) - sc * (Rg @ cc.mean(0))
    return Rg, sc, t


def floor_plane(points: "np.ndarray", cam_c: "np.ndarray", iters: int = 400):
    """Horizontal plane below the cameras with the most inliers."""
    rng = np.random.default_rng(1)
    ext = float(np.linalg.norm(points - points.mean(0), axis=1).max())
    best_n, best_d, best_in = None, 0.0, -1
    for _ in range(iters):
        q = points[rng.choice(len(points), 3, replace=False)]
        n = np.cross(q[1] - q[0], q[2] - q[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        # the floor is "up" from the first camera: OpenCV cam frame has
        # +y down, so the floor normal (pointing up) is near (0,-1,0);
        # allow 35 deg of phone tilt
        if n @ np.array([0, -1.0, 0]) < 0:
            n = -n
        if n @ np.array([0, -1.0, 0]) < 0.8:
            continue
        # and it must lie below (most of) the cameras
        if ((cam_c - q[0]) @ n > 0).mean() < 0.8:
            continue
        d = (points - q[0]) @ n
        inl = int((np.abs(d) < 0.03 * ext).sum())
        if inl > best_in:
            best_in, best_n, best_d = inl, n, float(q[0] @ n)
    return best_n, best_d, best_in / len(points)


def rotation_to_z(n: "np.ndarray") -> "np.ndarray":
    """Rotation that maps unit normal n to +z."""
    z = np.array([0, 0, 1.0])
    v = np.cross(n, z)
    c = float(n @ z)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else np.diag([1, -1, -1])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1 / (1 + c))


def write_ply(path: str, pts: "np.ndarray", rgb: "np.ndarray"):
    with open(path, "w") as f:
        f.write(f"ply\nformat ascii 1.0\nelement vertex {len(pts)}\n"
                "property float x\nproperty float y\nproperty float z\n"
                "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n")
        for p, c in zip(pts, rgb):
            f.write(f"{p[0]:.4f} {p[1]:.4f} {p[2]:.4f} {int(c[0])} {int(c[1])} {int(c[2])}\n")


def write_plan(path: str, pts: "np.ndarray", cams: "np.ndarray", res: float = 0.05):
    """Top-down occupancy: points in the 0.3..2.3 m band -> walls/furniture."""
    band = pts[(pts[:, 2] > 0.3) & (pts[:, 2] < 2.3)]
    x0, y0 = band[:, 0].min() - 0.5, band[:, 1].min() - 0.5
    W = int((band[:, 0].max() - x0 + 0.5) / res) + 1
    H = int((band[:, 1].max() - y0 + 0.5) / res) + 1
    img = np.zeros((H, W), dtype=np.float32)
    ix = ((band[:, 0] - x0) / res).astype(int)
    iy = ((band[:, 1] - y0) / res).astype(int)
    np.add.at(img, (iy, ix), 1.0)
    img = np.log1p(img)
    img = (255 * img / img.max()).astype(np.uint8)
    # floor points as light grey, path in red
    floorp = pts[np.abs(pts[:, 2]) < 0.05]
    fx = ((floorp[:, 0] - x0) / res).astype(int)
    fy = ((floorp[:, 1] - y0) / res).astype(int)
    out = np.stack([img, img, img], -1)
    out[fy.clip(0, H - 1), fx.clip(0, W - 1)] = np.maximum(out[fy.clip(0, H - 1), fx.clip(0, W - 1)], 120)
    cx = ((cams[:, 0] - x0) / res).astype(int).clip(0, W - 1)
    cy = ((cams[:, 1] - y0) / res).astype(int).clip(0, H - 1)
    out[cy, cx] = (220, 40, 40)
    for i in range(len(cams) - 1):
        n = int(max(abs(cx[i + 1] - cx[i]), abs(cy[i + 1] - cy[i]))) + 1
        xs = np.linspace(cx[i], cx[i + 1], n).astype(int).clip(0, W - 1)
        ys = np.linspace(cy[i], cy[i + 1], n).astype(int).clip(0, H - 1)
        out[ys, xs] = (220, 40, 40)
    from PIL import Image
    Image.fromarray(out[::-1]).save(path)  # image up = +y
    return {"x0": float(x0), "y0": float(y0), "res": res, "W": W, "H": H}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=1.0)
    ap.add_argument("--chunk", type=int, default=24)
    ap.add_argument("--overlap", type=int, default=3)
    ap.add_argument("--height", type=int, default=588)
    ap.add_argument("--cam-height", type=float, default=1.4)
    ap.add_argument("--weights", default=os.path.expanduser("~/.cache/vggt"))
    ap.add_argument("--skip-frames", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    import torch
    from vggt.models.vggt import VGGT
    device = "cuda"
    frames_dir = f"{a.out}/frames"
    if a.skip_frames and os.path.isdir(frames_dir):
        paths = sorted(os.path.join(frames_dir, f) for f in os.listdir(frames_dir))
    else:
        paths = extract(a.video, frames_dir, a.fps)
    H = a.height - a.height % PATCH
    from PIL import Image
    w0, h0 = Image.open(paths[0]).size
    W = max(PATCH, int(round(H * w0 / h0 / PATCH)) * PATCH)
    S = len(paths)
    print(f"{S} frames {W}x{H} (source {w0}x{h0})", flush=True)

    # fp32 weights + fp16 autocast is the supported path (the model
    # re-casts its inputs itself, so half weights fail); the activation
    # budget on a 12 GB card was measured: 588x266 x 24 frames = 8.4 GiB.
    model = VGGT.from_pretrained(a.weights).to(device).eval()
    print(f"weights {sum(p.numel() for p in model.parameters()) / 1e9:.2f}B params, "
          f"gpu {torch.cuda.memory_allocated() / 2**30:.2f} GiB", flush=True)

    # ---- chunks
    step = a.chunk - a.overlap
    chunks = []
    starts = list(range(0, max(1, S - a.overlap - 1), step))
    for ci, s0 in enumerate(starts):
        s1 = min(S, s0 + a.chunk)
        if ci > 0 and s1 - s0 < a.overlap + 2:
            break
        imgs = load_images(paths[s0:s1], H, W)
        r = run_chunk(model, imgs, device)
        r["s0"], r["s1"], r["imgs"] = s0, s1, imgs
        # metric scale from THIS chunk's floor: its cloud is locally
        # dense and coherent, so the floor plane and camera height are
        # reliable here even when the chunk has no global context
        P = r["pts"][::2, ::2].reshape(-1, 3)
        cf = r["pts_conf"][::2, ::2].reshape(-1)
        c = cam_centers(r["extri"])
        m = cf > np.quantile(cf, 0.5)
        n_k, d_k, inl_k = floor_plane(P[m], c)
        h_k = float(np.median((c - 0) @ n_k - d_k)) if n_k is not None else 0.0
        if n_k is not None and inl_k > 0.2 and h_k > 0:
            r["scale"] = a.cam_height / h_k
            how = ffloor = "floor"
        else:
            r["scale"] = None   # deferred: depth ratio against the neighbour
            how = "no-floor"
        r["floor"] = {"n": None if n_k is None else [float(x) for x in n_k],
                      "inl": inl_k, "h_units": h_k, "how": how}
        if r["scale"]:
            r["extri"][:, :, 3] *= r["scale"]
            r["pts"] *= r["scale"]
            r["depth"] *= r["scale"]
        chunks.append(r)
        c = cam_centers(r["extri"])
        print(f"chunk {ci}: frames {s0}-{s1 - 1}, path "
              f"{np.linalg.norm(np.diff(c, axis=0), axis=1).sum():.2f} "
              f"{'m' if r['scale'] else 'units'}, floor inl {inl_k:.2f}, "
              f"h {h_k:.2f} units, scale {r['scale'] and round(r['scale'], 3)}", flush=True)
        del imgs
        torch.cuda.empty_cache()

    # ---- stitch: chunk k -> chunk k-1 frame using overlap point maps
    sub = 4  # every 4th pixel of the overlap maps for the fit
    glob = {"centers": [], "R": [], "pts": [], "rgb": [], "frame": []}
    G = np.eye(3)  # chunk-frame -> global (similarity applied as R,s,t per chunk)
    def apply(M, s, t, P):
        return s * (M @ P.reshape(-1, 3).T).T.reshape(P.shape) + t
    for ci, r in enumerate(chunks):
        if ci > 0:
            prev = chunks[ci - 1]
            i_prev = list(range(prev["s0"], prev["s1"]))       # global frame ids
            i_cur = list(range(r["s0"], r["s1"]))
            common = [f for f in i_cur if f in i_prev]
            src, dst = [], []
            for f in common:
                pc = r["pts"][f - r["s0"]][::sub, ::sub].reshape(-1, 3)
                pp = prev["pts"][f - prev["s0"]][::sub, ::sub].reshape(-1, 3)
                cc = np.minimum(r["pts_conf"][f - r["s0"]][::sub, ::sub].reshape(-1),
                                prev["pts_conf"][f - prev["s0"]][::sub, ::sub].reshape(-1))
                m = cc > np.quantile(cc, 0.3)
                src.append(pc[m]); dst.append(pp[m])
            # a chunk without a floor takes its scale from the depth
            # ratio against its (already metric) neighbour
            if r["scale"] is None:
                dc = r["depth"][[f - r["s0"] for f in common]]
                dp = prev["depth"][[f - prev["s0"] for f in common]]
                rr = np.median([np.median(dp[i]) / max(np.median(dc[i]), 1e-9)
                                for i in range(len(common))])
                r["scale"] = float(rr)
                r["extri"][:, :, 3] *= rr
                r["pts"] *= rr
                r["depth"] *= rr
                print(f"  chunk {ci}: no floor -> depth-ratio scale {rr:.3f}", flush=True)
            if src:
                src, dst = np.concatenate(src), np.concatenate(dst)
            Rk, sk, tk, inl = None, None, None, None
            if len(src) >= 200:
                # dst is in chunk-(k-1) coordinates -> to global via the previous chain
                dst = apply(G["R"], G["s"], G["t"], dst)
                Rk, sk, tk, inl = ransac_similarity(src, dst)
                if not (0.6 <= sk <= 1.6):   # both chunks are metric: a wild
                    sk = 1.0                 # ratio means a bad fit, not scale
                    tk = dst.mean(0) - (Rk @ src.mean(0))
            if Rk is None or inl < 0.5:
                # fallback: poses of the same overlap frames in both chunks
                pc = r["extri"][[f - r["s0"] for f in common]]
                pp = prev["extri"][[f - prev["s0"] for f in common]]
                Rk, sk, tk = align_from_cameras(
                    pc, pp, r["depth"][[f - r["s0"] for f in common]],
                    prev["depth"][[f - prev["s0"] for f in common]])
                sk = 1.0
                tk = pp[:, :, 3].mean(0) * -1  # placeholder, fixed below
                cc_ = cam_centers(pc); cp_ = cam_centers(pp)
                tk = cp_.mean(0) - (Rk @ cc_.mean(0))
                inl = -1.0
                # chain: chunk-k -> chunk-(k-1) -> global
                tk = G["s"] * (G["R"] @ tk) + G["t"]
                sk = sk * G["s"]
                Rk = G["R"] @ Rk
                how = "cameras"
            else:
                how = "points"
            print(f"stitch {ci}: {len(src)} pts, inliers {inl:.2f}, scale {sk:.3f} ({how})", flush=True)
            if how == "points":
                G = {"R": Rk @ G["R"], "s": sk * G["s"],
                     "t": sk * (Rk @ G["t"]) + tk}
            else:
                G = {"R": Rk, "s": sk, "t": tk}
        else:
            G = {"R": np.eye(3), "s": 1.0, "t": np.zeros(3)}
        c = cam_centers(r["extri"])
        cg = apply(G["R"], G["s"], G["t"], c)
        glob["centers"].append(cg)
        glob["R"].append(G["R"][None].repeat(len(c), 0) @ r["extri"][:, :, :3])
        glob["frame"].append(np.arange(r["s0"], r["s1"]))
        # cloud: all frames of the chunk except the overlap already added
        first = 0 if ci == 0 else a.overlap
        for fi in range(first, r["s1"] - r["s0"]):
            P = r["pts"][fi][::sub, ::sub]
            conf = r["pts_conf"][fi][::sub, ::sub]
            m = conf > np.quantile(conf, 0.6)
            glob["pts"].append(apply(G["R"], G["s"], G["t"], P[m]))
            glob["rgb"].append((r["imgs"][fi][::sub, ::sub][m] * 255).astype(np.uint8))
    centers = np.concatenate(glob["centers"])
    Rc = np.concatenate(glob["R"])          # world->cam (OpenCV), world = chunk 0 frame
    fidx = np.concatenate(glob["frame"])
    pts = np.concatenate(glob["pts"])
    rgb = np.concatenate(glob["rgb"])
    order = np.argsort(fidx, kind="stable")
    centers, Rc, fidx = centers[order], Rc[order], fidx[order]
    uniq = np.unique(fidx, return_index=True)[1]
    centers, Rc, fidx = centers[uniq], Rc[uniq], fidx[uniq]

    # ---- gravity + floor
    n, d, inl = floor_plane(pts, centers)
    Gz = rotation_to_z(n)
    pts = pts @ Gz.T
    centers = centers @ Gz.T
    Rc = Rc @ Gz.T                      # R_cw' = R_cw Gz^T  -> (Gz R_cw^T)^T = R_cw Gz^T
    d2 = float(np.median((pts @ n) - d))  # plane offset after rotation (n -> z)
    pts[:, 2] -= d2
    centers[:, 2] -= d2
    heights = centers[:, 2]
    scale = a.cam_height / float(np.median(heights))
    if not (0.7 <= scale <= 1.4):   # chunks are already metric: the global
        print(f"WARNING global height scale {scale:.3f} out of range, kept 1.0")
        scale = 1.0
    pts *= scale
    centers *= scale
    print(f"floor inliers {inl:.2f}, normal {n.round(3)}, "
          f"cam height median {np.median(heights) * scale:.2f} m "
          f"(p10 {np.percentile(heights, 10) * scale:.2f}, p90 {np.percentile(heights, 90) * scale:.2f}), "
          f"scale {scale:.3f}", flush=True)

    # ---- outputs
    band = pts[(pts[:, 2] > 2.4)]
    ceil = float(np.percentile(band[:, 2], 50)) if len(band) else float("nan")
    intri = chunks[0]["intri"][0]
    poses = [{"frame": int(f), "t": [float(x) for x in centers[i]],
              "R_cw": Rc[i].round(6).tolist(), "fx": float(intri[0, 0]), "fy": float(intri[1, 1]),
              "cx": float(intri[0, 2]), "cy": float(intri[1, 2]), "W": W, "H": H}
             for i, f in enumerate(fidx)]
    json.dump(poses, open(f"{a.out}/poses_world.json", "w"))
    write_ply(f"{a.out}/cloud.ply", pts[::2], rgb[::2])
    meta = write_plan(f"{a.out}/plan.png", pts, centers)
    path_len = float(np.linalg.norm(np.diff(centers, axis=0), axis=1).sum())
    report = {
        "frames": int(len(centers)), "image": [W, H],
        "floor_inlier_frac": inl, "cam_height_m": a.cam_height,
        "cam_height_p10_p90": [float(np.percentile(heights, 10) * scale),
                               float(np.percentile(heights, 90) * scale)],
        "ceiling_read_m": ceil, "path_length_m": path_len,
        "extent_m": [float(x) for x in (pts.max(0) - pts.min(0))],
        "cloud_points": int(len(pts[::2])), "plan": meta,
        "stitches": len(chunks) - 1, "device": torch.cuda.get_device_name(0),
    }
    json.dump(report, open(f"{a.out}/report.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "plan"}), flush=True)
    print(f"wrote {a.out}/poses_world.json cloud.ply plan.png report.json")


if __name__ == "__main__":
    main()
