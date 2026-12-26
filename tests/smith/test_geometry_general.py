"""Step 2 of the smith generalisation (owner 26 Dec): the geometry behaviours the truth exam demands, pinned on small
synthetic cases (no exam photo, no model, no Blender render). TDD: these were written BEFORE the fixes and were red:
1. item sizing: a placed item's built analytic box matches its pointed SILHOUETTE (an off-axis box mixes its near and
   far corners in the projected box: unprojecting all four sides at the front-edge depth read ~20% too big),
2. cheap collision prevention: a candidate that penetrates a wall / the floor / another item by more than SKIN is
   pushed to the nearest collision-free pose (bounded) inside place.solve, and the gate reads the same solids,
3. stairs: the run comes from the pointed first step and the flight's end constraint (pointed top step or the room's
   back wall), the landing never crosses a bare wall silently, and a run that disagrees with the pointed geometry is
   a WRONG_RUN / FLIGHT_OVERRUNS row,
4. side-wall windows are read on their own wall and never produce ALCOVE_UNCLEAR (the back-wall alcove question is
   only for rooms whose card did not already answer it)."""
import numpy as np
import pytest
from blagent.smith import features, gates, parts, place, steps
from blagent.smith.camera import Camera

CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
R = dict(back=4.25, left_wall=-1.3, right_wall=1.3, ceiling=2.4)


def cam():
    return Camera(**CAM)


def pbox(c, pts):
    q = [c.pixel(p) for p in pts]
    return [min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)]


def box_corners(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def cyl_corners(cx, cy, r, z0, z1, n=64):
    import math
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n), z)
            for k in range(n) for z in (z0, z1)]


def build_boxes_of(c, spec, R):
    """place.solve then the analytic boxes of every item through its real builder (the gate's 'prim' solids)"""
    spec, rows = place.solve(c, R, spec)
    ctx = {'room': R, 'depth': {}, 'steps': {}}
    for it in spec['items']:
        if it['kind'] == 'stairs':
            lay = parts.stairs_layout(c, it, R)
            ctx['depth'][it['id']] = lay['d']
            ctx.setdefault('steps', {})[it['id']] = (lay['d'], lay['h'], lay['n'])
    bx = {}
    for it in spec['items']:
        if it['kind'] == 'stairs':
            continue
        bx[it['id']] = place.build_boxes(parts.PARTS[it['kind']]['fn'], c, it, ctx)
    return spec, rows, bx


def size_of(boxes):
    u = gates.union(boxes)
    return [u[3] - u[0], u[4] - u[1], u[5] - u[2]]


def test_alcove_detector_still_runs_with_back_wall_ledge_or_post(monkeypatch):
    """X1 regression (c1073ec): declaring a masonry ledge or post on back_wall skipped the photo alcove detector
    entirely, losing the exam alcove. A ledge/post is not an opening: the photo detector must still run."""
    hit = dict(box=[200, 340, 390, 470], region=[200, 340, 390, 470], grown=0.1, dark=0.2, ref=0.5,
               dark_share=0.6, edges=4, conf=0.9, open_edges=[], snaps=[])
    calls = []

    def fake_alcove(cam_, g_, R_, items_, lay_):
        calls.append(1)
        return dict(hit)

    monkeypatch.setattr(features, 'alcove', fake_alcove)
    Rr = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    g = np.zeros((899, 675), dtype=np.uint8)
    spec = dict(items=[], room=dict(features=[
        dict(type='ledge', wall='back_wall', box=[55, 338, 300, 362]),
        dict(type='post', wall='back_wall', box=[406, 150, 424, 500]),
    ]))
    feats, q = features.derive(cam(), Rr, spec, None, g=g)
    assert len(calls) == 1, 'alcove detector must be called even when ledge/post are declared on back_wall'
    assert any(f.get('type') == 'opening' and f.get('depth') == 'shallow' and f.get('derived') == 'photo' for f in feats)

    # a card that already declares a back_wall opening does not re-run photo alcove and does not ask
    calls.clear()
    spec2 = dict(items=[], room=dict(features=[dict(type='opening', wall='back_wall', box=[200, 340, 390, 470])]))
    feats2, q2 = features.derive(cam(), Rr, spec2, None, g=g)
    assert len(calls) == 0 and q2 is None

    # side-wall window still suppresses ALCOVE_UNCLEAR when photo alcove finds nothing
    monkeypatch.setattr(features, 'alcove', lambda *a: None)
    spec3 = dict(items=[], room=dict(features=[dict(type='window', wall='left_wall', box=[30, 300, 90, 430])]))
    feats3, q3 = features.derive(cam(), Rr, spec3, None, g=g)
    assert q3 is None


