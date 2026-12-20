#!/usr/bin/env python3
"""ref_read.py -- object-independent reference reader for 3D rebuilding from video.

Reads a directory of extracted video frames (JPG) and produces geometric
measurements that a 3D-rebuild pipeline can use without knowing what the
object is: edge statistics, sparse epipolar geometry (SIFT + fundamental
matrix + pose + triangulated point cloud), rotational repetition counting
(how many identical spokes/pads/holes a wheel part repeats per revolution),
and pixel-shift tracks (phase correlation).

USAGE
  uv run python scripts/ref_read.py edges FRAMES_GLOB --step 6 --out OUTDIR
  uv run python scripts/ref_read.py sift  FRAMES_GLOB --step 6 --out OUTDIR --fov 60
  uv run python scripts/ref_read.py repeat FRAME --center X,Y --radius R --out OUTDIR
  uv run python scripts/ref_read.py shift FRAMES_GLOB --step 1 --roi X0,Y0,X1,Y1 --out OUTDIR

  FRAMES_GLOB : glob such as /path/f12/REEL_ID/f0*.jpg (frames sorted lexically;
                frame k corresponds to t=(k-1)/fps seconds, fps assumed 12).
  --step N    : process every N-th frame of the glob (default 6).
  --fov DEG   : assumed horizontal field of view of a pinhole camera for the
                sift subcommand (principal point = image centre).

SUBCOMMAND OUTPUTS (each also writes report.json into OUTDIR with all numbers
and the input frame names; anything not measurable is "NOT MEASURED" + reason)

edges   Per processed frame: canny_low, canny_high (thresholds derived from
        the median grey level: low=0.66*med, high=1.33*med), edge_count
        (number of edge pixels), edge_density (edge_count / (W*H)).
        Every 24th processed frame also gets overlay_fXXXX.jpg: the frame in
        colour with Canny edges painted red.
        report.json: {frames:[{name, canny_low, canny_high, edge_count,
        edge_density}], overlay_every: 24, images:[...]}.

sift    Per sampled frame: n_keypoints. Per consecutive sampled pair:
        n_matches (Lowe ratio-test 0.75 survivors), n_inliers (RANSAC
        fundamental matrix, USAC_MAGSAC, 1 px), inlier_ratio, median
        reprojection error (px) of triangulated points, pair_angle_deg
        (signed rotation between the pair, positive when the rotation axis
        points up in the image, i.e. -y in image coords).
        PairPLY_fXXXX_fXXXX.ply: sparse 3D points (camera-1 frame, arbitrary
        scale, unit translation) with the sampled pixel colour.
        report.json: total_sweep_deg = accumulated signed rotation between the
        first and the last sampled frame (a turntable's total sweep),
        median_pair_angle_deg, pairs:[...], frames:[...].

repeat  One frame, one centre (px, origin top-left) and a radius in px.
        SIFT side: keypoints inside the radius; their angles about the centre;
        angular histogram (720 bins of 0.5 deg) weighted by keypoint response;
        FFT periodicity over candidate repeat counts 2..120; top 3 candidates
        with spectral power and pitch = 360/count (deg). Canny side: the same
        for edge pixels sampled along circles at radii 0.6R..1.0R in 0.05R
        steps. stronger = method with the higher peak_power/total_power
        (sharper periodicity). repeat_overlay.jpg shows the centre, the radius
        circle and the keypoints used.
        report.json: {sift:{n_keypoints, candidates:[{count, power, pitch_deg,
        power_fraction}]}, canny:{n_edge_samples, candidates:[...]}, stronger}.

shift   Phase correlation between consecutive frames (step 1) on --roi
        X0,Y0,X1,Y1 (full frame if omitted). Per pair: name_a, name_b,
        dx, dy (px: the shift to apply to frame B to align it to frame A,
        positive dx = content moved left), response (phase-correlation peak).
        shift_pairs.csv and shift_pairs.json with every pair; report.json adds
        summary: max |dx| and max |dy| with the frame pair where each happens,
        and median response.
        Use dx over a tread ROI as the per-frame travel of the tread region.
"""
import argparse
import csv
import glob
import json
import os
import sys

import numpy as np
import cv2

cv2.setNumThreads(4)

NOT_MEASURED = "NOT MEASURED"


