"""Room C2: the Terrain geometry-node group (templates_snippet.gn_terrain) measured on its EVALUATED mesh, in process (bpy).
The requirements: Resolution-squared points and faces under 200k; terrain_mask, terrain_curv and terrain_wild stored as FLOAT on the
points; the field equals room/terrain.py wherever the two share it (the mask, the growth, the waves inside the box and their
Laplacian); the far field spans at least half a metre inside the amplitude; no seam across the box's outline."""
import bpy
import numpy as np
import pathlib
import pytest

from blagent.smith.room import terrain

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
IN = dict(Extent=40.0, Resolution=101, BoxMin=(-2.0, -2.0, 0.0), BoxMax=(2.0, 2.0, 3.0), Margin=1.0, Blend=2.0,
          WaveAmp=0.02, NoiseAmp=1.5, NoiseScale=6.0, Seed=7)            # a small site (0.4 m spacing) that still reaches both regimes
REF = dict(box_min=IN['BoxMin'], box_max=IN['BoxMax'], margin=IN['Margin'], blend=IN['Blend'],
           wave_amp=IN['WaveAmp'], noise_amp=IN['NoiseAmp'], noise_scale=IN['NoiseScale'], seed=IN['Seed'])


@pytest.fixture(scope='module')
def templates():
    ns = dict(TEMPLATES_SHA='under_test', __name__='templates_under_test')
    exec((CODE / 'templates_snippet.py').read_text(), ns)
    return ns


@pytest.fixture(scope='module')
def built(templates):
    g = templates['gn_terrain']()
    me = bpy.data.meshes.new('terrain_under_test'); ob = bpy.data.objects.new('terrain_under_test', me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    items = {it.name: it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in IN.items():
        kind = items[k].socket_type
        getattr(mod.properties.inputs, items[k].identifier).value = tuple(float(x) for x in v) if kind == 'NodeSocketVector' else (int(v) if kind == 'NodeSocketInt' else float(v))
    assert [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT' if it.name != 'Geometry'][:2] == ['Extent', 'Resolution']
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = ev.to_mesh()
    co = np.array([v.co[:] for v in m.vertices]); edges = np.array([e.vertices[:] for e in m.edges])
    attrs = {a.name: (a.domain, a.data_type, np.array([d.value for d in a.data])) for a in m.attributes if a.data_type == 'FLOAT'}
    out = dict(co=co, edges=edges, faces=len(m.polygons), attrs=attrs, group=g)
    d = terrain._dist_to_box(co[:, 0], co[:, 1], IN['BoxMin'], IN['BoxMax']); z = co[:, 2]; far = attrs['terrain_wild'][2] > 0.999
    print('\nTERRAIN GROUP measured: points', len(co), 'faces', len(m.polygons), '| z inside the box', round(float(z[d == 0].min()), 4), round(float(z[d == 0].max()), 4),
          '| z far (growth 1) range', round(float(z[far].max() - z[far].min()), 3), '| z overall', round(float(z.min()), 3), round(float(z.max()), 3),
          '| curv inside', round(float(np.abs(attrs['terrain_curv'][2][d == 0]).max()), 4), 'far', round(float(np.abs(attrs['terrain_curv'][2][far]).max()), 4))
    yield out
    ev.to_mesh_clear(); bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me); bpy.data.node_groups.remove(g)


def test_the_terrain_is_a_detail_of_the_library(templates):
    assert templates['GROUPS'].get('terrain') is templates['gn_terrain'] and templates['RELATIONS'].get('terrain') == 'detail'


def test_the_grid_has_resolution_squared_points_and_faces_under_200k(built):
    assert len(built['co']) == 101 * 101 and built['faces'] == 100 * 100 < 200_000
    x, y = built['co'][:, 0], built['co'][:, 1]
    assert np.allclose([x.min(), x.max(), y.min(), y.max()], [-20, 20, -20, 20], atol=1e-3)      # centred on the box centre, which is the object's origin


def test_the_three_attributes_are_floats_on_the_points(built):
    assert {'terrain_mask', 'terrain_curv', 'terrain_wild'} <= set(built['attrs'])
    assert all(built['attrs'][n][:2] == ('POINT', 'FLOAT') for n in ('terrain_mask', 'terrain_curv', 'terrain_wild'))


def test_the_mask_and_the_growth_are_the_reference_field(built):
    x, y = built['co'][:, 0], built['co'][:, 1]
    _, mask_ref = terrain.terrain_height(x, y, **REF)
    d = terrain._dist_to_box(x, y, IN['BoxMin'], IN['BoxMax'])
    growth_ref = terrain._smoothstep(IN['Margin'], IN['Margin'] + 3 * IN['Blend'] + 10, d)       # the reference's own definitions
    assert mask_ref.min() == 0 and mask_ref.max() == 1 and growth_ref.max() == 1                  # the small site reaches the pad, the ring and the far field
    assert np.abs(built['attrs']['terrain_mask'][2] - mask_ref).max() < 1e-5
    assert np.abs(built['attrs']['terrain_wild'][2] - growth_ref).max() < 1e-5


def test_inside_the_box_the_ground_is_the_waves_a_centimetre_down(built):
    inside = terrain._dist_to_box(built['co'][:, 0], built['co'][:, 1], IN['BoxMin'], IN['BoxMax']) == 0; assert inside.sum() > 50
    x, y = built['co'][:, 0], built['co'][:, 1]
    z_ref, _ = terrain.terrain_height(x, y, **REF)
    assert np.abs(built['co'][inside, 2] - z_ref[inside]).max() < 1e-5                           # no noise inside: the reference's own z
    assert built['co'][inside, 2].max() <= IN['WaveAmp'] - 0.01 + 1e-5 and built['co'][inside, 2].min() >= -IN['WaveAmp'] - 0.01 - 1e-5


def test_the_curvature_inside_the_box_is_the_waves_laplacian(built):
    x, y = built['co'][:, 0], built['co'][:, 1]
    deep = (x > IN['BoxMin'][0] + 0.15) & (x < IN['BoxMax'][0] - 0.15) & (y > IN['BoxMin'][1] + 0.15) & (y < IN['BoxMax'][1] - 0.15); assert deep.sum() > 50
    curv_ref = terrain.terrain_curvature(x[deep], y[deep], **REF)
    assert np.abs(built['attrs']['terrain_curv'][2][deep] - curv_ref).max() < 1e-4


def test_the_far_field_spans_half_a_metre_inside_the_amplitude(built):
    z = built['co'][:, 2]; far = built['attrs']['terrain_wild'][2] > 0.999; assert far.sum() > 100
    assert z[far].max() - z[far].min() >= 0.5
    assert np.abs(z).max() <= IN['NoiseAmp'] * 0.5 + IN['WaveAmp'] + 0.01 + 1e-4                   # the centred noise's half-range x NoiseAmp, plus the waves and the centimetre


def test_no_seam_across_the_box_outline(built):
    x, y, z = built['co'][:, 0], built['co'][:, 1], built['co'][:, 2]
    d = terrain._dist_to_box(x, y, IN['BoxMin'], IN['BoxMax']) == 0
    e = built['edges']; cross = d[e[:, 0]] != d[e[:, 1]]; assert cross.sum() > 20
    steps = np.abs(z[e[cross, 0]] - z[e[cross, 1]])
    assert steps.max() < 0.035                                                                    # a wave's step over 0.4 m plus the centimetre term, never a jump
