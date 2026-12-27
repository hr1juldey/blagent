"""room V (the owner, 27 Dec: "empty!!! back roof not made"): the roofs meet by their SLOPE SLABS, never by their boxes.

The fault: the mutual Boolean cut each roof box by the other BOX; the tall box's base is the eave plane z 6.11, so the long box
was left with a flat cut face there (a bare shelf between the tiled slopes), and the long roof's ridge (7.9, over the tall eave
6.11) poked up through the tall slope with its tiles. The rule: a valley where the two SLOPES meet. The cutter under a slope is
a slab 0.35 thick (the tiles' CarveSlabT band); a roof whose ridge is the LOWER one also loses what pokes out over the higher
roof's surface (its box through the cutter grown over the surface, its tiles through CarveAbove); the audit reads a shelf per
roof (bare horizontal faces, no tile within 0.4 m). The parts are the live house's two roofs (out/room/model_parts.json)."""
import importlib, math
import bpy, pytest
from mathutils import Vector, Matrix

LONG = dict(id='long_roof', asset='roof_slab', at=[6.6102, 14.765, 4.9], yaw=0, params=dict(length=8.2205, span=6.0, rise=3.0))
TALL = dict(id='tall_roof', asset='roof_slab', at=[13.885, 13.22, 6.11], yaw=90, params=dict(length=12.1, span=8.14, rise=4.07))
T = 0.35                                                                                   # the slab band the tiles use (CarveSlabT)


def hk():
    return importlib.import_module('blagent.smith.room.housekeeping_snippet')


def r6(v):
    return tuple(round(c, 6) for c in v)


def closed_and_outward(verts, faces):
    """every edge shared by exactly two faces; every face normal points away from the solid's centroid (the EXACT solver reads the winding)"""
    edges = {}
    for f in faces:
        for k in range(len(f)):
            e = tuple(sorted((f[k], f[(k + 1) % len(f)]))); edges[e] = edges.get(e, 0) + 1
    assert set(edges.values()) == {2}, sorted(e for e, n in edges.items() if n != 2)
    c = Vector([sum(v[i] for v in verts) / len(verts) for i in range(3)])
    for f in faces:
        p0, p1, p2 = (Vector(verts[f[0]]), Vector(verts[f[1]]), Vector(verts[f[2]]))
        n = (p1 - p0).cross(p2 - p0); fc = sum((Vector(verts[k]) for k in f), Vector()) / len(f)
        assert n.dot(fc - c) > 0, f


def test_the_cutter_is_a_slab_under_the_slope_from_eave_to_ridge():
    h = hk(); verts, faces = h.meet_cutter_verts(TALL, 'A', T)
    assert len(verts) == 8 and len(faces) == 6
    top = [v for v in verts if abs(v[2] - (v[0] - 3.705)) < 1e-6]                      # on the tall west slope, z = x - 3.705
    floor = [v for v in verts if abs(v[2] - (v[0] - 3.705 - T * math.sqrt(2))) < 1e-6]  # 0.35 perpendicular is 0.495 vertical at 45 degrees
    assert len(top) == 4 and len(floor) == 4
    assert sorted(set(r6(v)[0] for v in top)) == [9.815, 13.885]                           # the eave to the ridge
    assert sorted(set(r6(v)[1] for v in verts)) == [7.17, 19.27]                            # over the length (the ridge along y at yaw 90)
    closed_and_outward(verts, faces)
    verts, faces = h.meet_cutter_verts(LONG, 'B', T)                                       # slope B of a yaw 0 roof: the +y eave, z = 22.665 - y
    top = [v for v in verts if abs(v[2] - (22.665 - v[1])) < 1e-6]
    assert len(top) == 4 and sorted(set(r6(v)[1] for v in top)) == [14.765, 17.765]
    assert sorted(set(round(v[0], 3) for v in verts)) == [2.5, 10.72]
    closed_and_outward(verts, faces)


