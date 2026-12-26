"""R7 wear on the side walls (owner 26 Dec 2026, fault 7: "the grime and the damage on the left side wall and the
right side wall, both walls, are missing"). The pure half: the reading and the budget are numpy (smith.wear); the
exam's ID pass is captured once in fixtures/exam_wear.npz (grid, the item mask, the names) and the photo's own reading
in fixtures/exam_wear.json. The recipe's mask and the render are tests/smith/test_wear_blender.py.

Rules, one per case:
  1. each exam side wall owns at least 5000 photo pixels and its wear share is between 0.05 and 0.60 (the photo shows
     stains, peeled patches and streaks on both walls, not a ruined one); the reading equals the recorded one;
  2. a clean synthetic wall (one tone, 1 percent grain) reads under 0.01; the same wall with its lowest quarter
     darkened reads 0.25 +- 0.005 as its share and 225 / 450 in its lowest third (the low third is 450 rows tall);
     a 100 x 300 px stain in the upper half reads 30000 / 606525 of the wall, nothing in the low third, and its runs
     are 300 and 100 pixels x 4 / 850 m;
  3. the budget's union (band, streaks, flakes) equals the share within 0.001 for every share / low-third pair; a wall
     without a reading budgets zeros and props() gives None (the object carries nothing); the streak share rises with
     the run aspect; the band's height is the band share x the wall height and rises with the low-third share;
  4. a paint (a saturated median) shows pale plaster under its flakes, a whitewash shows the dark tone;
  5. the render side (wear_share, render_share) reads the same rules on a lit sRGB image: 0.25 on the banded wall,
     under 0.01 on the clean one, None under MIN_OWNED pixels."""
import json
import pathlib

import numpy as np
import pytest
from PIL import Image

from blagent.smith import wear
from blagent.smith.camera import Camera

FIX = pathlib.Path(__file__).with_name('fixtures')
PHOTO = "/home/riju279/Downloads/stairwell_photo.jpg"
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)       # the exam camera (conftest.CAM)


def rec():
    """the recorded exam reading (fixtures/exam_wear.json): camera, planes, top, per wall the photo's own reading"""
    return json.loads((FIX / 'exam_wear.json').read_text())


def exam():
    """the exam build's ID pass (captured once), the item mask and the photo's linear pixels"""
    z = np.load(FIX / 'exam_wear.npz')
    photo = wear.lin(np.asarray(Image.open(PHOTO).convert('RGB'), np.float32) / 255.0)
    return z['grid'].astype(np.int32), json.loads(str(z['names'])), z['exclude'], photo


def read(name):
    grid, names, ex, photo = exam()
    R = rec()
    cam = Camera(**R['camera'])
    return wear.read_wall(photo, wear.owned(grid, names, name, ex), cam, tuple(R['planes'][name]), R['top'])


def test_each_exam_side_wall_carries_a_recorded_share_of_wear():
    for name in ('left_wall', 'right_wall'):
        r = read(name)
        print(name, json.dumps(r))
        assert r['n'] >= 5000, r['n']
        assert 0.05 <= r['share'] <= 0.60, r['share']
        assert r['low'] is not None and r['low_n'] >= 500, r
        assert r['dark'] is not None and r['run_v'] is not None and r['run_h'] is not None, r
        assert r == rec()["photo"][name], 'the reading moved: capture it again (the durable record is the report)'


def synthetic(stain=False, band=False, seed=1):
    """a 675 x 899 'photo' of one flat wall: the back wall's plane y = 4 m seen by the exam camera (4 / 850 m per pixel),
    one tone with 1 percent grain; `band`: its lowest 225 rows (a quarter of the frame, all inside the wall's lowest
    third, z under 1.07 m = rows under 450) halved; `stain`: rows 100..200 x cols 100..400 (z 2.2..2.7 m) halved"""
    rng = np.random.default_rng(seed)
    img = np.full((899, 675, 3), 0.5, np.float32) * (1 + 0.01 * rng.standard_normal((899, 675, 1))).astype(np.float32)
    if band:
        img[674:] *= 0.5
    if stain:
        img[100:200, 100:400] *= 0.5
    return img, np.ones((899, 675), bool)


def test_a_clean_wall_reads_no_wear_and_a_banded_one_reads_its_band():
    cam = Camera(**CAM)
    img, sel = synthetic()
    r = wear.read_wall(img, sel, cam, ('y', 4.0), 3.2)
    assert r['share'] < 0.01 and r['low'] < 0.01 and 'dark' not in r, r
    img, sel = synthetic(band=True)
    r = wear.read_wall(img, sel, cam, ('y', 4.0), 3.2)
    assert r['share'] == pytest.approx(0.25, abs=0.005), r['share']
    assert r['low'] == pytest.approx(225 / 450, abs=0.01), r['low']          # the low third is rows 450..899
    img, sel = synthetic(stain=True)
    r = wear.read_wall(img, sel, cam, ('y', 4.0), 3.2)
    assert r['share'] == pytest.approx(300 * 100 / (675 * 899), abs=0.005), r['share']
    assert r['low'] < 0.01, r['low']
    assert r['run_h'] == pytest.approx(300 * 4 / 850, rel=0.01) and r['run_v'] == pytest.approx(100 * 4 / 850, rel=0.01), r


