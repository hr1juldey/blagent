"""Material judge and descent (pure numpy and Pillow, no bpy): the six pixel bands of a crop, their errors against
the photo's bands, and the step table that turns one band's error into one slider's move. The bands are chosen so
that each one is owned by one slider group (section 7.1 of docs/research/MATERIAL_REALISM_2026-12-23.md); the
descent is coordinate descent on that ownership, with a hill-climb round for the coupled pairs."""
from __future__ import annotations

import numpy as np
from PIL import Image

# band -> (threshold, [(slider, sign), ...])  sign +1: raising the slider raises the band. The sliders are tried in
# order; the first one not pinned at its limit, in the direction the error asks for, moves. That is the built Jacobian.
BANDS = {
    "lum_p50": (0.08, [("value", +1)]),             # exposure is fixed first from the whole crop; after that, the colour's value
    "lum_p5": (0.05, [("grime", -1), ("gloss_loss", -1), ("halo", +1), ("grunge_med", +1)]),   # darker grime, the halo and a duller surface lower the dark percentile
    "lum_p95": (0.05, [("gloss_loss", -1), ("roughness_base", -1), ("fade", +1)]),   # rougher surface, dimmer highlights
    "mean_sat": (0.05, [("fade", -1), ("value", -1), ("sat", +1), ("roughness_base", -1)]),   # chalk desaturates; the base saturation is the reserve; a rougher metal
    "mean_hue": (0.02, [("hue", +1)]),          # the circular hue distance, in turns; the hue slider owns it
    "hi_frac": (0.005, [("gloss_loss", -1), ("roughness_base", -1), ("value", -1), ("edge_wear", +1), ("wear_lighten", -1)]),   # the chips add bright pixels
    "lo_frac": (0.01, [("grime", +1), ("value", -1), ("grunge_med", +1), ("grunge_large", +1)]),   # the fraction below 0.05 grows with grime
    "band_2": (1.0, [("weight_mm", +1), ("bump_mm", +1), ("grunge_fine", +1)]),   # texture energy at 2 px (millimetre band), compared as a ratio
    "band_16": (1.0, [("weight_cm", +1), ("grunge_med", +1), ("bump_med", +1)]),   # 16 px (centimetre band)
    "band_128": (1.0, [("weight_m", +1), ("grunge_large", +1), ("var_amount", +1)]),   # 128 px (metre band)
    "spec_frac": (0.03, [("roughness_base", +1), ("gloss_loss", +1), ("edge_wear", +1)]),   # the highlight's area: white, desaturated, above the
    # median. A dielectric's specular is white, so this is the lobe seen directly: rougher (alpha = r^2 up) spreads it.
    # Read with lum_p95 (the lobe's peak, down as alpha rises): if they disagree the key's size is wrong, not the material.
}
ALPHA_SLIDERS = ("roughness_base", "roughness", "coat_roughness")   # stepped in GGX alpha (r squared), where the lobe is linear
LUM = lambda a: 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def _sat(a):
    mx, mn = a.max(2), a.min(2)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)


def _band_std(lum, px):
    """Energy left after removing the structure larger than px: std of (image minus box-blurred image)."""
    k = max(2 * px + 1, 3)
    pad = k // 2
    p = np.pad(lum, pad, mode="edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    H, W = lum.shape
    s = c[k:k + H, k:k + W] - c[0:H, k:k + W] - c[k:k + H, 0:W] + c[0:H, 0:W]
    blur = s / (k * k)
    return float(np.std(lum - blur))


def _hue(a):
    mx, mn = a.max(2), a.min(2)
    d = mx - mn + 1e-9
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0


def mean_hue(a, min_sat=0.35):
    """Circular mean hue of the pixels that carry colour (turns, 0..1)."""
    sat = _sat(a)
    m = (sat > min_sat) * (a.max(2) > 0.15)
    if m.sum() < 20:
        return 0.6
    ang = _hue(a)[m] * 2 * np.pi
    return float((np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) / (2 * np.pi)) % 1.0)


def bands(img) -> dict:
    a = np.asarray(img.convert("RGB")).astype(float) / 255.0
    lum = LUM(a)
    p5, p50, p95 = np.percentile(lum, [5, 50, 95])
    sat = _sat(a)
    spec = (sat < 0.5 * float(np.median(sat))) * (lum > p50)        # the highlight: paler than half the crop's typical saturation
    return {
        "lum_p5": float(p5), "lum_p50": float(p50), "lum_p95": float(p95),
        "mean_sat": float(sat.mean()), "mean_hue": mean_hue(a),
        "hi_frac": float((lum > 0.95).mean()), "lo_frac": float((lum < 0.05).mean()),
        "band_2": _band_std(lum, 1), "band_16": _band_std(lum, 8), "band_128": _band_std(lum, 64),
        "spec_frac": float(spec.mean()),
    }


def errors(photo: dict, render: dict) -> dict:
    """Normalised error per band: (render - photo) / threshold. Inside +-1 is a pass. The three texture bands are
    log ratios (a doubling of energy is one unit), so a 2x error is +-1, matching their threshold of 2x."""
    out = {}
    for k, (thr, _sliders) in BANDS.items():
        if k not in photo or k not in render:                   # records written before a band existed stay readable
            continue
        if k.startswith("band_"):
            out[k] = float(np.log2(max(render[k], 1e-6) / max(photo[k], 1e-6)))
        elif k == "mean_hue":
            d = render[k] - photo[k]                                 # the short way around the circle
            d = d - round(d)
            out[k] = float(d / thr)
        else:
            out[k] = float((render[k] - photo[k]) / thr)
    return out


def worst(err: dict) -> tuple:
    k = max(err, key=lambda k: abs(err[k]))
    return k, err[k]


