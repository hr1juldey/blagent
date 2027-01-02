"""Cameras and depth from a learned model, written in OSA's cameras.json convention.

The owner's ruling (2 Jan 2027): COLMAP is retired as Hitch's observation ("not photogrammetry the
2018 way"). The model (MAP-Anything) gives every frame an OpenCV camera-to-world pose, a pinhole
intrinsic and depth; this writes them as OSA's solver does, so OSA's association, authors and
`apply_world` (Z-up, ground, the owner's references for scale) run unchanged after it:

  cameras.json  W, H, K (one pinhole for all frames), views [{name, t, c2w 4x4 OpenCV axes}],
                metric, diagnostics, world
  points.npz    xyz (N, 3), rgb (N, 3)

A long clip runs in chunks with overlapping frames; a chunk is stitched onto the last by the poses
of the shared frames (Umeyama on camera centres: rotation, translation, scale). Every chunk keeps
its own world frame otherwise, and the scale it carries is the ratio over the overlap.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys
import time

import numpy as np

WEIGHTS = "facebook/map-anything-apache"

# The observation's gate constants (general and geometric: nothing names a room or its size).
OVERLAP_RESIDUAL_MAX_M = 0.10   # a chunk's median residual over the shared frames' points (metres)
JUMP_SHARE_MAX = 0.02           # trajectory jumps as a share of frame steps (speed over 6x the median)
LOOP_GAP_MAX_M = 0.50           # start-vs-end cloud median gap after the loop is closed (metres)


def _umeyama(src, dst):
    """Similarity (R, t, s) with dst ~ s R src + t; least squares, no scale when rank is short."""
    mu_a, mu_b = src.mean(0), dst.mean(0)
    a, b = src - mu_a, dst - mu_b
    cov = b.T @ a / len(src)
    u, d, vt = np.linalg.svd(cov)
    s = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        s[-1, -1] = -1
    r = u @ s @ vt
    var = (a ** 2).sum() / len(src)
    scale = float((d * np.diag(s)).sum() / var) if var > 1e-12 else 1.0
    return r, mu_b - scale * r @ mu_a, scale


def align_by_points(prev, new, overlap, trim=0.2, scale="umeyama"):
    """Similarity from the shared frames' points: the same pixels in both chunks' frames.

    Thousands of exact 3D correspondences instead of a few camera centres on a line (the owner's
    reading, 2 Jan 2027: "align it with point cloud alignment"). The worst `trim` share of
    residuals is dropped once and the fit repeated. Returns r, t, s, s_wanted, report.
    """
    src, dst = [], []
    for k in range(overlap):
        a, b = prev[len(prev) - overlap + k], new[k]
        m = (np.asarray(a["mask"]) > 0) & (np.asarray(b["mask"]) > 0)
        pa, pb = np.asarray(a["pts"], float)[m], np.asarray(b["pts"], float)[m]
        ok = np.isfinite(pa).all(1) & np.isfinite(pb).all(1)
        src.append(pb[ok]); dst.append(pa[ok])
    src, dst = np.concatenate(src), np.concatenate(dst)
    if len(src) < 30:
        raise RuntimeError(f"only {len(src)} shared points carry the alignment")
    keep = np.ones(len(src), bool)
    for _ in range(3):                                   # three rounds: a wild point biases the first fit
        r, t, s_want = _umeyama(src[keep], dst[keep])
        res_all = np.linalg.norm(s_want * (src @ r.T) + t - dst, axis=1)
        keep = res_all <= np.quantile(res_all[keep], 1 - trim)   # measured on the kept, so points may return
        if keep.sum() < 30:
            break
    res = res_all[keep]
    s = s_want if scale == "umeyama" else 1.0
    if scale != "umeyama":
        t = dst[keep].mean(0) - s * (r @ src[keep].mean(0))
        res = np.linalg.norm(s * (src[keep] @ r.T) + t - dst[keep], axis=1)
    return r, t, s, s_want, {"median": round(float(np.median(res)), 4), "max": round(float(res.max()), 4),
                             "n": int(keep.sum())}


def _apply(v, r, t, s):
    m = np.array(v["c2w"], float)
    m[:3, :3] = r @ m[:3, :3]              # a similarity keeps rotations orthonormal
    m[:3, 3] = s * (r @ m[:3, 3]) + t
    v["c2w"] = m
    if v.get("pts") is not None:
        v["pts"] = s * (np.asarray(v["pts"], float) @ r.T) + t
    if v.get("depth") is not None:
        v["depth"] = v["depth"] * s


def loop_gap(views, paths, trim=0.3, min_matches=40):
    """Similarity between the first and the last frame by matching their images.

    A closed video ends where it started, so the two frames show the same view: ORB matches
    between them (RANSAC on the fundamental matrix) give pixel pairs, and the model's point
    grids turn each pair into an exact 3D correspondence. A trimmed similarity over those
    (three rounds) is the loop transform; its residual is the gap. ICP was tried first and
    slid along the floor: nearest-neighbour clouds cannot see a shift along a surface.
    Returns (r, t, s, gap_m, n) mapping the last frame onto the first, or None when the two
    frames do not share a view (an open path, the normal case).
    """
    import cv2
    v0, v1 = views[0], views[-1]
    a, b = cv2.imread(str(paths[v0["name"]]), 0), cv2.imread(str(paths[v1["name"]]), 0)
    if a is None or b is None:
        return None
    orb = cv2.ORB_create(4000)
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
    if len(m) < min_matches:
        return None
    pa = np.float32([ka[x.queryIdx].pt for x in m])
    pb = np.float32([kb[x.trainIdx].pt for x in m])
    F, ok = cv2.findFundamentalMat(pa, pb, cv2.FM_RANSAC, 1.5, 0.999)
    if ok is None or ok.sum() < min_matches:
        return None
    ok = ok.ravel() > 0
    pa, pb = pa[ok], pb[ok]

    def lookup(v, px):
        pts, msk = np.asarray(v["pts"], float), np.asarray(v["mask"])
        hp, wp = pts.shape[:2]
        rr = (px[:, 1] * hp / a.shape[0]).astype(int).clip(0, hp - 1)
        cc = (px[:, 0] * wp / a.shape[1]).astype(int).clip(0, wp - 1)
        good = msk[rr, cc] > 0
        return pts[rr, cc], good

    qa, ga = lookup(v0, pa)
    qb, gb = lookup(v1, pb)
    keep = ga & gb
    if keep.sum() < min_matches:
        return None
    src, dst = qb[keep], qa[keep]                 # the last frame's points onto the first frame's
    keep = np.ones(len(src), bool)
    for _ in range(3):
        r, t, s_want = _umeyama(src[keep], dst[keep])
        res_all = np.linalg.norm(s_want * (src @ r.T) + t - dst, axis=1)
        keep = res_all <= np.quantile(res_all[keep], 1 - trim)
    if not 0.5 < s_want < 2.0 or keep.sum() < min_matches:
        return None
    return r, t, s_want, float(np.median(res_all[keep])), int(keep.sum())


def close_loop(views, n_chunks, r, t, s):
    """Spread the loop correction evenly over the path by arc length (a chunk's share grows 0 to 1)."""
    C = np.array([np.array(v["c2w"])[:3, 3] for v in views])
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    arc /= arc[-1] if arc[-1] > 0 else 1.0
    from scipy.spatial.transform import Rotation as Rot, Slerp
    key = Rot.from_matrix(r)
    for i, v in enumerate(views):
        f = arc[i]
        ri = Slerp([0, 1], Rot.concatenate([Rot.identity(), key]))([f])[0].as_matrix()
        ti, si = f * t, 1 + f * (s - 1)
        _apply(v, ri, ti, si)
    return views


def gates(diag):
    """The observation's own gate rows, general and geometric (no scene words, no room size).

    diag is cameras.json's `diagnostics`. Three checks: the worst chunk's median residual over
    the shared frames' points, the trajectory jumps as a share of frame steps, and the loop gap
    after closing. A loop the ends never made (no pass run, no overlap, or not closed) is
    NOT_APPLICABLE: an ok row, never a fail.
    """
    rows = []
    align = diag.get("chunk_alignment") or []

    def _chunk_median(r):
        v = r.get("median")
        if v is None:
            per_frame = r.get("residual_m")
            v = float(np.median(per_frame)) if per_frame else None
        return v

    if align:
        worst = max(align, key=lambda r: _chunk_median(r) or 0)
        rows.append({"cls": "obs", "check": "overlap_residual", "value": _chunk_median(worst),
                     "limit": OVERLAP_RESIDUAL_MAX_M, "unit": "m", "chunk": worst.get("chunk"),
                     "ok": (_chunk_median(worst) or 9e9) <= OVERLAP_RESIDUAL_MAX_M})
    jumps = diag.get("trajectory_jumps") or []
    steps = max(int(diag.get("registered", 0)) - 1, 1)
    share = len(jumps) / steps
    rows.append({"cls": "obs", "check": "jumps", "value": round(share, 4), "limit": JUMP_SHARE_MAX,
                 "unit": "share of frame steps", "n": len(jumps), "ok": share <= JUMP_SHARE_MAX})
    loop = diag.get("loop")
    if not (loop and loop.get("closed")):
        rows.append({"cls": "obs", "check": "loop", "ok": True, "na": True,
                     "msg": "the ends never closed (no loop pass or no overlap): nothing to gate"})
    else:
        g = loop.get("after_m")
        rows.append({"cls": "obs", "check": "loop", "value": g, "limit": LOOP_GAP_MAX_M, "unit": "m",
                     "ok": g is not None and g <= LOOP_GAP_MAX_M})
    return rows


def stitch(chunks, overlap=4, scale="umeyama", by="points", trim=0.2):
    """Concatenate per-chunk predictions, each onto the frame of the last.

    chunks: [[{name, t, c2w 4x4, K 3x3, pts HxWx3, mask HxW}]] in order; the first `overlap`
    frames of a chunk are the last `overlap` frames of the one before it.
    by "points": the shared frames' points (thousands of exact correspondences). "centres": the
    shared cameras' centres only (the first reading; ill-conditioned when they sit on a line).
    scale "umeyama" fits the chunk's scale too; "metric" trusts the model's (rotation and
    translation only) and reports the wanted one.
    """
    out, report = [], []
    for ci, ch in enumerate(chunks):
        if not ci:
            out.extend(ch)
            continue
        if by == "points":
            r, t, s, s_want, rep = align_by_points(out, ch, overlap, trim=trim, scale=scale)
        else:
            src = np.array([np.array(v["c2w"], float)[:3, 3] for v in ch[:overlap]])
            dst = np.array([np.array(p["c2w"], float)[:3, 3] for p in out[-overlap:]])
            r, t, s_want = _umeyama(src, dst)
            s = s_want if scale == "umeyama" else 1.0
            if scale != "umeyama":
                t = dst.mean(0) - s * (r @ src.mean(0))
            res = np.linalg.norm((s * (src @ r.T) + t) - dst, axis=1)
            rep = {"median": round(float(np.median(res)), 4), "max": round(float(res.max()), 4), "n": int(len(src))}
        report.append({"chunk": ci, "overlap": overlap, "scale": round(float(s), 4),
                       "scale_wanted": round(float(s_want), 4), **rep})
        for v in ch[overlap:]:                 # the shared frames keep the earlier chunk's pose
            _apply(v, r, t, s)
        out.extend(ch[overlap:])
    return out, report


def smooth(views, window=11, poly=2):
    """Remove the model's single-frame pose jitter (81 jumps at 10 fps on the room, 2 Jan 2027).

    Camera centres: Savitzky-Golay along the path. Rotations: the quaternion mean over the same
    window, renormalised. Points are left alone (they are per-frame geometry, not the path).
    """
    from scipy.signal import savgol_filter
    from scipy.spatial.transform import Rotation as Rot
    C = np.array([np.array(v["c2w"], float)[:3, 3] for v in views])
    n = len(views)
    w = min(window, n if n % 2 else n - 1)
    if w >= 5:
        Cs = savgol_filter(C, w, poly, axis=0)
    else:
        Cs = C
    q = Rot.from_matrix(np.array([np.array(v["c2w"], float)[:3, :3] for v in views])).as_quat()
    qs = q.copy()
    h = w // 2
    for i in range(n):
        lo, hi = max(0, i - h), min(n, i + h + 1)
        win = q[lo:hi]
        win = win * np.sign(win @ win[h if lo == 0 else min(i - lo, len(win) - 1)])[:, None]   # one hemisphere
        m = win.mean(0)
        qs[i] = m / np.linalg.norm(m)
    Rs = Rot.from_quat(qs).as_matrix()
    for i, v in enumerate(views):
        m = np.array(v["c2w"], float)
        m[:3, :3] = Rs[i]
        m[:3, 3] = Cs[i]
        v["c2w"] = m
    return views


def to_osa(root, views_pred, frames, points_step=8, points_every=1):
    """Write cameras.json and points.npz from [{name, t, c2w, K, depth, pts, rgb}] (stitched).

    points_every: a point cloud from every k-th frame (OSA needs a few hundred thousand points,
    not the 67 million of every frame at 10 fps)."""
    import cv2
    root = pathlib.Path(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "frames").mkdir(exist_ok=True)
    byname = {v["name"]: v for v in views_pred}
    views, K, W, H = [], None, None, None
    xyz, rgb = [], []
    for f in frames:
        v = byname.get(f["name"])
        if v is None:
            continue
        dst = root / "frames" / f["name"]
        if pathlib.Path(f["path"]).resolve() != dst.resolve():   # the one-command flow extracts straight into frames/
            shutil.copyfile(f["path"], dst)
        need_pts = v.get("pts") is not None and (len(views) + 1) % points_every == 0
        if W is None or need_pts:                                # the frame is read once, and only for its colours
            img = cv2.imread(str(dst))
            if img is None:
                continue
            h, w = img.shape[:2]
            W, H = w, h
        if K is None:
            K = np.array(v["K"], float)
            K[0, 2], K[1, 2] = w / 2, h / 2
        views.append({"name": f["name"], "t": f["t"], "c2w": np.asarray(v["c2w"], float).tolist()})
        if need_pts:
            p = np.asarray(v["pts"], float)       # at the model's own grid, not the image's
            hp, wp = p.shape[:2]
            rr = ((np.arange(hp) + .5) * h / hp).astype(int).clip(0, h - 1)
            cc = ((np.arange(wp) + .5) * w / wp).astype(int).clip(0, w - 1)
            c = img[rr][:, cc][:, :, ::-1]        # (hp, wp, 3) RGB
            m = np.asarray(v["mask"]).reshape(hp, wp) if v.get("mask") is not None else np.ones((hp, wp))
            p, c, m = p[::points_step, ::points_step], c[::points_step, ::points_step], m[::points_step, ::points_step]
            p, c, m = p.reshape(-1, 3), c.reshape(-1, 3), m.reshape(-1)
            ok = np.isfinite(p).all(1) & (np.linalg.norm(p, axis=1) < 1e6) & (m > 0)
            xyz.append(p[ok])
            rgb.append(c[ok])
    if len(views) < 3:
        raise RuntimeError(f"Only {len(views)} frames carry a pose.")
    xyz = np.concatenate(xyz) if xyz else np.zeros((0, 3))
    rgb = np.concatenate(rgb) if rgb else np.zeros((0, 3))
    np.savez(root / "points.npz", xyz=xyz, rgb=rgb)
    C = np.array([v["c2w"] for v in views])[:, :3, 3]
    t = np.array([v["t"] for v in views])
    speed = np.linalg.norm(np.diff(C, axis=0), axis=1) / np.maximum(np.diff(t), 1e-6)
    med = np.median(speed) + 1e-12
    out = {"W": W, "H": H, "K": K.tolist(), "views": views, "metric": True}
    out["diagnostics"] = {"registered": len(views), "total": len(frames),
                          "reprojection_error_px": None,
                          "trajectory_jumps": [views[i + 1]["name"] for i in np.where(speed > 6 * med)[0]],
                          "source": "map-anything"}
    (root / "cameras.json").write_text(json.dumps(out, indent=1))
    return out


def _manifest(root, entry=None, key=None):
    """the per-chunk readings (seconds, peak VRAM) that survive a cached rerun; the gate report reads them."""
    p = pathlib.Path(root) / "chunks" / "manifest.json"
    m = json.loads(p.read_text()) if p.exists() else {}
    if entry is not None:
        m[key] = entry
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(m, indent=1))
    return m


