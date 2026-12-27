import bpy, json, os, math, sys
from mathutils import Vector, Matrix
ROOM = '/home/riju279/Documents/code/blagent/out/room'
"""Level two: the constructions as geometry-node assets, ONE object per element. Each group is built here in code (once; a
group that exists is reused), each object is an empty mesh plus the modifier with its inputs set, and carries 'on' and
'asset' so organize() files it. Local frames: x across (L), y the normal (depth), z up (H); a slope's origin is its eave
centre with +y toward the ridge. The objects use the material of their first slot for every instance."""

def _mk(g, t, **kw):
    n = g.nodes.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n

def _math(g, op, a, b=None):
    n = _mk(g, 'ShaderNodeMath', operation=op)
    if isinstance(a, (int, float)): n.inputs[0].default_value = float(a)
    else: g.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)): n.inputs[1].default_value = float(b)
        else: g.links.new(b, n.inputs[1])
    return n.outputs[0]

def _xyz(g, x, y, z):
    n = _mk(g, 'ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)): n.inputs[i].default_value = float(v)
        else: g.links.new(v, n.inputs[i])
    return n.outputs[0]

def _lift(g, geo, z):
    """move a mesh up by z (its foot to the origin)"""
    p = _mk(g, 'GeometryNodeSetPosition'); g.links.new(geo, p.inputs['Geometry']); g.links.new(_xyz(g, 0, 0, z), p.inputs['Offset']); return p.outputs[0]

def _group(name, inputs):
    g = bpy.data.node_groups.get(name)
    if g is not None:
        go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
        if go and go[0].inputs[0].is_linked: return g, None, None          # a finished group is reused
        bpy.data.node_groups.remove(g)                                        # a half-built one (an earlier call failed) is rebuilt
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for k, (v, lo, hi) in inputs.items():
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput')
    return g, gi, go

def _cube(g, sx, sy, sz):
    c = _mk(g, 'GeometryNodeMeshCube'); g.links.new(_xyz(g, sx, sy, sz), c.inputs['Size']); return c.outputs['Mesh']

def _line(g, count, start, step):
    l = _mk(g, 'GeometryNodeMeshLine'); g.links.new(count, l.inputs['Count']); l.inputs['Start Location'].default_value = start; l.inputs['Offset'].default_value = step; return l.outputs['Mesh']

def _inst(g, points, inst, rot=None):
    i = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(points, i.inputs['Points']); g.links.new(inst, i.inputs['Instance'])
    if rot is not None: g.links.new(rot, i.inputs['Rotation'])
    return i.outputs['Instances']

def _join(g, geos):
    j = _mk(g, 'GeometryNodeJoinGeometry')
    for geo in geos: g.links.new(geo, j.inputs[0])
    return j.outputs[0]

def _half(g, x):
    n = _mk(g, 'ShaderNodeMath', operation='DIVIDE'); g.links.new(x, n.inputs[0]); n.inputs[1].default_value = 2.0; return n.outputs[0]

def gn_tile_slope():
    """TileSlope: tiles in rows up a slope of rise R over a half-span S/2; L along the ridge. Points are tile centres; their
    positions are lifted by atan2(R, S/2) about x; the instances carry the same tilt; rows overlap by Overlap of a tile."""
    g, gi, go = _group('TileSlope', dict(L=(8.0, 0.5, 80.0), S=(5.0, 0.5, 40.0), R=(1.5, 0.05, 12.0), TileW=(0.33, 0.08, 1.5), TileH=(0.28, 0.08, 1.0), Overlap=(0.25, 0.0, 0.45), Thick=(0.035, 0.005, 0.3)))
    if gi is None: return g
    o = gi.outputs; half = _half(g, o['S'])
    sl = _math(g, 'SQRT', _math(g, 'ADD', _math(g, 'MULTIPLY', half, half), _math(g, 'MULTIPLY', o['R'], o['R'])))
    eff = _math(g, 'MULTIPLY', o['TileH'], _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['Overlap'], 2.0)))
    rows = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', sl, eff)), 2.0)
    step = _math(g, 'DIVIDE', sl, rows); cols = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['L'], o['TileW'])), 2.0)
    grid = _mk(g, 'GeometryNodeMeshGrid')
    g.links.new(_math(g, 'SUBTRACT', o['L'], o['TileW']), grid.inputs['Size X']); g.links.new(_math(g, 'SUBTRACT', sl, step), grid.inputs['Size Y'])
    g.links.new(cols, grid.inputs['Vertices X']); g.links.new(rows, grid.inputs['Vertices Y'])
    pos = _mk(g, 'GeometryNodeInputPosition'); sep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos.outputs['Position'], sep.inputs[0])
    ang = _math(g, 'ARCTAN2', o['R'], half); y = _math(g, 'ADD', sep.outputs['Y'], _half(g, sl))
    lifted = _xyz(g, sep.outputs['X'], _math(g, 'MULTIPLY', y, _math(g, 'COSINE', ang)), _math(g, 'MULTIPLY', y, _math(g, 'SINE', ang)))
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(grid.outputs['Mesh'], sp.inputs['Geometry']); g.links.new(lifted, sp.inputs['Position'])
    tile = _cube(g, _math(g, 'MULTIPLY', o['TileW'], 0.96), _math(g, 'MULTIPLY', step, 1.3), o['Thick'])
    g.links.new(_inst(g, sp.outputs['Geometry'], tile, _xyz(g, ang, 0, 0)), go.inputs[0])
    return g

