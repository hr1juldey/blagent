"""One command per video: frames at 10 fps, the learned observation, the gate report.

The owner's ruling (2 Jan 2027): a new video costs one command and no thinking.

  uv run python -m hitch.smith.observe VIDEO [--fps 10] [--out DIR]

1. ffmpeg lays the frames at `--fps` into OUT/frames (a rerun after an alignment change skips
   this: the frames manifest OUT/frames.json matches by video, mtime and fps).
2. The model (MAP-Anything) lives in OpenSceneAnything's venv, so the step runs there as a
   subprocess (`hitch.smith.observe_learned`), under the keeper's GPU handoff: the card is
   acquired for the mapanything tenant (Magnitude is evicted by the acquire), and released with
   the safe stance after. One GPU user at a time. The chunk cache under OUT/chunks makes a rerun
   after an alignment change cost seconds.
3. OUT/cameras.json and OUT/points.npz land in OSA's convention; the gate report prints ONE line
   on stdout saying whether the path held, and the numbers live in OUT/gate.json.

Cost on the card: 7.5 s per 32 frames at 10 fps (a 3.6 min video is 12 min; a 30 min walk 1.7 h).
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np

from .card import CardBusy, KEEPER

# The gate's named thresholds (provisional 2 Jan 2027: the stitching and the closure are tuned
# over the next videos; a threshold moves only with a measured run beside it).
RESIDUAL_MAX_M = 0.05     # worst per-chunk overlap residual (metres) the path may carry
LOOP_GAP_MAX_M = 0.10     # loop gap after closing (metres)
JUMPS_MAX = 0             # trajectory jumps (speed > 6x the median) a held path may contain
JUMP_MIN_M = 0.5          # a step smaller than this between frames is never a jump

OSA_ROOT = pathlib.Path(os.environ.get("HITCH_OSA_ROOT",
                                       "/home/riju279/Documents/code/OpenSceneAnything"))


def extract_frames(video, root, fps=10):
    """ffmpeg lays numbered frames into root/frames and root/frames.json carries {name, t, path}.

    A manifest matching the video's path, mtime and fps with every frame on disk is reused, so
    the one command can be rerun after an alignment change without re-reading the video."""
    import cv2
    video, root = pathlib.Path(video), pathlib.Path(root)
    fdir = root / "frames"
    man = root / "frames.json"
    if man.exists():
        old = json.loads(man.read_text())
        names = [f["name"] for f in old["frames"]]
        if (old["video"] == str(video.resolve()) and old["mtime"] == video.stat().st_mtime
                and old["fps"] == fps and all((fdir / n).exists() for n in names)):
            return old["frames"]
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not on PATH; it lays the frames")
    fdir.mkdir(parents=True, exist_ok=True)
    for old in fdir.iterdir():                     # a rebuild never mixes two extractions
        old.unlink()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
                    "-vf", f"fps={fps}", "-q:v", "2", str(fdir / "%05d.jpg")], check=True)
    frames = []
    for i, p in enumerate(sorted(fdir.glob("*.jpg"))):
        img = cv2.imread(str(p))
        if img is None:
            raise RuntimeError(f"ffmpeg wrote an unreadable frame: {p}")
        frames.append({"name": p.name, "t": round(i / fps, 4), "path": str(p)})
    if len(frames) < 3:
        raise RuntimeError(f"only {len(frames)} frames came out of {video}")
    man.write_text(json.dumps({"video": str(video.resolve()), "mtime": video.stat().st_mtime,
                               "fps": fps, "frames": frames}))
    return frames


def osa_runner(root, scale="metric", chunk=24, overlap=4, device="cuda", close=True):
    """the default runner: observe_learned in OSA's venv, where mapanything lives."""
    root = pathlib.Path(root)
    cmd = [str(OSA_ROOT / ".venv" / "bin" / "python"), "-m", "hitch.smith.observe_learned",
           str(root.resolve()), "--scale", scale, "--chunk", str(chunk), "--overlap", str(overlap),
           "--device", device] + ([] if close else ["--no-close"])
    src = pathlib.Path(__file__).resolve().parents[2]          # this repo's src/ on OSA's PYTHONPATH
    env = dict(os.environ)
    env["PYTHONPATH"] = str(src) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    def runner(root_, frames, log):
        r = subprocess.run(cmd, cwd=str(OSA_ROOT), env=env)
        if r.returncode != 0:
            raise RuntimeError(f"observe_learned failed with exit {r.returncode} (see its log above)")

    return runner