def frames_from_glob(pattern):
    frames = sorted(glob.glob(pattern))
    if not frames:
        sys.exit(f"no frames match: {pattern}")
    return frames


def load_gray(path):
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise IOError(f"cannot read {path}")
    return img


def load_bgr(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise IOError(f"cannot read {path}")
    return img


def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, default=float)


def save_ply(path, xyz, rgb):
    with open(path, "w") as f:
        f.write("ply\nformat ascii 1.0\n")
        f.write(f"element vertex {len(xyz)}\n")
        f.write("property float x\nproperty float y\nproperty float z\n")
        f.write("property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n")
        for (x, y, z), (r, g, b) in zip(xyz, rgb):
            f.write(f"{x:.4f} {y:.4f} {z:.4f} {r} {g} {b}\n")


def signed_angle_deg(R):
    """Signed rotation angle of R; positive when the axis points 'up' (-y)."""
    rvec, _ = cv2.Rodrigues(R)
    ang = float(np.degrees(np.linalg.norm(rvec)))
    sign = 1.0 if rvec[1, 0] <= 0 else -1.0
    return sign * ang


# --------------------------------------------------------------------- edges
def cmd_edges(args):
    frames = frames_from_glob(args.frames_glob)[:: args.step]
    os.makedirs(args.out, exist_ok=True)
    per_frame, overlays = [], []
    for i, fp in enumerate(frames):
        g = load_gray(fp)
        med = float(np.median(g))
        if med <= 1:
            low, high = 50, 100
        else:
            low = int(max(0, 0.66 * med))
            high = int(min(255, 1.33 * med))
        e = cv2.Canny(g, low, high)
        cnt = int(np.count_nonzero(e))
        per_frame.append({
            "name": os.path.basename(fp),
            "canny_low": low, "canny_high": high,
            "edge_count": cnt,
            "edge_density": cnt / e.size,
        })
        if i % 24 == 0:
            ov = load_bgr(fp)
            ov[e > 0] = (0, 0, 255)
            out = os.path.join(args.out, f"overlay_{os.path.basename(fp)}")
            cv2.imwrite(out, ov)
            overlays.append(os.path.basename(out))
    report = {
        "subcommand": "edges", "glob": args.frames_glob, "step": args.step,
        "n_frames": len(per_frame), "overlay_every": 24,
        "frames": per_frame, "overlays": overlays,
    }
    write_json(os.path.join(args.out, "report.json"), report)
    print(json.dumps({"n_frames": len(per_frame),
                      "median_edge_density": float(np.median([f["edge_density"] for f in per_frame])),
                      "overlays": overlays}))


