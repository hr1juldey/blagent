"""The hero shots' geometry and gate, without Blender (smith/shots.py): the camera maths, the four beats on a
synthetic room, and the numbers that refuse a flat, dark, clipped or empty frame."""
import math

import numpy as np
import pytest
from PIL import Image

from blagent.smith import shots


def cam_like():
    from blagent.smith.camera import Camera
    return Camera(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)


def room():
    R = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    lay = dict(d=2.2, h=0.18, n=12, x0=0.25, x1=0.95, xt=0.25, tread=0.26, landing=0.0)
    spec = dict(items=[
        dict(id='stairs', kind='stairs'),
        dict(id='table', kind='table'),
        dict(id='red_cari', kind='cloth'),
        dict(id='upper_door', kind='panel'),
    ])
    boxes = {
        'table': [[-0.75, 4.33, 0.0, -0.07, 4.74, 0.94]],
        'red_cari': [[-0.72, 3.84, 0.76, -0.69, 5.21, 1.72]],
        'upper_door': [[0.56, 4.81, 1.78, 0.90, 4.85, 2.77]],
    }
    feats = [dict(type='opening', wall='back_wall', box=[427, 142, 490, 625], depth='to_stairs'),
             dict(type='door', wall='back_wall', item='upper_door')]
    return dict(spec=dict(spec, _feats=feats), R=R, lay=lay, boxes=boxes, cam=cam_like())


# ---------------------------------------------------------------- the pinhole
def test_project_puts_the_target_at_the_frame_centre_and_scales_with_the_lens():
    s = dict(pos=(0.0, 0.0, 1.35), target=(0.0, 5.0, 1.35), lens=40.0, res=(1920, 1080))
    ctr = shots.project(s, [(0.0, 5.0, 1.35)])[0]
    assert (ctr[0], ctr[1]) == (0.5, 0.5) and abs(ctr[2] - 5.0) < 1e-9
    right = shots.project(s, [(1.0, 5.0, 1.35)])[0]          # 1 m right at 5 m: nx = 0.5 + (1/5) * 40/36
    assert abs(right[0] - (0.5 + 0.2 * 40 / 36)) < 1e-9
    up = shots.project(s, [(0.0, 5.0, 2.35)])[0]             # 1 m up at 5 m: ny = 0.5 - (1/5) * (40/36) * (1920/1080)
    assert abs(up[1] - (0.5 - 0.2 * (40 / 36) * 1920 / 1080)) < 1e-9
    longer = shots.project(dict(s, lens=80.0), [(1.0, 5.0, 1.35)])[0]
    assert abs((longer[0] - 0.5) - 2 * (right[0] - 0.5)) < 1e-9   # twice the lens, twice the offset: a zoom


def test_project_is_behind_the_camera_for_a_point_behind_it():
    s = dict(pos=(0.0, 0.0, 1.35), target=(0.0, 5.0, 1.35), lens=40.0, res=(1920, 1080))
    assert math.isnan(shots.project(s, [(0.0, -1.0, 1.35)])[0][0])


# ---------------------------------------------------------------- the beats
def test_beats_frame_their_subjects_and_name_the_beat_in_six_words():
    r = room()
    b = shots.beats(**r)
    assert [s['id'] for s in b] == ['hero', 'nosing', 'cloth', 'door']
    R = r['R']
    for s in b:
        assert len(s['title'].split()) <= shots.TITLE_WORDS, s['title']
        assert 18.0 <= s['lens'] <= 135.0 and s['res'] == list(shots.RES)
        fr = shots.framing(s, [s['frame_box']])               # the fitted box: whole, at the share asked for
        assert fr['inside'], (s['id'], fr)
        big = max(fr['raw'][2] - fr['raw'][0], fr['raw'][3] - fr['raw'][1])
        assert 0.7 * s['want'] <= big <= 1.0, (s['id'], big, s['want'])
        x, y, z = s['pos']                                    # the camera stays inside the room
        assert R['left_wall'] < x < R['right_wall'] and 0.0 <= y < R['back'] and 0.25 <= z < R['ceiling'], (s['id'], s['pos'])
        assert abs(s['focus'] - math.dist(s['pos'], s['target'])) < 2e-3
    by = {s['id']: s for s in b}
    assert by['nosing']['fstop'] and by['cloth']['fstop']          # the close-ups carry depth of field
    assert by['hero']['pos'] == [0.0, 0.0, 1.35]                   # the wide shot is the photo's own eye
    assert by['door']['pos'][1] < r['lay']['d']                    # the doorway is seen from the foot of the flight


