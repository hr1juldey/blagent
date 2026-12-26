"""R3 (the recovery design, Q2 Geometry from pixels, side walls only): is each side wall where the photo says it is?
A synthetic photo whose left wall junctions are drawn at -1.00 m is moved back within 2 cm, a wall drawn where the
model has it is ok, two lines that disagree give ask, a blank photo gives no opinion, a wall point inside an item's box
is OCCLUDED_CLICK, a NO_FIT whose only blockers are walls is BLOCKED_BY_WALL, both walls shifting one way is the
camera's. Then the exam photo at the measured room (owner 26 Dec 2026: re-pinned to the measured room): the left
wall's lines ask (the corner is the room card's lock, nothing moves), the right wall's floor line alone asks, and through
full_build (recover=True) every line is hidden by the items (no opinion), the gate reads <= 11 distinct PENETRATES
pairs and three BLOCKED_BY_WALL rows, no question."""
import json, time
from collections import Counter
import cv2, numpy as np, pytest
from PIL import Image
from blagent.smith import build, gates, place, silhouette, steps
from blagent.smith.camera import Camera
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)       # the exam's fixed camera (--calib)
ROOM = dict(left_wall=-0.823, right_wall=0.949, back=4.25, ceiling=2.773)  # build.room_dims of the exam room
JOIN = {('pillar', 'ledge')}        # masonry of one alcove modelled as items: reported, not allowed (Q2 owns it)


def picture(path, left=(None, None), right=(None, None)):
    """a grey 675x899 photo with the side walls' floor and ceiling junction lines drawn at the given x (metres)"""
    cam, im = Camera(**CAM), np.full((899, 675), 0.5, np.float32)
    for x, (xf, xc) in (('left_wall', left), ('right_wall', right)):
        for xx, z in ((xf, 0.0), (xc, ROOM['ceiling'])):
            if xx is None:
                continue
            a, b = (tuple(int(round(v)) for v in cam.pixel((xx, y, z))) for y in (1.2, ROOM['back']))
            cv2.line(im, a, b, 0.1, 2)
    Image.fromarray((im * 255).astype(np.uint8)).save(path)
    return str(path)


def exam_spec(root):
    """the blind exam's spec (out/exam_blind/project.json): the fixed camera, then the expert's cards"""
    p = steps.Project.new(str(root), PHOTO)
    p.spec['camera'] = dict(CAM)
    p.save()
    steps.answer(p, 'room', dict(ra.ROOM, back_wall_material='wallpaper'))
    for t in range(6):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ra.ITEMS[t::6]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ra.ITEMS:
        steps.answer(p, 'locate:' + i['id'], {k: v for k, v in i.items() if k not in ('id', 'kind')})
        if i['id'] in ra.MATS:
            p.spec['items'][-1]['material'] = ra.MATS[i['id']]
    return p.spec


