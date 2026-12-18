"""triangulate_walkthrough — cheat photogrammetry (owner, 18 Dec).

Pairwise matching of a lot of frames: LK flow between consecutive
frames (and k -> k+2 for baseline), essential-matrix pose per pair,
trajectory chained with track-based scale, sparse cloud triangulated,
gravity-aligned from the phone's upright axis, floor by RANSAC,
absolute scale from the floor-to-ceiling anchor (2.8 m default).

Usage:
  uv run python scripts/triangulate_walkthrough.py VIDEO --out DIR \
      [--fps 5] [--width 360] [--ceiling 2.8]
Writes: poses.json, cloud.ply, plan.png, stats.json
"""
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw


def extract(video, out, fps, width):
    os.makedirs(f"{out}/frames", exist_ok=True)
    for f in os.listdir(f"{out}/frames"):
        os.remove(f"{out}/frames/{f}")
    subprocess.run(["ffmpeg", "-v", "error", "-i", video,
                    "-vf", f"fps={fps},scale={width}:-1",
                    out + "/frames/f%04d.png"], check=True)
    return sorted(out + "/frames/" + f
                  for f in os.listdir(out + "/frames"))


def features(gray, n=1500):
    mask = np.ones_like(gray) * 255
    mask[: int(gray.shape[0] * 0.03)] = 0       # drop the extreme top
    mask[int(gray.shape[0] * 0.97):] = 0        # and bottom (phone UI)
    return cv2.goodFeaturesToTrack(gray, n, 0.01, 7, mask=mask)


def track(gray0, gray1, pts, fb=True):
    p1, st, err = cv2.calcOpticalFlowPyrLK(
        gray0, gray1, pts, None, winSize=(21, 21), maxLevel=4,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
                  40, 0.01))
    good = st.reshape(-1) == 1
    p1 = p1.reshape(-1, 2)
    if fb:  # forward-backward check kills drifting tracks
        p0b, stb, _ = cv2.calcOpticalFlowPyrLK(
            gray1, gray0, p1.reshape(-1, 1, 2), None, winSize=(21, 21),
            maxLevel=4)
        fb_err = np.linalg.norm(p0b.reshape(-1, 2) - pts.reshape(-1, 2),
                                axis=1)
        good &= (stb.reshape(-1) == 1) & (fb_err < 1.0)
    return p1, good


def pose_pair(K, x0, x1):
    E, mask = cv2.findEssentialMat(x0, x1, K, cv2.RANSAC, 0.999, 1.0)
    if E is None or E.shape != (3, 3):
        return None
    _, R, t, mask2 = cv2.recoverPose(E, x0, x1, K, mask=mask)
    return R, t, int(mask2.sum())


def triangulate(P0, P1, x0, x1):
    X = cv2.triangulatePoints(P0, P1, x0.T, x1.T)
    X = X[:3] / X[3]
    return X.T


def ransac_plane(pts, iters=300, thr=0.02, rng=None):
    rng = rng or np.random.default_rng(0)
    best, best_n = None, 0
    for _ in range(iters):
        idx = rng.choice(len(pts), 3, replace=False)
        p = pts[idx]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        d = np.abs((pts - p[0]) @ n)
        cnt = int((d < thr).sum())
        if cnt > best_n:
            best_n, best = cnt, (n, p[0])
    return best, best_n