def step(err: dict, params: dict, ranges: dict, gain=0.5, min_move=0.05) -> tuple:
    """One coordinate-descent move on the worst band. Returns (param, new_value, band).
    The band is too high (e > 0): a +1 slider goes down, a -1 slider goes up. The move is proportional to the
    error, never below min_move of the slider's range, never more than the whole range. A slider pinned at its
    limit in that direction is skipped for the band's next one; None when every slider is pinned."""
    band, e = worst(err)
    for slider, sign in BANDS[band][1]:
        if slider not in params:
            continue
        lo, hi = ranges[slider]
        mag = float(np.clip(gain * abs(e), min_move, 0.3))         # never more than 30 percent of a range in one step
        if slider in ALPHA_SLIDERS:                                 # the lobe is linear in alpha = r^2, so step there
            alpha = float(np.clip(params[slider], lo, hi)) ** 2
            new = float(np.sqrt(np.clip(alpha - np.sign(e) * sign * mag * (hi * hi - lo * lo), lo * lo, hi * hi)))
        else:
            new = float(np.clip(params[slider] - np.sign(e) * sign * mag * (hi - lo), lo, hi))
        if abs(new - params[slider]) > 1e-9:
            return slider, new, band
    return None, params, band


def neutral_rgb(img, max_sat=0.15, min_lum=0.6, min_pixels=30):
    """The photo's white: the median RGB of the crop's bright, nearly unsaturated pixels (a white label, white paint,
    or a dielectric's specular, which is the light's own colour). Normalised so its brightest channel is 1: this is
    the illuminant times the camera's white balance, the colour the judge's key must carry. None when the crop has
    no such pixels (then the key stays neutral and the profile says the light colour was assumed)."""
    a = np.asarray(img.convert("RGB")).astype(float) / 255.0
    sat, lum = _sat(a), LUM(a)
    m = (sat < max_sat) * (lum > min_lum)
    if m.sum() < min_pixels:
        return None
    med = np.median(a[m], axis=0)
    return tuple(float(v) for v in med / max(med.max(), 1e-6))


def sensitivity(cands, tile_bands, ranges, blind_below=0.5):
    """Which sliders can the bands see? A least-squares line per band over the wall's candidates: the band as a
    function of each slider's offset from the candidates' centre, in units of its full range. Returned per band in
    threshold units (a coefficient of 1 = moving the slider across its whole range moves the band by one threshold).
    `blind` lists the sliders no band moves by more than blind_below thresholds across their range: not identifiable
    under this crop and this rig, they stay at the class prior and the profile says so."""
    keys = [k for k in cands[0] if k in ranges]
    X = np.array([[c[k] for k in keys] for c in cands], dtype=float)
    centre = X.mean(0)
    span = np.array([ranges[k][1] - ranges[k][0] for k in keys])
    Xn = (X - centre) / np.where(span > 0, span, 1.0)
    Y = np.array([[tb[b] for b in tile_bands[0]] for tb in tile_bands], dtype=float)
    Xa = np.hstack([np.ones((len(Xn), 1)), Xn])
    coef, *_ = np.linalg.lstsq(Xa, Y, rcond=None)
    out = {}
    for j, b in enumerate(tile_bands[0]):
        thr = BANDS[b][0] if not b.startswith("band_") else 1.0
        out[b] = {k: float(coef[i + 1, j] / thr) for i, k in enumerate(keys)}
    reach = {k: max(abs(out[b][k]) for b in out) for k in keys}
    blind = sorted(k for k in keys if reach[k] < blind_below)
    return out, blind


WALL_BANDS = ("mean_sat", "band_2", "band_16", "band_128")   # the bands a flat tile can judge: colour and texture, not light


def total(err: dict, bands=None) -> float:
    return float(sum(max(abs(err[k]) - 1.0, 0.0) for k in (bands or err)))


def passed(err: dict) -> bool:
    return all(abs(v) <= 1.0 for v in err.values())


def load(path, box=None):
    im = Image.open(path).convert("RGB")
    return im.crop(box) if box else im


def candidates_hill(params: dict, ranges: dict, n=50, seed=0):
    """The paper's inner kernel: log-uniform scale steps, small colour steps, normal steps elsewhere; one to three
    sliders touched per candidate. The keep-worse policy (5 percent) is the caller's, at selection time."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        p = dict(params)
        for _k in range(int(rng.integers(1, 4))):
            k = str(rng.choice(list(params)))
            lo, hi = ranges[k]
            if k.startswith(("weight_", "scale_")):
                p[k] = float(np.clip(p[k] * (10 ** rng.uniform(-1, 1)), lo, hi))
            elif k.startswith("colour_"):
                p[k] = float(np.clip(p[k] + rng.normal(0, 0.08) * (hi - lo), lo, hi))
            else:
                p[k] = float(np.clip(p[k] + rng.normal(0, 0.15) * (hi - lo), lo, hi))
        out.append(p)
    return out


def hsv_median(img, min_sat=0.35):
    """The median hue, saturation and value of the pixels that carry colour (the object's own colour, not the
    label, not the highlights). This is the photo's measured base colour; the sliders start inside it."""
    a = np.asarray(img.convert("RGB")).astype(float) / 255.0
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = LUM(a)
    lo, hi = np.percentile(lum, [30, 70])
    m = (sat > min_sat) * (lum >= lo) * (lum <= hi)
    if m.sum() < 20:
        return 0.6, 0.85, 1.0
    sel = a[m]
    mxs, mns = sel.max(1), sel.min(1)
    d = mxs - mns + 1e-9
    r, g, b = sel[:, 0], sel[:, 1], sel[:, 2]
    h = np.where(mxs == r, ((g - b) / d) % 6, np.where(mxs == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    return float(np.median(h)), float(np.median(sat[m])), float(np.median(mxs))
