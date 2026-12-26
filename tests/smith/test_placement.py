"""R2 (the recovery design, Q1 Placement): the placement solver, ported from docs/design/proto/place.py. Pure maths
through a fake camera: a bottom row lands on its tread, the floor inside the flight is no support, the cheapest variant
that fits wins, a box wholly behind a wall is rejected, a table's primitives leave room for a shoe where its AABB does
not, the three relations, one wall failure for three items. Then the solver on synthetic specs through place.solve, and
the expert spec through full_build: the builders obey it['place'], the gate reads the ANALYTIC boxes (source 'prim'),
the gate line lists the placement findings and the distinct PENETRATES pairs are within the design's bar."""
import json, time
from collections import Counter
import pytest
from blagent.smith import build, gates, place, steps
from blagent.smith.camera import Camera
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
STAIRS = dict(d=2.758, h=0.162, n=11, tread=0.25, landing=0.54, x0=0.509, xt=0.609, x1=0.931)   # the exam flight
JOIN = {('pillar', 'ledge')}        # masonry of one alcove modelled as items: reported, not allowed (Q2 owns it)


def row(z, d):
    return CAM['vy'] + (CAM['height'] - z) * CAM['f'] / d


def expert_spec(root):
    """the 31 item expert project through the steps, as examples/reference_answers.py writes it"""
    p = steps.Project.new(str(root), PHOTO)
    steps.answer(p, 'calibrate', ra.CAL)
    steps.answer(p, 'room', dict(ra.ROOM))
    for t in range(6):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ra.ITEMS[t::6]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ra.ITEMS:
        steps.answer(p, 'locate:' + i['id'], {k: v for k, v in i.items() if k not in ('id', 'kind')})
        if i['id'] in ra.MATS:
            p.spec['items'][-1]['material'] = ra.MATS[i['id']]
    return p.spec


