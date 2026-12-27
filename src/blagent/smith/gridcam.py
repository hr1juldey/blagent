"""Camera from a viewport floor grid: yaw, pitch, roll, focal length, principal point and height, with no model.

Two vanishing points give the horizon and, with a principal point, the focal length. The principal point is NOT the
frame centre in a screen recording (the 3D viewport is off centre); it is the column at which the grid's cells come
out square, which is also the check that the answer is right. World: Z up, floor z = 0, camera above (0, 0, height),
X along the right-hand vanishing point and Y along the left-hand one. `report['square']` near 1 means trust it."""
import cv2
import numpy as np


def _unit(v):
    return v / np.linalg.norm(v)


class GridCam:
    def __init__(s, f, pp, axes, height):
        s.f, s.pp, s.R, s.height = float(f), np.array(pp, float), np.array(axes, float), float(height)
        s.C = np.array([0.0, 0.0, s.height])

    def dict(s):
        return dict(f=s.f, pp=s.pp.tolist(), axes=s.R.tolist(), height=s.height)

    def ray(s, px):
        return _unit(s.R @ np.r_[(np.array(px, float) - s.pp) / s.f, 1.0])

    def on(s, axis, value, px):
        """the point where the pixel's ray meets the plane axis = value"""
        i, r = 'xyz'.index(axis), s.ray(px)
        t = (value - s.C[i]) / r[i] if abs(r[i]) > 1e-9 else -1.0
        if t <= 0:
            raise ValueError(f'pixel {list(px)} never meets the plane {axis} = {value:.2f}')
        return s.C + t * r

    def height_over(s, foot, px):
        """z at which the vertical line through `foot` passes closest to the pixel's ray"""
        r, up, w = s.ray(px), np.array([0.0, 0.0, 1.0]), foot - s.C
        _, t = np.linalg.solve(np.array([[r @ r, -r @ up], [r @ up, -1.0]]), [w @ r, w @ up])
        return float(foot[2] + t)

    def project(s, point):
        q = s.R.T @ (np.array(point, float) - s.C)
        return s.pp + s.f * q[:2] / q[2]