def test_synthetic_walls_clicks_and_blockers(tmp_path):
    cam = Camera(**CAM)
    d = tmp_path / 'photos'
    d.mkdir()
    r = silhouette.wall(cam, picture(d / 'moved.png', (-1.0, -1.0)), ROOM, 'left_wall')
    assert r['verdict'] == 'move' and abs(r['x'] + 1.0) < 0.02 and r['conf'] >= 0.5, r   # recovered within 2 cm
    assert [l['z'] for l in r['lines']] == [0.0, ROOM['ceiling']] and all(l['disagrees'] for l in r['lines'])
    r = silhouette.wall(cam, picture(d / 'right.png', (-0.823, -0.823)), ROOM, 'left_wall')
    assert r['verdict'] == 'ok' and r['conf'] == 1.0 and r['dx'] == 0.0, r              # a correct wall is ok
    r = silhouette.wall(cam, picture(d / 'ask.png', (-1.05, -0.62)), ROOM, 'left_wall')
    assert r['verdict'] == 'ask' and r['conf'] == 0.3 and r['x'] == ROOM['left_wall'], r  # the lines disagree: ask
    r = silhouette.wall(cam, picture(d / 'blank.png'), ROOM, 'left_wall')
    assert r['verdict'] == 'no_opinion' and r['conf'] == 0.0, r                           # nothing to read
    r = silhouette.wall(cam, picture(d / 'open.png', (-1.0, None)), dict(ROOM, ceiling=None), 'left_wall')
    assert r['verdict'] == 'ask' and len(r['lines']) == 1, r        # one line alone (open sky) can never move a wall
    # the exam's own numbers on the support sweep (docs/design/proto/lines.py): 0.22 at the model, peak 0.62 at -1.12
    g = silhouette.gray(PHOTO)
    gx, gy = silhouette.gradients(g)
    assert silhouette.support(cam, gx, gy, ROOM['left_wall'], 0.0, 1.2, ROOM['back']) == pytest.approx(0.22, abs=0.01)
    assert silhouette.support(cam, gx, gy, -1.12, 0.0, 1.2, ROOM['back']) == pytest.approx(0.62, abs=0.01)
    # both walls: the camera rule (a wrong vanishing point shifts every line the same way: neither wall moves)
    V = silhouette.walls(cam, picture(d / 'shift.png', (-0.72, -0.72), (1.05, 1.05)), ROOM)
    assert [V[s]['verdict'] for s in silhouette.SIDES] == ['ask', 'ask'] and all('camera' in V[s] for s in V), V
    assert all(V[s]['conf'] < silhouette.MOVE_CONF for s in V)
    V = silhouette.walls(cam, picture(d / 'wide.png', (-1.0, -1.0), (1.1, 1.1)), ROOM)
    assert [V[s]['verdict'] for s in silhouette.SIDES] == ['move', 'move'], V    # a wider room: opposite ways
    # the recalibrate executor: a confident move lands in a COPY of R for this build, an ask moves nothing
    R2, moves = silhouette.apply_moves(dict(ROOM), V)
    assert abs(R2['left_wall'] + 1.0) < 0.02 and abs(R2['right_wall'] - 1.1) < 0.02 and R2['back'] == ROOM['back']
    assert ROOM['left_wall'] == -0.823 and set(moves) == set(silhouette.SIDES)
    assert silhouette.questions(V) == [], 'a moved wall and an agreeing one ask nothing'
    Va = silhouette.walls(cam, str(d / 'ask.png'), ROOM)
    R3, moves = silhouette.apply_moves(dict(ROOM), Va)
    assert R3 == ROOM and moves == {} and [q['wall'] for q in silhouette.questions(Va)] == ['left_wall']
    Vs = silhouette.walls(cam, str(d / 'shift.png'), ROOM)
    assert [q['wall'] for q in silhouette.questions(Vs)] == ['left_wall', 'right_wall']   # the camera rule asks both
    # the rows: one WALL_MUST_MOVE per moved wall (value |dx|), one WALL_UNCLEAR per unclear wall, cls room, the
    # sweep in the evidence; every code has a HINTS line (next_card does HINTS[code] on a re-ask card)
    rows = silhouette.verdict_rows(V)
    assert [(r['code'], r['item']) for r in rows] == [('WALL_MUST_MOVE', 'left_wall'), ('WALL_MUST_MOVE', 'right_wall')]
    assert all(r['cls'] == 'room' and r['source'] == 'photo' and r['bar'] == gates.SKIN and len(r['sig']) == 10 for r in rows)
    assert rows[0]['value'] == pytest.approx(0.177, abs=0.02) and rows[0]['conf'] == 1.0
    assert rows[0]['evidence']['lines'][0]['x'] == pytest.approx(-1.0, abs=0.02) and rows[0]['evidence']['moved'] is True
    unc = silhouette.verdict_rows(silhouette.walls(cam, str(d / 'shift.png'), ROOM))
    assert [r['code'] for r in unc] == ['WALL_UNCLEAR'] * 2 and all(r['conf'] == 0.3 and r['bar'] == silhouette.AGREE for r in unc)
    assert unc[0]['value'] == pytest.approx(0.1, abs=0.02) and 'camera' in unc[0]['evidence']
    assert silhouette.verdict_rows(silhouette.walls(cam, str(d / 'blank.png'), ROOM)) == []
    assert silhouette.line(V).startswith('walls: left_wall move -0.823 -> -1.01') and 'right_wall move +0.949 -> +1.08' in silhouette.line(V)
    assert set(silhouette.CODES) <= set(steps.HINTS)
    json.dumps(rows + unc)
    # OCCLUDED_CLICK: the exam's left wall point [75,800] lies inside grey_bucket [4,715,136,874] (F1); a point clear
    # of every box reads nothing; the value is how deep inside the box the point lies, in metres at its floor depth
    room = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=[60, 703])
    items = [dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11),
             dict(id='grey_bucket', kind='bucket', box=[4, 715, 136, 874]), dict(id='block', kind='block', box=[200, 700, 300, 849])]
    rows = silhouette.occluded_click(room, items, cam)
    assert [(r['item'], r['code'], r['against']) for r in rows] == [('left_wall', 'OCCLUDED_CLICK', 'grey_bucket')], rows
    assert rows[0]['cls'] == 'room' and rows[0]['conf'] == 1.0 and rows[0]['source'] == 'photo'
    assert rows[0]['evidence']['click'] == [75, 800] and rows[0]['evidence']['box'] == [4, 715, 136, 874]
    assert rows[0]['value'] == pytest.approx(61 * cam.floor_depth(800) / cam.f, abs=0.01) and rows[0]['value'] > 0.15
    px = silhouette.occluded_click(room, items)[0]
    assert px['value'] == 61 and px['evidence']['unit'] == 'px'        # without a camera the depth reads in px
    assert silhouette.occluded_click(dict(room, left_wall=[300, 880]), items, cam) == []
    # BLOCKED_BY_WALL: a NO_FIT whose only blockers are walls, one row per wall; mixed blockers or another code: none
    solver = [dict(item='a', code='NO_FIT', value=0.1, evidence=dict(blockers={'left_wall': 0.1})),
             dict(item='b', code='NO_FIT', value=0.1, evidence=dict(blockers={'left_wall': 0.1, 'table': 0.05})),
             dict(item='c', code='NO_FIT', value=0.0, evidence=dict(blockers={})),
             dict(item='d', code='SHIMMED', value=0.08, evidence={})]
    rows = silhouette.blocked_by_wall(None, ROOM, solver)
    assert [(r['item'], r['code'], r['value']) for r in rows] == [('left_wall', 'BLOCKED_BY_WALL', 0.1)], rows
    assert rows[0]['cls'] == 'room' and rows[0]['against'] == 'left_wall' and rows[0]['evidence']['items'] == {'a': 0.1}
    assert silhouette.blocked_by_wall(None, ROOM, solver[1:]) == []
    # the gate line lists the room class after the placement one
    line = gates.line([dict(code='PENETRATES', source='prim', cls='placement')] + rows + [dict(code='SHIMMED', source='prim', cls='placement')])
    assert 'PENETRATES 1; placement SHIMMED 1; room BLOCKED_BY_WALL 1' in line, line
    # a question is queued once per wall through steps (a rebuild does not repeat it)
    p = steps.Project.new(str(tmp_path / 'proj'), PHOTO)
    q = dict(step='room', wall='right_wall', q='Where does the right wall meet the floor?')
    steps.ask(p, q)
    steps.ask(p, dict(q))
    assert p.d['questions'] == [q] and len(steps.Project(p.root).d['questions']) == 1