def test_supports_variants_and_relations():
    """the prototype's test list (docs/design/proto/test_place.py) on the ported maths with the exam camera as the fake
    camera, one analytic box per primitive, then synthetic specs through place.solve"""
    cam = Camera(**CAM)
    y = STAIRS['d'] + STAIRS['tread'] + 0.12                        # the middle of tread 2
    s = place.supports(cam, row(2 * STAIRS['h'], y), lambda d: (0.6, 0.8), STAIRS)
    assert s[0][1] == 'tread 2' and s[0][0] < 1e-6                   # a tread-top row lands on that tread
    assert [x[1] for x in s] == ['tread 2']                          # the floor inside the flight is no support
    y = STAIRS['d'] + 0.37
    assert [x[1] for x in place.supports(cam, row(2 * STAIRS['h'], y), lambda d: (-0.3, -0.1), STAIRS)] == ['floor']
    assert not [x for x in place.supports(cam, 648, lambda d: (0.6, 0.8), STAIRS) if x[1] != 'floor']   # between treads
    wall = {'back': dict(kind='half', box=[-9, 4.25, 0, 9, 99, 3], axis=1, plane=4.25, sign=-1)}   # gates.solids' shape
    v = [(c, c, dict(tag=c), [[0, 4.0, 0, 0.5, 4.0 + t, 1]]) for c, t in ((0, 0.4), (0.2, 0.3), (0.4, 0.2))]
    cost, tag, pl, boxes = place.choose(v, wall, {})
    assert cost == 0.4 and boxes[0][4] <= 4.255                     # the cheapest variant that fits wins
    _, _, _, blockers = place.choose([(0, 'x', {}, [[0, 4.5, 0, 0.5, 4.8, 1]])], wall, {})
    assert blockers['back'] > 0.2                                   # wholly behind a wall is rejected (F5)
    table = [[0, 0, .9, 1, 1, 1]] + [[x, y, 0, x + .05, y + .05, .9] for x in (0, .95) for y in (0, .95)]
    shoe = [[.4, .4, 0, .6, .6, .1]]
    assert place.pen(table, shoe) <= 0 < place.pen([[0, 0, 0, 1, 1, 1]], shoe)     # primitives, not the AABB (F4)
    assert place.relation([327, 434, 411, 482], [314, 482, 425, 677], 'barrel', 'bucket') == 'atop'
    assert place.relation([542, 540, 592, 685], [531, 668, 604, 762], 'bucket', 'bristles') == 'inside'
    assert place.relation([178, 473, 312, 566], [178, 470, 312, 655], 'table', 'sheet') == 'in_front'
    n = {'a': ('left_wall', .15), 'b': ('left_wall', .13), 'c': ('left_wall', .12), 'd': ('right_wall', .03)}
    assert place.shared_cause(n) == [('left_wall', .15, ['c', 'b', 'a'])]      # three items: one wall failure
    assert place.shared_cause({k: n[k] for k in 'ab'}) == []                    # two items: none
    assert place.box_box((1, 2, 3), (0.2, 0.4, 0.6)) == [0.9, 1.8, 2.7, 1.1, 2.2, 3.3]
    assert place.box_box((0, 0, 0), (2, 4, 6), (0, 0, 3.14159265 / 2)) == pytest.approx([-2, -1, -3, 2, 1, 3])
    r = place.Rec()
    r.box((0, 0, 0), (1, 1, 1)); r.cone((0, 0, 5), 0.5, 0.2, 2); r.tube((0, 0, 0), (1, 1, 1), 0.1)
    r.blob((3, 0, 0), (0.2, 0.3, 0.4)); r.add('cloth', 'm', (0,) * 4, Top_Left=(0, 2, 3), Top_Right=(1, 2, 3), Length=1, Depth=0.04)
    r.add('text', 'm', (0,) * 4, Text='A')
    assert len(r.boxes) == 5 and r.boxes[1] == [-0.5, -0.5, 4, 0.5, 0.5, 6] and r.boxes[3] == [2.8, -0.3, -0.4, 3.2, 0.3, 0.4]
    assert r.boxes[4] == [-0.02, 1.98, 1.98, 1.02, 2.02, 3.02]
    # synthetic specs through place.solve: a floor block is seated on the floor inside the +-8 px band, a block pointed
    # past the left wall is NO_FIT and left as pointed (no 'place'), its child BLOCKED_BY; on the stairs a bucket lands on
    # tread 1 and a block whose row is between treads is NO_SUPPORT
    R = dict(left_wall=-0.823, right_wall=0.949, back=4.25, ceiling=2.773)
    spec = dict(camera=CAM, room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=[60, 703]),
                items=[dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11),
                       dict(id='box', kind='block', box=[200, 700, 300, 849]),              # bottom row 849: the floor at 2.5 m
                       dict(id='in_wall', kind='block', box=[60, 420, 140, 700]),           # 30+ cm past the left wall
                       dict(id='bag', kind='lump', box=[70, 330, 130, 410], on='in_wall'),
                       dict(id='on_tread', kind='bucket', box=[531, 668, 604, 762], on='stairs'),
                       dict(id='between', kind='block', box=[511, 580, 558, 648], on='stairs')])
    t = time.time()
    spec, rows = place.solve(cam, R, spec)
    assert (time.time() - t) < 5
    by = {it['id']: it for it in spec['items']}
    assert 'place' not in by['stairs'] and 'place' in by['box'] and by['box']['place']['z'] == 0.0
    assert by['box']['place']['tag'] == 'floor'
    d0, d1 = cam.floor_depth(849 + place.TAU_PX), cam.floor_depth(849 - place.TAU_PX)
    assert d0 - 1e-9 <= by['box']['place']['d'] <= d1 + 1e-9                           # inside the +-8 px band
    assert by['on_tread']['place']['tag'] == 'tread 1' and by['on_tread']['place']['z'] == pytest.approx(STAIRS['h'], abs=1e-3)
    assert 'place' not in by['in_wall'] and 'place' not in by['bag'] and 'place' not in by['between']
    f = {r['item']: r for r in rows}
    assert f['in_wall']['code'] == 'NO_FIT' and f['in_wall']['against'] == 'left_wall' and f['in_wall']['value'] > 0.2
    assert f['in_wall']['evidence']['blockers']['left_wall'] == f['in_wall']['value']
    assert f['bag']['code'] == 'BLOCKED_BY' and f['bag']['against'] == 'in_wall' and f['bag']['evidence']['parent_code'] == 'NO_FIT'
    assert f['between']['code'] == 'NO_SUPPORT' and f['between']['evidence']['row'] == 648 and f['between']['value'] > f['between']['bar']
    assert set(f) == {'in_wall', 'bag', 'between'}, f
    for r in rows:
        assert r['cls'] == 'placement' and r['source'] == 'prim' and len(r['sig']) == 10
        assert r['code'] == 'NO_SUPPORT' or r['bar'] == gates.SKIN        # NO_SUPPORT's bar is 8 px in metres
    assert set(rows[0]) == {'cls', 'item', 'code', 'value', 'bar', 'conf', 'sig', 'against', 'source', 'evidence'}
    json.dumps(rows)
    # every code the solver emits has a HINTS line: next_card does HINTS[code] on a fix card
    assert set(place.CODES + (place.SHARED,)) <= set(steps.HINTS)
    # the builders obey the place: the block's recorded boxes sit on the floor at the solved depth, the bucket on tread 1
    ctx = {'room': R, 'depth': {}, 'steps': {'stairs': (STAIRS['d'], STAIRS['h'], 11)}}
    from blagent.smith import parts
    bx = {n: place.build_boxes(parts.PARTS[by[n]['kind']]['fn'], cam, by[n], ctx) for n in ('box', 'on_tread')}
    assert gates.union(bx['box'])[2] == 0.0 and gates.union(bx['box'])[1] == pytest.approx(by['box']['place']['d'])
    assert gates.union(bx['on_tread'])[2] == pytest.approx(STAIRS['h'], abs=1e-3)
    assert not [r for r in gates.run(cam, spec, R, (), boxes=bx) if r['code'] == 'PENETRATES' and r['item'] in bx]


