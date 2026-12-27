"""Room W2: the Wood geometry-node group (templates_snippet.gn_wood) measured on its EVALUATED mesh, in process (bpy).
The requirements: the six grain attributes stored on POINT (ring_phase, ring_radius, earlywood, end_grain, log_rho FLOAT, grain_dir
VECTOR); the ring field equals wood.py (the reference mathematics) on the same points; the surface is displaced along the normal by
the centred latewood profile, point by point, inside the amplitude; the geometry input is the FIRST socket (a modifier feeds a group's
geometry only then); every fourth board quarter sawn (the rings cross its face at the full angle); the frame members stamp their own
grain axis; the catalog holds every node the group uses."""
import bpy
import json
import math
import pathlib
import pytest
import numpy as np

from blagent.smith import wood
from blagent.smith import housekeeping as H

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
ATTRS = ('ring_phase', 'ring_radius', 'earlywood', 'end_grain', 'grain_dir', 'log_rho')


@pytest.fixture(scope='module')
def templates():
    ns = dict(TEMPLATES_SHA='under_test', __name__='templates_under_test')
    exec((CODE / 'templates_snippet.py').read_text(), ns)
    return ns


def _box_mesh(name, L, W, T, k):
    """a plank-local box (x the length, y the THICKNESS, z the WIDTH, the document's frame) as k by k quads per face: real faces, so normals exist"""
    pts, faces = [], []
    half = (L, T, W)
    ext = {0: (T, W), 1: (L, W), 2: (L, T)}                 # the two other axes' full sizes, in axis order
    for axis, sign in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)):
        ext_a, ext_b = ext[axis]
        base = len(pts)
        for i in range(k + 1):
            for j in range(k + 1):
                p = [0.0, 0.0, 0.0]; p[axis] = sign * half[axis] / 2
                others = [q for q in range(3) if q != axis]
                p[others[0]] = (i / k - 0.5) * ext_a; p[others[1]] = (j / k - 0.5) * ext_b; pts.append(p)
        for i in range(k):
            for j in range(k):
                a = base + i * (k + 1) + j; q = (a, a + 1, a + k + 2, a + k + 1)
                faces.append(q if sign > 0 else q[::-1])
    me = bpy.data.meshes.new(name); me.from_pydata(pts, [], faces); me.update()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(me); bm.free(); me.update()
    return me


def _set(mod, items, inputs):
    for k, v in inputs.items():
        kind = items[k].socket_type
        getattr(mod.properties.inputs, items[k].identifier).value = tuple(float(x) for x in v) if kind == 'NodeSocketVector' else (int(v) if kind == 'NodeSocketInt' else float(v))


