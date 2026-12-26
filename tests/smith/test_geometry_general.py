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