def test_the_lower_roofs_cutter_also_takes_what_pokes_over_the_surface():
    """the long roof's ridge (7.9) is over the tall eave (6.11): the tall slope's cutter, applied to the long roof, grows from the
    slab's floor at the eave up to the block's top, so the long box loses its ridge where it would come through the tall slope"""
    h = hk(); verts, faces = h.meet_cutter_verts(TALL, 'A', T, over=True)
    want = sorted(r6((x, y, z)) for y in (7.17, 19.27) for (x, z) in ((9.815, 6.11 - T * math.sqrt(2)), (9.815, 10.18), (13.885, 10.18), (13.885 + T / math.sqrt(2), 10.18 - T / math.sqrt(2))))
    assert sorted(r6(v) for v in verts) == want and len(faces) == 6
    closed_and_outward(verts, faces)
    # a point of the long roof's ridge end lies inside it, a point under the slab does not: ray parity through the mesh
    me = bpy.data.meshes.new('MeetCut_probe'); me.from_pydata(verts, [], faces); me.update()
    inside = lambda p: sum(1 for hit in _ray_hits(me, Vector(p), Vector((0, 0, 1))) if hit) % 2 == 1
    assert inside((10.3, 14.7, 7.5)) and not inside((10.3, 14.7, 5.3)) and not inside((9.5, 14.7, 7.0))
    bpy.data.meshes.remove(me)


def _ray_hits(me, o, d):
    import mathutils
    bv = mathutils.bvhtree.BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    hits = []; t = 0.0
    while True:
        p, n, i, dist = bv.ray_cast(o + d * t, d, 100.0)
        if p is None: break
        hits.append(p); t = (p - o).length + 1e-5
    return hits


@pytest.fixture
def scene():
    sc = bpy.data.scenes.new('Room_V')
    yield sc
    for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in [m for m in bpy.data.meshes if m.name.startswith('MeetCut_')]: bpy.data.meshes.remove(m)
    bpy.data.scenes.remove(sc)