# ---------------------------------------------------------------------- sift
def cmd_sift(args):
    frames = frames_from_glob(args.frames_glob)[:: args.step]
    os.makedirs(args.out, exist_ok=True)
    sift = cv2.SIFT_create()
    kps_all, des_all, per_frame = [], [], []
    for fp in frames:
        g = load_gray(fp)
        kps, des = sift.detectAndCompute(g, None)
        kps_all.append(kps)
        des_all.append(des)
        per_frame.append({"name": os.path.basename(fp), "n_keypoints": len(kps)})

    h, w = load_gray(frames[0]).shape
    focal = (w / 2.0) / np.tan(np.radians(args.fov) / 2.0)
    K = np.array([[focal, 0, w / 2.0], [0, focal, h / 2.0], [0, 0, 1.0]], dtype=np.float64)
    bf = cv2.BFMatcher()

    pairs, sweep = [], 0.0
    first_img = None
    P1_base = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], dtype=np.float64)
    for i in range(len(frames) - 1):
        if des_all[i] is None or des_all[i + 1] is None or len(kps_all[i]) < 8 or len(kps_all[i + 1]) < 8:
            pairs.append({"a": os.path.basename(frames[i]), "b": os.path.basename(frames[i + 1]),
                          "error": NOT_MEASURED, "reason": "too few keypoints"})
            continue
        raw = bf.knnMatch(des_all[i], des_all[i + 1], k=2)
        good = [m for m, n in (r for r in raw if len(r) == 2) if m.distance < 0.75 * n.distance]
        p1 = np.float32([kps_all[i][m.queryIdx].pt for m in good])
        p2 = np.float32([kps_all[i + 1][m.trainIdx].pt for m in good])
        entry = {"a": os.path.basename(frames[i]), "b": os.path.basename(frames[i + 1]),
                 "n_matches": len(good)}
        if len(good) < 8:
            entry.update({"n_inliers": 0, "inlier_ratio": 0.0, "pair_angle_deg": NOT_MEASURED,
                          "median_reproj_err_px": NOT_MEASURED, "reason": "too few ratio-test matches"})
            pairs.append(entry)
            continue
        F, maskF = cv2.findFundamentalMat(p1, p2, cv2.USAC_MAGSAC, 1.0, 0.999)
        if F is None:
            entry.update({"n_inliers": 0, "inlier_ratio": 0.0, "pair_angle_deg": NOT_MEASURED,
                          "median_reproj_err_px": NOT_MEASURED, "reason": "F estimation failed"})
            pairs.append(entry)
            continue
        inl = maskF.ravel().astype(bool)
        entry["n_inliers"] = int(inl.sum())
        entry["inlier_ratio"] = float(inl.sum()) / len(good)
        p1i, p2i = p1[inl], p2[inl]
        if inl.sum() < 8:
            entry.update({"pair_angle_deg": NOT_MEASURED, "median_reproj_err_px": NOT_MEASURED,
                          "reason": "too few F inliers"})
            pairs.append(entry)
            continue
        E = (K.T @ F @ K)
        ret, R, t, maskP = cv2.recoverPose(E, p1i, p2i, K)
        ok = maskP.ravel().astype(bool)
        p1t, p2t, Rv, tv = p1i[ok], p2i[ok], R, t / (np.linalg.norm(t) + 1e-12)
        angle = signed_angle_deg(Rv)
        sweep += angle
        if first_img is None:
            first_img = angle
        entry["pair_angle_deg"] = angle
        P2 = K @ np.hstack([Rv, tv])
        ph1 = cv2.triangulatePoints(K @ P1_base, P2, p1t.T.copy(), p2t.T.copy())
        X = (ph1[:3] / ph1[3]).T
        front = X[:, 2] > 0
        Xf, q1f, q2f = X[front], p1t[front], p2t[front]
        if len(Xf) >= 4:
            pr1 = (K @ Xf.T).T
            pr1 = pr1[:, :2] / pr1[:, 2:3]
            Xc2 = (Rv @ Xf.T).T + tv.ravel()
            pr2 = (K @ Xc2.T).T
            pr2 = pr2[:, :2] / pr2[:, 2:3]
            errs = np.linalg.norm(pr1 - q1f, axis=1)
            errs = np.concatenate([errs, np.linalg.norm(pr2 - q2f, axis=1)])
            entry["median_reproj_err_px"] = float(np.median(errs))
        else:
            entry["median_reproj_err_px"] = NOT_MEASURED
        # PLY with colours sampled from frame i
        g1 = load_gray(frames[i])
        b1 = load_bgr(frames[i])
        cols = [b1[int(round(y)), int(round(x))][::-1].tolist() for x, y, _ in Xf]
        plyname = f"pairPLY_{os.path.basename(frames[i])[:-4]}_{os.path.basename(frames[i+1])[:-4]}.ply"
        save_ply(os.path.join(args.out, plyname), Xf, cols)
        entry["ply"] = plyname
        pairs.append(entry)

    report = {
        "subcommand": "sift", "glob": args.frames_glob, "step": args.step,
        "fov_deg": args.fov, "camera": {"focal_px": focal, "cx": w / 2.0, "cy": h / 2.0},
        "n_frames": len(per_frame), "frames": per_frame, "pairs": pairs,
        "total_sweep_deg": sweep,
        "median_pair_angle_deg": float(np.median([p["pair_angle_deg"] for p in pairs
                                                  if isinstance(p.get("pair_angle_deg"), float)]))
        if any(isinstance(p.get("pair_angle_deg"), float) for p in pairs) else NOT_MEASURED,
    }
    write_json(os.path.join(args.out, "report.json"), report)
    print(json.dumps({"total_sweep_deg": sweep, "n_pairs": len(pairs),
                      "median_inlier_ratio": float(np.median([p["inlier_ratio"] for p in pairs if "inlier_ratio" in p]))}))


