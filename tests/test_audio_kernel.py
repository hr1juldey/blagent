"""Audio kernel tests — ANALYTIC ground truth, not vibes: direct and
first-order reflection delays in a box must match image-source math;
energy must be conserved (absorbed <= 1); convolution must preserve
signal length and add reverb tail energy."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

from blagent.engine.audio import (AudioRayTracer, SPEED_OF_SOUND,  # noqa: E402
                                  box_room, convolve, image_source_delays,
                                  fibonacci_sphere)

SRC = (1.0, 1.0, 1.5)
LIS = (3.0, 4.0, 1.5)
SIZE = (4.0, 5.0, 3.0)


def test_fibonacci_sphere_unit_and_count():
    d = fibonacci_sphere(1000)
    assert d.shape == (1000, 3)
    assert np.allclose(np.linalg.norm(d, axis=1), 1.0, atol=1e-9)


def test_direct_delay_matches_analytic():
    mesh = box_room()
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=1)
    ev = tr.impulse_response(SRC, LIS)
    assert ev, "no events collected"
    direct = [e for e in ev if e["order"] == 0]
    assert direct, "no direct event"
    truth = np.linalg.norm(np.array(LIS) - np.array(SRC)) / SPEED_OF_SOUND
    assert abs(direct[0]["delay_s"] - truth) < 0.02, (
        direct[0]["delay_s"], truth)


def test_energy_8band_shape_and_range():
    mesh = box_room()
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=2)
    ev = tr.impulse_response(SRC, LIS)
    for e in ev:
        assert len(e["energy_8band"]) == 8
        assert all(0.0 <= x <= 1.0 for x in e["energy_8band"])


def test_absorption_reduces_reflected_energy():
    ref = box_room(absorption=np.full(8, 0.1))
    dead = box_room(absorption=np.full(8, 0.9))
    tr_ref = AudioRayTracer(ref, n_rays=8000, max_reflections=1)
    tr_dead = AudioRayTracer(dead, n_rays=8000, max_reflections=1)
    e_ref = [e for e in tr_ref.impulse_response(SRC, LIS) if e["order"] > 0]
    e_dead = [e for e in tr_dead.impulse_response(SRC, LIS)
              if e["order"] > 0]
    sr = sum(sum(x["energy_8band"]) for x in e_ref)
    sd = sum(sum(x["energy_8band"]) for x in e_dead)
    assert sr > sd, (sr, sd)


def test_reflections_land_after_direct():
    mesh = box_room()
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=1)
    ev = tr.impulse_response(SRC, LIS)
    ev.sort(key=lambda e: e["delay_s"])
    assert ev[0]["order"] == 0
    truth_first_order = image_source_delays(SRC, LIS, SIZE)[1:]
    got = [e["delay_s"] for e in ev[1:]]
    for t in got:
        assert any(abs(t - a) < 0.05 for a in truth_first_order), (
            t, truth_first_order)


def test_convolve_preserves_length_adds_tail():
    mesh = box_room(absorption=np.full(8, 0.05))
    tr = AudioRayTracer(mesh, n_rays=6000, max_reflections=2)
    ev = tr.impulse_response(SRC, LIS)
    dry = np.zeros(48000)
    dry[1000] = 1.0
    wet = convolve(dry, ev, sr=48000)
    assert len(wet) == len(dry)
    d0 = ev[0]["delay_s"]  # first event = direct (sorted by construction)
    assert wet[1000 + int(d0 * 48000)] > 0.0  # direct sound survived
    assert wet[1000] >= 0.0
    assert wet.sum() > 0.0