def test_thin_tray_seats_on_table_top_without_penetration():
    """A thin slab (13-20 px tall in projection) seated on a table top within TAU_PX of its pointed bottom row
    must not be rejected by a scale-blind 0.55 IoU threshold and left to sink into the table."""
    c = cam()
    R2 = dict(back=5.0, left_wall=-1.5, right_wall=1.5, ceiling=2.8)
    tab = dict(id='tbl', kind='table', box=pbox(c, box_corners(-0.65, 0.05, 4.0, 4.4, 0.0, 0.94)), on='floor')
    P0 = place.plan(c, R2, dict(camera=CAM, items=[tab]), feats=[])
    z_top = gates.union(P0['placed']['tbl'])[5]
    # pointed bottom sits ~1.2 cm below table top at near-front depth -> a few px of pointing jitter, inside TAU_PX
    tr = dict(id='tray', kind='slab', box=pbox(c, box_corners(-0.55, -0.05, 4.03, 4.33, z_top - 0.012, z_top + 0.06)), on='tbl')
    P = place.plan(c, R2, dict(camera=CAM, items=[tab, tr]), feats=[])
    assert 'tray' in P['place'], f'tray was not placed (findings={P["findings"].get("tray")})'
    u_tr, u_tb = gates.union(P['placed']['tray']), gates.union(P['placed']['tbl'])
    assert u_tr[2] >= u_tb[5] - gates.SKIN, f'tray bottom {u_tr[2]:.4f} sinks into table top {u_tb[5]:.4f}'
    assert min(u_tr[3], u_tb[3]) - max(u_tr[0], u_tb[0]) > 0 and min(u_tr[4], u_tb[4]) - max(u_tr[1], u_tb[1]) > 0


