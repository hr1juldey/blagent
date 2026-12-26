"""R1 (the recovery design, Q6 task 1): honest, REPORT-ONLY geometry gates that run before any render. PENETRATES
reads an item's box against the walls as HALF-SPACES (a box wholly behind a wall collides too, F5), against ONE
PRISM PER STAIR STEP (never the stairs' AABB, F4) and against the other items; OUTSIDE_ROOM reads a box wholly
outside the room; FLOATING reads a bottom above its support. The bar is the 5 mm skin. On today's builders, which
record no analytic boxes, the gate reads each object's evaluated-mesh world box and says so in every row."""
import json, re, time
from collections import Counter
import pytest
from blagent.smith import build, gates, steps
from blagent.smith.camera import Camera
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
ROOM = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=[60, 703])
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)


def expert_spec(root):
    """the 31 item expert project through the steps, as examples/reference_answers.py writes it"""
    p = steps.Project.new(str(root), PHOTO)
    steps.answer(p, 'calibrate', ra.CAL); steps.answer(p, 'room', dict(ra.ROOM))
    for t in range(6):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ra.ITEMS[t::6]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ra.ITEMS:
        steps.answer(p, 'locate:' + i['id'], {k: v for k, v in i.items() if k not in ('id', 'kind')})
        if i['id'] in ra.MATS:
            p.spec['items'][-1]['material'] = ra.MATS[i['id']]
    return p.spec


def test_synthetic_boxes_read_the_three_codes():
    """analytic boxes (R2's Obj.boxes, passed as `boxes=`): 3 cm into a wall plane, inside tread 1, 9 cm up, wholly
    outside, and 4 mm into a wall (nothing); identical evidences hash alike"""
    cam = Camera(**CAM)
    spec = dict(camera=CAM, room=dict(ROOM), items=[
        dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11),
        dict(id='in_wall', kind='block'), dict(id='on_tread', kind='block'), dict(id='floating', kind='block'),
        dict(id='outside', kind='block'), dict(id='touching', kind='block')])
    R = build.room_dims(cam, spec['room'])
    xl = R['left_wall']
    boxes = {'in_wall': [[xl - 0.03, 1.0, 0.0, xl + 0.2, 1.3, 0.3]],          # 3 cm past the left wall's plane
             'on_tread': [[0.6, 2.8, 0.0, 0.7, 2.9, 0.1]],                      # inside the first step's prism
             'floating': [[-0.3, 1.0, 0.09, -0.1, 1.3, 0.4]],                   # 9 cm above the floor, on nothing
             'outside': [[xl - 0.5, 1.0, 0.0, xl - 0.3, 1.3, 0.4]],             # wholly behind the left wall
             'touching': [[xl - 0.004, 2.0, 0.0, xl + 0.2, 2.2, 0.3]]}          # 4 mm into the wall: under the skin
    rows = gates.run(cam, spec, R, boxes=boxes)
    for r in rows:
        print(f"  {r['item']:9s} {r['code']:12s} {r['value']:.3f} against {r['against']:16s} [{r['source']}] {r['evidence']['solid']}")
    by = {(r['item'], r['code']): r for r in rows}
    assert len(by) == len(rows), 'one finding per item, code and target'
    w = by[('in_wall', 'PENETRATES')]
    assert w['value'] == 0.03 and w['against'] == 'left_wall' and w['bar'] == 0.005 and w['cls'] == 'placement'
    assert w['evidence']['solid'] == 'half_space' and w['source'] == 'prim' and w['conf'] == 1.0
    assert by[('on_tread', 'PENETRATES')]['against'] == 'stairs:tread 1'
    assert by[('on_tread', 'PENETRATES')]['value'] == pytest.approx(0.1, abs=1e-3)      # wholly inside: its thinnest side
    f = by[('floating', 'FLOATING')]
    assert f['value'] == 0.09 and f['against'] == 'floor'
    o = by[('outside', 'OUTSIDE_ROOM')]
    assert o['value'] == pytest.approx(0.3, abs=1e-3)                              # 30 cm from the room
    assert by[('outside', 'PENETRATES')]['against'] == 'left_wall'                 # F5: wholly behind the wall still collides
    assert by[('outside', 'PENETRATES')]['value'] == pytest.approx(0.5, abs=1e-3)
    assert not any(r['item'] == 'touching' for r in rows), '4 mm is inside the skin'
    assert not any(r['item'] == 'stairs' for r in rows), 'the stairs is a solid, never a subject'
    assert not any(r['against'] == 'stairs' for r in rows), 'never the stairs AABB (F4)'
    assert all(r['value'] > r['bar'] for r in rows)
    a = gates.Failure('placement', 'x', 'PENETRATES', 0.03, evidence=dict(against='left_wall', box=[1, 2, 3, 4, 5, 6]))
    b = gates.Failure('placement', 'y', 'PENETRATES', 0.9, evidence=dict(box=[1, 2, 3, 4, 5, 6], against='left_wall'))
    c = gates.Failure('placement', 'x', 'PENETRATES', 0.03, evidence=dict(against='left_wall', box=[1, 2, 3, 4, 5, 6.1]))
    assert a.sig() == b.sig() and len(a.sig()) == 10 and c.sig() != a.sig()
    assert a.key() == 'placement:x:PENETRATES' and a.excess() == pytest.approx(5.0)
    row = a.row()
    assert row['sig'] == a.sig() and row['against'] == 'left_wall' and 'evidence' not in row
    assert set(row) == {'cls', 'item', 'code', 'value', 'bar', 'conf', 'sig', 'against', 'source'}   # the ledger row
    assert a.report()['evidence'] == a.evidence
    with pytest.raises(ValueError):
        gates.Failure('box', 'x', 'PENETRATES', 0.03)
    json.dumps([r.report() for r in (a, b)])


