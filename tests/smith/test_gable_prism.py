"""Room G2: the gable is a TRIANGULAR PRISM, not a plank (the owner, 27 Dec: "a triangle proper"): the roof's cross-section triangle,
its eave corners at -span/2 and +span/2 on the eave z and its ridge at eave z + rise, extruded along the ridge by the part's length,
centred on the part's position; 6 vertices and 5 faces (two triangles, three quads); yaw 0 the ridge along x, yaw 90 along y; never
wider or taller than the roof (every vertex on or under the roof's slopes). Built from the part by make_gable (the templates) and by
rebuild's block loop, so a gable without a claim is a prism too; a hand duplicate that shared its mesh gets its own; the object's
material, name, lo/hi and filing stay. In process (bpy)."""
import bpy
import pathlib
import pytest

from blagent.smith import elements as E
from blagent.smith import housekeeping as H

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
LONG = dict(id='long_roof_gable', asset='gable', at=[2.5, 14.765, 4.9], yaw=0, params=dict(length=0.2, span=6.0, rise=3.0))
TALL = dict(id='tall_roof_gable', asset='gable', at=[13.885, 7.17, 6.11], yaw=90, params=dict(length=0.2, span=8.14, rise=4.07))
TALL_BACK = dict(TALL, id='tall_roof_gable_back', at=[13.885, 19.27, 6.11])
WALL = dict(id='long_wall', asset='mass', at=[7.0885, 14.7638, 1.3948], yaw=0, params=dict(w=7.8, d=4.9693, h=3.5089))
GABLES = (LONG, TALL, TALL_BACK)


@pytest.fixture(scope='module')
def ns():
    """the Blender-side code, in the driver's order"""
    d = dict(TEMPLATES_SHA='under_test', __name__='room_under_test')
    for f in ('apply_snippet.py', 'organize_snippet.py', 'templates_snippet.py', 'housekeeping_snippet.py'):
        exec((CODE / f).read_text(), d)
    return d


@pytest.fixture
def room():
    """a scene named Room with nothing in it; what a test leaves (objects, collections, meshes, materials) is removed after"""
    sc = bpy.data.scenes.get('Room') or bpy.data.scenes.new('Room')
    before = dict(ob=set(bpy.data.objects), coll=set(bpy.data.collections), me=set(bpy.data.meshes), mat=set(bpy.data.materials))
    yield sc
    for ob in [o for o in bpy.data.objects if o not in before['ob']]: bpy.data.objects.remove(ob, do_unlink=True)
    for c in sorted((c for c in bpy.data.collections if c not in before['coll']), key=lambda c: -len(c.name)): bpy.data.collections.remove(c)
    for me in [m for m in bpy.data.meshes if m not in before['me'] and m.users == 0]: bpy.data.meshes.remove(me)
    for m in [m for m in bpy.data.materials if m not in before['mat'] and m.users == 0]: bpy.data.materials.remove(m)
    for o in list(sc.collection.objects): sc.collection.objects.unlink(o)


def _object(sc, name, shared=None):
    me = shared if shared is not None else bpy.data.meshes.new(name)
    if shared is None:
        me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.update()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    return ob


def expected(part):
    """the six corners of the prism over the part's own box: the triangle (the two bottom corners of the box's cross-section, the top
    centre) at both ends of the ridge axis"""
    m = E.ControlMesh.from_parts([part]).masses[part['id']]; lo, hi = [float(v) for v in m.lo], [float(v) for v in m.hi]
    cross = 1 if part.get('yaw', 0) == 0 else 0; along = 1 - cross
    tri = [(lo[cross], lo[2]), (hi[cross], lo[2]), ((lo[cross] + hi[cross]) / 2, hi[2])]
    pts = []
    for a in (lo[along], hi[along]):
        for c, z in tri:
            p = [0.0, 0.0, z]; p[along] = a; p[cross] = c; pts.append(tuple(round(v, 4) for v in p))
    return sorted(pts), lo, hi, cross, along