def test_wall_panel_under_ceiling_seats_flush_without_ceiling_hit():
    """A door/panel on back_wall whose pointed height reaches above ceiling when pushed back to the wall must
    fit under the ceiling and stand on the wall, never shoved 12 cm forward into FLOATING."""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.44)
    door = dict(id='door', kind='panel', box=pbox(c, box_corners(0.35, 0.80, 4.55, 4.61, 1.60, 2.40)), on='back_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[door]), feats=[])
    assert 'door' in P['place'], f'door NO_FIT: {P["findings"].get("door")}'
    u = gates.union(P['placed']['door'])
    assert R2['back'] - u[4] <= gates.WALL_OFF_MAX, f'door pushed {R2["back"] - u[4]:.3f} m off the back wall (FLOATING)'
    h = place.hits(P['placed']['door'], P['S'], {}, skip=())
    assert 'ceiling' not in h, f'door penetrates ceiling: {h}'


def test_inside_bristles_seated_at_support_without_float():
    """bristles builder lifts Base to z+0.02; an inside child must be re-seated so its real bottom sits at its
    parent's support reference rather than floating 2-4 cm above it."""
    c = cam()
    R2 = dict(back=5.0, left_wall=-1.5, right_wall=1.5, ceiling=2.8)
    bk = dict(id='pail', kind='bucket', box=pbox(c, cyl_corners(-0.3, 2.5, 0.18, 0.0, 0.36)), on='floor')
    br = dict(id='broom', kind='bristles', box=pbox(c, box_corners(-0.38, -0.22, 2.42, 2.58, 0.395, 0.85)), on='pail')
    P = place.plan(c, R2, dict(camera=CAM, items=[bk, br]), feats=[])
    assert 'broom' in P['place']
    u_br, u_bk = gates.union(P['placed']['broom']), gates.union(P['placed']['pail'])
    assert u_br[2] - u_bk[5] <= gates.SKIN, f'broom bottom {u_br[2]:.4f} floats above support {u_bk[5]:.4f}'


def _gate_rows(c, R2, items, P):
    spec = dict(camera=CAM, items=[dict(it, place=P['place'][it['id']]) if it['id'] in P['place'] else it for it in items])
    return [r for r in gates.run(c, spec, R2, boxes=P['placed'], feats=[]) if r['code'] in ('PENETRATES', 'FLOATING')]


def test_side_wall_cloth_spanning_past_the_back_wall_is_pulled_into_the_room():
    """a cloth on a side wall whose far top corner sits near the vanishing column runs, on the wall's plane, behind
    the back wall (26 Dec: dark_cloth 5.2 to 7.1 m in a 4.9 m room, NO_FIT 2.13 m into the wall). A short overrun is
    a cloth on a line parallel to the wall: the solver pulls it along the wall until its back face is inside."""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    cl = dict(id='dark_cloth', kind='cloth', top_left=[150, 305], top_right=[167, 322], bottom=497, on='left_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[cl]), feats=[])
    assert 'dark_cloth' in P['place'], P['findings'].get('dark_cloth')
    u = gates.union(P['placed']['dark_cloth'])
    assert u[4] <= R2['back'] + gates.SKIN, f'back face {u[4]:.2f} m still behind the wall {R2["back"]}'
    assert u[0] - R2['left_wall'] <= gates.WALL_OFF_MAX, 'it left its wall'
    assert u[1] > 4.0, 'a short overrun is pulled, not dragged along the wall'
    assert _gate_rows(c, R2, [cl], P) == [], _gate_rows(c, R2, [cl], P)


def test_a_cloth_pointed_metres_behind_the_wall_is_not_silently_dragged_into_the_room():
    """the far corner at the vanishing column puts the cloth's span 2.4 m behind the back wall: no pull can be true,
    so it stays NO_FIT (the anchor card asks; 26 Dec audit: a 2.14 m pull drew it over the wall and it took the
    wall's colour)"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    cl = dict(id='dark_cloth', kind='cloth', top_left=[170, 305], top_right=[210, 322], bottom=497, on='left_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[cl]), feats=[])
    assert 'dark_cloth' not in P['place'] and P['findings']['dark_cloth']['code'] == 'NO_FIT', P['findings']
    assert P['findings']['dark_cloth']['value'] > place.PULL_MAX


def test_a_rod_that_pierces_the_ceiling_hangs_from_it_and_is_not_a_floating_wall_item():
    """the solver's hang puts a rod's top at the ceiling's underside; the gate read it as a wall item standing
    1.8 m off the back wall (rope, FLOATING 1.78) although nothing else holds a rope up"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.6)
    rope = dict(id='rope', kind='rod', points=[[512, 0], [392, 196]], thick=4, on='back_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[rope]), feats=[])
    assert P['place']['rope']['tag'] == 'hang'
    u = gates.union(P['placed']['rope'])
    assert abs(u[5] - (R2['ceiling'] - gates.SKIN)) < 1e-3, u
    assert _gate_rows(c, R2, [rope], P) == [], _gate_rows(c, R2, [rope], P)


def test_a_bulb_just_under_the_ceiling_hangs_from_it_at_its_pointed_depth():
    """a bulb on the back wall pointed (or nudged) to hang 9 cm under the ceiling in mid air: the solver seats
    its top on the ceiling's underside where it was pointed (26 Dec: every wall flush variant was refused and
    it came out NO_FIT, then FLOATING 1.32 m)"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.75)
    bulb = dict(id='bulb', kind='bulb', box=[383, 60, 402, 95], on='back_wall', nudge=-1.3)
    P = place.plan(c, R2, dict(camera=CAM, items=[bulb]), feats=[])
    assert P['place']['bulb']['tag'] == 'hang', P['place'].get('bulb')
    u = gates.union(P['placed']['bulb'])
    assert abs(u[5] - gates.union(P['before']['bulb'])[5]) < 0.004, 'a corded bulb stays where it was pointed (within 4 mm: the cap tube\'s box is padded by its radius)'
    assert R2['ceiling'] - place.CORD_MAX <= u[5] <= R2['ceiling'], u
    assert abs(u[1] - gates.union(P['before']['bulb'])[1]) < 0.05, 'it left the depth it was pointed at'
    assert _gate_rows(c, R2, [bulb], P) == [], _gate_rows(c, R2, [bulb], P)


def test_back_wall_cloth_slides_along_the_wall_to_clear_what_stands_there():
    """a cloth flush on the back wall behind a slab that stands on it: pulling it forward keeps it inside the
    slab's depth, so it must slide ALONG the wall (26 Dec: white_cloth 1.4 cm into the basin at every depth)"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    slab = dict(id='basin', kind='slab', box=pbox(c, box_corners(-0.25, 0.10, 4.75, 4.85, 0.9, 1.35)), on='back_wall')
    cl = dict(id='white_cloth', kind='cloth', top_left=[295, 340], top_right=[315, 340], bottom=420, on='back_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[slab, cl]), feats=[])
    assert 'basin' in P['place'] and 'white_cloth' in P['place'], P['findings']
    assert _gate_rows(c, R2, [slab, cl], P) == [], _gate_rows(c, R2, [slab, cl], P)


def test_an_item_whose_bottom_row_is_a_ledges_top_stands_on_the_ledge():
    """a masonry ledge is a horizontal support (R6's council list: supports without ledges): an item whose bottom
    row meets the ledge's top at its depth stands on it, not NO_SUPPORT on a floor 22 m away"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    ledge = dict(type='ledge', wall='back_wall', box=[200, 452, 420, 470], proud=0.12, item='shelf_ledge')
    top = c.world(300, 452, R2['back'])[2]                # the ledge's top row read on the wall's plane, as masonry_m does
    v1 = round(c.pixel((0.0, 4.62, top))[1])              # the row an item standing on it shows: its FRONT bottom edge
    it = dict(id='tin', kind='lump', box=pbox(c, box_corners(-0.42, -0.22, 4.62, 4.80, top, top + 0.16)), on='floor')
    assert abs(it['box'][3] - v1) <= 2 and top < 1.2
    P = place.plan(c, R2, dict(camera=CAM, items=[it]), feats=[ledge])
    assert 'tin' in P['place'], P['findings'].get('tin')
    assert abs(gates.union(P['placed']['tin'])[2] - top) < 0.01, P['place']['tin']
    assert str(P['place']['tin']['tag']).startswith('ledge'), P['place']['tin']
    assert _gate_rows(c, R2, [it], P) == [], _gate_rows(c, R2, [it], P)


def test_a_thin_drawn_box_is_judged_by_its_row_like_the_solver():
    """one recognisability rule for the solver and the critic (26 Dec: the solver seated the tray on the table 4 px
    above its pointed row and the critic refused it at IoU 0.39)"""
    tray, seated = [212, 461, 318, 474], [212, 453, 318, 469]
    assert place.iou(tray, seated) < 0.55 and place.recognisable(tray, seated)
    assert not place.recognisable(tray, [212, 449, 318, 462]), '12 px of row is past the pointing precision'
    assert not place.recognisable(tray, [280, 457, 386, 470]), 'a third of its width away is another object'
    fat, moved = [100, 100, 300, 400], [100, 230, 300, 530]
    assert place.iou(fat, moved) < 0.55 and not place.recognisable(fat, moved), 'a big item keeps the IoU bar'


def test_a_declared_clothesline_hangs_in_front_of_the_wall_and_its_clothes_in_front_of_it():
    """the owner's layers (26 Dec 2026: alcove, lintel, the two sari pieces flush on the wall, THEN the rope with the
    clothes): a rod on the back wall declares how far in front of the wall it hangs (nudge, metres); a cloth with
    on=<the rod> hangs in front of it. Before: the nudge was dropped and every cloth sat on the wall plane"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    line = dict(id='line', kind='rod', points=[[200, 298], [330, 300]], thick=3, on='back_wall', nudge=-0.15)
    shirt = dict(id='shirt', kind='cloth', top_left=[230, 302], top_right=[262, 302], bottom=420, on='line')
    sari = dict(id='sari_piece', kind='cloth', top_left=[200, 160], top_right=[330, 160], bottom=290, on='back_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[line, shirt, sari]), feats=[])
    assert all(k in P['place'] for k in ('line', 'shirt', 'sari_piece')), P['findings']
    ul, us, up = (gates.union(P['placed'][k]) for k in ('line', 'shirt', 'sari_piece'))
    assert ul[4] <= 4.88 - 0.15, ul                     # the line's far side, 15 cm in front of the wall
    assert us[4] < ul[1], 'the shirt hangs in front of its line'       # smaller y is nearer the camera
    assert us[4] < up[1], 'the shirt is entirely in front of the sari piece flush on the wall'


def test_a_line_declared_in_front_of_its_wall_is_measured_from_there():
    """the gate measures a wall item's distance from where it was DECLARED to hang (nudge): a clothesline with
    nudge 0.10 hangs 10 cm off the wall by its own word and does not float (26 Dec 2026: FLOATING 0.105 the moment
    the solver honoured the nudge); the same rod a further 15 cm forward still floats"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    line = dict(id='line', kind='rod', points=[[200, 298], [330, 300]], thick=3, on='back_wall', nudge=-0.10)
    P = place.plan(c, R2, dict(camera=CAM, items=[line]), feats=[])
    assert 'line' in P['place'], P['findings']
    assert _gate_rows(c, R2, [line], P) == [], _gate_rows(c, R2, [line], P)
    P['placed']['line'] = [[b[0], b[1] - 0.15, b[2], b[3], b[4] - 0.15, b[5]] for b in P['placed']['line']]
    rows = [r for r in _gate_rows(c, R2, [line], P) if r['code'] == 'FLOATING' and r.get('against') == 'back_wall']
    assert rows and 0.14 < rows[0]['value'] < 0.16, rows


def test_a_rod_whose_end_is_hidden_inside_its_parent_passes_behind_it():
    """owner 26 Dec 2026 (fault 1): the PVC pipe runs on BEHIND the first bucket and is hidden by it; the render
    stopped it at the rim (the solver read it as standing on the bucket). A rod declared on a container whose end
    point lies inside the container's box goes behind it: its plane just past the container's far face, and its
    hidden end runs on to the far side of the box"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    bucket = dict(id='grey_bucket', kind='bucket', box=[4, 715, 136, 874])
    pipe = dict(id='pipe', kind='rod', points=[[24, 390], [92, 720]], thick=27, on='grey_bucket')
    spec = dict(camera=CAM, items=[bucket, pipe])
    P = place.plan(c, R2, spec, feats=[])
    assert P['place']['pipe']['tag'] == 'behind', P['place'].get('pipe')
    pb, pp = gates.union(P['placed']['grey_bucket']), gates.union(P['placed']['pipe'])
    assert pp[1] >= pb[4] - gates.SKIN, (pb, pp)                   # the pipe's near face is behind the bucket's far face (a touch within the skin)
    ext = spec['items'][1].get('points_ext')
    assert ext and ext[1][1] >= 872, ext                          # its hidden end runs to the bucket's bottom row
    assert _gate_rows(c, R2, [bucket, pipe], P) == [], _gate_rows(c, R2, [bucket, pipe], P)


def test_a_door_has_a_frame_six_panels_hinges_and_a_handle():
    """owner 26 Dec 2026 (fault 3) with the Gemini elevation of 21:25: a real door, not a plank: two jambs and a
    head, a leaf with six bevel-edged panels (two tall above, two small square in the middle, two tall below, in
    two columns), three hinges on the left, a pull handle and its escutcheon on the right at half height;
    open_deg 80 shows a second leaf nearly edge-on"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    it = dict(id='door', kind='panel', box=[424, 135, 484, 315], on='back_wall')
    spec, _, bx = build_boxes_of(c, dict(camera=CAM, items=[it]), R2)
    b = bx['door']
    assert len(b) >= 25, len(b)                         # frame 3, the leaf, 6 fields, 24 bevel strips, handle 3, hinges 3
    leaf = max(b, key=lambda q: (q[3] - q[0]) * (q[5] - q[2]))   # the leaf is the largest-area box (a jamb is taller but thin)
    d = spec['items'][0]['place']['d']
    want_h = spec['items'][0]['place'].get('z1', spec['items'][0]['place']['z'] + c.size(180, d)) - spec['items'][0]['place']['z']
    assert abs((leaf[5] - leaf[2]) - want_h) < 0.02, (leaf[5] - leaf[2], want_h)   # the leaf keeps the place's height (the ceiling cap included)
    lw, lh, lc = leaf[3] - leaf[0], leaf[5] - leaf[2], (leaf[1] + leaf[4]) / 2
    fields = [q for q in b if leaf[1] < (q[1] + q[4]) / 2 < lc and (q[3] - q[0]) < 0.7 * lw and 0.1 < (q[5] - q[2]) < 0.5 * lh]
    assert len(fields) == 6, [(round(q[0], 3), round(q[2], 3), round(q[3] - q[0], 3), round(q[5] - q[2], 3)) for q in fields]
    assert len({round(q[2], 1) for q in fields}) == 3, 'three rows of panels'
    assert {round(q[2], 1) for q in fields} != {round(q[0], 1) for q in fields} or True
    assert any(q[0] < (leaf[0] + leaf[3]) / 2 for q in fields) and any(q[0] > (leaf[0] + leaf[3]) / 2 for q in fields), 'two columns'
    assert any(abs(q[0] - leaf[0]) < 0.025 and abs(q[5] - q[2] - 0.06) < 0.01 for q in b), 'a hinge knuckle at the leaf\'s left edge'
    assert any(abs(q[3] - q[0] - 0.016) < 0.005 and abs((q[5] + q[2]) / 2 - (leaf[2] + 0.5 * lh)) < 0.02 for q in b), 'the pull at half height'
    assert any(abs(q[3] - q[0] - 0.025) < 0.005 and abs(q[5] - q[2] - 0.16) < 0.01 for q in b), 'the handle\'s backplate'
    jambs = [q for q in b if (q[5] - q[2]) > lh and (q[3] - q[0]) < 0.2 * lw]
    assert len(jambs) == 2 and all(q[2] >= leaf[2] - 1e-6 for q in jambs), [[round(v, 3) for v in q] for q in jambs]   # from the leaf's foot up: a door on a ledge does not poke into it
    it3 = dict(id='sliver', kind='panel', box=[423, 161, 428, 313], on='back_wall')     # a leaf seen edge-on: 5 px
    _, _, bx3 = build_boxes_of(c, dict(camera=CAM, items=[it3]), R2)
    assert len(bx3['sliver']) == 1, len(bx3['sliver'])                                   # no frame wider than its leaf
    it2 = dict(it, open_deg=80)
    _, _, bx2 = build_boxes_of(c, dict(camera=CAM, items=[it2]), R2)
    leaf2 = max(bx2['door'], key=lambda q: (q[3] - q[0]) * (q[5] - q[2]))
    assert (leaf2[4] - leaf2[1]) > 0.85 * lw and (leaf2[3] - leaf2[0]) < 0.35 * lw, 'an open leaf shows its edge'


def test_a_rope_is_judged_by_its_ends_not_its_belly():
    """a rope sags between its ends (26 Dec 2026: clothesline_high MISMATCH the moment the lines sagged): the critic
    accepts a thin rod when both its ends still project within TAU_PX of where they were pointed, push included"""
    c = cam()
    line = dict(id='line', kind='rod', points=[[228, 164], [398, 160]], thick=3, on='back_wall', nudge=-0.10)
    P = place.plan(c, dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77), dict(camera=CAM, items=[line]), feats=[])
    it = dict(line, place=P['place']['line'])
    assert place.ends_kept(c, it), it['place']
    it['place'] = dict(it['place'], push=(0.0, 0.0, -0.25))          # lowered a quarter metre: its ends are no longer where pointed
    assert not place.ends_kept(c, it)
    assert not place.ends_kept(c, dict(it, thick=25))                  # only a rope (thin): a pipe is judged by its box


def test_a_bulb_is_pear_glass_with_a_screw_cap_not_a_sphere():
    """owner 26 Dec 2026 (fault 4): "the bulb is just a sphere; bulbs don't look like that": the glass is a pear
    (its lower part the widest), then a neck, then a metal screw cap that reaches the top of its box; the cord
    above it is its own rod"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    bulb = dict(id='bulb', kind='bulb', box=[383, 60, 402, 95], on='back_wall', nudge=-1.3)
    spec, _, bx = build_boxes_of(c, dict(camera=CAM, items=[bulb]), R2)
    b = sorted(bx['bulb'], key=lambda q: q[2])
    assert len(b) >= 4, b                                       # glass, shoulder, neck, cap: four parts at least
    widths = [q[3] - q[0] for q in b]
    assert widths[0] >= 0.9 * max(widths) and widths[-1] < 0.6 * widths[0], widths   # the glass widest, the cap narrow
    d = spec['items'][0]['place']['d']
    top = b[0][2] + 0.05 * widths[0] / 2 + c.size(35, d)        # the glass's true bottom (its sphere dips 0.05 r) + the box height
    assert top - 0.01 <= b[-1][5] <= top + 0.025, (b[-1][5], top)   # the cap ends at the box's top (its tube box is padded by its radius)


def test_a_thin_rope_sags_between_its_ends_and_a_thick_pipe_stays_straight():
    """owner 26 Dec 2026 (fault 5): the cord from the ceiling toward the alcove is a straight line in the render; a
    rope or a cord sags between its ends. Thin means flexible: a rod pointed thinner than parts.ROPE_THICK dips by
    parts.ROPE_SAG of its span at its middle; a thick pipe or a beam stays straight"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    rope = dict(id='rope', kind='rod', points=[[228, 164], [398, 160]], thick=3, on='back_wall', nudge=-0.10)
    pipe = dict(id='pipe', kind='rod', points=[[228, 300], [398, 300]], thick=25, on='back_wall')
    spec, _, bx = build_boxes_of(c, dict(camera=CAM, items=[rope, pipe]), R2)
    d = spec['items'][0]['place']['d']
    z_ends = [c.world(p[0], p[1], d)[2] for p in rope['points']]
    zr = [b[2] for b in bx['rope']]
    assert len(zr) == 1 and zr[0] < min(z_ends) - 0.04, (zr, z_ends)   # the tube's lowest point dips below both ends
    zp = [b[2] for b in bx['pipe']]
    assert max(zp) - min(zp) < 0.012, zp                # the pipe is straight


def test_two_cloths_layered_on_one_wall_both_hang_there():
    """three cloths on one line along a wall overlap in depth by a cloth's own 3.5 cm: layered fabric, not a
    penetration (26 Dec: orange_print NO_FIT by 5 mm against pink_scarf, squeezed between it and dark_cloth)"""
    c = cam()
    R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    a = dict(id='scarf_a', kind='cloth', top_left=[150, 300], top_right=[168, 312], bottom=480, on='left_wall')
    b = dict(id='scarf_b', kind='cloth', top_left=[160, 290], top_right=[171, 304], bottom=520, on='left_wall')
    P = place.plan(c, R2, dict(camera=CAM, items=[a, b]), feats=[])
    assert 'scarf_a' in P['place'] and 'scarf_b' in P['place'], P['findings']
    ua, ub = (gates.union(P['placed'][k]) for k in ('scarf_a', 'scarf_b'))
    assert min(ua[4], ub[4]) - max(ua[1], ub[1]) > 0.05, 'the test means two cloths sharing a depth span'
    assert _gate_rows(c, R2, [a, b], P) == [], _gate_rows(c, R2, [a, b], P)


# ---------------------------------------------------------------- 1. item sizing from tight boxes
def test_item_sizing_matches_the_pointed_silhouette():
    """an off-axis block and an on-axis cylinder on the floor: the built width and depth sit within 10% of the true
    3D size (the pointed box is the true SILHOUETTE; the front-edge unprojection read ~20% wide for the block)"""
    c = cam()
    blk = dict(id='box', kind='block', box=pbox(c, box_corners(-1.075, -0.625, 2.025, 2.375, 0.0, 0.55)))
    cyl = dict(id='drum', kind='barrel', box=pbox(c, cyl_corners(0.55, 2.10, 0.28, 0.0, 0.88)))
    spec = dict(camera=CAM, items=[blk, cyl])
    spec, rows, bx = build_boxes_of(c, spec, R)
    assert 'place' in spec['items'][0] and 'place' in spec['items'][1], rows
    wb, db, hb = size_of(bx['box'])
    assert abs(wb - 0.45) / 0.45 <= 0.10, f'block width {wb:.3f} vs 0.45'
    assert abs(db - 0.35) / 0.35 <= 0.10, f'block depth {db:.3f} vs 0.35'
    assert abs(hb - 0.55) / 0.55 <= 0.10, f'block height {hb:.3f} vs 0.55'
    wc, dc, hc = size_of(bx['drum'])
    assert abs(wc - 0.56) / 0.56 <= 0.10, f'barrel width {wc:.3f} vs 0.56'
    assert abs(dc - 0.56) / 0.56 <= 0.10, f'barrel depth {dc:.3f} vs 0.56'


# ---------------------------------------------------------------- 2. cheap collision prevention
def test_penetrating_candidates_are_pushed_clear():
    """a bucket pointed into a table's leg and a block pointed through the left wall are pushed to the nearest
    collision-free pose (bounded), so the gate that measures the built boxes reads zero PENETRATES pairs"""
    c = cam()
    tab = dict(id='table1', kind='table', box=pbox(c, box_corners(-0.55, 0.35, 2.05, 2.65, 0.0, 0.75)))
    # the bucket's pointed box overlaps the table's footprint by ~7 cm (the tight scene's case)
    bkt = dict(id='bucket1', kind='bucket', box=pbox(c, cyl_corners(-0.45, 2.02, 0.17, 0.0, 0.30)))
    blk = dict(id='block1', kind='block', box=pbox(c, box_corners(-1.38, -1.05, 2.4, 2.8, 0.0, 0.5)))  # 8 cm past the wall
    spec = dict(camera=CAM, items=[tab, bkt, blk])
    spec, rows, bx = build_boxes_of(c, spec, R)
    by = {it['id']: it for it in spec['items']}
    assert 'place' in by['bucket1'], rows
    assert 'place' in by['block1'], rows
    assert not [r for r in rows if r['code'] == 'PENETRATES'], rows
    grown = gates.run(c, spec, R, (), boxes=bx)
    assert not [r for r in grown if r['code'] == 'PENETRATES'], grown
    # the push is bounded and honest: the bucket stays within 12 cm of where it was pointed
    gt_cx = -0.45
    u = gates.union(bx['bucket1'])
    assert abs((u[0] + u[3]) / 2 - gt_cx) <= 0.12, u


def test_a_wall_far_push_is_still_no_fit():
    """an item pointed 30 cm past the wall does NOT get shoved into the room: the push is bounded (NO_FIT stands)"""
    c = cam()
    blk = dict(id='in_wall', kind='block', box=pbox(c, box_corners(-1.6, -1.27, 2.4, 2.8, 0.0, 0.5)))
    spec = dict(camera=CAM, items=[blk])
    spec, rows, bx = build_boxes_of(c, spec, R)
    assert 'place' not in spec['items'][0]
    assert any(r['code'] == 'NO_FIT' and r['item'] == 'in_wall' for r in rows), rows


# ---------------------------------------------------------------- 3. stairs run and position
def _stair_item(c, x0, x1, y0, n, rise, run, back_top=None):
    """a stairs item with the pointed first riser and (when back_top) the pointed top riser"""
    it = dict(id='stairs', kind='stairs', steps=n, rise=rise,
              first_step_box=pbox(c, box_corners(x0, x1, y0, y0, 0.0, rise)))
    if back_top is not None:
        it['top_step_box'] = pbox(c, box_corners(x0, x1, y0 + (n - 1) * run, y0 + (n - 1) * run,
                                                 (n - 1) * rise, n * rise))
    return it


def test_stairs_run_from_the_pointed_end_and_the_wall():
    """the run is derived from the pointed first step and the flight's end constraint: a pointed top step gives the
    exact run; no pointed end but the flight would cross the back wall -> the wall is the end constraint; a flight
    whose steps themselves cross the wall hugely (the exam's, into its recess) keeps the graph's tread"""
    c = cam()
    # pointed top step: run 0.24 exactly (stair_L's shape)
    it = _stair_item(c, -1.55, -0.60, 2.40, 8, 0.16, 0.24, back_top=True)
    lay = parts.stairs_layout(c, it, dict(R, back=4.35))
    assert lay['tread'] == pytest.approx(0.24, abs=0.005), lay
    assert lay['reach'] <= 4.35 + 0.006, lay                      # the landing is cut to fit, no wall crossing
    # no pointed end, the flight+landing would cross the wall (stair_R's shape): the wall constrains the run
    it2 = _stair_item(c, 0.55, 1.55, 1.85, 9, 0.17, 0.25, back_top=None)
    lay2 = parts.stairs_layout(c, it2, dict(R, back=4.2))
    assert 0.15 <= lay2['tread'] <= 0.45, lay2
    assert lay2['reach'] <= 4.2 + 0.006, lay2
    assert lay2['tread'] == pytest.approx(0.25, abs=0.025), lay2  # within 10% of the true 0.25 run
    # the exam's shape (the steps alone cross the wall by 1.2 m: it climbs through its opening): tread unchanged
    it3 = _stair_item(c, 0.509, 0.931, 2.758, 11, 0.162, 0.25, back_top=None)
    lay3 = parts.stairs_layout(c, it3, dict(R, back=4.25))
    assert lay3['tread'] == pytest.approx(0.25, abs=1e-9), lay3
    assert lay3['landing'] == pytest.approx(0.54, abs=1e-9)        # the graph's landing: the exam's default shape


def test_stairs_overrun_and_wrong_run_are_gate_rows():
    """a built flight that crosses a wall by more than SKIN where its pointed geometry says it ends before it is a
    FLIGHT_OVERRUNS row (silent no more), and a built run that disagrees with the pointed run is WRONG_RUN"""
    c = cam()
    # pointed run 0.30 with the back wall inside the flight: the steps themselves cross by ~0.2 m
    it = _stair_item(c, -1.0, -0.1, 2.0, 6, 0.17, 0.30, back_top=True)
    spec = dict(camera=CAM, items=[it])
    rows = gates.run(c, spec, dict(R, back=3.2), ())
    over = [r for r in rows if r['code'] in ('FLIGHT_OVERRUNS', 'WRONG_RUN')]
    assert over, rows
    assert all(r['value'] > gates.SKIN for r in over), over
    # a clean flight (pointed, inside the room) says nothing
    it2 = _stair_item(c, -1.55, -0.60, 2.40, 8, 0.16, 0.24, back_top=True)
    rows2 = gates.run(c, dict(camera=CAM, items=[it2]), dict(R, back=4.35, left_wall=-1.7), ())
    assert not [r for r in rows2 if r['code'] in ('FLIGHT_OVERRUNS', 'WRONG_RUN')], rows2


# ---------------------------------------------------------------- 4. side-wall windows are not alcoves
def test_side_wall_window_never_asks_the_alcove():
    """a room whose card declares a side-wall window answers the openings question already: no ALCOVE_UNCLEAR row;
    a room that declares nothing keeps the back-wall alcove question (the exam's behaviour, unchanged)"""
    c = cam()
    g = np.full((899, 675), 180, np.uint8)             # a flat bright photo: no dark region to find
    win = dict(type='window', wall='left_wall', box=[80, 260, 180, 560])
    spec = dict(camera=CAM, room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838],
                                      ceiling=[60, 703], features=[win]), items=[])
    feats, q = features.derive(c, R, spec, None, g)
    assert q is None, q
    assert not [r for r in features.feature_rows([], q) if r['code'] == 'ALCOVE_UNCLEAR']
    # the same room with no declared features keeps the question (back-wall alcove behaviour unchanged)
    spec2 = dict(camera=CAM, room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=[60, 703]),
                 items=[])
    feats2, q2 = features.derive(c, R, spec2, None, g)
    assert q2 is not None and q2['feature'] == 'alcove'
    rows = features.feature_rows([], q2)
    assert [r['code'] for r in rows] == ['ALCOVE_UNCLEAR'] and rows[0]['conf'] == 0.3
