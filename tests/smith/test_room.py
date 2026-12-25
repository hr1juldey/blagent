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
