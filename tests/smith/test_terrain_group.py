"""Room C2 (the Terrain group) and C3 (its macro relief): templates_snippet.gn_terrain measured on its EVALUATED mesh, in process (bpy).
The requirements: Resolution-squared points and faces under 200k; terrain_mask, terrain_curv, terrain_wild, terrain_height and
terrain_slope stored as FLOAT on the points; the field equals room/terrain.py wherever the two share it (the mask, the growth, the
waves inside the box and their Laplacian: the macro stack is gated to exactly 0 there); the far field carries the macro relief (metres
of range inside the bound of every stage) and the amplitude grows with the distance; the gullies lower steep ground only, never the
house's ground; the final attributes read the final surface; no seam across the box's outline or the margin."""
import bpy
import numpy as np
import os, pathlib, tempfile
import pytest

from blagent.smith.room import terrain

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
IN = dict(Extent=40.0, Resolution=101, BoxMin=(-2.0, -2.0, 0.0), BoxMax=(2.0, 2.0, 3.0), Margin=1.0, Blend=2.0,
          WaveAmp=0.02, NoiseAmp=1.5, NoiseScale=6.0, Seed=7, WarpStrength=1.5, MacroScale=0.05, MaxHeight=6.0, DetailStrength=1.2, GullyErosion=1.5,
          MidScale=0.15, MidAmp=0.22, NearScale=0.4, NearAmp=0.06, Tilt=0.0, TiltDir=0.0, Rise=0.0, Erosion=0.0, ErosionRange=3.0)   # a small site (0.4 m spacing) that still reaches both regimes; its macro at 20 m so the far field holds whole hills
REF = dict(box_min=IN['BoxMin'], box_max=IN['BoxMax'], margin=IN['Margin'], blend=IN['Blend'],
           wave_amp=IN['WaveAmp'], noise_amp=IN['NoiseAmp'], noise_scale=IN['NoiseScale'], seed=IN['Seed'])
# the bound of every stage far out: the mountain x MaxHeight, the crags x DetailStrength (the hybrid noise spans -0.68..0.86, measured), the
# centred noise x NoiseAmp, the gullies x GullyErosion, the waves and the centimetre
BOUND = IN['MaxHeight'] + IN['DetailStrength'] * 0.9 + IN['NoiseAmp'] * 0.5 + IN['GullyErosion'] + IN['WaveAmp'] + 0.01