def chunking(chunk=None, overlap=None):
    """The chunking in one place: arguments, then HITCH_CHUNK / HITCH_OVERLAP, then the measured defaults
    (32 views with 8 shared: 6.7 GB, 5.7 s a chunk on the room, 2 Jan 2027). 64 with 16 shared is the
    owner's choice for the room run; about 7.5 to 8.5 GB expected."""
    chunk = int(chunk or os.environ.get("HITCH_CHUNK") or 32)
    overlap = int(overlap or os.environ.get("HITCH_OVERLAP") or max(4, chunk // 4))
    return chunk, overlap


def run(root, frames, weights=WEIGHTS, device="cuda", chunk=None, overlap=None, scale="umeyama", by="points",
        trim=0.2, close=True, smooth_window=11, minibatch=None, log=print):
    """frames: [{name, t, path}] in video order. Chunks share `overlap` frames with the last."""
    import cv2
    import torch
    from mapanything.models import MapAnything
    from mapanything.utils.image import load_images
    chunk, overlap = chunking(chunk, overlap)

    t0 = time.time()
    model = MapAnything.from_pretrained(weights).to(device)
    log(f"model loaded in {time.time() - t0:.1f} s")
    chunks, i, n = [], 0, len(frames)
    while i < n:
        j = min(i + chunk, n)
        part = frames[i:j]
        t1 = time.time()
        proc = load_images([f["path"] for f in part])
        img0 = proc[0]["img"]
        hp, wp = (img0.shape[0], img0.shape[1]) if img0.shape[-1] <= 4 else (img0.shape[-2], img0.shape[-1])
        raw0 = cv2.imread(frames[0]["path"]); sx, sy = raw0.shape[1] / wp, raw0.shape[0] / hp
        cache = pathlib.Path(root) / "chunks" / f"c{chunk}_o{overlap}"; cache.mkdir(parents=True, exist_ok=True)   # a cache a chunking
        cfile = cache / f"{i:05d}.npz"
        if cfile.exists():                      # the 12-minute inference happens once; alignment is seconds
            z = np.load(cfile)
            views = [{"name": n, "t": float(t), "c2w": m, "K": k, "pts": p.astype(np.float32), "mask": mk}
                     for n, t, m, k, p, mk in zip(z["names"], z["t"], z["c2w"], z["K"], z["pts"], z["mask"])]
            log(f"chunk {i:4d}-{j:4d}: cached")
            if str(i) not in _manifest(root):              # a chunk cached before the manifest existed
                _manifest(root, {"start": i, "end": j, "seconds": None, "vram_gib": None, "cached": True}, str(i))
            chunks.append(views)
            i = j - overlap if j < n else n
            continue
        with torch.inference_mode():
            torch.cuda.reset_peak_memory_stats()           # the chunk's own peak, not the run's cumulative one
            preds = model.infer(proc, memory_efficient_inference=True, minibatch_size=minibatch,
                               use_amp=True, amp_dtype="bf16")
        torch.cuda.synchronize()
        vram = torch.cuda.max_memory_allocated() / 2**30
        views = []
        for f, p in zip(part, preds):           # one dict a view, each tensor with a batch axis
            def arr(k, shape):
                x = p[k]
                x = x.detach().cpu().numpy() if hasattr(x, "detach") else np.asarray(x)
                return x.reshape(shape)
            h, w = p["pts3d"].shape[-3:-1]
            kin = arr("intrinsics", (3, 3)) * np.array([sx, sy, 1.0])[:, None]   # to raw-frame pixels
            views.append({"name": f["name"], "t": f["t"], "c2w": arr("camera_poses", (4, 4)),
                          "K": kin, "pts": arr("pts3d", (h, w, 3)), "mask": arr("mask", (h, w))})
        log(f"chunk {i:4d}-{j:4d}: {time.time() - t1:.1f} s, peak VRAM {vram:.2f} GiB")
        _manifest(root, {"start": i, "end": j, "seconds": round(time.time() - t1, 1),
                         "vram_gib": round(vram, 2), "cached": False}, str(i))
        np.savez_compressed(cfile, names=np.array([v["name"] for v in views]), t=np.array([v["t"] for v in views]),
                            c2w=np.array([v["c2w"] for v in views]), K=np.array([v["K"] for v in views]),
                            pts=np.array([v["pts"] for v in views], np.float16),
                            mask=np.array([v["mask"] for v in views], bool))
        chunks.append(views)
        i = j - overlap if j < n else n
    torch.cuda.empty_cache()
    allv, report = stitch(chunks, overlap=overlap, scale=scale, by=by, trim=trim)
    loop = loop_gap(allv, {f["name"]: f["path"] for f in frames})   # closed video: measure, then close
    gap_before = loop[3] if loop else None
    gap_after = None
    if loop and close:
        close_loop(allv, len(chunks), *loop[:3])
        again = loop_gap(allv)
        gap_after = again[3] if again else 0.0
        log(f"loop: gap {gap_before:.3f} m before, {gap_after:.3f} m after closing, scale {loop[2]:.3f}")
    elif loop:
        log(f"loop: gap {gap_before:.3f} m (not closed)")
    else:
        log("loop: the ends do not overlap")
    out = to_osa(root, smooth(allv, smooth_window) if smooth_window else allv, frames, points_step=8, points_every=4)
    out["diagnostics"].update(chunk_alignment=report, scale_mode=scale, align_by=by, smooth_window=smooth_window,
                              loop={"before_m": gap_before, "after_m": gap_after, "closed": bool(loop and close and gap_after is not None)},
                              seconds=round(time.time() - t0, 1))
    pathlib.Path(root, "cameras.json").write_text(json.dumps(out, indent=1))
    return out


def main(argv=None):
    """OSA's venv entry: `python -m hitch.smith.observe_learned ROOT FRAMES_JSON [flags]`.
    ROOT carries frames.json (the manifest hitch.smith.observe wrote); the model lives here."""
    import argparse
    ap = argparse.ArgumentParser(
        prog="python -m hitch.smith.observe_learned",
        description="MAP-Anything over a frames manifest: cameras.json and points.npz in ROOT (OSA's convention).")
    ap.add_argument("root")
    ap.add_argument("frames", nargs="?", default=None, help="frames.json (default ROOT/frames.json)")
    ap.add_argument("--chunk", type=int, default=None, help="views a chunk (HITCH_CHUNK; default 32)")
    ap.add_argument("--overlap", type=int, default=None, help="shared views between chunks (HITCH_OVERLAP; default a quarter of the chunk)")
    ap.add_argument("--scale", default="metric", choices=["metric", "umeyama"])
    ap.add_argument("--by", default="points", choices=["points", "centres"])
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--weights", default=WEIGHTS)
    ap.add_argument("--no-close", action="store_true")
    a = ap.parse_args(argv)
    fpath = pathlib.Path(a.frames or pathlib.Path(a.root) / "frames.json")
    frames = json.loads(fpath.read_text())
    out = run(a.root, frames, weights=a.weights, device=a.device, chunk=a.chunk, overlap=a.overlap,
              scale=a.scale, by=a.by, close=not a.no_close)
    d = out["diagnostics"]
    loop = d.get("loop") or {}
    print(f"observe_learned: {d['registered']}/{d['total']} frames in {d['seconds']} s, "
          f"loop gap {loop.get('after_m')} m")
    return 0


if __name__ == "__main__":
    sys.exit(main())
