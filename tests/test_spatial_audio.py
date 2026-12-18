"""Spatial audio tests (owner order 18 Dec): directionality, ray
tracing, another-room occlusion, proximity, mixed directions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

from blagent.engine.audio import (SPEED_OF_SOUND,  # noqa: E402
                                  AudioRayTracer, binaural_stereo,
                                  box_room, convolve_stereo,
                                  two_room_box)


def test_direction_recorded_on_events():
    mesh = box_room()
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=1)
    ev = tr.impulse_response((1.0, 1.0, 1.5), (3.0, 4.0, 1.5))
    assert ev
    d0 = np.asarray(ev[0]["direction"])
    assert abs(np.linalg.norm(d0) - 1.0) < 1e-6
    # arrival-from points from the listener TOWARD the source:
    # source at (1,1), listener at (3,4) -> mostly -x and -y
    assert d0[0] < -0.4 and d0[1] < -0.4


def test_direction_distinguishes_sides():
    mesh = box_room()
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=0)
    # listener at center; source to the LEFT (-x) vs RIGHT (+x)
    left = tr.impulse_response((0.5, 2.5, 1.5), (2.0, 2.5, 1.5))[0]
    right = tr.impulse_response((3.5, 2.5, 1.5), (2.0, 2.5, 1.5))[0]
    d_left = np.asarray(left["direction"])
    d_right = np.asarray(right["direction"])
    assert d_left[0] < -0.5, d_left
    assert d_right[0] > 0.5, d_right


def test_two_room_occlusion_attenuates():
    """Voice from ANOTHER ROOM: direct path blocked; only doorway
    paths survive — energy must drop vs the open room at the same
    straight distance."""
    open_room = box_room(size=(8.0, 4.0, 3.0))
    walled = two_room_box(size=(8.0, 4.0, 3.0))
    src = (1.0, 2.0, 1.5)          # room A, off the door axis
    lis = (6.0, 3.0, 1.5)          # room B
    tr_o = AudioRayTracer(open_room, n_rays=20000, max_reflections=2)
    tr_w = AudioRayTracer(walled, n_rays=20000, max_reflections=3)
    e_o = sum(sum(e["energy_8band"]) for e in
              tr_o.impulse_response(src, lis))
    e_w = sum(sum(e["energy_8band"]) for e in
              tr_w.impulse_response(src, lis))
    # occluded must be clearly weaker than line-of-sight
    assert e_w < 0.75 * e_o, (e_w, e_o)


def test_two_room_no_direct_event():
    walled = two_room_box()
    tr = AudioRayTracer(walled, n_rays=20000, max_reflections=3)
    ev = tr.impulse_response((1.0, 3.5, 1.5), (6.0, 3.0, 1.5))
    orders = [e["order"] for e in ev]
    assert 0 not in orders, "a direct path cannot exist through a wall"
    assert orders, "doorway reflections must carry the sound"


def test_proximity_energy_ratio():
    """Coming close: 1 m vs 6 m same axis — closer is louder."""
    mesh = box_room(size=(10.0, 4.0, 3.0))
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=0)
    lis = (5.0, 2.0, 1.5)
    near = tr.impulse_response((6.0, 2.0, 1.5), lis)[0]
    far = tr.impulse_response((9.0, 2.0, 1.5), lis)[0]
    e_near = sum(near["energy_8band"])
    e_far = sum(far["energy_8band"])
    assert e_near > e_far * 2, (e_near, e_far)
    # delays match geometry
    d_near = np.linalg.norm(np.subtract((6.0, 2.0, 1.5), lis))
    d_far = np.linalg.norm(np.subtract((9.0, 2.0, 1.5), lis))
    assert abs(near["delay_s"] - d_near / SPEED_OF_SOUND) < 0.02
    assert abs(far["delay_s"] - d_far / SPEED_OF_SOUND) < 0.02


def test_binaural_stereo_lateral_balance():
    """Listener FACES +x (forward=(1,0,0)); right = cross(forward,up)
    = -y. A source at -y is on the RIGHT; +y is the LEFT."""
    mesh = box_room(size=(10.0, 6.0, 3.0))
    tr = AudioRayTracer(mesh, n_rays=8000, max_reflections=0)
    lis = (5.0, 3.0, 1.5)
    right_ev = tr.impulse_response((5.0, 0.5, 1.5), lis)  # -y side
    left_ev = tr.impulse_response((5.0, 5.5, 1.5), lis)   # +y side
    Lr, Rr = binaural_stereo(right_ev)
    Ll, Rl = binaural_stereo(left_ev)
    # source on the right -> R channel energy dominates
    assert Rr.sum() > Lr.sum() * 1.5, (Rr.sum(), Lr.sum())
    # source on the left -> L channel energy dominates
    assert Ll.sum() > Rl.sum() * 1.5, (Ll.sum(), Rl.sum())


def test_mixed_scene_renders_to_stereo():
    """Voice inside + noise outside + SFX from a side, all ray-traced
    and mixed into one stereo timeline."""
    walled = two_room_box()
    dry = np.zeros(48000)
    dry[1000] = 1.0
    voice = AudioRayTracer(walled, n_rays=6000,
                           max_reflections=2).impulse_response(
        (1.0, 1.0, 1.5), (6.0, 2.0, 1.5))
    noise = AudioRayTracer(walled, n_rays=6000,
                           max_reflections=1).impulse_response(
        (7.5, 0.2, 1.5), (6.0, 2.0, 1.5))
    stereo_v = convolve_stereo(dry, voice)
    stereo_n = convolve_stereo(dry, noise)
    mix = stereo_v * 1.0 + stereo_n * 0.5
    assert mix.shape == (48000, 2)
    assert np.abs(mix).sum() > 0
    # the two sources arrive from different directions: channel
    # balances must differ
    bal_v = stereo_v[:, 0].sum() / max(stereo_v[:, 1].sum(), 1e-12)
    bal_n = stereo_n[:, 0].sum() / max(stereo_n[:, 1].sum(), 1e-12)
    assert abs(bal_v - bal_n) > 0.2, (bal_v, bal_n)


def test_diffuse_tail_no_explosion():
    """Owner spectrogram verdict 18 Dec: no full-band burst at the
    start. The tail must fade IN (attack), stay below the early
    signal, and never step."""
    import numpy as np
    from blagent.engine.audio import diffuse_tail
    events = [{"delay_s": 0.006, "energy_8band": [0.01] * 8,
               "direction": [1, 0, 0]},
              {"delay_s": 0.011, "energy_8band": [0.005] * 8,
               "direction": [1, 0, 0]}]
    L, R = diffuse_tail(events, room_m3=252.0, mean_absorption=0.1,
                        sr=48000, early_rms=0.05)
    n = len(L)
    assert n > 1
    # attack: the first 5 ms after the last event must be quieter
    # than the tail's own later peak (no step, no explosion)
    last_i = int(0.011 * 48000)
    head = np.abs(L[last_i:last_i + 240])
    later = np.abs(L[last_i + 240:last_i + 4800])
    assert head.max() < later.max() * 0.5, (head.max(), later.max())
    # level law: tail RMS well below the early RMS it references
    assert np.std(L) < 0.05 * 0.15 * 1.5
    # decaying: the second half is quieter than the first
    half = n // 2
    assert np.std(L[half:]) < np.std(L[:half])


def test_sabine_t60_realistic():
    """Owner catch: the tail rang like a bathroom. T60 must follow
    0.161 V / (alpha S) — 0.35 alpha (furnished) must decay several
    times faster than 0.05 (bathroom)."""
    import numpy as np
    from blagent.engine.audio import diffuse_tail
    ev = [{"delay_s": 0.02, "energy_8band": [0.01] * 8,
           "direction": [1, 0, 0]}]

    def energy_span(alpha):
        L, _ = diffuse_tail(ev, room_m3=252.0, mean_absorption=alpha,
                            sr=48000, early_rms=0.05)
        e = np.abs(L)
        above = np.where(e > 1e-6)[0]
        return (above[-1] - above[0]) / 48000 if len(above) else 0.0

    furnished = energy_span(0.35)
    bathroom = energy_span(0.05)
    assert furnished < bathroom / 2, (furnished, bathroom)
    assert furnished < 0.7, furnished
