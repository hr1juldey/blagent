"""C4 parity: the stairs part builds the photo's flight through the staircase graph.

build.build(spec) returns (cam, room metres, errors); the part's object is bpy.data.objects['stairs'].
Risers are counted from the tread tops, not from sx_step (the graph's repeat zone stamps the last index on
everything) and not from distinct vertex z (the bricks have 1040 of them).
"""
import bpy, numpy as np, pytest
from blagent.smith import build

PHOTO = dict(camera=dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35),
             room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none'),
             items=[dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11, on='floor')])
RISE = 0.162                                   # the riser's 50 px at d 2.758 m, clamped into [0.12, 0.22] by the part


@pytest.fixture(scope='module')
def flight():
    cam, R, errors = build.build(PHOTO)
    assert errors == {}, errors
    return cam


def _face_range(me, name):
    """per face: (min, max) of a float attribute named `name` over the face's vertices"""
    a = me.attributes[name]
    nf = len(me.polygons)
    if a.domain == 'CORNER':
        v = np.empty(len(me.loops), np.float32); a.data.foreach_get('value', v)
    else:
        assert a.domain == 'POINT', a.domain                   # the evaluated mesh keeps every sx_ attribute on points
        v = np.empty(len(me.vertices), np.float32); a.data.foreach_get('value', v)
        vl = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vl)
        v = v[vl]
    face = np.repeat(np.arange(nf), _ints(me, 'loop_total'))
    mn = np.full(nf, np.inf); mx = np.full(nf, -np.inf)
    np.minimum.at(mn, face, v); np.maximum.at(mx, face, v)
    return mn, mx


def _ints(me, name):
    a = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get(name, a); return a


def tread_levels(me):
    """z of the tread tops, one per riser. The slab is sx_part 1 (skin 0, bricks 2); its upward faces are where a tread
    carries real area: a z counts when the upward faces within 2 cm of it total 0.03 m2 or more (a tread is 0.075 m2 up,
    chips and lips stay under 0.005 m2), and the counted z's form one run per tread (risers are 16 cm apart). The level
    is the top of the run's band. Gaps alone do not separate treads: a chip's faces bridge them."""
    mn, mx = _face_range(me, 'sx_part')
    nf = len(me.polygons)
    nz = np.empty(nf * 3, np.float32); me.polygons.foreach_get('normal', nz)
    area = np.empty(nf, np.float32); me.polygons.foreach_get('area', area)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    vl = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vl)
    cz = np.bincount(np.repeat(np.arange(nf), _ints(me, 'loop_total')), weights=co[vl, 2], minlength=nf) / _ints(me, 'loop_total')
    up = (mn > 0.99) & (mx < 1.01) & (nz.reshape(-1, 3)[:, 2] > 0.9)
    z, a = cz[up], area[up]
    zs = np.unique(np.round(z, 3))
    heavy = zs[np.array([a[np.abs(z - s) <= 0.02].sum() >= 0.03 for s in zs])]
    assert len(heavy), 'no upward slab face with area'
    runs = np.split(heavy, np.where(np.diff(heavy) > 0.05)[0] + 1)
    return [float(z[np.abs(z - r.mean()) <= 0.025].max()) for r in runs]


def test_stairs_part_builds_the_flight(flight):
    cam = flight
    ob = bpy.data.objects['stairs']
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    try:
        assert len(me.polygons) > 20000, len(me.polygons)
        levels = tread_levels(me)
    finally:
        ev.to_mesh_clear()
    assert len(levels) == 11, levels                       # eleven risers
    assert max(levels) == pytest.approx(11 * RISE, abs=0.03), levels
    box = build.projected_box(cam, 'stairs')
    assert box is not None
    assert box[3] == pytest.approx(806, abs=8), box        # the pointed bottom of the first step
