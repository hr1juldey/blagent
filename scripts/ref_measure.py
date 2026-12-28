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


def load_pixels(path, max_side=None):
    im = Image.open(path).convert('RGB')
    if max_side and max(im.size) > max_side:                       # the measurement does not need more than ~0.8 MP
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
    # the texture (28 Dec, second pass): the high-passed luminance (the lighting blobs removed) measured by its
    # autocorrelation (the correlation length: the lag where the correlation has fallen to half, i.e. the scale of the
    # features) and its structure tensor (the streak direction and how coherent it is). The first pass's "spectrum peaks
    # at 3 to 7 cycles" were the lighting, not the texture, and its orientation printed a bin index as radians: fixed.
    g = (srgb_to_linear(rgb) @ np.array([0.2126, 0.7152, 0.0722]))
    gg = g.copy()
    if grid.any():
        gg[grid] = np.median(g[~grid])
    if box is not None:
        x0, y0, x1, y1 = [int(v) for v in box]
        crop = gg[y0:y1, x0:x1]
    else:
        x0 = y0 = 0
        crop = gg
    hp = crop - gaussian_blur(crop, 14.0)
    hp = hp - hp.mean()
    var = (hp ** 2).mean()
    ac = np.real(np.fft.ifft2(np.abs(np.fft.fft2(hp, s=None)) ** 2)) / (hp.size * var + 1e-30)
    ac = np.fft.fftshift(ac)
    cy, cx = np.array(ac.shape) // 2

    def half_lag(profile):
        half = 0.5 * (profile[0])
        for i, v in enumerate(profile):
            if v <= half:
                # linear interpolation between i-1 and i
                return (i - 1) + (profile[i - 1] - half) / (profile[i - 1] - v + 1e-30) if i else float(i)
        return float(len(profile))

    cl_x = half_lag(ac[cy, cx:cx + ac.shape[1] // 2])
    cl_y = half_lag(ac[cy:cy + ac.shape[0] // 2, cx])
    gy, gx = np.gradient(hp)
    Jxx = (gx * gx).mean(); Jyy = (gy * gy).mean(); Jxy = (gx * gy).mean()
    theta = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)            # the gradient's dominant direction (radians, modulo pi)
    coh = float(((Jxx - Jyy) ** 2 + 4 * Jxy ** 2) ** 0.5 / (Jxx + Jyy + 1e-30))
    streak = (np.degrees(theta) + 90.0) % 180.0              # the streaks run across the gradient
    col = grid[y0:y1, x0:x1].mean(0) if grid.size else None
    # the grid pitch (the green lines in the crop): the median spacing of the columns whose green share is high
    pitch_px = None
    if col is not None and (col > 0.25).any():
        idx = np.where(col > 0.25)[0]
        runs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
        ctr = [r.mean() for r in runs if len(r)]
        if len(ctr) > 2:
            pitch_px = float(np.median(np.diff(ctr)))
    out['texture'] = {
        'corr_len_px': [round(float(cl_x), 1), round(float(cl_y), 1)],
        'anisotropy': round(float(max(cl_x, cl_y) / (min(cl_x, cl_y) + 1e-30)), 2),
        'streak_direction_deg': round(float(streak), 1), 'coherence': round(coh, 3),
        'hp_energy_rel': round(float(np.sqrt(var) / (np.sqrt((crop ** 2).mean()) + 1e-30)), 4),
        'grid_pitch_px': round(pitch_px, 1) if pitch_px else None,
    }
    if px_per_m:
        out['mm_per_px'] = round(1000.0 / px_per_m, 2)
        out['corr_len_mm'] = [round(v * 1000.0 / px_per_m, 1) for v in (cl_x, cl_y)]
    return out


def gaussian_blur(a, sigma):
    """Separable gaussian blur in the Fourier domain (no scipy needed)."""
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.fftfreq(w)[None, :]
    k = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * k))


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