def _attach(me, group, inputs):
    ob = bpy.data.objects.new(me.name + '_ob', me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('Wood', 'NODES'); mod.node_group = group
    items = {it.name: it for it in group.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    _set(mod, items, inputs)
    return ob, mod, items


def _evaluate(ob):
    ob.update_tag(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); m = ev.to_mesh()
    co = np.array([v.co[:] for v in m.vertices]); ns = np.array([v.normal[:] for v in m.vertices])
    attrs = {a.name: np.array([d.value for d in a.data]) for a in m.attributes if a.data_type == 'FLOAT' and a.domain == 'POINT'}
    vecs = {a.name: np.array([d.vector[:] for d in a.data]) for a in m.attributes if a.data_type == 'FLOAT_VECTOR' and a.domain == 'POINT'}
    types = {a.name: (a.data_type, a.domain) for a in m.attributes}
    out = dict(co=co, ns=ns, attrs=attrs, vecs=vecs, types=types, n=len(co))
    ev.to_mesh_clear(); return out


def _cleanup(ob, me=None, group=None):
    bpy.data.objects.remove(ob, do_unlink=True)
    if me is not None and me.users == 0: bpy.data.meshes.remove(me)
    if group is not None and group.users == 0: bpy.data.node_groups.remove(group)


@pytest.fixture(scope='module')
def plank(templates):
    """the default plank of wood.py (2 m x 16 cm x 4 cm, pith 18 cm beyond the wide face, the axis along x) through the Wood group with
    a STRAIGHT pith (the group takes LogPith and LogAxis; wood.py's default bend is not an input), the amplitudes zeroed, Level 0
    (no subdivision: the box's own grid is the sample)"""
    g = templates['gn_wood']()
    me = _box_mesh('wood_plank', 2.0, 0.16, 0.04, 40)
    P = wood.Plank(log_bend=0.0)
    inputs = dict(LogPith=P.log_pith, LogAxis=P.log_axis, RingW=P.ring_w, RingPhase0=P.ring_phase0, SawAngle=0.0, GrainTilt=P.grain_tilt,
                  A_Ring=0.0, A_Fibre=0.0, A_Check=0.0, QuarterEvery=0, Level=0, Length=P.L, Thick=P.T)
    ob, mod, items = _attach(me, g, inputs)
    r = _evaluate(ob); r.update(ob=ob, mod=mod, items=items, P=P, me=me)
    yield r
    _cleanup(ob, me, g)


def test_wood_is_a_detail_group_of_the_library(templates):
    assert templates['GROUPS'].get('wood') is templates['gn_wood'] and templates['RELATIONS'].get('wood') == 'detail'


def test_the_geometry_input_is_the_first_socket(plank):
    ins = [it.name for it in plank['mod'].node_group.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT']
    assert ins[0] == 'Geometry'            # measured 27 Dec: a float before it and the modifier's geometry never reaches the group


def test_every_node_type_is_in_the_catalog(templates):
    assert H.check_nodes((CODE / 'templates_snippet.py').read_text(), CODE / 'node_catalog.json') == []
    cat = json.load(open(CODE / 'node_catalog.json'))
    assert {'GeometryNodeInputNormal', 'GeometryNodeStoreNamedAttribute', 'ShaderNodeTexNoise', 'ShaderNodeMapRange', 'GeometryNodeCaptureAttribute',
            'GeometryNodeSubdivideMesh', 'ShaderNodeMix'} <= set(cat)


def test_the_six_attributes_are_stored_on_the_points(plank):
    for n in ATTRS:
        assert n in plank['types'], n
        typ, dom = plank['types'][n]
        assert dom == 'POINT' and typ == ('FLOAT_VECTOR' if n == 'grain_dir' else 'FLOAT'), (n, dom, typ)
    assert plank['n'] > 0


def test_the_ring_field_equals_the_reference_mathematics(plank):
    P, co, a = plank['P'], plank['co'], plank['attrs']
    ref = wood.attributes(co, plank['ns'], P)
    assert np.allclose(a['ring_radius'], ref['ring_radius'], atol=2e-4)            # rho from the pith axis, metres
    assert np.allclose(a['log_rho'], a['ring_radius'])
    # the phase wraps at every ring boundary: compare through the sine, most points within a hundredth of a ring
    dp = np.abs(np.sin(2 * math.pi * (a['ring_phase'] - ref['ring_phase'])))
    assert np.median(dp) < 0.01 and np.percentile(dp, 90) < 0.05, (float(np.median(dp)), float(np.percentile(dp, 90)))
    assert a['ring_phase'].min() >= 0.0 and a['ring_phase'].max() < 1.0
    # the latewood band (1 mm of every 4 mm): where the reference is in the band the group is too, and the group's earlywood is 1 - L(phi)
    in_band = ref['earlywood'] < 0.999
    assert in_band.sum() >= 5, int(in_band.sum())
    assert np.allclose(a['earlywood'][in_band], ref['earlywood'][in_band], atol=0.08)
    assert np.allclose(a['earlywood'], 1.0 - wood.latewood(a['ring_phase'], P), atol=1e-5)


def test_end_grain_is_one_on_the_end_faces_only(plank):
    co, eg, P = plank['co'], plank['attrs']['end_grain'], plank['P']
    assert set(np.round(eg)) <= {0.0, 1.0}
    assert np.all(eg[np.abs(co[:, 0]) > P.L / 2 - 1e-6] == 1.0)                     # every point of an end face
    assert np.all(eg[np.abs(co[:, 0]) < P.L / 2 - 1e-6] == 0.0)                     # and nowhere on the long faces


def test_grain_dir_is_the_axis_tilted_in_the_ring_tangent_plane(plank):
    P, gd = plank['P'], plank['vecs']['grain_dir']
    want = np.array([math.cos(P.grain_tilt), 0.0, -math.sin(P.grain_tilt)])    # wood.py: cos(tilt) e_s + sin(tilt) e_theta, e_theta = x x (pith -> point) = -z
    assert np.allclose(gd, want, atol=1e-5)
    assert np.allclose(np.linalg.norm(gd, axis=1), 1.0, atol=1e-5)


def test_every_fourth_board_is_quarter_sawn(templates):
    """with QuarterEvery 4 and boards at z = k BoardPitch, the board at k = 0 is quarter sawn (the pith in the face plane along the
    width: the radius changes across the width at full rate) and the board at k = 1 plain sawn (the pith line is the cathedral's apex:
    the radius barely changes across the width there)"""
    g = templates['gn_wood']()
    me = _box_mesh('wood_deck', 0.5, 0.16, 0.04, 12)
    outs = []
    for k, zc in ((0, 0.0), (1, 0.172)):
        me2 = me.copy(); ob = bpy.data.objects.new(f'deck_{k}', me2); bpy.context.scene.collection.objects.link(ob)
        mod = ob.modifiers.new('Wood', 'NODES'); mod.node_group = g
        items = {it.name: it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
        _set(mod, items, dict(LogPith=(0.0, 0.45, -0.02), LogAxis=(1.0, 0.0, 0.0), QuarterEvery=4, BoardPitch=0.172, Level=0, A_Ring=0.0, A_Fibre=0.0, Length=0.5))
        for v in me2.vertices: v.co.z += zc               # the group reads Position (object space): move the vertices, not the object
        outs.append(_evaluate(ob))
    # the saw angle of a face (the document 3.1): beta = atan2(|n . e_rho|, |n . e_theta|): pi/2 plain sawn (the face normal radial), 0
    # quarter sawn (the face normal tangential). On the wide face n = y, so |n . e_rho| = d rho / dy and |n . e_theta| = d rho / dz, read
    # as local differences of the stored ring_radius at the board's centre column (x = 0, z = the board's centre; y on its side face)
    betas = []
    for r, zc in zip(outs, (0.0, 0.172)):
        co, rho = r['co'], r['attrs']['ring_radius']
        col = np.abs(co[:, 0]) < 1e-6
        top = col & (np.abs(co[:, 1] - 0.02) < 1e-6); side = col & (np.abs(co[:, 2] - (zc + 0.08)) < 1e-6)
        zt, rt = co[top, 2], rho[top]; o_ = np.argsort(zt); k_ = int(np.argmin(np.abs(zt[o_] - zc)))
        gz = abs(rt[o_][k_ + 1] - rt[o_][k_ - 1]) / abs(zt[o_][k_ + 1] - zt[o_][k_ - 1])
        ys, rs = co[side, 1], rho[side]; o_ = np.argsort(ys); k_ = int(np.argmin(np.abs(ys[o_] - 0.0)))
        gy = abs(rs[o_][k_ + 1] - rs[o_][k_ - 1]) / abs(ys[o_][k_ + 1] - ys[o_][k_ - 1])
        betas.append(math.atan2(gy, gz))
    for ob in [o for o in bpy.data.objects if o.name.startswith('deck_')]: bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    if g.users == 0: bpy.data.node_groups.remove(g)
    assert betas[1] >= math.radians(60), math.degrees(betas)      # the board at k = 1: plain sawn, beta >= 60 degrees
    assert betas[0] <= math.radians(30), math.degrees(betas)      # the board at k = 0: quarter sawn, beta <= 30 degrees


def test_the_displacement_is_the_centred_latewood_profile_within_its_amplitude(templates):
    """A_Ring 1.2 mm, A_Fibre 0: every point moves along its normal by A_Ring (latewood(phi) − its mean), the sign and size point by point"""
    g = templates['gn_wood']()
    me = _box_mesh('wood_disp', 1.0, 0.16, 0.04, 24)
    P = wood.Plank(L=1.0, log_bend=0.0)
    ob, mod, items = _attach(me, g, dict(LogPith=P.log_pith, LogAxis=P.log_axis, GrainTilt=P.grain_tilt, QuarterEvery=0, Level=0, Length=1.0, Thick=P.T, A_Ring=0.0, A_Fibre=0.0))
    r0 = _evaluate(ob)
    _set(mod, items, dict(A_Ring=0.0012, A_Fibre=0.0))
    r1 = _evaluate(ob)
    assert r0['n'] == r1['n']
    d = np.linalg.norm(r1['co'] - r0['co'], axis=1)
    assert 0.0002 < d.max() <= 0.0012 + 1e-6, d.max()                                            # the task's bounds: it moves, never past the amplitude
    signed = np.sum((r1['co'] - r0['co']) * r0['ns'], axis=1)
    want = 0.0012 * wood.latewood_profile(r1['attrs']['ring_phase'], P)
    assert np.allclose(signed, want, atol=2e-5), float(np.abs(signed - want).max())
    ph = np.linspace(0, 1, 4000, endpoint=False)
    assert abs(wood.latewood_profile(ph, P).mean()) < 1e-3                                       # the centred profile moves no volume over a ring
    _cleanup(ob, me, g)


def test_the_frame_members_stamp_their_own_axis(templates):
    """FramedWall stamps member_axis on every member (posts stand: (0, 0, 1); sill, plate and rail run: (1, 0, 0)); the members are
    instances, so the stamp is read on a REALIZED copy (as the Wood stage reads it after its own realize)"""
    fw = templates['gn_framed_wall']()
    g = bpy.data.node_groups.new('frame_realize', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    sub = g.nodes.new('GeometryNodeGroup'); sub.node_tree = fw; real = g.nodes.new('GeometryNodeRealizeInstances'); go = g.nodes.new('NodeGroupOutput')
    g.links.new(sub.outputs[0], real.inputs[0]); g.links.new(real.outputs[0], go.inputs[0])
    ob = bpy.data.objects.new('frame_ob', bpy.data.meshes.new('frame_me')); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    items = {it.name: it for it in fw.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for nm, v in dict(L=3.0, H=2.6, Post=0.2, N=4, KeepClear=0.0).items():
        getattr(mod.properties.inputs, items[nm].identifier).value = int(v) if items[nm].socket_type == 'NodeSocketInt' else float(v)
    # the Openings object socket stays unassigned: Object Info reads an empty geometry (no openings)
    ob.update_tag(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    m = ev.to_mesh()
    ma = m.attributes.get('member_axis')
    assert ma is not None and ma.domain == 'POINT' and ma.data_type == 'FLOAT_VECTOR', 'FramedWall stamps member_axis'
    v = np.array([d.vector[:] for d in ma.data]); co = np.array([p.co[:] for p in m.vertices])
    up = np.all(np.abs(v - [0, 0, 1]) < 1e-6, axis=1); run = np.all(np.abs(v - [1, 0, 0]) < 1e-6, axis=1)
    assert up.any() and run.any() and not (up & run).any()
    assert co[up][:, 2].max() - co[up][:, 2].min() > 2.0 and co[run][:, 0].max() - co[run][:, 0].min() > 2.9   # the posts stand the height, the horizontals run the length
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True); bpy.data.node_groups.remove(g)
    if fw.users == 0: bpy.data.node_groups.remove(fw)
