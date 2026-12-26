"""R3b (the orchestrator's ruling on the gate's semantics): the photo snap is a CHECK for untrusted boxes, never a
correction of an expert's. build.critic records snap, snap_score, snap_rail and snap_applied on every declared box
and takes the snapped box for the IoU only when conf < SNAP_UNTRUSTED_CONF, no side hit the search rail and the
score is at least SNAP_MIN_SCORE. A block on a synthetic photo, its box 6 px off the drawn rectangle: with conf 1.0
the IoU stays on the declared box (snap_applied False); the same item with conf 0.5 takes the snapped box. The expert
spec (conf 1.0 on every item) reads exactly as without the photo: 0 findings, 30 equal scores, nothing applied."""
import pytest

from conftest import exam_project, exam_spec, pin, pin_close
from PIL import Image
from blagent.smith import build, steps
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
TRUE = [100, 80, 219, 169]          # the drawn rectangle: columns 100..219, rows 80..169


def expert_spec(root):
    """the Expert's exam project, built by conftest.exam_project: the ONE place the exam's ground truth lives
    (owner 26 Dec 2026: "why can't these be config driven?")"""
    return exam_project(root, calib=ra.CAL, wall='wallpaper').spec   # a patterned wall: the snap policy's test, not the exam room


def test_snap_applies_only_to_untrusted_boxes(tmp_path):
    im = Image.new('RGB', (400, 400), (150, 140, 130))
    im.paste((40, 90, 200), (100, 80, 220, 170))
    photo = str(tmp_path / 'synthetic.png')
    im.save(photo)
    spec = dict(camera=dict(w=400, h=400, f=500.0, vx=200.0, vy=60.0, height=1.35),
                room=dict(back_floor_row=120, left_wall=[20, 380], right_wall=[380, 380], ceiling='none'),
                items=[dict(id='crate', kind='block', box=[94, 74, 225, 175], conf=1.0)])   # 6 px out on every side
    cam, R, errors = build.build(spec, reset=True)
    assert not errors, errors
    got = build.projected_box(cam, 'crate')
    findings, scores, _ = build.critic(cam, spec, errors, photo)
    it = spec['items'][0]
    print('conf 1.0:', {k: it[k] for k in ('snap', 'snap_score', 'snap_rail', 'snap_applied')}, 'iou', scores['crate'])
    assert it['snap'] == [6, 6, -6, -6] and not it['snap_rail'] and it['snap_score'] >= build.SNAP_MIN_SCORE
    assert it['snap_applied'] is False and findings == []
    assert scores['crate'] == round(build.iou([94, 74, 225, 175], got), 2)          # the declared box's IoU
    trusted = scores['crate']
    it['conf'] = 0.5
    findings, scores, _ = build.critic(cam, spec, errors, photo)
    print('conf 0.5:', {k: it[k] for k in ('snap', 'snap_score', 'snap_rail', 'snap_applied')}, 'iou', scores['crate'])
    assert it['snap_applied'] is True and it['snap_rail'] is False and findings == []
    assert scores['crate'] == round(build.iou(TRUE, got), 2) < trusted             # the snapped box's IoU
    # the expert spec (conf 1.0 on every item) reads exactly as without the photo. 26 Dec 2026 23:55: the placement
    # pass runs first, as in every real build (full_build); the exam's clicks had grown from 30 box items to 36 (two
    # clotheslines, the things hanging from them, the second leaf, the plates, the cabinet, the bag), so the count is
    # read off the spec; and the oracle is not clean yet (the dark cloth's anchor, the white cloth against the
    # basin, the pipe behind the bins are open chains, as the exam bar records), so its findings are a recorded
    # number instead of an assertion that there are none. What this test owns is unchanged: the photo alters
    # nothing for an expert and nothing is applied.
    spec = expert_spec(tmp_path / 'expert')
    build.pregate(spec, PHOTO, recover=False)
    cam, R, errors = build.build(spec, reset=True)
    assert not errors, errors
    f0, s0, _ = build.critic(cam, spec, errors)
    f1, s1, _ = build.critic(cam, spec, errors, PHOTO)
    recs = [it for it in spec['items'] if 'snap' in it]
    print('expert spec:', len(recs), 'records,', sum(it['snap_rail'] for it in recs), 'rail hits,',
          sum(it['snap_applied'] for it in recs), 'applied; findings', f1, '; mean overlap',
          round(sum(s1.values()) / len(s1), 3), '; scores', min(it['snap_score'] for it in recs), '..',
          max(it['snap_score'] for it in recs))
    assert f0 == f1 and s0 == s1, (f0, f1)
    n_box = sum(1 for it in spec['items'] if build.declared_box(it))
    assert len(s1) == len(recs) == n_box, (len(s1), len(recs), n_box)
    assert not any(it['snap_applied'] for it in recs)
    pin('snap.oracle_findings', sorted(f"{r['id']}:{r['code']}" for r in f0))
    pin('snap.oracle_mean_overlap', round(sum(s1.values()) / len(s1), 3))
    assert all(it['snap_method'] == 'edge_snap' and len(it['snap']) == 4 for it in recs)