def gn_planks():
    """Planks: n planks along z (W across), each L long, PlankW wide with a Gap, Thick deep; the deck's plane is local xz."""
    g, gi, go = _group('Planks', dict(L=(4.0, 0.3, 60.0), W=(3.0, 0.3, 40.0), PlankW=(0.16, 0.05, 0.6), Gap=(0.012, 0.0, 0.1), Thick=(0.04, 0.01, 0.3)))
    if gi is None: return g
    o = gi.outputs; pitch = _math(g, 'ADD', o['PlankW'], o['Gap']); n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['W'], pitch)), 1.0)
    span = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', n, 1.0), pitch)
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, 0, 0, _math(g, 'MULTIPLY', span, -0.5)), line.inputs['Start Location']); g.links.new(_xyz(g, 0, 0, pitch), line.inputs['Offset'])
    g.links.new(_inst(g, line.outputs['Mesh'], _cube(g, o['L'], o['Thick'], o['PlankW'])), go.inputs[0])
    return g

def gn_framed_wall():
    """FramedWall: N posts of Post square standing H, a sill and a plate along L, a rail at mid height; the wall's plane is local xz."""
    g, gi, go = _group('FramedWall', dict(L=(7.0, 0.5, 60.0), H=(3.0, 0.5, 12.0), Post=(0.2, 0.08, 0.6), N=(4.0, 2.0, 40.0)))
    if gi is None: return g
    o = gi.outputs; n = _math(g, 'MAXIMUM', _math(g, 'ROUND', o['N']), 2.0); pitch = _math(g, 'DIVIDE', o['L'], _math(g, 'SUBTRACT', n, 1.0))
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, _math(g, 'MULTIPLY', o['L'], -0.5), 0, 0), line.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), line.inputs['Offset'])
    posts = _inst(g, line.outputs['Mesh'], _lift(g, _cube(g, o['Post'], _math(g, 'MULTIPLY', o['Post'], 0.7), o['H']), _math(g, 'MULTIPLY', o['H'], -0.5)))
    sill = _lift(g, _cube(g, o['L'], _math(g, 'MULTIPLY', o['Post'], 0.7), o['Post']), _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', o['H'], -0.5), _math(g, 'MULTIPLY', o['Post'], 0.5)))
    plate = _lift(g, _cube(g, o['L'], _math(g, 'MULTIPLY', o['Post'], 0.7), o['Post']), _math(g, 'SUBTRACT', _half(g, o['H']), _math(g, 'MULTIPLY', o['Post'], 0.5)))
    rail = _lift(g, _cube(g, o['L'], _math(g, 'MULTIPLY', o['Post'], 0.5), _math(g, 'MULTIPLY', o['Post'], 0.8)), 0.0)
    g.links.new(_join(g, [posts, sill, plate, rail]), go.inputs[0])
    return g

def gn_railing():
    """Railing: balusters every Spacing along L, Thick square, standing H, under a handrail; along local x."""
    g, gi, go = _group('Railing', dict(L=(3.0, 0.3, 40.0), H=(0.95, 0.3, 2.0), Spacing=(0.25, 0.08, 1.0), Thick=(0.08, 0.02, 0.3)))
    if gi is None: return g
    o = gi.outputs; n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['L'], o['Spacing'])), 2.0); pitch = _math(g, 'DIVIDE', o['L'], _math(g, 'SUBTRACT', n, 1.0))
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, _math(g, 'MULTIPLY', o['L'], -0.5), 0, 0), line.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), line.inputs['Offset'])
    balusters = _inst(g, line.outputs['Mesh'], _lift(g, _cube(g, o['Thick'], o['Thick'], o['H']), 0.0))
    rail = _lift(g, _cube(g, o['L'], _math(g, 'MULTIPLY', o['Thick'], 1.6), _math(g, 'MULTIPLY', o['Thick'], 1.2)), o['H'])
    g.links.new(_join(g, [balusters, rail]), go.inputs[0])
    return g