# -------------------------------------------------------------------- repeat
def angular_periodicity(angles, weights, kmin=2, kmax=120, nbins=720):
    """Histogram of angles (deg, 0..360) and FFT peak repeat counts."""
    hist, _ = np.histogram(np.mod(angles, 360.0), bins=nbins, range=(0, 360),
                           weights=weights)
    h = hist.astype(np.float64)
    if h.sum() <= 0:
        return None
    h -= h.mean()
    spec = np.abs(np.fft.rfft(h)) ** 2
    ks = np.arange(len(spec))
    sel = (ks >= kmin) & (ks <= min(kmax, len(spec) - 1))
    ks, pw = ks[sel], spec[sel]
    total = float(pw.sum())
    order = np.argsort(pw)[::-1]
    taken, cands = [], []
    for idx in order:
        k = int(ks[idx])
        if any(abs(k - t) <= 1 for t in taken):
            continue
        taken.append(k)
        cands.append({"count": k, "power": float(pw[idx]),
                      "power_fraction": float(pw[idx]) / total if total > 0 else 0.0,
                      "pitch_deg": 360.0 / k})
        if len(cands) == 3:
            break
    return {"candidates": cands, "peak_power_fraction": cands[0]["power_fraction"] if cands else 0.0,
            "n_samples": int(len(angles))}


def cmd_repeat(args):
    os.makedirs(args.out, exist_ok=True)
    cx, cy = args.center
    R = args.radius
    img = load_bgr(args.frame)
    g = load_gray(args.frame)

    # --- SIFT side
    sift = cv2.SIFT_create()
    kps, _ = sift.detectAndCompute(g, None)
    inside, angles, weights = [], [], []
    for k in kps:
        x, y = k.pt
        dx, dy = x - cx, y - cy
        r = np.hypot(dx, dy)
        if r <= R:
            inside.append(k)
            angles.append(np.degrees(np.arctan2(-dy, dx)) % 360.0)  # math convention, y up
            weights.append(k.response)
    sift_res = angular_periodicity(np.array(angles), np.array(weights)) if len(inside) >= 8 else None

    # --- Canny edge pixels along circles 0.6R..1.0R
    med = float(np.median(g))
    low = int(max(0, 0.66 * med)) if med > 1 else 50
    high = int(min(255, 1.33 * med)) if med > 1 else 100
    e = cv2.Canny(g, low, high)
    eang, ew = [], []
    n_theta = 3600
    thetas = np.linspace(0, 2 * np.pi, n_theta, endpoint=False)
    for frac in np.arange(0.6, 1.0001, 0.05):
        r = frac * R
        xs = (cx + r * np.cos(thetas)).round().astype(int)
        ys = (cy - r * np.sin(thetas)).round().astype(int)  # math convention, y up
        ok = (xs >= 0) & (xs < g.shape[1]) & (ys >= 0) & (ys < g.shape[0])
        hit = ok & (e[ys[ok], xs[ok]] > 0)
        eang.extend(np.degrees(thetas[ok][hit]) % 360.0)
        ew.extend([1.0] * int(hit.sum()))
    canny_res = angular_periodicity(np.array(eang), np.array(ew)) if len(eang) >= 16 else None

    def pack(res):
        if res is None:
            return {"candidates": NOT_MEASURED, "peak_power_fraction": NOT_MEASURED,
                    "reason": "too few samples"}
        return res

    stronger = NOT_MEASURED
    s_sift = pack(sift_res)
    s_canny = pack(canny_res)
    if sift_res and canny_res:
        stronger = "sift" if sift_res["peak_power_fraction"] >= canny_res["peak_power_fraction"] else "canny"

    ov = img.copy()
    cv2.circle(ov, (cx, cy), int(round(R)), (0, 255, 0), 1)
    for k in inside:
        cv2.circle(ov, (int(round(k.pt[0])), int(round(k.pt[1]))),
                   max(2, int(round(k.size / 2))), (0, 0, 255), 1)
    cv2.imwrite(os.path.join(args.out, "repeat_overlay.jpg"), ov)

    report = {
        "subcommand": "repeat", "frame": os.path.basename(args.frame),
        "center_px": [cx, cy], "radius_px": R,
        "sift": {**s_sift, "n_keypoints_in_radius": len(inside)},
        "canny": {**s_canny, "n_edge_samples": int(len(eang)),
                  "radii_range": [0.6 * R, 1.0 * R], "canny_low": low, "canny_high": high},
        "stronger": stronger,
    }
    write_json(os.path.join(args.out, "report.json"), report)
    print(json.dumps({"sift_top": s_sift.get("candidates", NOT_MEASURED),
                      "canny_top": s_canny.get("candidates", NOT_MEASURED),
                      "stronger": stronger}))