def box_object(sc, part):
    """the block as rebuild writes it: the box in world coordinates, origin at the world origin"""
    a, q, yaw = part['at'], part['params'], part.get('yaw', 0); L, S = q['length'], q['span']; w, d = (L, S) if yaw == 0 else (S, L)
    lo = (a[0] - w / 2, a[1] - d / 2, a[2]); hi = (a[0] + w / 2, a[1] + d / 2, a[2] + q['rise'])
    x0, y0, z0 = lo; x1, y1, z1 = hi
    me = bpy.data.meshes.new(part['id']); me.from_pydata([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [],
                                                        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.update()
    ob = bpy.data.objects.new(part['id'], me); sc.collection.objects.link(ob); ob.matrix_world = Matrix.Identity(4)
    ob['asset'] = 'mass'; ob['kind'] = 'block'; ob['lo'] = list(lo); ob['hi'] = list(hi)
    return ob


def evaluated(sc, name):
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get(); ev = sc.objects[name].evaluated_get(dg); me = ev.to_mesh()
        out = ([(ev.matrix_world @ v.co) for v in me.vertices], [(ev.matrix_world @ p.center, (ev.matrix_world.to_3x3() @ p.normal).normalized(), p.area) for p in me.polygons])
        ev.to_mesh_clear(); return out


def test_roofs_meet_by_their_slopes_no_shelf_no_poke(scene):
    h = hk(); sc = scene; box_object(sc, LONG); box_object(sc, TALL)
    met = h.meet_cutters([LONG, TALL], sc)
    cutters = sorted(o.name for o in sc.objects if o.name.startswith('MeetCut_'))
    assert cutters == ['MeetCut_long_roof_A', 'MeetCut_long_roof_B', 'MeetCut_tall_roof_A_up', 'MeetCut_tall_roof_B_up'], cutters
    for r, partner in (('long_roof', 'tall_roof'), ('tall_roof', 'long_roof')):
        ms = [m for m in sc.objects[r].modifiers if m.name.startswith('Meet_')]
        assert len(ms) == 2 and all(m.type == 'BOOLEAN' and m.operation == 'DIFFERENCE' and m.solver == 'EXACT' and m.object.name.startswith('MeetCut_' + partner) for m in ms), [m.name for m in ms]
    assert sorted(met) == sorted(m.name for r in ('long_roof', 'tall_roof') for m in sc.objects[r].modifiers if m.name.startswith('Meet_'))
    for n in cutters:                                                                      # never visible, never a loose part, filed under its own roof
        o = sc.objects[n]; assert o.hide_viewport and o.hide_render and o.get('kind') == 'data' and o.get('on') == '_'.join(n[len('MeetCut_'):].split('_')[:2]) + '/f5'   # the cutter's roof: long_roof_A_up -> long_roof
    LV, LF = evaluated(sc, 'long_roof'); TV, TF = evaluated(sc, 'tall_roof')
    assert len(LV) > 8, 'the hidden cutter still cuts (hide_viewport keeps the Boolean alive)'
    # the long roof: nothing over the tall slab's floor where it enters the tall roof's footprint (x past the tall eave 9.815): its ridge may not poke through
    assert all(v.z <= v.x - 3.705 - T * math.sqrt(2) + 1e-6 for v in LV if v.x > 9.815 + 1e-6), [tuple(round(c, 3) for c in v) for v in LV if v.x > 9.815]
    # ...and no horizontal face there (the shelf); its top west of the tall eave stays, at the ridge level, the whole height of the block
    assert not [f for f in LF if f[1].z > 0.999 and f[0].x > 9.815 + 1e-6]
    assert any(abs(f[1].z - 1) < 1e-6 and f[0].x < 9.815 for f in LF) and max(v.z for v in LV if v.x < 9.815) == pytest.approx(7.9)
    # the tall roof keeps its base corners (its overhang above the long roof's slopes) and is notched by the long south slope's SLAB at its
    # base (the band 0.495 m under the surface where it crosses z 6.11: y 12.975 to 13.47), cut along that slope's plane
    corners = {r6((v.x, v.y, v.z)) for v in TV}
    assert (9.815, 7.17, 6.11) in corners and (9.815, 19.27, 6.11) in corners and (17.955, 19.27, 6.11) in corners, sorted(corners)
    assert (9.815, 12.975, 6.11) in corners and (9.815, 13.469975, 6.11) in corners, sorted(corners)
    assert any(abs(f[1].y + 0.70710678) < 1e-4 and abs(f[1].z - 0.70710678) < 1e-4 for f in TF), 'no face on the long south slope\'s plane'
    # a second call rebuilds the cutters and the modifiers, never doubling them
    h.meet_cutters([LONG, TALL], sc)
    assert sorted(o.name for o in sc.objects if o.name.startswith('MeetCut_')) == cutters
    assert all(len([m for m in sc.objects[r].modifiers if m.name.startswith('Meet_')]) == 2 for r in ('long_roof', 'tall_roof'))


def test_a_roof_without_a_partner_keeps_no_meet(scene):
    h = hk(); box_object(scene, LONG); box_object(scene, TALL); h.meet_cutters([LONG, TALL], scene)
    h.meet_cutters([LONG], scene)                                                            # the tall roof gone from the parts: its cutters and modifiers go
    assert not [o for o in scene.objects if o.name.startswith('MeetCut_')]
    assert not [m for m in scene.objects['long_roof'].modifiers if m.name.startswith('Meet_')]
    assert not [o for o in scene.objects if o.name == 'MeetCut_tall_roof_A_up' and o.name in scene.objects]


def test_shelf_reads_a_bare_horizontal_face_and_passes_a_tiled_one(scene):
    h = hk(); sc = scene
    ob = box_object(sc, dict(LONG, id='long_roof', at=[0.0, 0.0, 0.0], params=dict(length=2.0, span=2.0, rise=1.0)))
    g = bpy.data.node_groups.new('Shingle_V', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    go = g.nodes.new('NodeGroupOutput'); line = g.nodes.new('GeometryNodeMeshLine'); line.inputs['Count'].default_value = 3
    line.inputs['Start Location'].default_value = (-0.2, 0.0, 1.05); line.inputs['Offset'].default_value = (0.2, 0.0, 0.0)
    iop = g.nodes.new('GeometryNodeInstanceOnPoints'); g.links.new(line.outputs['Mesh'], iop.inputs['Points']); g.links.new(g.nodes.new('GeometryNodeMeshCube').outputs['Mesh'], iop.inputs['Instance']); g.links.new(iop.outputs['Instances'], go.inputs[0])
    sh = bpy.data.objects.new('P_shingle_long_roof_A', bpy.data.meshes.new('P_shingle_long_roof_A')); sc.collection.objects.link(sh)
    mod = sh.modifiers.new('GN', 'NODES'); mod.node_group = g; sh['on'] = 'long_roof/f5'; sh['asset'] = 'shingle'; sh['kind'] = 'construction'
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get()
        assert h.roof_shelf(dg, sc, ['long_roof']) == ({'long_roof': 0.0}, {})                    # tiles over the top's centre: covered
        line.inputs['Start Location'].default_value = (5.0, 0.0, 1.05); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        shelf, faces = h.roof_shelf(dg, sc, ['long_roof'])
        assert shelf == {'long_roof': 4.0} and len(faces['long_roof']) == 1 and abs(faces['long_roof'][0][3] - 4.0) < 1e-6, (shelf, faces)
        assert h.roof_shelf(dg, sc, []) == ({}, {})                                               # the base (facing down) and the sides never count


def test_the_lower_roofs_tiles_stop_at_the_partners_surface(tmp_path, monkeypatch):
    rd = importlib.import_module('blagent.smith.room.room_driver')
    monkeypatch.setattr(rd, 'ROOM', tmp_path); monkeypatch.setattr(rd, 'rt', lambda code, port=9876, timeout=120: None)
    claims = [dict(id=f'shingle_{r}_A', asset='shingle', on=r + '/f5', construction=True, carve=other, color='#d1bba8', origin=list(p['at']), axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                   inputs=dict(L=p['params']['length'], S=p['params']['span'], R=p['params']['rise'])) for r, other, p in (('long_roof', 'tall_roof', LONG), ('tall_roof', 'long_roof', TALL))]
    for c in claims: rd.H.append_claim(tmp_path, c)
    rd.valley_claims(claims, [LONG, TALL])
    got = {c['id']: c for c in rd.H.read_claims(tmp_path)}
    assert got['shingle_long_roof_A']['inputs']['CarveAbove'] == 1.0 and got['shingle_long_roof_A']['inputs']['CarveOn'] == 1.0 and got['shingle_long_roof_A']['inputs']['Carve2Above'] == 0.0
    assert got['shingle_tall_roof_A']['inputs']['CarveAbove'] == 0.0 and got['shingle_tall_roof_A']['inputs']['Carve2On'] == 1.0 and got['shingle_tall_roof_A']['inputs']['Carve2Above'] == 0.0
    assert got['shingle_long_roof_A']['inputs']['CarveSlabT'] == T


def test_a_tile_of_the_lower_roof_over_the_higher_roofs_surface_goes_with_the_flag(scene):
    tp = importlib.import_module('blagent.smith.room.templates_snippet')
    for g in [g for g in bpy.data.node_groups if g.name.startswith('TileSlope')]: bpy.data.node_groups.remove(g)
    g = tp.gn_tile_slope(); sc = scene
    ob = bpy.data.objects.new('P_shingle_long_roof_A', bpy.data.meshes.new('P_shingle_long_roof_A')); sc.collection.objects.link(ob)
    ob.matrix_world = Matrix.Translation(tuple(LONG['at'])); mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    n = Vector((-1, 0, 1)).normalized(); o = Vector((TALL['at'][0] - TALL['params']['span'] / 2, TALL['at'][1], TALL['at'][2]))
    vals = dict(L=LONG['params']['length'], S=LONG['params']['span'], R=LONG['params']['rise'],
                CarveOrigin=list(o + n * 0.115), CarveNormal=list(n), CarveMin=[9.815, 7.17, 6.11], CarveMax=[17.955, 19.27, 10.18], CarveAxis=0.0, CarveSign=1.0, CarveRidge=TALL['at'][0], CarveOn=1.0,
                Carve2Origin=[0, 0, 0], Carve2Normal=[0, 0, 1], Carve2Min=[0, 0, 0], Carve2Max=[0, 0, 0], Carve2Axis=0.0, Carve2Sign=1.0, Carve2Ridge=0.0, Carve2On=0.0, Carve2Above=0.0,
                CarveAx0=[1, 0, 0], CarveAx1=[0, 1, 0], CarveAx2=[0, 0, 1], CarveObj=list(LONG['at']), CarveSlabT=T, CarveAbove=0.0)
    for k, v in vals.items(): getattr(mod.properties.inputs, ids[k]).value = tuple(float(x) for x in v) if isinstance(v, list) else float(v)
    def tiles():
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            dg = bpy.context.evaluated_depsgraph_get()
            return [i.matrix_world.translation.copy() for i in dg.object_instances if i.is_instance and i.parent is not None and i.parent.name == ob.name]
    def over(p):                                                                             # over the tall west slope's tiles (the raised plane), inside its box, on its ridge side
        return (p - o).dot(n) > 0.115 + 1e-6 and 9.815 < p.x < 13.885 and 7.17 < p.y < 19.27 and 6.11 < p.z < 10.18
    p0 = tiles(); assert p0 and any(over(p) for p in p0), 'the long roof\'s ridge tiles poke over the tall slope before the flag'
    getattr(mod.properties.inputs, ids['CarveAbove']).value = 1.0; bpy.context.view_layer.update(); p1 = tiles()
    assert len(p1) < len(p0) and not any(over(p) for p in p1), (len(p0), len(p1), [tuple(round(c, 3) for c in p) for p in p1 if over(p)][:3])
    assert all(p.x < 9.815 + 0.14 or p.y < 7.17 or p.y > 19.27 or p.z <= p.x - 3.705 - T * math.sqrt(2) + 0.05 for p in p1), 'what stays under the tall eave is below the slab floor of the tall roof (in the air under its overhang)'