def gate(cameras, points_path, manifest):
    """The gate report from a run's files. It can fail: the cause names what broke the path."""
    d = cameras["diagnostics"]
    views = cameras["views"]
    C = np.array([v["c2w"] for v in views])[:, :3, 3]
    t = np.array([float(v["t"]) for v in views])
    step = np.linalg.norm(np.diff(C, axis=0), axis=1)
    med = float(np.median(step)) + 1e-12
    jumps = [views[i + 1]["name"] for i in np.where((step > 6 * med) & (step > JUMP_MIN_M))[0]]
    vram = [c.get("vram_gib") for c in manifest.values() if c.get("vram_gib") is not None]
    align = d.get("chunk_alignment") or []
    g = {
        "registered": d["registered"], "total": d["total"],
        "seconds": d.get("seconds"),
        "peak_vram_gib": max(vram) if vram else None,
        "residual_median_m": max((a["median"] for a in align), default=None),
        "residual_max_m": max((a["max"] for a in align), default=None),
        "jumps": jumps,
        "path_length_m": round(float(step.sum()), 3),
        "path_seconds": round(float(t[-1] - t[0]), 3),
        "loop_gap_before_m": (d.get("loop") or {}).get("before_m"),
        "loop_gap_after_m": (d.get("loop") or {}).get("after_m"),
        "K": cameras["K"],
        "points": int(np.load(points_path)["xyz"].shape[0]),
        "thresholds": {"residual_max_m": RESIDUAL_MAX_M, "loop_gap_after_m": LOOP_GAP_MAX_M,
                       "jumps_max": JUMPS_MAX},
    }
    fails = []
    if g["registered"] != g["total"]:
        fails.append(f"registered {g['registered']}/{g['total']}")
    if g["residual_max_m"] is not None and g["residual_max_m"] > RESIDUAL_MAX_M:
        fails.append(f"residual max {g['residual_max_m']} m over {RESIDUAL_MAX_M}")
    if len(jumps) > JUMPS_MAX:
        fails.append(f"jump at {', '.join(jumps[:3])}")
    after = g["loop_gap_after_m"]
    if after is not None and after > LOOP_GAP_MAX_M:
        fails.append(f"loop gap {after} m over {LOOP_GAP_MAX_M}")
    g["verdict"] = "broke" if fails else "held"
    g["cause"] = "; ".join(fails)
    return g


def _one_line(g):
    fx = g["K"][0][0] if g["K"] else None
    loop = g["loop_gap_after_m"]
    return (f"observe: PATH {g['verdict'].upper()} registered {g['registered']}/{g['total']}, "
            f"{g['seconds']} s, peak {g['peak_vram_gib']} GiB, residual "
            f"med {g['residual_median_m']} max {g['residual_max_m']} m, jumps {len(g['jumps'])}, "
            f"path {g['path_length_m']} m / {g['path_seconds']} s, loop {loop} m, "
            f"fx {fx}, points {g['points']}"
            + (f" — {g['cause']}" if g["cause"] else ""))


def main(argv=None, runner=None, keeper=None):
    """`uv run python -m hitch.smith.observe VIDEO [--fps 10] [--out DIR]` — one command, no thinking."""
    import argparse
    ap = argparse.ArgumentParser(
        prog="uv run python -m hitch.smith.observe",
        description="Frames at 10 fps, MAP-Anything (OSA's venv, keeper's GPU handoff), cameras.json "
                    "+ points.npz, and a gate report (gate.json) saying in one line whether the path held.")
    ap.add_argument("video")
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--out", default=None, help="default out/observe/<video stem>")
    ap.add_argument("--scale", default="umeyama", choices=["metric", "umeyama"],
                    help="umeyama fits each chunk's scale (measured on the room: the model's metric scale wanders 0.13 to 1.07 a chunk)")
    ap.add_argument("--chunk", type=int, default=None, help="views a chunk (HITCH_CHUNK; default 32, measured 6.7 GB)")
    ap.add_argument("--overlap", type=int, default=None, help="shared views (HITCH_OVERLAP; default a quarter of the chunk)")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--no-close", action="store_true")
    a = ap.parse_args(argv)
    from .observe_learned import chunking           # the chunking in one place (arguments, environment, measured default)
    a.chunk, a.overlap = chunking(a.chunk, a.overlap)
    video = pathlib.Path(a.video)
    if not video.exists():
        print(f"observe: no such video {video}", file=sys.stderr)
        return 2
    root = pathlib.Path(a.out or pathlib.Path("out") / "observe" / video.stem)
    root.mkdir(parents=True, exist_ok=True)
    frames = extract_frames(video, root, fps=a.fps)
    k = keeper or KEEPER
    try:
        lease = k.acquire("mapanything", need="gpu")
    except CardBusy as e:
        print(f"observe: the card is busy ({e}); nothing ran", file=sys.stderr)
        return 2
    try:
        run = runner or osa_runner(root, scale=a.scale, chunk=a.chunk, overlap=a.overlap,
                                   device=a.device, close=not a.no_close)
        run(root, frames, print)
    finally:
        k.safe()
        k.release(lease)
    cams = json.loads((root / "cameras.json").read_text())
    g = gate(cams, root / "points.npz", json.loads((root / "chunks" / "manifest.json").read_text()))
    (root / "gate.json").write_text(json.dumps(g, indent=1))
    print(_one_line(g))
    return 0 if g["verdict"] == "held" else 1


if __name__ == "__main__":
    sys.exit(main())