# --------------------------------------------------------------------- shift
def cmd_shift(args):
    frames = frames_from_glob(args.frames_glob)[:: args.step]
    os.makedirs(args.out, exist_ok=True)
    g0 = load_gray(frames[0])
    roi = None
    if args.roi:
        x0, y0, x1, y1 = args.roi
        roi = (int(x0), int(y0), int(x1), int(y1))
    rows = []
    for i in range(len(frames) - 1):
        a = load_gray(frames[i])
        b = load_gray(frames[i + 1])
        if a.shape != g0.shape:
            rows.append({"a": os.path.basename(frames[i]), "b": os.path.basename(frames[i + 1]),
                         "dx": NOT_MEASURED, "dy": NOT_MEASURED, "response": NOT_MEASURED,
                         "reason": "size mismatch"})
            continue
        if roi:
            a, b = a[roi[1]:roi[3], roi[0]:roi[2]], b[roi[1]:roi[3], roi[0]:roi[2]]
        (dx, dy), resp = cv2.phaseCorrelate(a.astype(np.float32), b.astype(np.float32))
        rows.append({"a": os.path.basename(frames[i]), "b": os.path.basename(frames[i + 1]),
                     "dx": float(dx), "dy": float(dy), "response": float(resp)})
    with open(os.path.join(args.out, "shift_pairs.csv"), "w", newline="") as f:
        wtr = csv.DictWriter(f, fieldnames=["a", "b", "dx", "dy", "response"])
        wtr.writeheader()
        for r in rows:
            wtr.writerow(r)
    dxs = [r["dx"] for r in rows if isinstance(r["dx"], float)]
    dys = [r["dy"] for r in rows if isinstance(r["dy"], float)]
    resps = [r["response"] for r in rows if isinstance(r["response"], float)]
    summary = {}
    if dxs:
        imax = int(np.argmax(np.abs(dxs)))
        summary["max_abs_dx"] = {"value": float(dxs[imax]), "pair": [rows[imax]["a"], rows[imax]["b"]]}
        imax = int(np.argmax(np.abs(dys)))
        summary["max_abs_dy"] = {"value": float(dys[imax]), "pair": [rows[imax]["a"], rows[imax]["b"]]}
        summary["median_response"] = float(np.median(resps))
        summary["n_pairs"] = len(rows)
    else:
        summary = {NOT_MEASURED: "no valid pairs"}
    report = {
        "subcommand": "shift", "glob": args.frames_glob, "step": args.step,
        "roi_px": list(roi) if roi else None, "n_frames": len(frames),
        "pairs": rows, "summary": summary,
    }
    write_json(os.path.join(args.out, "report.json"), report)
    print(json.dumps({"summary": summary}))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("edges", help="Canny edges per frame")
    p.add_argument("frames_glob")
    p.add_argument("--step", type=int, default=6)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_edges)

    p = sub.add_parser("sift", help="SIFT + epipolar + sweep")
    p.add_argument("frames_glob")
    p.add_argument("--step", type=int, default=6)
    p.add_argument("--out", required=True)
    p.add_argument("--fov", type=float, default=60.0)
    p.set_defaults(func=cmd_sift)

    p = sub.add_parser("repeat", help="rotational repetition count")
    p.add_argument("frame")
    p.add_argument("--center", required=True)  # X,Y
    p.add_argument("--radius", type=float, required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_repeat)

    p = sub.add_parser("shift", help="phase correlation shift tracking")
    p.add_argument("frames_glob")
    p.add_argument("--step", type=int, default=1)
    p.add_argument("--roi", required=False)  # X0,Y0,X1,Y1
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_shift)

    args = ap.parse_args()
    if args.cmd == "repeat":
        x, y = args.center.split(",")
        args.center = (int(float(x)), int(float(y)))
    if args.cmd == "shift" and args.roi:
        vals = [float(v) for v in args.roi.split(",")]
        args.roi = vals
    args.func(args)


if __name__ == "__main__":
    main()