def test_the_budget_spends_the_share_on_the_band_the_streaks_and_the_flakes():
    def union(b):
        return b['band'] + (1 - b['band']) * (b['streak'] + b['patch'] * (1 - b['streak']))
    tone = [0.4, 0.4, 0.38]
    for W, L in ((0.2, 0.3), (0.1, 0.1), (0.2, 0.6), (0.3, 0.2), (0.05, 0.5), (0.4, 0.4)):
        b = wear.budget(dict(share=W, low=L, median=tone, dark=[0.2, 0.2, 0.2], run_v=0.5, run_h=0.1), 3.2)
        assert union(b) == pytest.approx(W, abs=0.001), (W, L, b)
        assert b['band_h'] == pytest.approx(min(L, 3 * W) / 3 * 3.2, abs=1e-3)   # the low third can hold at most 3 W
        assert 0 <= b['streak'] <= 1 and 0 <= b['patch'] <= 1
    z = wear.budget(None, 3.2)
    assert z['share'] == 0 and z['band'] == 0 and z['streak'] == 0 and z['patch'] == 0 and z['band_h'] == 0
    assert wear.props(z) is None and wear.props(None) is None
    r = dict(share=0.2, low=0.2, median=tone, dark=[0.2, 0.2, 0.2], run_v=0.5, run_h=0.1)
    long_narrow = wear.budget(r, 3.2)
    round_ = wear.budget(dict(r, run_v=0.1), 3.2)
    assert long_narrow['streak'] > 0 and round_['streak'] == 0 and round_['patch'] > long_narrow['patch']
    assert (long_narrow['length'], long_narrow['width']) == (0.5, 0.1)                   # the measured runs, in metres
    low_heavy = wear.budget(dict(r, low=0.5), 3.2)
    assert low_heavy['band_h'] == pytest.approx(0.5 / 3 * 3.2, abs=1e-3)     # the band is as tall as the low third's wear is deep
    assert low_heavy['band_h'] > long_narrow['band_h'] > 0 and long_narrow['band_h'] == pytest.approx(0.2 / 3 * 3.2, abs=1e-3)
    assert wear.budget(dict(r, low=0.0), 3.2)['band_h'] == 0                   # no wear low: no band
    p = wear.props(low_heavy)
    assert p['sx_wear'] == 0.2 and p['sx_wear_low'] == 0.5 and p['sx_wear_band_h'] == pytest.approx(0.5333, abs=1e-3)
    assert set(p) == set(wear.PROPS)


def test_a_paint_shows_pale_plaster_under_its_flakes_and_a_whitewash_the_dark_tone():
    teal = dict(share=0.2, low=0.2, median=[0.1, 0.35, 0.35], dark=[0.15, 0.1, 0.05], pale=[0.5, 0.48, 0.45], pale_size=0.2,
                run_v=0.6, run_h=0.08, median_sat=0.71)                 # a saturated median: a paint
    paint = wear.budget(teal, 3.2)
    assert paint['under'] == teal['pale'] and paint['size'] == 0.2 and paint['dark'] == teal['dark']
    assert (paint['width'], paint['length']) == (0.08, 0.6)              # the streaks take the measured runs
    cream = dict(teal, median=[0.5, 0.48, 0.46], median_sat=0.08)       # a near-neutral median: a whitewash
    whitewash = wear.budget(cream, 3.2)
    assert whitewash['under'] == teal['dark'] and whitewash['size'] == 0.6   # its flakes are as long as its dark runs
    no_pale = wear.budget(dict(teal, pale=None, pale_size=None), 3.2)
    assert no_pale['under'] == teal['dark'] and no_pale['size'] == 0.6  # nothing pale measured: nothing pale shown
    assert wear.saturation([0.2, 0.2, 0.1]) == pytest.approx(0.5)


def test_the_render_side_reads_the_same_rule_on_a_lit_image():
    img, sel = synthetic(band=True)
    img = np.where(img <= 0.0031308, 12.92 * img, 1.055 * img ** (1 / 2.4) - 0.055)       # sRGB encode
    assert wear.wear_share(img, sel) == pytest.approx(0.25, abs=0.02)
    assert wear.render_share(img, sel) == pytest.approx(0.25, abs=0.02)                 # a halved tone differs by 50 percent
    img, sel = synthetic()
    assert wear.wear_share(img, sel) < 0.01 and wear.render_share(img, sel) < 0.01
    assert wear.wear_share(img, np.zeros_like(sel)) is None and wear.render_share(img, np.zeros_like(sel)) is None
