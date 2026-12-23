"""The material judge (pure numpy): bands, errors, the step table, the measured colour, the hill-climb kernel."""
import numpy as np
import pytest
from PIL import Image

from blagent.scene import mat_metrics as mm


def img(arr):
    return Image.fromarray(np.asarray(arr, dtype=np.uint8))


def test_bands_on_a_flat_grey_and_a_flat_blue():
    g = mm.bands(img(np.full((40, 60, 3), 128)))
    assert abs(g["lum_p50"] - 128 / 255) < 1e-6 and g["mean_sat"] < 1e-6 and g["hi_frac"] == 0 and g["lo_frac"] == 0
    b = mm.bands(img(np.stack([np.full((40, 60), 13), np.full((40, 60), 128), np.full((40, 60), 230)], -1)))
    assert b["mean_sat"] > 0.9 and abs(b["mean_hue"] - 0.578) < 0.01          # the photo's azure: 13,128,230


def test_texture_bands_grow_with_noise_and_separate_by_scale():
    rng = np.random.default_rng(1)
    flat = np.full((128, 128), 0.5)
    fine = flat + rng.normal(0, 0.05, flat.shape)
    coarse = flat + 0.2 * np.sin(np.arange(128)[None, :] * 2 * np.pi / 100)
    fb, cb, zb = mm.bands(img(fine * 255)), mm.bands(img(coarse * 255)), mm.bands(img(flat * 255))
    assert fb["band_2"] > 5 * zb["band_2"] and cb["band_128"] > 5 * zb["band_128"] and cb["band_2"] < fb["band_2"]


def test_errors_are_threshold_units_and_hue_wraps():
    photo = {"lum_p50": 0.5, "lum_p5": 0.2, "lum_p95": 0.7, "mean_sat": 0.8, "mean_hue": 0.98, "hi_frac": 0.0, "lo_frac": 0.0,
             "band_2": 0.02, "band_16": 0.05, "band_128": 0.1}
    render = dict(photo, lum_p50=0.54, mean_hue=0.01, band_2=0.04)
    e = mm.errors(photo, render)
    assert abs(e["lum_p50"] - 0.5) < 1e-9 and abs(e["mean_hue"] - 1.5) < 1e-9 and abs(e["band_2"] - 1.0) < 1e-9
    assert mm.passed(e) is False and abs(mm.total(e) - 0.5) < 1e-9          # only the hue is over: 1.5 -> 0.5 over


def test_step_moves_the_owned_slider_in_the_right_direction_and_never_more_than_30_percent():
    params = {"value": 1.0, "grime": 0.2, "gloss_loss": 0.15, "sat": 0.9, "fade": 0.1, "hue": 0.55}
    ranges = {k: (0.0, 1.0) for k in params}
    slider, new, band = mm.step({"lum_p50": 3.0, "mean_sat": 0.0, "mean_hue": 0.0, "lum_p5": 0.0, "lum_p95": 0.0, "hi_frac": 0.0, "lo_frac": 0.0,
                                 "band_2": 0.0, "band_16": 0.0, "band_128": 0.0}, params, ranges)
    assert (slider, band) == ("value", "lum_p50") and abs(new - 0.7) < 1e-9          # too bright: value down by the cap
    slider, new, band = mm.step({"lum_p50": 0.0, "mean_sat": -2.0, "mean_hue": 0.0, "lum_p5": 0.0, "lum_p95": 0.0, "hi_frac": 0.0, "lo_frac": 0.0,
                                 "band_2": 0.0, "band_16": 0.0, "band_128": 0.0}, params, ranges)
    assert (slider, band) == ("fade", "mean_sat") and new == 0.0                       # too pale: chalk down to its floor
    slider, new, band = mm.step({"lum_p50": 0.0, "mean_sat": 0.0, "mean_hue": -1.0, "lum_p5": 0.0, "lum_p95": 0.0, "hi_frac": 0.0, "lo_frac": 0.0,
                                 "band_2": 0.0, "band_16": 0.0, "band_128": 0.0}, params, ranges)
    assert slider == "hue" and new > 0.55                                                 # hue too low: hue up


def test_step_skips_a_pinned_slider_and_reports_the_next():
    params = {"fade": 0.0, "value": 0.3, "sat": 1.0}
    ranges = {"fade": (0.0, 1.0), "value": (0.3, 1.5), "sat": (0.0, 1.0)}
    err = {k: 0.0 for k in mm.BANDS}
    err["mean_sat"] = -2.0
    slider, new, band = mm.step(err, params, ranges)
    assert slider is None                                                                  # every reserve is at its limit


def test_measured_colour_ignores_the_label_and_the_shadows():
    a = np.zeros((60, 60, 3))
    a[..., 2] = 0.85
    a[..., 1] = 0.45
    a[..., 0] = 0.05
    a[:10] = (0.9, 0.9, 0.85)                                                               # a white label band
    a[-10:] *= 0.1                                                                          # a shadow band
    h, s, v = mm.hsv_median(img(a * 255))
    assert abs(h - 0.58) < 0.02 and s > 0.9 and 0.8 < v < 0.95


def test_hill_climb_kernel_touches_one_to_three_sliders_and_stays_inside_the_ranges():
    params = {"hue": 0.55, "sat": 0.9, "weight_m": 0.3, "fade": 0.1}
    ranges = {"hue": (0.0, 1.0), "sat": (0.0, 1.0), "weight_m": (0.0, 1.0), "fade": (0.0, 1.0)}
    cands = mm.candidates_hill(params, ranges, n=50, seed=3)
    assert len(cands) == 50 and all(1 <= sum(c[k] != params[k] for k in params) <= 3 for c in cands)
    assert all(ranges[k][0] <= c[k] <= ranges[k][1] for c in cands for k in params)