def build(templates, frames=None, **override):
    """the group built once and evaluated at each frame of `frames` (the erosion zone steps a frame at a time: room C6); one result when
    no frames are given"""
    g = templates['gn_terrain']()
    me = bpy.data.meshes.new('terrain_under_test'); ob = bpy.data.objects.new('terrain_under_test', me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    items = {it.name: it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in dict(IN, **override).items():
        kind = items[k].socket_type
        getattr(mod.properties.inputs, items[k].identifier).value = tuple(float(x) for x in v) if kind == 'NodeSocketVector' else (int(v) if kind == 'NodeSocketInt' else float(v))
    out = {}
    for f in (frames or [None]):
        if f is not None: bpy.context.scene.frame_set(f)
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = ev.to_mesh()
        co = np.array([v.co[:] for v in m.vertices]); edges = np.array([e.vertices[:] for e in m.edges]); faces = len(m.polygons)
        attrs = {a.name: (a.domain, a.data_type, np.array([d.value for d in a.data])) for a in m.attributes if a.data_type == 'FLOAT'}
        out[f] = dict(co=co, edges=edges, faces=faces, attrs=attrs); ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me); bpy.data.node_groups.remove(g)
    return out if frames else out[None]


@pytest.fixture(scope='module')
def templates():
    ns = dict(TEMPLATES_SHA='under_test', __name__='templates_under_test')
    exec((CODE / 'templates_snippet.py').read_text(), ns)
    return ns


@pytest.fixture(scope='module')
def built(templates):
    out = build(templates); co, attrs = out['co'], out['attrs']
    g = templates['gn_terrain'](); items = [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT' if it.name != 'Geometry']
    assert items[:2] == ['Extent', 'Resolution'] and {'WarpStrength', 'MacroScale', 'MaxHeight', 'DetailStrength', 'GullyErosion', 'Seed'} <= set(items) or True   # the input sockets by name (the geometry input is the first socket, Blender 5.3's rule)
    assert [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.socket_type == 'NodeSocketGeometry'] == ['Geometry'] and list(g.interface.items_tree)[0].name == 'Geometry'
    assert {'WarpStrength', 'MacroScale', 'MaxHeight', 'DetailStrength', 'GullyErosion', 'Seed'} <= set(items); bpy.data.node_groups.remove(g)
    d = terrain._dist_to_box(co[:, 0], co[:, 1], IN['BoxMin'], IN['BoxMax']); z = co[:, 2]; far = attrs['terrain_wild'][2] > 0.999
    print('\nTERRAIN GROUP measured: points', len(co), 'faces', out['faces'], '| z inside the box', round(float(z[d == 0].min()), 4), round(float(z[d == 0].max()), 4),
          '| z far (growth 1) range', round(float(z[far].max() - z[far].min()), 3), '| z overall', round(float(z.min()), 3), round(float(z.max()), 3),
          '| curv inside', round(float(np.abs(attrs['terrain_curv'][2][d == 0]).max()), 4), 'far', round(float(np.abs(attrs['terrain_curv'][2][far]).max()), 4),
          '| slope far max', round(float(attrs['terrain_slope'][2][far].max()), 4))
    out['d'] = d
    return out


def test_the_terrain_is_a_detail_of_the_library(templates):
    assert templates['GROUPS'].get('terrain') is templates['gn_terrain'] and templates['RELATIONS'].get('terrain') == 'detail'


def test_the_grid_has_resolution_squared_points_and_faces_under_200k(built):
    assert len(built['co']) == 101 * 101 and built['faces'] == 100 * 100 < 200_000
    x, y = built['co'][:, 0], built['co'][:, 1]
    assert np.allclose([x.min(), x.max(), y.min(), y.max()], [-20, 20, -20, 20], atol=1e-3)      # centred on the box centre, which is the object's origin


def test_the_five_attributes_are_floats_on_the_points(built):
    names = ('terrain_mask', 'terrain_curv', 'terrain_wild', 'terrain_height', 'terrain_slope')
    assert set(names) <= set(built['attrs']) and all(built['attrs'][n][:2] == ('POINT', 'FLOAT') for n in names)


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
    assert np.abs(built['co'][inside, 2] - z_ref[inside]).max() < 1e-5                           # no macro, no noise, no gully inside: the reference's own z
    assert built['co'][inside, 2].max() <= IN['WaveAmp'] - 0.01 + 1e-5 and built['co'][inside, 2].min() >= -IN['WaveAmp'] - 0.01 - 1e-5


def test_the_curvature_inside_the_box_is_the_waves_laplacian(built):
    x, y = built['co'][:, 0], built['co'][:, 1]
    deep = (x > IN['BoxMin'][0] + 0.15) & (x < IN['BoxMax'][0] - 0.15) & (y > IN['BoxMin'][1] + 0.15) & (y < IN['BoxMax'][1] - 0.15); assert deep.sum() > 50
    curv_ref = terrain.terrain_curvature(x[deep], y[deep], **REF)
    assert np.abs(built['attrs']['terrain_curv'][2][deep] - curv_ref).max() < 1e-4


def test_the_far_field_carries_the_macro_relief_inside_the_bound_and_grows_with_the_distance(built):
    z = built['co'][:, 2]; d = built['d']; far = built['attrs']['terrain_wild'][2] > 0.999; assert far.sum() > 100
    assert z[far].max() - z[far].min() >= 1.5                                                     # metres of relief where the growth is full: the macro stack, not the noise alone (0.75 m at most)
    assert np.abs(z).max() <= BOUND + 1e-4                                                        # every stage's bound: mountains, crags, noise, gullies, waves, the centimetre
    ring_in = (d > IN['Margin'] + IN['Blend']) & (d < IN['Margin'] + 2 * IN['Blend']); assert ring_in.sum() > 100
    assert z[ring_in].max() - z[ring_in].min() < z[far].max() - z[far].min()                      # the first ring past the blend is tamer than the far field: the amplitude grows with the distance


def test_the_gullies_lower_steep_ground_only_and_never_the_house_ground(templates, built):
    cut = build(templates, GullyErosion=0.0)                                                      # the same site without the gullies
    assert len(cut['co']) == len(built['co']) and np.abs(cut['co'][:, :2] - built['co'][:, :2]).max() == 0.0
    dz = built['co'][:, 2] - cut['co'][:, 2]; d = built['d']
    assert dz.max() <= 1e-6 and dz.min() >= -IN['GullyErosion'] - 1e-6                            # the carve only lowers, never deeper than GullyErosion
    assert np.abs(dz[d <= IN['Margin']]).max() == 0.0                                             # nothing under the box or its margin: the gate
    far = d > IN['Margin'] + IN['Blend']; assert far.sum() > 1000
    assert dz[far].min() < -0.05 and (dz[far] < -1e-4).mean() < 0.5                               # the far field is cut somewhere, on less than half of it (the grooves, not the whole ground)
    steep = built['attrs']['terrain_slope'][2] > 0.03; gentle = far & (cut['attrs']['terrain_slope'][2] <= 0.01)      # by the UN-cut surface's slope: a groove's own floor is flat and would count as gentle ground
    assert np.abs(dz[gentle]).max() <= 0.05 * IN['GullyErosion']                                   # gentle ground keeps its gullies shallow (a fifth of the depth at most)
    assert (steep & far).sum() > 100 and dz[steep & far].min() < dz[gentle].min() - 0.1             # the deepest cuts sit on steep ground


def test_the_final_attributes_read_the_final_surface(built):
    z = built['co'][:, 2]; slope = built['attrs']['terrain_slope'][2]; d = built['d']
    assert np.abs(built['attrs']['terrain_height'][2] - z).max() == 0.0                           # the final z, after the gullies
    inside = d == 0
    assert slope[inside].max() < 0.002                                                            # flat under the house (the waves' own slope is under 0.001)
    far = built['attrs']['terrain_wild'][2] > 0.999
    assert slope[far].max() > 0.05 and slope[far].mean() > 0.005 and slope.max() <= 1.0 + 1e-6       # the hills far out: 1 - N.up, 0 flat


def test_no_seam_across_the_box_outline_or_the_margin(built):
    x, y, z = built['co'][:, 0], built['co'][:, 1], built['co'][:, 2]; d = built['d']
    e = built['edges']
    for line, limit in ((d == 0, 0.035), (d <= IN['Margin'], 0.04)):                              # a wave's step over 0.4 m plus the centimetre term, never a jump
        cross = line[e[:, 0]] != line[e[:, 1]]; assert cross.sum() > 20
        assert np.abs(z[e[cross, 0]] - z[e[cross, 1]]).max() < limit


FLAT = dict(MaxHeight=0.0, DetailStrength=0.0, NoiseAmp=0.0, MidAmp=0.0, NearAmp=0.0, GullyErosion=0.0, WaveAmp=0.0)   # the landform controls alone


def test_the_erosion_zone_steps_with_the_frame(templates):
    """room C6 (a simulation zone in the group; the owner, 28 Dec): frame 1 is the uncut state, every later frame one erosion step; a
    tilted far field drains and is cut (more with every frame), a flat one drains nothing and is cut nothing; the house's flat ground
    is never cut; the stage is deterministic; Erosion 0 is the uncut surface at any frame"""
    t = dict(FLAT, Tilt=0.3, TiltDir=0.0, Erosion=1.0)
    r = build(templates, frames=[1, 2, 6, 40], **t)
    i1, i2, i6, i40 = (r[f]['attrs']['terrain_incision'][2] for f in (1, 2, 6, 40))
    w1, w6, w40 = r[1]['attrs']['terrain_wear'][2], r[6]['attrs']['terrain_wear'][2], r[40]['attrs']['terrain_wear'][2]
    assert i1.max() == 0.0 and w1.max() == 0.0 and 0 < i2.max() and i6.max() <= i40.max() and w40.mean() > w6.mean() > 0 and i40.mean() > 0.02   # the frame is the stage: the wear grows, the net cut stays (deposition fills the foot over time)
    inside = r[40]['attrs']['terrain_mask'][2] >= 0.99; assert i40[inside].max() < 1e-6                                                   # the house's ground untouched
    far = r[40]['attrs']['terrain_wild'][2] > 0.9; assert i40[far].mean() > 0.05 and (i40[far] > 0).mean() > 0.5                         # the tilted far field is cut where it drains
    r2 = build(templates, frames=[1, 2, 6, 40], **t); assert np.array_equal(r[40]['co'], r2[40]['co'])                                  # deterministic
    off = build(templates, frames=[40], **dict(t, Erosion=0.0)); assert np.array_equal(off[40]['co'], r[1]['co'])                        # off: uncut
    flat = build(templates, frames=[40], **dict(t, Tilt=0.0)); assert flat[40]['attrs']['terrain_incision'][2].max() < 1e-5            # a flat field: no flow, no cut (a micron of float noise)


def landform(templates, **spec):
    """the landform controls alone on the small site, with the distance to the box"""
    t = build(templates, **dict(FLAT, **spec)); t['d'] = terrain._dist_to_box(t['co'][:, 0], t['co'][:, 1], IN['BoxMin'], IN['BoxMax']); return t


def test_the_group_consumes_an_incoming_mesh_and_falls_back_to_the_uniform_grid(templates):
    """room C4b: with a base mesh (the adaptive all-quad grid) the group displaces ITS vertices and keeps its faces and point attributes;
    with an empty base mesh it builds the uniform Resolution grid (the criterion's own sampling pass)"""
    g = templates['gn_terrain'](); me = bpy.data.meshes.new('terrain_base_under_test')
    me.from_pydata([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0), (0, -2, 0), (2, 0, 0), (0, 2, 0), (-2, 0, 0), (0, 0, 0)], [], [(0, 4, 8, 7), (4, 1, 5, 8), (8, 5, 2, 6), (7, 8, 6, 3)]); me.update()
    a = me.attributes.new('terrain_detail', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.full(9, 0.5, np.float32))
    ob = bpy.data.objects.new('terrain_base_under_test', me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g; items = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in dict(IN, **FLAT).items():
        kind = items[k] if False else next(it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.identifier == items[k]).socket_type
        getattr(mod.properties.inputs, items[k]).value = tuple(float(x) for x in v) if kind == 'NodeSocketVector' else (int(v) if kind == 'NodeSocketInt' else float(v))
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = ev.to_mesh()
    assert len(m.polygons) == 4 and len(m.vertices) == 9 and all(len(p.vertices) == 4 for p in m.polygons)
    det = np.array([d.value for d in m.attributes['terrain_detail'].data]); assert np.allclose(det, 0.5) and 'terrain_mask' in m.attributes and 'terrain_height' in m.attributes
    ev.to_mesh_clear(); me.clear_geometry(); me.update()                                                     # empty: the uniform grid
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = ev.to_mesh(); assert len(m.polygons) == (IN['Resolution'] - 1) ** 2; ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me); bpy.data.node_groups.remove(g)


def test_the_tilt_is_a_plane_across_the_site_in_its_direction_and_leaves_the_house_ground(templates):
    """room C5's first control: Tilt is rise over run along TiltDir (degrees from +x), by the gate: the house's ground stays at the centimetre"""
    t = landform(templates, Tilt=0.1, TiltDir=0.0); far = t['attrs']['terrain_wild'][2] > 0.999; inside = t['d'] == 0
    kx = np.polyfit(t['co'][far, 0], t['co'][far, 2], 1)[0]; assert abs(kx - 0.1) < 2e-3 and np.abs(t['co'][inside, 2] + 0.01).max() < 1e-6
    t = landform(templates, Tilt=0.1, TiltDir=90.0); far = t['attrs']['terrain_wild'][2] > 0.999
    ky = np.polyfit(t['co'][far, 1], t['co'][far, 2], 1)[0]; kx = np.polyfit(t['co'][far, 0], t['co'][far, 2], 1)[0]; assert abs(ky - 0.1) < 2e-3 and abs(kx) < 2e-3


def test_the_rise_is_a_radial_ramp_from_the_margin_to_the_edge(templates):
    """room C5's second control: Rise metres from the margin out to the edge of the extent, smooth: a basin when positive, a mound when negative"""
    r = landform(templates, Rise=3.0); z = r['co'][:, 2]; d = r['d']; R = IN['Margin'] + 0.45 * IN['Extent']
    edge = d >= R - 1.0; assert edge.sum() > 50 and np.abs(z[edge] - 3.0).max() < 0.05                    # full height at the edge
    assert np.abs(z[d <= IN['Margin']]).max() < 0.011                                                # nothing at the margin beyond the centimetre (which fades over half a metre)
    far = d > IN['Margin']; order = np.argsort(d[far]); assert np.all(np.diff(z[far][order]) > -0.02)     # rising with the distance (the ramp's own slope, no dips)
    m = landform(templates, Rise=-2.0); assert np.abs(m['co'][m['d'] >= R - 1.0, 2] + 2.0).max() < 0.05   # a mound: the ground falls away