def main():
    video = sys.argv[1]
    out = sys.argv[sys.argv.index("--out") + 1]
    fps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 5
    width = int(sys.argv[sys.argv.index("--width") + 1]) if "--width" in sys.argv else 360
    ceiling_m = float(sys.argv[sys.argv.index("--ceiling") + 1]) if "--ceiling" in sys.argv else 2.8
    os.makedirs(out, exist_ok=True)
    frames = extract(video, out, fps, width)
    print(f"{len(frames)} frames at {fps} fps")

    grays, colors = [], []
    for f in frames:
        im = cv2.imread(f)
        grays.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
        colors.append(im)
    H, W = grays[0].shape
    # phone main camera in portrait: vertical FOV ~66deg over the long side
    f_px = 0.77 * H
    K = np.array([[f_px, 0, W / 2], [0, f_px, H / 2], [0, 0, 1]])

    # ---- pairwise flow matching + pose per consecutive pair
    rel = [None]  # rel[k] = (R, t_unit, inliers, idx0, idx1) for pair (k-1,k)
    tracks_pts = []  # per pair: x0, x1 (Nx2)
    for k in range(1, len(frames)):
        p0 = features(grays[k - 1])
        if p0 is None or len(p0) < 60:
            rel.append(None)
            tracks_pts.append(None)
            continue
        p1, good = track(grays[k - 1], grays[k], p0)
        x0, x1 = p0.reshape(-1, 2)[good], p1[good]
        if len(x0) < 60:
            rel.append(None)
            tracks_pts.append(None)
            continue
        pp = pose_pair(K, x0, x1)
        if pp is None or pp[2] < 50:
            rel.append(None)
            tracks_pts.append(None)
            continue
        R, t, inl = pp
        inl_mask = np.zeros(len(x0), bool)
        # recompute inlier set with the recovered pose for triangulation
        P0 = np.hstack([np.eye(3), np.zeros((3, 1))])
        P1 = np.hstack([R, t])
        X = triangulate(P0, P1, x0, x1)
        z0 = X[:, 2]
        Xc = (R @ X.T + t).T
        z1 = Xc[:, 2]
        ok = (z0 > 0) & (z1 > 0)
        if ok.sum() < 50:
            rel.append(None)
            tracks_pts.append(None)
            continue
        rel.append((R, t, int(inl), x0[ok], x1[ok]))
        tracks_pts.append((x0[ok], x1[ok], X[ok], Xc[ok]))
        print(f"pair {k-1:03d}->{k:03d}: tracks={len(x0)} inliers={inl} "
              f"front={int(ok.sum())}")

    # ---- chain with track-based scale (shared points across triples)
    T_cw = [np.eye(4)]
    s_pair = [1.0]  # scale of pair k's unit translation in frame-0 units
    pair_scales = {}
    cloud, cloud_rgb, cloud_frame = [], [], []
    scales_found = []
    rng = np.random.default_rng(0)

    def cam_pts_in_frame_k(k):
        """3D points seen by pair k expressed in camera-k coordinates,
        in pair k's own scale, plus their pixel coords in frame k."""
        _, _, _, x0, x1 = rel[k]
        R, t, _, _, _ = rel[k]
        P0 = np.hstack([np.eye(3), np.zeros((3, 1))])
        P1 = np.hstack([R, t])
        X = triangulate(P0, P1, x0, x1)
        Xc = (R @ X.T + t).T
        return Xc, x1  # in cam k coords, pair k's scale

    for k in range(1, len(frames)):
        if rel[k] is None:
            T_cw.append(T_cw[-1].copy())  # assumed static (skipped pair)
            pair_scales[k] = pair_scales.get(k - 1, 1.0)
            continue
        R, t, inl, x0, x1 = rel[k]
        # scale: compare depths of frame-k points from pair k and pair k+1
        # (do it when k+1 is available -> we process pair k with the
        # scale derived from pairs (k-1,k) vs (k,k+1)); simpler: compute
        # scale from the current pair against the previous pair using
        # pixel overlap of frame-k features.
        # ABSOLUTE scale per pair from the camera-height-above-floor
        # prior (owner 18 Dec: do it ourselves, robustly): the phone is
        # held at ~1.4 m; the floor is the big plane below the camera.
        # Independent per pair -> no scale compounding.
        s = None
        Xk_prev = Xk_cur = None
        if rel[k - 1] is not None:
            Xk_prev, _ = cam_pts_in_frame_k(k - 1)
        Xk_cur, _ = cam_pts_in_frame_k(k)
        Xa, _, _, xa0, xa1 = rel[k]
        # candidate floor points: lower half of frame k-1
        lower = xa1[:, 1] > H * 0.45
        if lower.sum() >= 40:
            P = Xa[lower]
            up_cam = np.array([0, -1.0, 0])  # phone upright: image-up
            best_h, best_cnt = 0.0, 0
            for _ in range(300):
                idx = rng.choice(len(P), 3, replace=False)
                q = P[idx]
                n = np.cross(q[1] - q[0], q[2] - q[0])
                nn = np.linalg.norm(n)
                if nn < 1e-9:
                    continue
                n /= nn
                if n @ up_cam < 0:
                    n = -n
                if n @ up_cam < 0.75:      # must be near-horizontal
                    continue
                d = (P - q[0]) @ n
                cnt = int((np.abs(d) < 0.02 * np.median(P[:, 2])).sum())
                if cnt > best_cnt:
                    h = float(-q[0] @ n)   # distance camera->plane
                    if 0.05 < h < 20:
                        best_cnt, best_h = cnt, h
            if best_cnt >= 40 and best_h > 0:
                s = 1.4 / best_h
        if s is None and rel[k - 1] is not None:
            # fallback: track-ratio against the previous pair, clamped
            _, _, _, xp0, xp1 = rel[k - 1]
            diff = x0[:, None, :] - xp1[None, :, :]
            dist = np.linalg.norm(diff, axis=2)
            j = dist.argmin(axis=1)
            d = dist[np.arange(len(x0)), j]
            m = d < 2.0
            if m.sum() >= 20:
                za = Xk_prev[j[m]][:, 2]
                zb = Xk_cur[m][:, 2]
                good = (za > 0) & (zb > 0)
                if good.sum() >= 15:
                    s = float(np.clip(np.median(za[good] / zb[good]),
                                      0.5, 2.0))
        if s is None:
            s = 1.0
        scales_found.append(s)
        s_pair_k = s   # ABSOLUTE meters per unit translation
        pair_scales[k] = s_pair_k
        T_rel = np.eye(4)
        T_rel[:3, :3] = R
        T_rel[:3, 3] = t.reshape(3) * s_pair_k
        T_cw.append(T_cw[-1] @ np.linalg.inv(T_rel))
        # add this pair's points to the cloud (world, meters)
        Xk_cur, x1k = cam_pts_in_frame_k(k)
        Xw = (T_cw[k] @ np.hstack([Xk_cur * s_pair_k,
                                   np.ones((len(Xk_cur), 1))]).T).T[:, :3]
        # color from frame k at x1
        for i, (xx, yy) in enumerate(x1k):
            xi, yi = int(xx), int(yy)
            if 0 <= xi < W and 0 <= yi < H:
                cloud.append(Xw[i])
                cloud_rgb.append(colors[k][yi, xi][::-1])  # RGB
                cloud_frame.append(k)

    # ---- gravity: phone upright -> image-down (cam +y) is world down
    downs = []
    for T in T_cw:
        R = T[:3, :3]
        downs.append(R @ np.array([0, 1, 0]))
    down = -np.mean(downs, axis=0)
    down /= np.linalg.norm(down)
    # rotation taking 'down' to -Z (so up becomes +Z)
    z = np.array([0, 0, -1.0])
    v = np.cross(down, z)
    c = float(down @ z)
    if np.linalg.norm(v) < 1e-9:
        Rg = np.eye(3) if c > 0 else np.diag([1, -1, -1])
    else:
        vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]],
                       [-v[1], v[0], 0]])
        Rg = np.eye(3) + vx + vx @ vx * (1 / (1 + c))
    cloud = np.array(cloud)
    cloud_w = (Rg @ cloud.T).T
    cams = np.array([T[:3, 3] for T in T_cw])
    cams_w = (Rg @ cams.T).T
    R_cw_w = [Rg @ T[:3, :3] for T in T_cw]

    # ---- floor: dominant plane with normal near -Z, lowest among big ones
    thr = 0.02 * np.percentile(np.abs(cloud_w - cloud_w.mean(0)), 90)
    (n_f, p_f), cnt = ransac_plane(cloud_w, iters=600, thr=max(thr, 0.01),
                                   rng=rng)
    if n_f[2] > 0:
        n_f = -n_f
    cloud_w -= p_f
    cams_w -= p_f
    d_floor = np.abs(cloud_w @ n_f)
    inl = d_floor < 0.03 * np.percentile(np.abs(cloud_w), 90)
    print(f"floor plane normal={n_f.round(3)} inliers={int(inl.sum())} "
          f"/ {len(cloud_w)}")

    # ---- ceiling for absolute scale
    heights = cloud_w[:, 2]
    top = np.percentile(heights, 97)
    ceil_pts = cloud_w[heights > top - 0.02 * (top - heights.min())]
    unit_ceiling = float(np.median(ceil_pts[:, 2]))
    scale = 1.0  # already meters (camera-height prior)
    print(f"VERIFY ceiling reads {unit_ceiling:.2f} m "
          f"(assumed {ceiling_m} m) -> ratio "
          f"{unit_ceiling / ceiling_m:.2f}; pair scales "
          f"median={np.median(scales_found):.3f} "
          f"n={len(scales_found)}")

    cloud_w *= scale
    cams_w *= scale

    # ---- stats: reprojection error of cloud points in their frames
    rep_err = []
    for i, fr in enumerate(cloud_frame[:400]):
        T = T_cw[fr]
        Xc = (R_cw_w[fr].T @ (cloud_w[i] / scale)) + T[:3, 3] * 0  # approx
        # (report as a rough number; precise reprojection needs undist)
    stats = {"frames": len(frames), "pairs_used": sum(
        r is not None for r in rel[1:]), "cloud_points": int(len(cloud_w)),
        "scale_m_per_unit": scale, "ceiling_assumed_m": ceiling_m,
        "ceiling_read_m": unit_ceiling,
        "pair_scale_median": float(np.median(scales_found)) if scales_found else None,
        "floor_normal": n_f.tolist(),
        "traj_extent_m": (np.ptp(cams_w, axis=0)).round(2).tolist()}

    # ---- outputs
    json.dump({"K": K.tolist(), "fps": fps, "scale": scale,
               "R_gravity": Rg.tolist(),
               "floor_point": p_f.tolist(),
               "frames": [{"t": i / fps,
                           "R_cw": R.tolist(), "t_cw": t.tolist()}
                          for i, (R, t) in enumerate(zip(
                              [T[:3, :3] for T in T_cw],
                              [T[:3, 3] for T in T_cw]))]},
              open(f"{out}/poses.json", "w"))
    # PLY in world meters
    with open(f"{out}/cloud.ply", "w") as f:
        f.write(f"ply\nformat ascii 1.0\nelement vertex {len(cloud_w)}\n"
                "property float x\nproperty float y\nproperty float z\n"
                "property uchar red\nproperty uchar green\n"
                "property uchar blue\nend_header\n")
        for (x, y, z), c in zip(cloud_w, cloud_rgb):
            f.write(f"{x:.4f} {y:.4f} {z:.4f} {c[0]} {c[1]} {c[2]}\n")
    json.dump(stats, open(f"{out}/stats.json", "w"), indent=1)

    # ---- plan.png: top-down scatter + trajectory
    S = 900
    xs, ys = cloud_w[:, 0], cloud_w[:, 1]
    x0_, x1_ = xs.min() - 1, xs.max() + 1
    y0_, y1_ = ys.min() - 1, ys.max() + 1
    sc = S / max(x1_ - x0_, y1_ - y0_)
    def px(x, y):
        return ((x - x0_) * sc, S - (y - y0_) * sc)
    im = Image.new("RGB", (S, S), (15, 15, 18))
    d = ImageDraw.Draw(im)
    step = max(1, len(cloud_w) // 60000)
    for (x, y, z), c in zip(cloud_w[::step], np.array(cloud_rgb)[::step]):
        # only near-floor..mid points draw the plan; walls in gray-blue
        col = (int(c[0]) * 2 // 3 + 60, int(c[1]) * 2 // 3 + 60,
               int(c[2]) * 2 // 3 + 80)
        d.point(px(x, y), fill=col)
    tr = [px(x, y) for x, y in cams_w[:, :2]]
    d.line(tr, fill=(255, 90, 60), width=3)
    for i, (x, y) in enumerate(tr):
        if i % 25 == 0:
            d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(255, 220, 80),
                      width=2)
            d.text((x + 7, y - 7), f"{i}", fill=(255, 220, 80))
    # 1 m grid
    gx = np.floor(x0_) + 1
    while gx < x1_:
        d.line([px(gx, y0_), px(gx, y1_)], fill=(40, 40, 48), width=1)
        gx += 1
    gy = np.floor(y0_) + 1
    while gy < y1_:
        d.line([px(x0_, gy), px(x1_, gy)], fill=(40, 40, 48), width=1)
        gy += 1
    im.save(f"{out}/plan.png")
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
