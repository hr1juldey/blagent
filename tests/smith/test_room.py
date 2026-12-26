"""R1: the room closes (four walls, floor, an explicit ceiling) and build() never resets the file."""
import bpy
from blagent.smith import build

CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
ROOM = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838])
WALLS = ['back_wall', 'front_wall', 'left_wall', 'right_wall']


def spec(ceiling):
    return dict(camera=CAM, room=dict(ROOM, ceiling=ceiling), items=[])


def names(part):
    return sorted(o.name for o in bpy.data.objects if part in o.name)


def test_open_sky_has_no_ceiling_and_four_walls_and_floor():
    cam, R, errors = build.build(spec('none'))
    assert errors == {} and 'ceiling' not in R
    assert names('ceiling') == []
    assert names('wall') == WALLS
    assert names('floor') and all(n.startswith('floor_') for n in names('floor'))


def test_ceiling_builds_four_walls_floor_and_ceiling():
    cam, R, errors = build.build(spec([60, 703]))
    assert errors == {} and R['ceiling'] > 2.0
    assert names('wall') == WALLS
    assert len(names('ceiling')) == 1
    assert names('floor') and all(n.startswith('floor_') for n in names('floor'))


def test_the_walls_close_into_the_ceiling_and_the_sheet_overhangs_them():
    """owner 26 Dec 2026 (fault 11): thin gaps where the corrugated sheet meets the walls. The sheet's troughs dip
    below the wall tops but its ridges stand 3.2 cm above them, and it stopped at the wall faces: every wall now runs
    up into the ridges and the sheet overhangs the walls, so no sliver of sky shows along a joint"""
    import mathutils
    cam, R, errors = build.build(spec([60, 703]))
    assert errors == {}
    top = R['ceiling']
    dg = bpy.context.evaluated_depsgraph_get()

    def box(name):
        ev = bpy.data.objects[name].evaluated_get(dg)
        pts = [ev.matrix_world @ mathutils.Vector(c) for c in ev.bound_box]
        return ([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])

    for w in WALLS:
        assert box(w)[1][2] >= top + 0.027 - 1e-3, (w, box(w)[1][2])      # the wall top reaches the sheet's ridge underside
    lo, hi = box('ceiling')
    assert lo[0] <= R['left_wall'] - 0.16 - 0.25 and hi[0] >= R['right_wall'] + 0.16 + 0.25, (lo[0], hi[0])
    assert lo[1] <= build.FRONT - 0.12 - 0.25 and hi[1] >= R['back'] + 0.06 + 0.25, (lo[1], hi[1])


def test_build_never_resets_the_file():
    keep = bpy.data.objects.new('KEEP_ME', bpy.data.meshes.new('KEEP_ME'))
    bpy.context.collection.objects.link(keep)
    build.build(spec('none'))
    assert bpy.data.objects.get('KEEP_ME') == keep
    build.build(spec('none'))                      # a rebuild replaces its own objects, it piles nothing up
    assert bpy.data.objects.get('KEEP_ME') == keep
    every = [o.name for o in bpy.data.objects]
    assert len(every) == len(set(every)) and not any('.001' in n for n in every)
    assert names('wall') == WALLS