def _assert_prism(ob, part):
    pts, lo, hi, cross, along = expected(part); me = ob.data
    assert len(me.vertices) == 6 and len(me.polygons) == 5, (len(me.vertices), len(me.polygons))
    assert sorted(len(p.vertices) for p in me.polygons) == [3, 3, 4, 4, 4]               # the two triangles and the three quads
    got = sorted(tuple(round(v, 4) for v in (ob.matrix_world @ vert.co)[:]) for vert in me.vertices)
    assert got == pts, (got, pts)
    span, rise = hi[cross] - lo[cross], hi[2] - lo[2]; mid = (lo[cross] + hi[cross]) / 2
    for p in got:                                                                        # never above the roof's slopes: the roof plane over the cross coordinate
        assert p[2] <= lo[2] + rise * (1 - abs(p[cross] - mid) / (span / 2)) + 1e-9, p
    assert max(p[cross] for p in got) - min(p[cross] for p in got) == pytest.approx(span)  # exactly as wide as the roof
    assert max(p[2] for p in got) - min(p[2] for p in got) == pytest.approx(rise)          # exactly as tall as the roof
    assert max(p[along] for p in got) - min(p[along] for p in got) == pytest.approx(hi[along] - lo[along])   # the part's length along the ridge


@pytest.mark.parametrize('part', GABLES, ids=[p['id'] for p in GABLES])
def test_make_gable_is_a_triangular_prism(ns, room, part):
    ob = _object(room, part['id'])
    assert ns['make_gable'](part['id'], *ns['gable_box'](part)) == part['id']
    _assert_prism(ob, part)
    assert ob.get('asset') == 'gable' and ob.get('kind') == 'block' and ob.display_type == 'TEXTURED'
    assert ob.data.users == 1 and [tuple(round(c, 4) for c in row) for row in ob.matrix_world] == [(1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)]   # the mesh is in world coordinates
    assert me_material(ob) == 'Room_#5e524a'                                               # the gable's colour when the mesh had none


def me_material(ob):
    return ob.data.materials[0].name if ob.data.materials else None


def test_gable_box_is_the_resolvers_own_box(ns):
    """the shell path and the block loop build the same prism: both from the part's box as the resolver derives it"""
    for part in GABLES + (WALL,):
        m = E.ControlMesh.from_parts([part]).masses[part['id']]
        lo, hi, yaw = ns['gable_box'](part)
        assert [round(float(v), 6) for v in lo] == [round(float(v), 6) for v in m.lo] and [round(float(v), 6) for v in hi] == [round(float(v), 6) for v in m.hi] and yaw == part.get('yaw', 0)


def test_a_hand_duplicate_sharing_the_mesh_gets_its_own(ns, room):
    front = _object(room, 'tall_roof_gable'); back = _object(room, 'tall_roof_gable_back', shared=front.data)
    assert front.data == back.data and front.data.users == 2
    ns['make_gable']('tall_roof_gable', *ns['gable_box'](TALL))
    assert front.data != back.data and front.data.users == 1 and back.data.users == 1
    assert len(front.data.vertices) == 6 and len(back.data.vertices) == 8               # the duplicate keeps what it had until its own turn


def test_the_gable_keeps_its_material(ns, room):
    ob = _object(room, 'long_roof_gable'); m = bpy.data.materials.new('Room_daub'); ob.data.materials.append(m)
    ns['make_gable']('long_roof_gable', *ns['gable_box'](LONG))
    assert [x.name for x in ob.data.materials] == ['Room_daub']                            # the owner's material stays; none is added


def test_rebuild_builds_every_gable_part_as_a_prism(ns, room):
    """the block loop: a gable part is a prism whether or not a claim sits on it (the back gable had none); a block stays a box"""
    wall = _object(room, 'long_wall'); front = _object(room, 'tall_roof_gable'); back = _object(room, 'tall_roof_gable_back', shared=front.data)
    r = ns['rebuild']([], [WALL, LONG, TALL, TALL_BACK])
    assert r.get('error') is None and r['refused'] == [] and r['shells'] == 0, r        # no claim: the prism comes from the part alone
    for part in GABLES:
        ob = bpy.data.objects[part['id']]; _assert_prism(ob, part)
        lo, hi, _ = expected(part)[1:4]
        assert [round(v, 4) for v in ob['lo']] == [round(v, 4) for v in lo] and [round(v, 4) for v in ob['hi']] == [round(v, 4) for v in hi]   # the audit's box is the envelope
        assert ob.get('asset') == 'gable' and [c.name for c in ob.users_collection] == [part['id'] + '/mass']   # filed and named as before
    assert len(bpy.data.objects['long_wall'].data.vertices) == 8 and [c.name for c in wall.users_collection] == ['long_wall/mass']
    assert bpy.data.objects['tall_roof_gable'].data != bpy.data.objects['tall_roof_gable_back'].data


def test_the_code_passes_the_pre_flight():
    assert H.check_nodes((CODE / 'templates_snippet.py').read_text(), CODE / 'node_catalog.json') == []
    assert H.check_snippets(CODE) == []
