"""sfm_colmap — COLMAP incremental SfM through pycolmap (the cheat
photogrammetry, done robust): SIFT features, sequential matching,
incremental mapping with bundle adjustment, then the walkthrough
post-processing from triangulate_walkthrough (gravity align, floor
RANSAC, ceiling-anchored scale, plan.png).

Usage:
  uv run python scripts/sfm_colmap.py VIDEO --out DIR [--fps 3] \
      [--width 540] [--ceiling 2.8]
Writes: colmap/ (database, sparse), poses.json, cloud.ply, plan.png,
stats.json
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pycolmap
from PIL import Image, ImageDraw


def extract(video, out, fps, width):
    d = f"{out}/frames"
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.remove(f"{d}/{f}")
    subprocess.run(["ffmpeg", "-v", "error", "-i", video,
                    "-vf", f"fps={fps},scale={width}:-1",
                    d + "/f%04d.png"], check=True)
    return sorted(d + "/" + f for f in os.listdir(d))


def run_sfm(frames, out, overlap=12):
    db_path = f"{out}/colmap.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    image_path = os.path.dirname(frames[0])
    # SIFT extraction + sequential matching through the official
    # pipelines (features, geometric verification, two-view geometry)
    names = [os.path.basename(f) for f in frames]
    pycolmap.extract_features(
        database_path=db_path, image_path=image_path,
        camera_mode=pycolmap.CameraMode.SINGLE,
        image_names=names)
    popts = pycolmap.SequentialPairingOptions()
    popts.overlap = overlap
    pycolmap.match_sequential(database_path=db_path,
                              pairing_options=popts)
    maps = pycolmap.incremental_mapping(
        database_path=db_path, image_path=image_path,
        output_path=f"{out}/sparse")
    return maps


def main():
    video = sys.argv[1]
    out = sys.argv[sys.argv.index("--out") + 1]
    fps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 3
    width = int(sys.argv[sys.argv.index("--width") + 1]) if "--width" in sys.argv else 540
    ceiling_m = float(sys.argv[sys.argv.index("--ceiling") + 1]) if "--ceiling" in sys.argv else 2.8
    os.makedirs(out, exist_ok=True)
    if "--load" in sys.argv:
        frames = sorted(out + "/frames/" + f
                        for f in os.listdir(out + "/frames"))
    else:
        frames = extract(video, out, fps, width)
    print(f"{len(frames)} frames")
    # COLMAP wants the images in a folder; symlink the frames dir as
    # the image path (they already are files under out/frames)
    if "--load" in sys.argv and os.path.isdir(f"{out}/sparse"):
        cands = []
        for sub in sorted(os.listdir(f"{out}/sparse")):
            try:
                rc = pycolmap.Reconstruction(f"{out}/sparse/{sub}")
                cands.append((len(rc.images), rc))
                print(f"  sparse/{sub}: {len(rc.images)} images "
                      f"{len(rc.points3D)} pts")
            except Exception as e:
                print(f"  sparse/{sub}: {e}")
        best = max(cands)[1]
        maps = {"loaded": best}
    else:
        maps = run_sfm(frames, out)
        best = max(maps.values(), key=lambda m: len(m.images))
    print(f"model: {len(best.images)} images registered, "
          f"{len(best.points3D)} points")
    # poses: COLMAP image.cam_from_world = R|t (world -> cam)
    names = sorted(best.images, key=lambda i: best.images[i].name)
    poses = []
    for i in names:
        im = best.images[i]
        cfw = im.cam_from_world()
        R = np.array(cfw.rotation.matrix())
        t = np.array(cfw.translation)
        poses.append({"name": im.name, "R_cw": R.tolist(),
                      "t_cw": t.tolist()})
    pts = np.array([[p.xyz[0], p.xyz[1], p.xyz[2]]
                    for p in best.points3D.values()])
    cols = np.array([[p.color[0], p.color[1], p.color[2]]
                     for p in best.points3D.values()], dtype=np.uint8)
    cams = np.array([np.array(p["t_cw"]) for p in poses])
    Rs = [np.array(p["R_cw"]) for p in poses]

    # ---- gravity from the phone's upright axis (image down = cam +y)
    downs = np.array([R @ np.array([0, 1, 0]) for R in Rs])
    down = -downs.mean(0)
    down /= np.linalg.norm(down)
    z = np.array([0, 0, -1.0])
    v = np.cross(down, z)
    c = float(down @ z)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]],
                   [-v[1], v[0], 0]])
    Rg = np.eye(3) + vx + vx @ vx * (1 / (1 + c)) if np.linalg.norm(v) > 1e-9 \
        else np.eye(3)
    pts_w = (Rg @ pts.T).T
    cams_w = (Rg @ cams.T).T
    Rs_w = [Rg @ R for R in Rs]

    # ---- floor: RANSAC, normal near -Z, lowest big plane
    rng = np.random.default_rng(0)
    thr = 0.02 * np.percentile(np.abs(pts_w - pts_w.mean(0)), 90)
    best_n, best_p, best_cnt = None, None, 0
    for _ in range(800):
        idx = rng.choice(len(pts_w), 3, replace=False)
        p = pts_w[idx]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        if n[2] > 0:
            n = -n
        if n[2] > -0.85:      # must be near-horizontal
            continue
        d = np.abs((pts_w - p[0]) @ n)
        cnt = int((d < max(thr, 0.01)).sum())
        if cnt > best_cnt:
            best_cnt, best_n, best_p = cnt, n, p[0]
    pts_w -= best_p
    cams_w -= best_p
    # ---- ceiling for scale
    heights = pts_w[:, 2]
    top = np.percentile(heights, 98)
    unit_ceiling = float(np.median(heights[heights > top - 0.01]))
    scale = ceiling_m / max(unit_ceiling, 1e-9)
    pts_w *= scale
    cams_w *= scale
    stats = {"images_registered": len(poses), "points": int(len(pts_w)),
             "scale_m_per_unit": scale, "floor_normal": best_n.tolist(),
             "traj_extent_m": np.ptp(cams_w, axis=0).round(2).tolist(),
             "heights_pct": {p: float(np.percentile(heights * scale, p))
                             for p in (5, 50, 95, 99)}}
    print(json.dumps(stats))
    json.dump({"fps": fps, "scale": scale, "R_gravity": Rg.tolist(),
               "floor_point": best_p.tolist(),
               "frames": poses}, open(f"{out}/poses.json", "w"))
    with open(f"{out}/cloud.ply", "w") as f:
        f.write(f"ply\nformat ascii 1.0\nelement vertex {len(pts_w)}\n"
                "property float x\nproperty float y\nproperty float z\n"
                "property uchar red\nproperty uchar green\n"
                "property uchar blue\nend_header\n")
        for (x, y, z_), c in zip(pts_w, cols):
            f.write(f"{x:.4f} {y:.4f} {z_:.4f} {c[0]} {c[1]} {c[2]}\n")
    json.dump(stats, open(f"{out}/stats.json", "w"), indent=1)

    # ---- plan.png
    S = 1000
    xs, ys = pts_w[:, 0], pts_w[:, 1]
    x0_, x1_ = xs.min() - 1, xs.max() + 1
    y0_, y1_ = ys.min() - 1, ys.max() + 1
    sc = S / max(x1_ - x0_, y1_ - y0_)
    px = lambda x, y: ((x - x0_) * sc, S - (y - y0_) * sc)
    im = Image.new("RGB", (S, S), (15, 15, 18))
    d = ImageDraw.Draw(im)
    gx = np.floor(x0_) + 1
    while gx < x1_:
        d.line([px(gx, y0_), px(gx, y1_)], fill=(40, 40, 48))
        gx += 1
    gy = np.floor(y0_) + 1
    while gy < y1_:
        d.line([px(x0_, gy), px(x1_, gy)], fill=(40, 40, 48))
        gy += 1
    # near-floor points (0..0.1 m) = footprint; wall points = edges
    for (x, y, z_), c in zip(pts_w, cols):
        if 0 <= z_ < 0.15:
            d.point(px(x, y), fill=(200, 200, 190))
    for (x, y, z_), c in zip(pts_w, cols):
        if 0.8 < z_ < 1.6:
            d.point(px(x, y), fill=(int(c[0]) // 2 + 20,
                                    int(c[1]) // 2 + 20,
                                    int(c[2]) // 2 + 40))
    tr = [px(x, y) for x, y in cams_w[:, :2]]
    d.line(tr, fill=(255, 90, 60), width=3)
    for i, (x, y) in enumerate(tr):
        if i % 20 == 0:
            d.ellipse([x - 5, y - 5, x + 5, y + 5],
                      outline=(255, 220, 80), width=2)
            d.text((x + 7, y - 7), f"{i}", fill=(255, 220, 80))
    im.save(f"{out}/plan.png")
    print("plan written")


if __name__ == "__main__":
    main()