def test_expert_spec_reads_its_pairs_and_names_treads(tmp_path):
    """today's expert spec through build.build (no render): the mesh-box fallback reads at least 25 findings, every
    stairs pair names a tread; the F2 float (blue_drum, table 9 cm) is gone with the frame() clamp (R5): the FLOATING rows
    are the children of unplaced parents and the two on the stairs (owner 26 Dec 2026: re-pinned to the measured room)"""
    spec = expert_spec(tmp_path / 'expert')
    cam, R, errors = build.build(spec, reset=True)
    assert not errors, errors
    t = time.time()
    rows = gates.run(cam, spec, R, errors)
    ms = (time.time() - t) * 1000
    report = dict(gates=rows)
    codes = Counter(r['code'] for r in rows)
    print(gates.line(rows), f'in {ms:.0f} ms')
    for r in rows:
        print(f"  {r['item']:14s} {r['code']:12s} {r['value']:.3f} against {r['against']:18s} [{r['source']}]")
    assert sum(codes.values()) >= 25 and codes['PENETRATES'] >= 25, codes
    need = {'cls', 'item', 'code', 'value', 'bar', 'conf', 'source', 'against', 'sig', 'evidence'}
    assert all(need <= set(r) for r in rows)
    # the bar is per code: 5 mm for a solid, CLOTH_DEPTH (4 cm) for two cloths hanging against one layer (26 Dec 19:14:
    # the garments moved onto the two lines; grey_towel into red_sari 9.6 cm stays a finding, listed in the audit)
    assert all(r['cls'] == 'placement' and r['bar'] in (0.005, gates.CLOTH_DEPTH) and r['value'] > r['bar'] and len(r['sig']) == 10
               for r in rows), [(r['item'], r['code'], r['value'], r['bar']) for r in rows if r['bar'] not in (0.005, gates.CLOTH_DEPTH) or r['value'] <= r['bar']]
    assert all(r['source'] == 'mesh' for r in rows), 'today\'s builders record no analytic boxes: the fallback says so'
    st = [r for r in rows if r['against'].startswith('stairs')]
    assert st and all(re.fullmatch(r'stairs:tread \d+', r['against']) for r in st), st
    assert {r['item'] for r in st} >= {'white_bucket', 'jerrycan'}
    assert not any(r['item'] == 'stairs' for r in rows)
    fl = {r['item']: r['value'] for r in rows if r['code'] == 'FLOATING'}
    # 26 Dec 19:12, measured: the garments on the two lines and the bulb (nudge -1.3) and the lintel and pillar (nudge
    # -0.12) hang where they were DECLARED to, so they read no wall FLOATING here; the two sari pieces read like every
    # flush wall cloth in this mesh-bounds fallback (0.23..0.27: the cloth's billow, not its plane)
    assert fl == pytest.approx(dict(alcove_sari_top=0.266, alcove_sari_low=0.251, orange_print=0.229, pink_scarf=0.229,
                                    dark_cloth=0.148, pipe=0.110, basin=0.058, jerrycan=0.047, broom=0.037), abs=0.002), fl
    assert ms < 30000, 'F7: a geometry gate costs milliseconds, not a build'
    json.dumps(report)
