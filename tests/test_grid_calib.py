"""The viewport floor grid gives the camera (src/blagent/smith/grid.py). Real data only (owner, 27 Dec 2026: "do not
use synthetic images"): six frames of the medieval house video at half size, 960 x 540, the viewport region
(30, 50, 792, 495) and the principal point at its centre; the hero camera is a human calibration on record
(out/night/hero_camera.json, 1080p: f 633, level, yaw 36 deg, H 5 m).

What these tests hold: the solver never guesses (it solves or raises ValueError) and never crashes; it finishes in
time; the overlay and the coverage number run on a real frame. What they do not hold: that the automatic solve is
RIGHT on these frames; on the faint rendered-mode grid it is not (one false family from the porch edges, four true
lines of the steep family), and the human calibrates. That finding is written in the module and in the night log."""
import os, time
import numpy as np, pytest
from PIL import Image

from blagent.smith import grid

FX = os.path.join(os.path.dirname(__file__), 'smith', 'fixtures', 'grid')
FRAMES = [330, 540, 1380, 1650, 1860, 1980]
REGION = (30, 50, 792, 495); CX, CY = 405.0, 272.5


@pytest.mark.parametrize('t', FRAMES)
def test_a_viewport_frame_solves_or_refuses_honestly(t):
    path = os.path.join(FX, 'viewport_%ds.jpg' % t)
    if not os.path.exists(path): pytest.skip('fixture not distributed')
    im = Image.open(path); t0 = time.time()
    try:
        r = grid.solve(im, CX, CY, region=REGION, t=6.0)
    except ValueError as e:
        assert any(k in str(e) for k in ('vanishing points', 'focal length', 'height', 'lens range')), str(e)
        return                                                     # refused with its reason: honest
    for k in ('f', 'vy', 'pitch', 'yaw', 'H', 'lines'):
        assert k in r, (k, r)
    assert 0.3 * (REGION[2] - REGION[0]) <= r['f'] <= 5.0 * (REGION[2] - REGION[0]) and 0.2 < r['H'] < 200, r   # the solver's own sanity bounds, nothing more: honesty, not correctness
    assert time.time() - t0 < 90


def test_the_overlay_and_the_coverage_run_on_the_hero_frame_with_the_calibrated_camera():
    path = os.path.join(FX, 'viewport_1380s.jpg')
    if not os.path.exists(path): pytest.skip('fixture not distributed')
    im = Image.open(path)
    cam = dict(f=633.0 / 2, cx=CX, cy=CY, pitch=0.0, yaw=np.deg2rad(35.9), H=5.0, x=0.6, y=0.9)   # the record, at half size
    out = grid.overlay(im, cam, k=30)
    assert out.shape == (540, 960, 3)
    cov, n = grid.coverage(im, cam, region=REGION, exclude=[(120, 70, 650, 452)], t=6.0)
    assert n > 1000 and 0.0 <= cov <= 1.0
    # the number is NOT a pass or fail on a faint grid: it read 0.43 at full size and 0.78 at half (the 2 px
    # tolerance and the line density change with the resolution), so it is reported, never judged; a human calibrates


def test_a_flat_image_refuses_instead_of_guessing():
    with pytest.raises(ValueError):
        grid.solve(np.zeros((540, 960), np.uint8), CX, CY)
