"""Tests for the pure terrain field (src/blagent/smith/room/terrain.py).

These prove the contract in the task body:
  1. mask == 1 inside the box and at d <= margin
  2. mask == 0 at d >= margin + blend
  3. z <= 0 everywhere with d <= 0 (under the box, nothing pokes through)
  4. along a line crossing the blend zone at step 0.05 m no step |dz| > 0.02 m
  5. far field's z standard deviation within 20 percent of noise_amp
  6. curvature positive at a hill top
"""
import numpy as np

import pytest

from blagent.smith.room import terrain

# -- fixed parameters (metres) --------------------------------------------
BOX_MIN = (0.0, 0.0, 0.0)
BOX_MAX = (10.0, 10.0, 0.0)
MARGIN = 0.5
BLEND = 2.0
WAVE_AMP = 0.0
NOISE_AMP = 0.15
NOISE_SCALE = 2.0
SEED = 42

P = dict(box_min=BOX_MIN, box_max=BOX_MAX, margin=MARGIN, blend=BLEND,
         wave_amp=WAVE_AMP, noise_amp=NOISE_AMP, noise_scale=NOISE_SCALE, seed=SEED)


def _height(x, y, **kw):
    z, mask = terrain.terrain_height(x, y, **P, **kw)
    return z, mask


def test_mask_inside_and_up_to_margin():
    # inside the box: d = 0 -> mask == 1
    z, mask = terrain.terrain_height(5.0, 5.0, **P)
    assert mask == 1.0
    # a grid of interior points
    xs, ys = np.meshgrid(np.linspace(0.1, 9.9, 20), np.linspace(0.1, 9.9, 20), indexing='ij')
    _, mask = terrain.terrain_height(xs, ys, **P)
    assert np.all(mask == 1.0)
    # at d == margin exactly (just outside the box edge) mask is still 1
    # point (10.5, 5.0) has d = 0.5 = margin
    _, mask = terrain.terrain_height(10.5, 5.0, **P)
    assert mask == 1.0
    # and anywhere with d < margin
    _, mask = terrain.terrain_height(10.4, 5.0, **P)
    assert mask == 1.0


def test_mask_zero_beyond_blend():
    # d == margin + blend exactly -> mask == 0
    # point (12.5, 5.0) has d = 2.5 = margin + blend
    _, mask = terrain.terrain_height(12.5, 5.0, **P)
    assert mask == 0.0
    # and further out
    _, mask = terrain.terrain_height(13.0, 5.0, **P)
    assert mask == 0.0
    # a grid far from the box
    xs, ys = np.meshgrid(np.linspace(14.0, 30.0, 20), np.linspace(14.0, 30.0, 20), indexing='ij')
    _, mask = terrain.terrain_height(xs, ys, **P)
    assert np.all(mask == 0.0)


def test_z_nonpositive_under_box():
    # d == 0 (inside the box) -> z <= 0 everywhere
    xs, ys = np.meshgrid(np.linspace(0.0, 10.0, 40), np.linspace(0.0, 10.0, 40), indexing='ij')
    z, _ = terrain.terrain_height(xs, ys, **P)
    assert np.all(z <= 0.0)
    assert z.min() <= 0.0


def test_no_seam_across_blend_zone():
    # a line crossing the blend zone, step 0.05 m; no step |dz| > 0.02 m.
    # along y = 5.0 (box centre line), d = max(0, x - 10); blend zone is d in [0.5, 2.5].
    x = np.arange(9.9, 12.6 + 1e-9, 0.05)
    y = np.full_like(x, 5.0)
    z, _ = terrain.terrain_height(x, y, **P)
    dz = np.abs(np.diff(z))
    assert dz.max() <= 0.02
    # and the spacing is really 0.05 m
    assert np.allclose(np.diff(x), 0.05, atol=1e-9)


def test_far_field_std_within_20_pct_of_noise_amp():
    # far field: d > margin + 3*blend + 10 = 16.5 so growth == 1 and mask == 0,
    # hence z == noise_amp * fbm. Use a large region with fine sampling.
    x = np.linspace(25.0, 40.0, 31)
    y = np.linspace(25.0, 40.0, 31)
    X, Y = np.meshgrid(x, y, indexing='ij')
    z, mask = terrain.terrain_height(X, Y, **P)
    # sanity: the whole region is genuinely far field
    assert np.all(mask == 0.0)
    std = z.std()
    assert abs(std - NOISE_AMP) <= 0.20 * NOISE_AMP


def test_curvature_positive_at_hill_top():
    # in the far field (d > 16.5, growth == 1), on a 0.1 m grid, find a strict
    # local maximum of z; the curvature (negative Laplacian) must be positive there.
    x = np.linspace(25.0, 31.0, 61)   # 0.1 m spacing
    y = np.linspace(25.0, 31.0, 61)
    X, Y = np.meshgrid(x, y, indexing='ij')
    z, _ = terrain.terrain_height(X, Y, **P)
    curv = terrain.terrain_curvature(X, Y, **P)

    # strict local maxima among interior points (0.1 m neighbours)
    centre = z[1:-1, 1:-1]
    right = z[1:-1, 2:]
    left = z[1:-1, :-2]
    top = z[:-2, 1:-1]
    bottom = z[2:, 1:-1]
    local_max = (centre > right) & (centre > left) & (centre > top) & (centre > bottom)
    assert local_max.any(), "expected at least one hill top in the far field"
    idx = np.argwhere(local_max) + 1
    # check the curvature at every hill top found; it must be positive
    for (i, j) in idx:
        assert curv[i, j] > 0.0, f"curvature not positive at hill top ({i}, {j}): {curv[i, j]}"


def test_grid_returns_shape_and_keys():
    g = terrain.terrain_grid(51, 20.0, **P)
    assert set(g.keys()) == {"x", "y", "z", "mask", "curv"}
    for key in ("x", "y", "z", "mask", "curv"):
        assert g[key].shape == (51, 51)