GROUPS = dict(shingle=gn_tile_slope, plank=gn_planks, frame=gn_framed_wall, rail=gn_railing)

def _material(color):
    col = color or '#8f7e6c'; rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    m = bpy.data.materials.get('Room_' + col) or bpy.data.materials.new('Room_' + col); m.diffuse_color = (*rgb, 1.0); return m

def _gn_object(name, asset, inputs, on, origin, axes, color):
    """one object: empty mesh, the modifier with its inputs by socket identifier, its material in slot 0, 'on' and 'asset'"""
    g = GROUPS[asset]() if callable(GROUPS[asset]) else GROUPS[asset]
    old = bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); bpy.data.scenes['Room'].collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in inputs.items(): getattr(mod.properties.inputs, ids[k]).value = float(v)        # Blender 5: mod.properties.inputs.<identifier>.value
    me.materials.append(_material(color)); ob['on'] = on; ob['asset'] = asset; ob['kind'] = 'construction'
    ax, ay, az = axes
    ob.matrix_world = Matrix(((ax.x, ay.x, az.x, origin[0]), (ax.y, ay.y, az.y, origin[1]), (ax.z, ay.z, az.z, origin[2]), (0, 0, 0, 1)))
    return ob

def apply_constructions(constructions):
    """constructions: [{id, asset (shingle | plank | frame | rail), on, inputs, origin, axes, color}] -> one object each"""
    made = []
    for c in constructions:
        made.append(_gn_object('P_' + c['id'], c['asset'], c['inputs'], c['on'], c['origin'], [Vector(a) for a in c['axes']], c.get('color')).name)
    return made

def slope_constructions(name, mass, params, color='#d1bba8'):
    """a roof mass (a box in the control mesh) -> two slopes A and B with the ridge along the box's long axis"""
    lo, hi = mass['lo'], mass['hi']; dx, dy, dz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
    cx, cy, ze = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
    L, S, R = (dx, dy, dz) if dx >= dy else (dy, dx, dz)
    inputs = dict(L=round(L, 3), S=round(S, 3), R=round(R, 3), **params)
    if dx >= dy: A = dict(origin=[cx, cy - S / 2, ze], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]); B = dict(origin=[cx, cy + S / 2, ze], axes=[[-1, 0, 0], [0, -1, 0], [0, 0, 1]])
    else: A = dict(origin=[cx - S / 2, cy, ze], axes=[[0, 1, 0], [1, 0, 0], [0, 0, 1]]); B = dict(origin=[cx + S / 2, cy, ze], axes=[[0, -1, 0], [-1, 0, 0], [0, 0, 1]])
    return [dict(id=f'shingle_{name}_A', asset='shingle', on=name + '/f5', inputs=inputs, color=color, **A), dict(id=f'shingle_{name}_B', asset='shingle', on=name + '/f5', inputs=inputs, color=color, **B)]

def face_construction(name, asset, face, params, color):
    """a face (centre, normal, tu, tv, width, height) -> one construction centred on it, x along u, y the normal, z along v"""
    c, n, tu, tv = face['centre'], face['normal'], face['tu'], face['tv']
    inputs = dict(plank=dict(L=round(face['width'], 3), W=round(face['height'], 3)), frame=dict(L=round(face['width'], 3), H=round(face['height'], 3), N=max(2, round(face['width'] / 2.2) + 1)))[asset]
    inputs.update(params)
    return [dict(id=f'{asset}_{name}', asset=asset, on=face['name'], inputs=inputs, color=color, origin=c, axes=[tu, n, [-tv[0], -tv[1], -tv[2]]])]

def edge_construction(name, asset, edge, params, color, mass_lo, mass_hi):
    """an edge (start, direction, length) -> one construction along it, x along the edge; a railing stands on the mass's top
    surface, on the edge's top counterpart, inset half its thickness into the mass"""
    d = edge['direction']; side = [-d[1], d[0], 0] if abs(d[2]) < 1e-6 else [1, 0, 0]
    start = list(edge['start']); start[2] = mass_hi[2]
    inward = [(mass_lo[i] + mass_hi[i]) / 2 - start[i] for i in range(3)]; inward[2] = 0; n = math.hypot(inward[0], inward[1]) or 1; inward = [inward[0] / n, inward[1] / n, 0]
    t = params.get('Thick', 0.08) / 2; start = [start[i] + inward[i] * t for i in range(3)]
    return [dict(id=f'{asset}_{name}', asset=asset, on=edge['name'], inputs=dict(L=round(edge['length'], 3), **params), color=color, origin=start, axes=[d, side, [0, 0, 1]])]
print(json.dumps(dict(templates=list(GROUPS))))
