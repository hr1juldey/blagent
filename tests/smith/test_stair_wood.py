"""room W2b: the Wood stage on every wooden member of the Stair (treads, stringers, handrail, balusters) inside the Stair group, and on
every gable block as its modifier: the six grain attributes on the evaluated mesh, the surface subdivided and displaced, the grain along
each member's own axis (a baluster stands, a tread runs across the stair, a stringer and the handrail run along the slant). In process (bpy)."""
import pathlib

import bpy
import pytest
from mathutils import Vector

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
ATTRS = ('ring_phase', 'ring_radius', 'earlywood', 'end_grain', 'grain_dir', 'log_rho')
LONG = dict(id='long_roof_gable', asset='gable', at=[2.5, 14.765, 4.9], yaw=0, params=dict(length=0.2, span=6.0, rise=3.0))
TALL = dict(id='tall_roof_gable', asset='gable', at=[13.885, 7.17, 6.11], yaw=90, params=dict(length=0.2, span=8.14, rise=4.07))


@pytest.fixture(scope='module')
def ns():
    d = dict(TEMPLATES_SHA='w2b_test', __name__='room_w2b')
    exec((CODE / 'templates_snippet.py').read_text(), d)
    return d


@pytest.fixture
def scene():
    sc = bpy.data.scenes.new('Room_W2b')
    yield sc
    for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.scenes.remove(sc)


def evaluated(sc, name):
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get(); ev = sc.objects[name].evaluated_get(dg); me = ev.to_mesh()
        verts = [(ev.matrix_world @ v.co).copy() for v in me.vertices]
        attrs = {a.name for a in me.attributes}
        grain = []
        if 'grain_dir' in attrs:
            import numpy as np
            arr = np.empty(len(me.vertices) * 3); me.attributes['grain_dir'].data.foreach_get('vector', arr); grain = arr.reshape(-1, 3)
        ev.to_mesh_clear()
    return verts, attrs, grain


def directions(grain):
    import numpy as np
    u = grain / np.maximum(np.linalg.norm(grain, axis=1)[:, None], 1e-9)
    return {tuple(round(float(c), 2) for c in row) for row in u}


def test_the_stairs_members_carry_wood(ns, scene):
    me = bpy.data.meshes.new('steps'); ob = bpy.data.objects.new('steps', me); scene.collection.objects.link(ob)
    ns['attach_stair']('steps', Vector((0, 0, 0)), dict(Run=1.95, Rise=1.5, Width=1.65, Steps=8, Rail=0.95, Thick=0.08))
    verts, attrs, grain = evaluated(scene, 'steps')
    assert all(a in attrs for a in ATTRS), sorted(attrs)
    assert len(verts) > 8 * 6 * 64, len(verts)                                           # the treads alone: 8 boxes subdivided 8 per edge
    d = directions(grain)
    assert (0.0, 0.0, 1.0) in d and (0.0, -1.0, 0.0) in d or (0.0, 1.0, 0.0) in d, sorted(d)[:12]   # a baluster stands, a tread runs across
    assert any(abs(x) > 0.5 and z > 0.4 for x, y, z in d), sorted(d)[:12]                 # a stringer or the handrail: along the slant (0.79, 0, 0.61)


@pytest.mark.parametrize('part', (LONG, TALL), ids=['long', 'tall'])


def test_every_gable_block_carries_wood(ns, scene, part):
    ob = bpy.data.objects.new(part['id'], bpy.data.meshes.new(part['id'])); scene.collection.objects.link(ob)
    ns['make_gable'](part['id'], *ns['gable_box'](part))
    assert [m.name for m in ob.modifiers if m.name == 'Wood' and m.node_group and m.node_group.name == 'Wood'] == ['Wood']
    verts, attrs, grain = evaluated(scene, part['id'])
    assert all(a in attrs for a in ATTRS), sorted(attrs)
    assert len(verts) > 6, len(verts)                                                     # subdivided so the surface can carry the grain
    d = directions(grain)
    want = (1.0, 0.0, 0.0) if part['yaw'] == 0 else (0.0, 1.0, 0.0)
    assert want in d or tuple(-c for c in want) in d, sorted(d)[:8]                       # the grain along the ridge