@pytest.mark.exam_pin
def test_exam_photo_at_the_measured_room_asks_about_both_walls(tmp_path):
    """owner 26 Dec 2026: re-pinned to the measured room (back wall floor row 625 = 4.88 m, corner column 155 = left wall
    -0.98 m, rise 0.178, f assumed): the left wall's two lines are visible again and one of them disagrees with the card
    (ask, never a move: the corner is locked by the room card), the right wall's floor line alone asks; through full_build
    the item boxes hide every line (no opinion, nothing moves, no question), the corner click is clear of every box and
    the gate reads <= 11 distinct PENETRATES pairs with the three walls the solver's misfits blame"""
    spec = exam_spec(tmp_path / 'exam')
    cam = Camera(**spec['camera'])
    R = build.room_dims(cam, spec['room'])
    assert R['back'] == pytest.approx(4.88, abs=0.01) and R['left_wall'] == pytest.approx(-0.98, abs=0.01)   # the measured room
    V = silhouette.walls(cam, PHOTO, R)
    print(silhouette.line(V))
    L, Rr = V['left_wall'], V['right_wall']
    assert L['verdict'] == 'ask' and L['conf'] == silhouette.ASK_CONF and L['x'] == pytest.approx(-0.977, abs=0.005), L
    assert all(l['kept'] for l in L['lines']) and sum(l['disagrees'] for l in L['lines']) == 1, L['lines']
    assert L['lines'][0]['x'] == pytest.approx(-1.097, abs=0.03) and L['lines'][1]['x'] == pytest.approx(-1.047, abs=0.03)
    assert Rr['verdict'] == 'ask' and Rr['conf'] < 0.5, Rr
    assert silhouette.occluded_click(spec['room'], spec['items'], cam) == [], 'the corner click [155,625] lies in no box'
    t = time.time()
    rep = build.full_build(spec, PHOTO, str(tmp_path / 'out'), samples=2, save=False, recover=True)
    print(f'full_build {time.time() - t:.0f} s')
    print(rep['wall_line'])
    print(rep['gate_line'])
    for r in rep['gates']:
        print(f"  {r['item']:14s} {r['code']:16s} {r['value']:.3f} against {str(r['against']):18s} [{r['source']}] {r['evidence']}")
    print('questions', rep['questions'])
    print('findings', rep['findings'])
    print('room_m', rep['room_m'], 'moves', {k: round(v['dx'], 3) for k, v in rep['wall_moves'].items()})
    print('scores', len(rep['scores']), 'mean', round(sum(rep['scores'].values()) / max(len(rep['scores']), 1), 3),
          'min', min(rep['scores'].values()))
    assert rep['errors'] == {}, rep['errors']
    assert rep['findings'] == [], rep['findings']                    # the dark_cloth is built as pointed and seen
    assert len(rep['scores']) == 30 and 'dark_cloth' in rep['scores']
    assert not rep['walls']['left_wall']['moved'] and not rep['walls']['right_wall']['moved']
    assert all(not l['kept'] and l['hidden'] for v in rep['walls'].values() for l in v['lines'])   # the items hide every line
    assert rep['room_m']['left_wall'] == -0.98 and rep['room_m']['back'] == 4.88 and 'left_wall_adjusted' not in rep['room_m']
    assert spec['room']['left_wall'] == [155, 625], 'the room card is not edited'
    assert rep['wall_moves'] == {}
    pairs = {(r['item'], r['against']) for r in rep['gates'] if r['code'] == 'PENETRATES'}
    print('pairs', len(pairs), sorted(pairs - JOIN))
    assert len(pairs - JOIN) <= 11, sorted(pairs - JOIN)                 # the design's bar, distinct pairs
    room = [r for r in rep['gates'] if r['cls'] == 'room']
    c = Counter(r['code'] for r in room)
    assert c == dict(BLOCKED_BY_WALL=3) and {r['item'] for r in room} == {'back_wall', 'recess_wall', 'left_wall'}, c
    assert all(r['item'] != 'grey_bucket' for r in rep['gates']), 'the bucket fits at the measured wall'
    assert all(r['cls'] in ('placement', 'room') and len(r['sig']) == 10 for r in rep['gates'])
    assert '; room BLOCKED_BY_WALL 3' in rep['gate_line'], rep['gate_line']
    assert rep['questions'] == [], rep['questions']                    # a hidden line is no opinion, not a question
    assert sum(rep['scores'].values()) / len(rep['scores']) >= 0.75 and all(s >= 0.55 for s in rep['scores'].values())
    assert len(rep['gates']) == len(set(json.dumps(r, sort_keys=True) for r in rep['gates']))
    json.dumps(rep)
