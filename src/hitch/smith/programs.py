"""The 'program' step of the smith (owner's word, 2 Jan 2027: program vision is a native Hitch feature).

Rule (code-vision-model.com, "Coding Agents Are State-of-the-Art Computer Vision Models"): for one footage and one
task the agent writes a program made of a task-specific measurement, classical operations (pyramidal Lucas-Kanade,
phase correlation, splines, dynamic programming) and scene values written into the program; no training, no learned
predictor. Running the program yields the prediction. Hitch runs it in its own process (it cannot hurt the smith),
keeps the program and the artifact as evidence, and scores the artifact against the truth when there is one.

Artifacts: trajectory.npy (one value or xyz per frame, the camera's path), depth.npy (AbsRel against truth),
masks.npz (boolean arrays, IoU). The program gets argv[1] = the footage folder and argv[2] = the artifact path.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
import numpy as np

from hitch.smith import ledger

ARTIFACTS = {'trajectory': 'trajectory.npy', 'depth': 'depth.npy', 'masks': 'masks.npz'}


def run_program(path, footage, out, timeout: int = 900, cwd=None) -> dict:
    """Run an agent-written program on the footage folder. Returns exit code, stdout/stderr tails, the artifact.
    The program is run with this interpreter, in a subprocess, with a timeout; it is never imported."""
    path, footage, out = Path(path), Path(footage), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    kind = next((k for k, v in ARTIFACTS.items() if v in path.read_text()), 'trajectory')
    artifact = out / ARTIFACTS[kind]
    t0 = time.time()
    p = subprocess.run([sys.executable, str(path), str(footage), str(artifact)], capture_output=True, text=True,
                       timeout=timeout, cwd=str(cwd or out))
    return {'exit_code': p.returncode, 'seconds': round(time.time() - t0, 2), 'kind': kind,
            'artifact': str(artifact) if artifact.exists() else None,
            'stdout': p.stdout[-2000:], 'stderr': p.stderr[-2000:]}


def _align_ate(pred, truth):
    """Similarity alignment (rotation, scale, translation; Umeyama) of a 2-D path onto the truth's principal
    plane. Returns the centred ATE_RMSE, the truth's path length and their ratio (the unit-free reading)."""
    p = np.asarray(pred, float).reshape(len(pred), -1)[:, :2]
    t = np.asarray(truth, float).reshape(len(truth), -1)
    n = min(len(p), len(t))
    p, t = p[:n] - p[:n].mean(0), t[:n] - t[:n].mean(0)
    # the truth's principal plane: its two largest-variance directions
    _, _, vt = np.linalg.svd(t, full_matrices=False)
    t2 = t @ vt[:2].T
    # Umeyama: p -> t2
    cp, ct = p.mean(0), t2.mean(0)
    pc, tc = p - cp, t2 - ct
    cov = tc.T @ pc / n
    u, s, vth = np.linalg.svd(cov)
    d = np.sign(np.linalg.det(u @ vth))
    D = np.diag([1, d])
    r = u @ D @ vth
    var = (pc ** 2).sum() / n
    scale = s @ np.diag([1, d]).diagonal() / var if var > 0 else 1.0
    aligned = scale * pc @ r.T + ct
    ate = float(np.sqrt(((aligned - t2) ** 2).sum(1).mean()))
    length = float(np.linalg.norm(np.diff(t2, axis=0), axis=1).sum())
    return {'ate': ate, 'path_length': length, 'relative': ate / length if length else float('inf')}


def score(kind: str, pred, truth):
    """trajectory: ATE after centring (same frame) or, with a 3-D truth, after similarity alignment onto its
    principal plane (a dict: ate, path_length, relative); depth: AbsRel; masks: mean IoU."""
    if kind == 'trajectory':
        if np.asarray(truth).reshape(len(truth), -1).shape[1] >= 3:
            return _align_ate(pred, truth)
        p, t = np.asarray(pred, float).reshape(len(pred), -1), np.asarray(truth, float).reshape(len(truth), -1)
        n = min(len(p), len(t))
        p, t = p[:n] - p[:n].mean(0), t[:n] - t[:n].mean(0)
        return float(np.sqrt(((p - t) ** 2).sum(1).mean()))
    if kind == 'depth':
        p, t = np.asarray(pred, float), np.asarray(truth, float)
        return float(np.mean(np.abs(p - t) / np.maximum(np.abs(t), 1e-6)))
    if kind == 'masks':
        p, t = np.asarray(pred, bool), np.asarray(truth, bool)
        return float((p & t).sum() / max((p | t).sum(), 1))
    raise ValueError(kind)


