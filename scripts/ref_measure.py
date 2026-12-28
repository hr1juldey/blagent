"""Reference measurement (28 Dec 2026): a reference crop -> the numbers a claim carries, MEASURED.

The subsystem (the owner, 28 Dec): the materials are derived, not authored by eye. A reference (the house video's frame, a
crop of the asset) is measured: the colours and their coverages, the value spread, the micro-detail energy, the feature
size and the anisotropy (grain). The geometry's own attributes say where a layer goes (matclaim's attribute fields: grain
axis, wear, deposit, exposure); matclaim compiles the claim into nodes; matlight fits rough and metal against renders.
The render in render mode (Cycles or EEVEE), compared with the reference, is the verdict.

CLI:  .venv/bin/python scripts/ref_measure.py <image> [--box x0,y0,x1,y1] [--px-per-m S]
"""
import json
import sys

import numpy as np
from PIL import Image


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * (c ** (1 / 2.4)) - 0.055)


def hex_of(lin, prefix='#'):
    s = (linear_to_srgb(lin) * 255.0 + 0.5).astype(int)
    return prefix + ''.join('%02x' % int(v) for v in s)


def load_pixels(path, max_side=900):
    im = Image.open(path).convert('RGB')
    if max(im.size) > max_side:                       # the measurement does not need more than ~0.8 MP
        k = max_side / max(im.size)
        im = im.resize((int(im.size[0] * k), int(im.size[1] * k)), Image.LANCZOS)
    return np.asarray(im, dtype=np.float64) / 255.0   # sRGB 0..1, H x W x 3


def mask_overlays(rgb):
    """The reference crops carry a bright green coordinate grid (drawn over the asset): a pixel is grid when green
    dominates both other channels by a wide margin. The checkerboard background of a screenshot is grey and alternates
    dark/darker; it is excluded by the caller's box."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    grid = (g > 0.22) & (g > 1.35 * np.maximum(r, b))
    return grid


def kmeans_points(x, k=3, iters=30):
    """Deterministic k-means in linear RGB: init at luminance percentiles, Lloyd iterations."""
    lum = x @ np.array([0.2126, 0.7152, 0.0722])
    order = np.argsort(lum)
    cent = np.stack([x[order[int((i + 0.5) / k * (len(x) - 1))]] for i in range(k)])
    lab = np.zeros(len(x), dtype=int)
    for _ in range(iters):
        d = ((x[:, None, :] - cent[None, :, :]) ** 2).sum(-1)
        new = d.argmin(1)
        if (new == lab).all():
            break
        lab = new
        for j in range(k):
            m = lab == j
            if m.any():
                cent[j] = x[m].mean(0)
    counts = np.bincount(lab, minlength=k) / len(x)
    return cent, counts, lab


def measure(path, box=None, px_per_m=None, k=3):
    rgb = load_pixels(path)
    H, W = rgb.shape[:2]
    grid = mask_overlays(rgb)
    keep = ~grid
    if box is not None:
        x0, y0, x1, y1 = [int(v) for v in box]
        m = np.zeros((H, W), dtype=bool)
        m[y0:y1, x0:x1] = True
        keep &= m
    px = srgb_to_linear(rgb[keep])                    # N x 3 linear
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    cent, cov, lab = kmeans_points(px, k=k)
    order = np.argsort(cent @ np.array([0.2126, 0.7152, 0.0722]))
    cent = cent[order]; cov = cov[order]
    q = np.percentile(lum, [5, 25, 50, 75, 95])
    out = {
        'file': str(path), 'size': [W, H], 'box': box, 'kept_pixels': int(keep.sum()),
        'clusters': [{'hex': hex_of(c), 'linear': [round(float(v), 4) for v in c], 'coverage': round(float(v), 3)} for c, v in zip(cent, cov)],
        'lum_p05_p25_p50_p75_p95': [round(float(v), 4) for v in q],
    }
    # the micro-detail: the high-pass energy relative to the local mean (grey of the kept region, 2D on a full frame with the
    # grid replaced by the local mean so the lines do not add energy)
    g = (srgb_to_linear(rgb) @ np.array([0.2126, 0.7152, 0.0722]))
    gg = g.copy()
    if grid.any():
        gg[grid] = np.median(g[~grid])
    if box is not None:
        x0, y0, x1, y1 = [int(v) for v in box]
        crop = gg[y0:y1, x0:x1]
    else:
        crop = gg
    crop = crop - crop.mean()
    F = np.fft.fftshift(np.abs(np.fft.fft2(crop)) ** 2)
    yy, xx = np.indices(F.shape)                       # the shifted frequency coordinates (odd sizes included)
    r = np.hypot(yy - F.shape[0] // 2, xx - F.shape[1] // 2)
    rad = r.astype(int)
    prof = np.bincount(rad.ravel(), F.ravel()) / np.maximum(1, np.bincount(rad.ravel()))
    f0 = 3
    prof[:f0] = 0
    top = np.argsort(prof)[-5:][::-1]
    out['spectrum_peaks_cycles'] = [[int(t), round(float(prof[t] / (prof[f0:].mean() + 1e-30)), 1)] for t in top]
    if px_per_m:
        out['feature_sizes_m'] = [round(float(v) / px_per_m, 3) for v in top[:3]]
    # anisotropy: energy in a directional band (8 orientations of the |gradient| structure tensor on the crop)
    gy, gx = np.gradient(crop)
    s = np.hypot(gx, gy)
    ang = np.arctan2(gy, gx) % np.pi
    hist = np.histogram(ang, bins=18, range=(0, np.pi), weights=s)[0]
    hist = hist / (hist.sum() + 1e-30)
    out['gradient_orientation_peak'] = {'deg': round(float(np.degrees(np.argmax(hist)) + 5), 1), 'share': round(float(hist.max()), 3)}
    out['detail_energy'] = round(float(np.sqrt((crop ** 2).mean()) / (np.sqrt((gg ** 2).mean()) + 1e-30)), 4)
    return out


if __name__ == '__main__':
    p = sys.argv[1]
    kw = {}
    for i, a in enumerate(sys.argv):
        if a == '--box':
            kw['box'] = [int(v) for v in sys.argv[i + 1].split(',')]
        if a == '--px-per-m':
            kw['px_per_m'] = float(sys.argv[i + 1])
    m = measure(p, **kw)
    print(json.dumps(m, indent=1))