@pytest.mark.exam_pin
def test_expert_spec_through_full_build(tmp_path):
    """the 31 item expert spec through full_build (place.solve before the first build): the gate reads the builders'
    analytic boxes (source 'prim'), the distinct PENETRATES pairs are within the design's bar (13; the ledge x pillar
    masonry join is reported, not allowed: Q2 owns it), the placement findings are listed with their HINTS; at the
    MEASURED back wall (4.82 m under ra.CAL) the drum and the table stand on the floor with no shim (the frame() clamp is
    gone, R5), the jerrycan sits on tread 2 and the white bucket is seated on tread 1 with no penetration after allowing its
    11 px row discrepancy under the explicit stairs anchor (owner 26 Dec 2026: re-pinned to the measured room)."""
    spec = expert_spec(tmp_path / 'expert')
    t = time.time()
    rep = build.full_build(spec, PHOTO, str(tmp_path / 'out'), samples=2, save=False)
    print(f'full_build {time.time() - t:.0f} s')
    print(rep['gate_line'])
    for r in rep['gates']:
        print(f"  {r['item']:14s} {r['code']:14s} {r['value']:.3f} against {str(r['against']):18s} [{r['source']}] {r['evidence']}")
    print('scores', len(rep['scores']), 'mean', round(sum(rep['scores'].values()) / max(len(rep['scores']), 1), 3),
          'min', min(rep['scores'].values()))
    assert rep['errors'] == {}, rep['errors']
    assert rep['id_pass']['width'] == 675 and rep['id_pass']['height'] == 899
    assert set(rep['item_scores']) == {it['id'] for it in spec['items']}
    assert all('route' in score for score in rep['item_scores'].values())
    assert {'n', 'dx_median', 'dy_median', 'mad', 'share', 'suspect'} <= set(rep['shift_distribution'])
    shell = {r['id']: r for r in rep['shell']}
    assert all({'state', 'visible', 'camera', 'epoch', 'stale'} <= set(r) for r in rep['shell'])
    assert shell['back_wall']['state'] == 'measured' and shell['back_wall']['f_state'] == 'assumed'
    assert shell['back_wall']['camera']['f'] > 0
    rows = rep['gates']
    pairs = {(r['item'], r['against']) for r in rows if r['code'] == 'PENETRATES'}
    assert len(pairs - JOIN) <= 13, sorted(pairs - JOIN)                  # the design's bar, distinct pairs
    assert all(r['cls'] == 'placement' and r['source'] == 'prim' and len(r['sig']) == 10 for r in rows)
    assert all(r['bar'] in (gates.SKIN, gates.WALL_OFF_MAX) for r in rows
               if r['code'] not in ('NO_SUPPORT', 'BLOCKED_BY'))
    c = Counter(r['code'] for r in rows)
    print('codes', dict(c))
    assert c['NO_FIT'] >= 6 and c['BLOCKED_BY'] == 0 and c['NO_SUPPORT'] == 0, c
    by = {it['id']: it for it in spec['items']}
    for n in ('table', 'blue_drum'):
        assert by[n]['place']['tag'] == 'floor' and by[n]['place']['z'] == 0.0, by[n]['place']
        assert not [r for r in rows if r['item'] == n and r['code'] == 'FLOATING'], 'the floor carries them'
    assert next(r for r in rows if r['code'] == 'NO_FIT')['item'] == 'dark_cloth'
    assert by['jerrycan']['place']['tag'] == 'tread 2'
    assert by['white_bucket']['place']['tag'] == 'tread 1'
    assert by['white_bucket']['place']['z'] == pytest.approx(0.178, abs=1e-3)  # measured 0.178 m riser
    for n in ('jerrycan', 'white_bucket'):
        assert not [r for r in rows if r['item'] == n and r['code'] == 'PENETRATES']
    rope = [r for r in rows if r['item'] == 'rope']
    assert len(rope) == 1 and rope[0]['code'] == 'FLOATING' and rope[0]['against'] == 'back_wall'
    assert rope[0]['evidence']['state'] == 'measured'  # the back-wall row is a measured shell value
    assert sum(rep['scores'].values()) / len(rep['scores']) >= 0.78, 'the 8-corner projection reads 0.797 (design)'
    assert all(s >= 0.55 for s in rep['scores'].values()), rep['scores']
    json.dumps(rep)