def step(kind: str, path, footage, out, truth=None, timeout: int = 900) -> dict:
    """One ledger row for a program step: the kind, seconds, exit code, the score when a truth is given. The line:
    the actor is qwen4-local (the program writer, spec section 6) and the status is read from the exit code."""
    r = run_program(path, footage, out, timeout)
    row = {'step': 'program', 'kind': kind, 'seconds': r['seconds'], 'exit_code': r['exit_code'],
           'program': str(path), 'artifact': r['artifact'],
           'actor': 'qwen4-local', 'status': 'ok' if r['exit_code'] == 0 else 'failed'}
    if r['exit_code'] == 0 and r['artifact'] is not None and truth is not None:
        a = np.load(r['artifact'], allow_pickle=False)
        row['score'] = round(score(kind, a, truth), 5)
    if r['exit_code'] != 0:
        row['error'] = r['stderr'][-300:]
    return ledger.validate(row)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('kind', choices=sorted(ARTIFACTS))
    ap.add_argument('program', type=Path)
    ap.add_argument('--footage', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--truth', type=Path, help='npy or npz with the truth, to score')
    ap.add_argument('--timeout', type=int, default=900)
    a = ap.parse_args()
    truth = np.load(a.truth, allow_pickle=False) if a.truth else None
    print(json.dumps(step(a.kind, a.program, a.footage, a.out, truth, a.timeout), indent=1))


def self_score(trajectory, footage, margin: int = 80, stride: int = 1) -> dict:
    """The validation a program path has when no reference exists (Room.mp4, 2 Jan 2027): warp frame t+1 by the
    predicted step and compare the mean absolute gray difference with the unwarped one, on a central crop.
    explained = 1 - warped / unwarped; helps = the share of frames where the warp lowers the difference."""
    import cv2
    files = sorted(Path(footage).glob('*.png'))[::stride]
    tr = np.asarray(trajectory, float).reshape(-1, 2) if np.asarray(trajectory).ndim == 2 and np.asarray(trajectory).shape[1] >= 2 \
        else np.hstack([np.asarray(trajectory, float).reshape(-1, 1), np.zeros((len(trajectory), 1))])
    steps = np.diff(tr, axis=0)
    raw, exp, signs = [], [], []
    for i, (a, b) in enumerate(zip(files, files[1:])):
        if i >= len(steps):
            break
        ga = cv2.imread(str(a), 0).astype(np.float32)
        gb = cv2.imread(str(b), 0).astype(np.float32)
        h, w = ga.shape
        m = min(margin, h // 4, w // 4)
        bw = cv2.warpAffine(gb, np.float32([[1, 0, -steps[i, 0]], [0, 1, -steps[i, 1]]]), (w, h))
        bw2 = cv2.warpAffine(gb, np.float32([[1, 0, steps[i, 0]], [0, 1, steps[i, 1]]]), (w, h))   # the other sign convention
        raw.append(np.abs(ga[m:h - m, m:w - m] - gb[m:h - m, m:w - m]).mean())
        e1 = np.abs(ga[m:h - m, m:w - m] - bw[m:h - m, m:w - m]).mean()
        e2 = np.abs(ga[m:h - m, m:w - m] - bw2[m:h - m, m:w - m]).mean()
        signs.append(1 if e2 < e1 else 0)
        exp.append(min(e1, e2))
    raw, exp, signs = np.array(raw), np.array(exp), np.array(signs, bool)
    return {'frames': int(len(raw)), 'unwarped': float(raw.mean()), 'warped': float(exp.mean()),
            'explained': float(1 - exp.mean() / raw.mean()) if raw.mean() else 0.0,
            'helps': float((exp < raw).mean()) if len(raw) else 0.0,
            'sign_flips': int((signs[1:] != signs[:-1]).sum()) if len(signs) > 1 else 0}
