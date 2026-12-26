"""R2: the geometry signature ported from scene_harness v0.4 (blender/geometry_signature.py): every tagged object's
EVALUATED geometry (world-space vertices rounded to 6 digits, edges, loops, faces, the material index histogram and
the named attribute payload) hashed to one sha256 per object and one over the scene. The same spec built twice must
give the same digests, and one item's box moved must change exactly that item's object: the room, the stairs and
their cutter are built from the same numbers, so nothing else may drift."""
import bpy, pytest
from blagent.smith import build, signature

CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
ROOM = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none')
STAIRS = dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11, on='floor')


def spec(block_box):
    return dict(camera=CAM, room=ROOM,
                items=[STAIRS, dict(id='block', kind='block', box=block_box, on='floor')])


def _sign(sp):
    """build the spec (build() purges the previous build's tagged data), then sign every tagged mesh object"""
    _, _, errors = build.build(sp)
    assert errors == {}, errors
    names = sorted(o.name for o in bpy.context.scene.objects if build.TAG in o.keys() and o.type == 'MESH')
    return signature.scene_geometry_signature(bpy.context.scene, names, include_payload=False)


@pytest.fixture(scope='module')
def signed():
    """three builds: the spec twice, then the block 5 px to the right"""
    a = _sign(spec([100, 700, 160, 740]))
    b = _sign(spec([100, 700, 160, 740]))
    moved = _sign(spec([105, 700, 165, 740]))
    return a, b, moved


def test_the_same_spec_built_twice_gives_equal_signatures(signed):
    a, b, _ = signed
    assert len(a['objects']) == len(b['objects']) > 50                     # the room's tiles, walls, stairs, cutter, block
    assert a['scene_geometry_digest'] == b['scene_geometry_digest']
    assert {n: r['geometry_digest'] for n, r in a['objects'].items()} == \
           {n: r['geometry_digest'] for n, r in b['objects'].items()}
    assert signature.diff(a, b)['equivalent']
    s = a['objects']['stairs']                                             # the record names what it hashed
    assert s['face_count'] > 20000 and s['loop_count'] >= s['face_count'] * 4
    assert sum(s['material_index_histogram'].values()) == s['face_count']
    assert {'sx_part', 'sx_dtype', 'sx_step'} <= set(s['attribute_names'])
    assert s['attribute_names'] == sorted(s['attribute_names']) and 'material_index' not in s['attribute_names']
    assert 'payload' not in s                                               # include_payload=False keeps only the record
    assert a['objects']['fall_cutter_662']['face_count'] > 1000            # the hidden cutter is signed too
    assert len(s['geometry_digest']) == 64 and len(a['scene_geometry_digest']) == 64


def test_one_moved_box_changes_exactly_one_object(signed):
    _, b, moved = signed
    d = signature.diff(b, moved)
    assert d['changed_objects'] == ['block'] and not d['missing_objects'] and not d['added_objects']
    assert len(d['unchanged_objects']) == len(b['objects']) - 1
    assert b['scene_geometry_digest'] != moved['scene_geometry_digest']
    assert b['objects']['block']['vertex_count'] == moved['objects']['block']['vertex_count']   # the same box, elsewhere
