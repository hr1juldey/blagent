"""R3b (the orchestrator's ruling on the gate's semantics): the photo snap is a CHECK for untrusted boxes, never a
correction of an expert's. build.critic records snap, snap_score, snap_rail and snap_applied on every declared box
and takes the snapped box for the IoU only when conf < SNAP_UNTRUSTED_CONF, no side hit the search rail and the
score is at least SNAP_MIN_SCORE. A block on a synthetic photo, its box 6 px off the drawn rectangle: with conf 1.0
the IoU stays on the declared box (snap_applied False); the same item with conf 0.5 takes the snapped box. The expert
spec (conf 1.0 on every item) reads exactly as without the photo: 0 findings, 30 equal scores, nothing applied."""
import pytest
from PIL import Image
from blagent.smith import build, steps
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
TRUE = [100, 80, 219, 169]          # the drawn rectangle: columns 100..219, rows 80..169


def expert_spec(root):
    """the 31 item expert project through the steps, as examples/reference_answers.py writes it"""
    p = steps.Project.new(str(root), PHOTO)
    steps.answer(p, 'calibrate', ra.CAL); steps.answer(p, 'room', dict(ra.ROOM))
    p.spec['room']['back_wall_material'] = 'wallpaper'
    for t in range(6):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ra.ITEMS[t::6]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ra.ITEMS:
        steps.answer(p, 'locate:' + i['id'], {k: v for k, v in i.items() if k not in ('id', 'kind')})
        if i['id'] in ra.MATS:
            p.spec['items'][-1]['material'] = ra.MATS[i['id']]
    return p.spec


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
    # the expert spec (conf 1.0 on every item) reads exactly as without the photo
    spec = expert_spec(tmp_path / 'expert')
    cam, R, errors = build.build(spec, reset=True)
    assert not errors, errors
    f0, s0, _ = build.critic(cam, spec, errors)
    f1, s1, _ = build.critic(cam, spec, errors, PHOTO)
    recs = [it for it in spec['items'] if 'snap' in it]
    print('expert spec:', len(recs), 'records,', sum(it['snap_rail'] for it in recs), 'rail hits,',
          sum(it['snap_applied'] for it in recs), 'applied; findings', f1, '; mean overlap',
          round(sum(s1.values()) / len(s1), 3), '; scores', min(it['snap_score'] for it in recs), '..',
          max(it['snap_score'] for it in recs))
    assert f0 == f1 == [] and s0 == s1 and len(s1) == 30
    assert len(recs) == 30 and all(it['snap_applied'] is False for it in recs)
    assert all(it['snap_method'] == 'edge_snap' and len(it['snap']) == 4 for it in recs)
    assert sum(s1.values()) / len(s1) == pytest.approx(0.862, abs=0.002)
