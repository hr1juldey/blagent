"""Q2 prototype: is each side wall where the photo says it is? For src/blagent/smith/silhouette.py."""
import numpy as np
import cv2

AGREE = 0.10        # m: two lines of one wall must peak this close before the wall is moved
RATIO = 0.6         # the model's line has under RATIO x the peak's support -> this line disagrees


def gradients(gray):
    return cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) / 4, cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) / 4


def support(cam, gx, gy, x, z, y0, y1, n=400, th=0.08, tol=2):
    """share of samples on the line (x, y0..y1, z) with a gradient across it within +-tol px"""
    uv = np.array([cam.pixel((x, y, z)) for y in np.linspace(y0, y1, n)])
    t = uv[-1] - uv[0]
    t /= max(np.linalg.norm(t), 1e-9)
    nx, ny = -t[1], t[0]
    hit = m = 0
    for u, v in uv:
        if not (3 <= u < cam.w - 3 and 3 <= v < cam.h - 3):
            continue
        m += 1
        hit += max(abs(gx[b, a] * nx + gy[b, a] * ny) for a, b in
                   ((int(round(u + k * nx)), int(round(v + k * ny))) for k in range(-tol, tol + 1))) >= th
    return hit / m if m >= 40 else 0.0            # under 40 samples in frame: the line says nothing


def wall(cam, gray, x_model, top, back, span=0.30, step=0.01):
    """verdict for one side wall from its floor and ceiling junctions: ok | move | ask"""
    gx, gy = gradients(gray)
    xs = x_model + np.arange(-span, span + step / 2, step)
    lines = []
    for z in (0.0, top):
        sc = np.array([support(cam, gx, gy, x, z, 1.2, back) for x in xs])
        best, here = float(sc.max()), support(cam, gx, gy, x_model, z, 1.2, back)
        if best >= max(np.percentile(sc, 90), 0.4):               # a real peak, not noise
            lines.append((float(xs[int(sc.argmax())]), here < RATIO * best))
    bad = [x for x, disagrees in lines if disagrees]
    if not bad:
        return dict(verdict='ok', x=x_model, conf=1.0 if lines else 0.0, lines=lines)
    if len(bad) == 2 and abs(bad[0] - bad[1]) <= AGREE:
        return dict(verdict='move', x=float(np.mean(bad)), conf=1 - abs(bad[0] - bad[1]) / (2 * AGREE), lines=lines)
    return dict(verdict='ask', x=x_model, conf=0.3, lines=lines)
