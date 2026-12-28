"""The room's ground: a pure function of the house's bounding box.

No Blender, no IO -- only numpy. Given the house's invisible bounding box
(box_min / box_max, only x and y are used) the module produces a height field
z(x, y) and a mask of where the box itself sits, plus the curvature (Laplacian)
of that height field.

The field has three regimes:
  * inside the box and up to `margin` away: mask = 1, the *waves* show through
    (the flat floor the house sits on),
  * a blend ring of width `blend` where mask fades 1 -> 0,
  * the far field (beyond margin + blend): mask = 0 and the *wild* value-noise
    fbm takes over, ramping to full amplitude with distance from the box.

The last term of z keeps the ground under the box at or below z = -0.01 so
nothing pokes through the floors.

Usage:
    from blagent.smith.room import terrain
    z, mask = terrain.terrain_height(x, y, box_min, box_max, margin, blend,
                                    wave_amp, noise_amp, noise_scale, seed)
    g = terrain.terrain_grid(res, extent, box_min, box_max, margin, blend,
                             wave_amp, noise_amp, noise_scale, seed)
"""
import numpy as np

# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _smoothstep(a, b, x):
    """smoothstep clamped to [a, b]: 0 for x <= a, 1 for x >= b, smooth in between."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _dist_to_box(x, y, box_min, box_max):
    """Euclidean distance from (x, y) to the box in the xy plane.

    0 inside the box; outside, the distance to the nearest point on the box
    (the nearest edge / corner). Only the x and y components of the box are used.
    """
    bx0, bx1 = box_min[0], box_max[0]
    by0, by1 = box_min[1], box_max[1]
    dx = np.where(x < bx0, bx0 - x, np.where(x > bx1, x - bx1, 0.0))
    dy = np.where(y < by0, by0 - y, np.where(y > by1, y - by1, 0.0))
    return np.hypot(dx, dy)


def _hash01(ix, iy, seed):
    """Deterministic sin-free integer hash of a lattice point -> [0, 1).

    A 32-bit mix (murmur-style) over the corner indices and the seed. Only
    numpy is used; the multipliers all fit in int64 so the arithmetic is exact
    for world coordinates of any realistic magnitude.
    """
    ix = np.asarray(ix, dtype=np.int64)
    iy = np.asarray(iy, dtype=np.int64)
    h = (ix * 0x9E3779B1) ^ (iy * 0x85EBCA6B) ^ (seed * 0x9E3779B9)
    h = h & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 0x5BD1E995) & 0xFFFFFFFF
    h = ((h ^ (h >> 15)) * 0x9E3779B1) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h >> 16) / 0x10000  # 16 bits -> [0, 1)


def _value_noise(x, y, freq, seed):
    """Bilinearly interpolated value noise in [-1, 1] at base frequency `freq` (cycles/m)."""
    fx = x * freq
    fy = y * freq
    ix = np.floor(fx).astype(np.int64)
    iy = np.floor(fy).astype(np.int64)
    fx = fx - ix
    fy = fy - iy
    u = fx * fx * (3.0 - 2.0 * fx)
    v = fy * fy * (3.0 - 2.0 * fy)
    n00 = _hash01(ix, iy, seed)
    n10 = _hash01(ix + 1, iy, seed)
    n01 = _hash01(ix, iy + 1, seed)
    n11 = _hash01(ix + 1, iy + 1, seed)
    top = n00 * (1.0 - u) + n10 * u
    bot = n01 * (1.0 - u) + n11 * u
    n = top * (1.0 - v) + bot * v
    return 2.0 * n - 1.0  # [0, 1] -> [-1, 1]


# The standard deviation of the un-normalised fbm (4 octaves, lacunarity 2,
# gain 0.5) of bilinear-interpolated value noise whose corners are uniform in
# [-1, 1]. Per octave the interpolated field has variance (4/27) * amp^2, so
# over four octaves the total std is (2/sqrt(27)) * sqrt(sum amp^2). Dividing
# by this makes the fbm unit-standard-deviation, so the far field (growth = 1)
# has std ~= noise_amp.
_FBM_STD = (2.0 / np.sqrt(27.0)) * np.sqrt(sum(0.5 ** (2.0 * o) for o in range(4)))


def _fbm(x, y, seed, noise_scale):
    """4-octave value-noise fbm, unit standard deviation, seeded by `seed`."""
    freq = 1.0 / noise_scale
    total = 0.0
    amp = 1.0
    for o in range(4):
        total += amp * _value_noise(x, y, freq * (2.0 ** o), seed + o)
        amp *= 0.5
    return total / _FBM_STD


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def terrain_height(x, y, box_min, box_max, margin, blend, wave_amp, noise_amp, noise_scale, seed):
    """Height field z and the box mask, vectorised over the x, y arrays.

    Returns (z, mask).
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    d = _dist_to_box(x, y, box_min, box_max)

    mask = 1.0 - _smoothstep(margin, margin + blend, d)

    waves = (wave_amp * (np.sin(x * 2.1 + 0.3) * np.cos(y * 1.7 - 0.2)
                         + 0.5 * np.sin((x + y) * 3.3))) / 1.5

    noise = _fbm(x, y, seed, noise_scale)
    growth = _smoothstep(margin, margin + 3.0 * blend + 10.0, d)
    wild = noise_amp * growth * noise

    z = mask * waves + (1.0 - mask) * wild - 0.01 * (1.0 - _smoothstep(0.0, 0.5, d))
    return z, mask


def terrain_curvature(x, y, box_min, box_max, margin, blend, wave_amp, noise_amp, noise_scale, seed):
    """Curvature of the height field: the (negative) Laplacian of z by finite
    differences with step 0.1 m, so it is positive on hill tops (local maxima).

    Evaluated on the continuous field via the 5-point stencil, so it works for
    any input grid (not just a regular one).
    """
    h = 0.1
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    kwargs = dict(box_min=box_min, box_max=box_max, margin=margin, blend=blend,
                  wave_amp=wave_amp, noise_amp=noise_amp, noise_scale=noise_scale, seed=seed)
    zc, _ = terrain_height(x, y, **kwargs)
    zr, _ = terrain_height(x + h, y, **kwargs)
    zl, _ = terrain_height(x - h, y, **kwargs)
    zup, _ = terrain_height(x, y + h, **kwargs)
    zdn, _ = terrain_height(x, y - h, **kwargs)
    return (4.0 * zc - zr - zl - zup - zdn) / (h * h)


def terrain_grid(res, extent, box_min, box_max, margin, blend, wave_amp, noise_amp, noise_scale, seed):
    """A square grid of the terrain.

    `res` is the number of points per side; `extent` is the side length (m) of
    the square, centred on the box centre. Returns a dict with keys
    x, y, z, mask, curv (2-D arrays of shape (res, res)).
    """
    cx = 0.5 * (box_min[0] + box_max[0])
    cy = 0.5 * (box_min[1] + box_max[1])
    x = np.linspace(cx - extent / 2.0, cx + extent / 2.0, res)
    y = np.linspace(cy - extent / 2.0, cy + extent / 2.0, res)
    X, Y = np.meshgrid(x, y, indexing='ij')
    z, mask = terrain_height(X, Y, box_min, box_max, margin, blend,
                             wave_amp, noise_amp, noise_scale, seed)
    curv = terrain_curvature(X, Y, box_min, box_max, margin, blend,
                             wave_amp, noise_amp, noise_scale, seed)
    return dict(x=X, y=Y, z=z, mask=mask, curv=curv)