def segments(image, rect, min_len=30):
    """thin bright lines inside the viewport rect [x0, y0, x1, y1]; the screen-aligned checker is filtered out"""
    x0, y0, x1, y1 = rect
    grey = cv2.cvtColor(image[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    hat = cv2.morphologyEx(cv2.GaussianBlur(grey, (3, 3), 0), cv2.MORPH_TOPHAT,
                           cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    found = cv2.createLineSegmentDetector(0).detect(255 - np.clip(hat.astype(float) * 22, 0, 255).astype(np.uint8))[0]
    if found is None:
        raise ValueError('no lines found: is the floor grid visible inside the rect?')
    s = found.reshape(-1, 4) + [x0, y0, x0, y0]
    d = s[:, 2:] - s[:, :2]
    steep = (np.abs(d[:, 0]) < 0.02 * np.abs(d[:, 1])) | (np.abs(d[:, 1]) < 0.02 * np.abs(d[:, 0]))
    return s[(np.hypot(*d.T) >= min_len) & ~steep]      # screen-aligned segments are UI edges and checker


def _fits(v, seg, degrees=0.8):
    mid, d = (seg[:, :2] + seg[:, 2:]) / 2, seg[:, 2:] - seg[:, :2]
    t = v[:2] - v[2] * mid
    cross = np.abs(d[:, 0] * t[:, 1] - d[:, 1] * t[:, 0])
    return cross / (np.linalg.norm(d, axis=1) * np.linalg.norm(t, axis=1) + 1e-9) < np.sin(np.radians(degrees))


def vanishing_points(seg, size, trials=6000, seed=0):
    """the two strongest line families whose meeting points are finite and near the frame's height band"""
    rng = np.random.default_rng(seed)
    lines = np.cross(np.c_[seg[:, :2], np.ones(len(seg))], np.c_[seg[:, 2:], np.ones(len(seg))])
    weight, left, out = np.linalg.norm(seg[:, 2:] - seg[:, :2], axis=1), np.arange(len(seg)), []
    norm = np.array([[2 / size[0], 0, -1], [0, 2 / size[0], -size[1] / size[0]], [0, 0, 1.0]])
    for _ in range(2):
        best, inliers = 0.0, None
        for _ in range(trials):
            i, j = rng.choice(left, 2, replace=False)
            v = np.cross(lines[i], lines[j])
            if abs(v[2]) < 1e-9 * np.linalg.norm(v):
                continue
            v = v / v[2]
            if not -size[1] < v[1] < 1.5 * size[1] or (out and abs(v[0] - out[0][0]) < 0.3 * size[0]):
                continue
            hit = _fits(v, seg[left])
            if weight[left][hit].sum() > best:
                best, inliers = weight[left][hit].sum(), left[hit]
        if inliers is None or len(inliers) < 4:
            raise ValueError('fewer than two line families: draw the rect over more bare floor')
        rows = lines[inliers] / np.linalg.norm(lines[inliers][:, :2], axis=1)[:, None] * np.sqrt(weight[inliers])[:, None]
        v = np.linalg.inv(norm) @ np.linalg.svd(rows @ np.linalg.inv(norm))[2][-1]
        out.append(v[:2] / v[2])
        left = np.setdiff1d(left, inliers)
    return sorted(out, key=lambda v: v[0])              # left, right


def _axes(left, right, pp):
    f2 = -np.dot(left - pp, right - pp)
    if f2 <= 0:
        return None
    f = np.sqrt(f2)
    ex, ey = _unit(np.r_[(right - pp) / f, 1.0]), _unit(np.r_[(left - pp) / f, 1.0])
    ez = np.cross(ex, ey)
    if ez[1] > 0:                                       # image rows grow downwards: up must point to smaller rows
        ez, ex, ey = -ez, ey, ex
    return f, np.array([ex, ey, ez])


def _period(cam, seg, axis):
    """grid spacing (in camera heights) of one line family, by the strongest periodicity of its offsets"""
    xs, ws = [], []
    for a, b in zip(seg[:, :2], seg[:, 2:]):
        try:
            p, q = cam.on('z', 0.0, a), cam.on('z', 0.0, b)
        except ValueError:
            continue
        d = q - p
        if abs(d[1 - axis]) > 8 * abs(d[axis]):        # this segment runs along the other axis
            xs.append((p[axis] + q[axis]) / 2)
            ws.append(np.hypot(*(b - a)))
    periods = np.linspace(0.08, 0.6, 2600)
    score = np.abs(np.exp(2j * np.pi * np.outer(1 / periods, xs)) @ np.array(ws)) / max(sum(ws), 1e-9)
    return float(periods[score.argmax()]), float(score.max())


def solve(image, rect, cell=1.0, seg=None):
    """(GridCam, report) from a frame and the 3D viewport's rect. cell: metres per grid square."""
    h, w = image.shape[:2]
    seg = segments(image, rect) if seg is None else seg
    left, right = vanishing_points(seg, (w, h))
    cy, best = (rect[1] + rect[3]) / 2, None
    for cx in np.arange(rect[0] + 0.25 * (rect[2] - rect[0]), rect[0] + 0.75 * (rect[2] - rect[0]), 2.0):
        got = _axes(left, right, np.array([cx, cy]))
        if got is None:
            continue
        unit = GridCam(got[0], (cx, cy), got[1], 1.0)
        (a, sa), (b, sb) = _period(unit, seg, 0), _period(unit, seg, 1)
        err = abs(np.log(a / b))
        if best is None or (err, -(sa + sb)) < best[0]:
            best = ((err, -(sa + sb)), unit, (a + b) / 2, a / b, min(sa, sb))
    if best is None:
        raise ValueError('the two vanishing points admit no focal length')
    _, unit, spacing, ratio, strength = best
    cam = GridCam(unit.f, unit.pp, unit.R, cell / spacing)
    return cam, dict(f=round(cam.f, 1), pp=cam.pp.tolist(), height=round(cam.height, 2), square=round(ratio, 3),
                     periodicity=round(strength, 2), left=left.round().tolist(), right=right.round().tolist())