def test_fit_moves_a_close_up_back_until_its_subject_fits():
    s = dict(pos=[0.0, 3.5, 1.0], target=[0.0, 4.5, 1.0], lens=85.0, res=list(shots.RES),
             frame_box=[-0.2, 4.48, 0.6, 0.2, 4.52, 1.4])      # 0.8 m tall at 1 m with 85 mm: far too close
    assert not shots.framing(s, [s['frame_box']])['inside']
    shots.fit(s, (-1.0, 0.25, 0.3, 1.0, 4.85, 2.6), 'dist', 0.7)
    fr = shots.framing(s, [s['frame_box']])
    assert fr['inside'] and 0.7 <= fr['raw'][3] - fr['raw'][1] <= 1.0 and s['lens'] == 85.0
    assert s['pos'][1] == 0.25                                       # the room's front stopped it: 0.79 of the height


def test_beats_leave_out_what_the_build_does_not_have():
    r = room()
    r['boxes'].pop('red_cari')
    r['spec']['_feats'] = []
    assert [s['id'] for s in shots.beats(**r)] == ['hero', 'nosing']
    assert shots.beats(dict(items=[]), dict(back=4.9, left_wall=-1.0, right_wall=1.0, ceiling=2.8), None, {}, None) == []


# ---------------------------------------------------------------- the gate
def _png(path, arr, mode='RGB'):
    a = np.clip(arr * 255, 0, 255).astype(np.uint8)
    im = Image.fromarray(a if a.ndim == 2 else a[..., :3] if mode == 'RGB' else a, 'L' if a.ndim == 2 else mode)
    im.save(path)
    return np.asarray(im.convert('RGB') if mode == 'RGB' else im, np.float32) / 255.0


@pytest.mark.parametrize('kind, code', [
    ('flat', 'range'), ('dark', 'mean'), ('clip', 'clip'), ('empty', 'fill'), ('crush', 'crush'), ('title', 'title')])
def test_gate_refuses_flat_dark_clipped_empty_and_wordy_frames(tmp_path, kind, code):
    h = w = 64
    yy, xx = np.mgrid[0:h, 0:w]
    ramp = np.linspace(0.05, 0.8, w)[None, :, None].repeat(3, 2) * np.ones((h, 1, 3))
    if kind == 'flat':
        a, al = np.full((h, w, 3), 0.55), np.ones((h, w))
    elif kind == 'dark':
        a, al = np.full((h, w, 3), 0.02), np.ones((h, w))
    elif kind == 'clip':
        a, al = np.where((yy < 20)[..., None], 1.0, ramp), np.ones((h, w))
    elif kind == 'empty':
        a, al = ramp, np.zeros((h, w))
    elif kind == 'crush':
        a, al = np.where((xx < 12)[..., None], 0.9, 0.0).repeat(3, axis=2), np.ones((h, w))
    else:
        a, al = ramp, np.ones((h, w))
    rgb = _png(tmp_path / 'f.png', a)
    alpha = _png(tmp_path / 'a.png', al)
    row = dict(shots.measure(rgb, alpha), fill_min=0.12,
               title='one two three four five six seven' if kind == 'title' else 'six words at the most',
               framing=dict(box=[0.0, 0.0, 1.0, 1.0]))
    assert any(code in f for f in shots.gate(row)), (kind, shots.gate(row))


def test_measure_reads_numbers_off_a_render(tmp_path):
    a = np.zeros((32, 32, 3))
    a[:16] = (0.6, 0.6, 0.6)
    al = np.zeros((32, 32))
    al[:, :8] = 1.0
    m = shots.measure(_png(tmp_path / 'f.png', a), al)
    assert m['fill'] == 0.25 and m['mean'] == pytest.approx(0.3, abs=0.01)
    assert m['range'] > shots.HERO_RANGE and m['clip'] == 0 and m['crush'] == 0.5
    good = dict(m, fill_min=0.2, crush=0.1, title='a clean frame', framing=dict(box=[0.1, 0.1, 0.9, 0.9]))
    assert shots.gate(good) == []
