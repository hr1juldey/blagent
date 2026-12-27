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
    g = bpy.data.node_groups.get(name); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # a group is rebuilt when its builder's text changed
        else:
            go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go and go[0].inputs[0].is_linked: return g, None, None                      # a finished group is reused
            bpy.data.node_groups.remove(g)                                                   # a half-built one (an earlier call failed) is rebuilt
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    if sha: g['sha'] = sha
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
    positions are lifted by atan2(R, S/2) about x; the instances carry the slope angle MINUS a loft, so each tile's downhill
    end rides above the row it overlaps and nothing intersects (the owner: "each shingle had to have a loft angle"); the
    rows are then raised by the loft's dip so the uphill ends sit on the slope."""
    g, gi, go = _group('TileSlope', dict(L=(8.0, 0.5, 80.0), S=(5.0, 0.5, 40.0), R=(1.5, 0.05, 12.0), TileW=(0.33, 0.08, 1.5), TileH=(0.28, 0.08, 1.0), Overlap=(0.25, 0.0, 0.45), Thick=(0.035, 0.005, 0.3), Loft=(12.0, 0.0, 35.0)))
    if gi is None: return g
    if 'Carve' not in [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET']: _obj(g, 'Carve')
    o = gi.outputs; half = _half(g, o['S'])
    sl = _math(g, 'SQRT', _math(g, 'ADD', _math(g, 'MULTIPLY', half, half), _math(g, 'MULTIPLY', o['R'], o['R'])))
    eff = _math(g, 'MULTIPLY', o['TileH'], _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['Overlap'], 2.0)))
    rows = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', sl, eff)), 2.0)
    step = _math(g, 'DIVIDE', sl, rows); cols = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['L'], o['TileW'])), 2.0); tile_len = _math(g, 'MULTIPLY', step, 1.3)
    grid = _mk(g, 'GeometryNodeMeshGrid')
    ang = _math(g, 'ARCTAN2', o['R'], half)
    # the rows stop at the eave and, at the ridge, a tile's half length plus the loft's lift on BOTH slopes short of the ridge line (a ridge cap's place)
    g.links.new(_math(g, 'SUBTRACT', o['L'], o['TileW']), grid.inputs['Size X']); g.links.new(_math(g, 'SUBTRACT', _math(g, 'SUBTRACT', sl, tile_len), _math(g, 'DIVIDE', 0.16, _math(g, 'COSINE', ang))), grid.inputs['Size Y'])
    g.links.new(cols, grid.inputs['Vertices X']); g.links.new(rows, grid.inputs['Vertices Y'])
    pos = _mk(g, 'GeometryNodeInputPosition'); sep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos.outputs['Position'], sep.inputs[0])
    y = _math(g, 'ADD', sep.outputs['Y'], _half(g, sl))
    lifted = _xyz(g, sep.outputs['X'], _math(g, 'MULTIPLY', y, _math(g, 'COSINE', ang)), _math(g, 'MULTIPLY', y, _math(g, 'SINE', ang)))
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(grid.outputs['Mesh'], sp.inputs['Geometry']); g.links.new(lifted, sp.inputs['Position'])
    tile_len = _math(g, 'MULTIPLY', step, 1.3)
    tile = _cube(g, _math(g, 'MULTIPLY', o['TileW'], 0.96), tile_len, o['Thick'])
    loft = _math(g, 'MULTIPLY', o['Loft'], math.pi / 180.0)
    tilt = _math(g, 'SUBTRACT', ang, loft)
    raise_ = _math(g, 'ADD', _math(g, 'MULTIPLY', _math(g, 'SINE', loft), _math(g, 'MULTIPLY', tile_len, 0.5)), _math(g, 'MULTIPLY', o['Thick'], 0.5))
    off = _mk(g, 'GeometryNodeSetPosition'); g.links.new(sp.outputs['Geometry'], off.inputs['Geometry']); g.links.new(_xyz(g, 0, 0, raise_), off.inputs['Offset'])
    if o.get('Carve') is None:
        g.links.new(_inst(g, off.outputs['Geometry'], tile, _xyz(g, tilt, 0, 0)), go.inputs[0]); return g
    # the valley, per tile: a tile goes when its centre lies inside the other roof's solid or within a tile's reach of its surface (the
    # proximity of the centre to the solid's faces; no boolean: cuts on lofted tiles left slivers, and this Blender's intersect mode and
    # extruded solids both misbehaved, measured 27 Dec). A tile is kept or removed whole; the open valley is at most a tile wide
    info = _mk(g, 'GeometryNodeObjectInfo', transform_space='RELATIVE'); g.links.new(o['Carve'], info.inputs['Object'])
    prox = _mk(g, 'GeometryNodeProximity'); g.links.new(info.outputs['Geometry'], prox.inputs['Target'])
    for attr in ('target_element_type', 'element_type'):
        if hasattr(prox, attr): setattr(prox, attr, 'FACES'); break
    reach = _math(g, 'ADD', _math(g, 'MULTIPLY', o['TileW'], 0.5), o['Thick'])   # half a tile's width plus its thickness
    sel = _math(g, 'GREATER_THAN', prox.outputs['Distance'], reach)
    iop = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(off.outputs['Geometry'], iop.inputs['Points']); g.links.new(tile, iop.inputs['Instance'])
    g.links.new(_xyz(g, tilt, 0, 0), iop.inputs['Rotation']); g.links.new(sel, iop.inputs['Selection'])
    g.links.new(iop.outputs['Instances'], go.inputs[0])
    return g

def gn_planks():
    """Planks: n planks along z (W across), each L long, PlankW wide with a Gap, Thick deep; the deck's plane is local xz."""
    g, gi, go = _group('Planks', dict(L=(4.0, 0.3, 60.0), W=(3.0, 0.3, 40.0), PlankW=(0.16, 0.05, 0.6), Gap=(0.012, 0.0, 0.1), Thick=(0.04, 0.01, 0.3)))
    if gi is None: return g
    o = gi.outputs; pitch = _math(g, 'ADD', o['PlankW'], o['Gap']); n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['W'], pitch)), 1.0)
    span = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', n, 1.0), pitch)
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, 0, 0, _math(g, 'MULTIPLY', span, -0.5)), line.inputs['Start Location']); g.links.new(_xyz(g, 0, 0, pitch), line.inputs['Offset'])
    # the planks SIT on the surface: their centre a half thickness plus a millimetre out along the normal (local +y), never sunk into it
    pl = _inst(g, line.outputs['Mesh'], _cube(g, _math(g, 'SUBTRACT', o['L'], 0.002), o['Thick'], _math(g, 'SUBTRACT', o['PlankW'], 0.002)))
    tr = _mk(g, 'GeometryNodeTransform'); g.links.new(pl, tr.inputs['Geometry']); tr.inputs['Translation'].default_value = (0, 0, 0)
    off = _mk(g, 'GeometryNodeSetPosition'); g.links.new(tr.outputs['Geometry'], off.inputs['Geometry']); g.links.new(_xyz(g, 0, _math(g, 'ADD', _half(g, o['Thick']), 0.001), 0), off.inputs['Offset'])
    g.links.new(off.outputs['Geometry'], go.inputs[0])
    return g

def gn_framed_wall():
    """FramedWall: N posts of Post square standing the panel's full H, a sill at its bottom edge and a plate at its top edge, a rail at
    mid height; the wall's plane is local xz. UP IS LOCAL -z (the face frame is x = u, y = outward normal, z = -v). A post
    within KeepClear (horizontally) of an opening's centre is left out, so no post crosses a window or a door."""
    g, gi, go = _group('FramedWall', dict(L=(7.0, 0.5, 60.0), H=(3.0, 0.5, 12.0), Post=(0.2, 0.08, 0.6), N=(4.0, 2.0, 40.0), KeepClear=(0.6, 0.0, 3.0)))
    if gi is None: return g
    if 'Openings' not in [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET']: g.interface.new_socket('Openings', in_out='INPUT', socket_type='NodeSocketGeometry')
    o = gi.outputs; n = _math(g, 'MAXIMUM', _math(g, 'ROUND', o['N']), 2.0); pitch = _math(g, 'DIVIDE', o['L'], _math(g, 'SUBTRACT', n, 1.0))
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, _math(g, 'MULTIPLY', o['L'], -0.5), 0, 0), line.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), line.inputs['Offset'])
    prox = _mk(g, 'GeometryNodeProximity', target_element='POINTS'); g.links.new(o['Openings'], prox.inputs['Target']); g.links.new(line.outputs['Mesh'], prox.inputs['Geometry'])
    near = _mk(g, 'FunctionNodeCompare', data_type='FLOAT', operation='LESS_THAN'); g.links.new(prox.outputs['Distance'], near.inputs['A']); g.links.new(o['KeepClear'], near.inputs['B'])
    dele = _mk(g, 'GeometryNodeDeleteGeometry', domain='POINT', mode='ALL'); g.links.new(line.outputs['Mesh'], dele.inputs['Geometry']); g.links.new(near.outputs['Result'], dele.inputs['Selection'])
    # the posts run in three segments BETWEEN the horizontal members, a millimetre clear of each (no shared face or volume)
    half_post = _half(g, o['Post']); rail_t = _math(g, 'MULTIPLY', o['Post'], 0.8); half_H = _half(g, o['H'])
    sill_z = _math(g, 'SUBTRACT', half_H, half_post); plate_z = _math(g, 'SUBTRACT', half_post, half_H)          # local +z is the bottom edge, -z the top
    seg = [(_math(g, 'ADD', sill_z, _math(g, 'ADD', half_post, 0.001)), _math(g, 'SUBTRACT', _half(g, rail_t), 0.001)),      # sill top to rail bottom
           (_math(g, 'ADD', _half(g, rail_t), 0.001), _math(g, 'SUBTRACT', plate_z, _math(g, 'ADD', half_post, 0.001)))]    # rail top to plate bottom
    posts = []
    for z0, z1 in seg:
        h = _math(g, 'SUBTRACT', z1, z0); cz = _math(g, 'MULTIPLY', _math(g, 'ADD', z0, z1), 0.5)
        posts.append(_inst(g, dele.outputs['Geometry'], _lift(g, _cube(g, o['Post'], _math(g, 'MULTIPLY', o['Post'], 0.7), h), cz)))
    sill = _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 0.002), _math(g, 'MULTIPLY', o['Post'], 0.7), _math(g, 'SUBTRACT', o['Post'], 0.002)), sill_z)
    plate = _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 0.002), _math(g, 'MULTIPLY', o['Post'], 0.7), _math(g, 'SUBTRACT', o['Post'], 0.002)), plate_z)
    rail = _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 0.002), _math(g, 'MULTIPLY', o['Post'], 0.5), _math(g, 'SUBTRACT', rail_t, 0.002)), 0.0)
    g.links.new(_join(g, posts + [sill, plate, rail]), go.inputs[0])
    return g

def gn_railing():
    """Railing: balusters every Spacing along L, Thick square, STANDING on the surface (foot at z = 0) to height H, under a
    handrail whose underside rests on their heads at z = H; along local x, up is +z."""
    g, gi, go = _group('Railing', dict(L=(3.0, 0.3, 40.0), H=(0.95, 0.3, 2.0), Spacing=(0.25, 0.08, 1.0), Thick=(0.08, 0.02, 0.3)))
    if gi is None: return g
    o = gi.outputs; n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['L'], o['Spacing'])), 2.0); pitch = _math(g, 'DIVIDE', o['L'], _math(g, 'SUBTRACT', n, 1.0))
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, _math(g, 'MULTIPLY', o['L'], -0.5), 0, 0), line.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), line.inputs['Offset'])
    balusters = _inst(g, line.outputs['Mesh'], _lift(g, _cube(g, o['Thick'], o['Thick'], o['H']), _half(g, o['H'])))
    rail = _lift(g, _cube(g, o['L'], _math(g, 'MULTIPLY', o['Thick'], 1.6), _math(g, 'MULTIPLY', o['Thick'], 1.2)), _math(g, 'ADD', o['H'], _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Thick'], 1.2), 0.5)))
    g.links.new(_join(g, [balusters, rail]), go.inputs[0])
    return g

def gn_opening():
    """Opening (local: x across W, y the wall depth with -y OUTWARD, z = -v so UP IS LOCAL -z): a frame of jambs, a head and a
    deeper sill of section Frame, filling the wall's depth t; mullions; a pane recessed to mid depth. It sits in a cut made
    2 cm larger than W x H, so nothing intersects. A door is the same with Mullions 0 and a board for the pane."""
    g, gi, go = _group('Opening', dict(W=(0.9, 0.3, 4.0), H=(1.1, 0.3, 3.5), t=(0.2, 0.05, 1.0), Frame=(0.08, 0.03, 0.3), Mullions=(1.0, 0.0, 6.0), PaneT=(0.02, 0.0, 0.2)))
    if gi is None: return g
    o = gi.outputs; F, W, H, t = o['Frame'], o['W'], o['H'], o['t']; hf = _half(g, F)
    jamb_h = _math(g, 'SUBTRACT', H, 0.002)                                                   # the jambs a millimetre short of the opening's full height
    td = _math(g, 'ADD', t, 0.02)                                                             # every member projects a centimetre past each wall face (no coplanar face)
    def member(sx, sz, x, z):
        n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, sx, td, sz), n.inputs['Geometry']); g.links.new(_xyz(g, x, 0, z), n.inputs['Translation']); return n.outputs['Geometry']
    jx = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', _half(g, W), hf), 0.001)                  # jambs a millimetre inside the cut's sides
    inner = _math(g, 'SUBTRACT', W, _math(g, 'ADD', _math(g, 'MULTIPLY', F, 2.0), 0.004))   # the head and sill a millimetre clear of each jamb
    sill_t = _math(g, 'MULTIPLY', F, 1.5)
    head_z = _math(g, 'ADD', _math(g, 'MULTIPLY', _half(g, H), -1.0), _math(g, 'ADD', hf, 0.001))            # up is -z: the head at the top edge
    sill_z = _math(g, 'SUBTRACT', _half(g, H), _math(g, 'SUBTRACT', _half(g, sill_t), 0.001))                # the sill at the bottom edge
    parts = [member(F, jamb_h, _math(g, 'MULTIPLY', jx, -1.0), 0), member(F, jamb_h, jx, 0), member(inner, F, 0, head_z), member(inner, sill_t, 0, sill_z)]
    # the pane per light (between two mullions or a mullion and a jamb) and the mullions between the head and the sill, a millimetre clear of both
    head_bottom = _math(g, 'ADD', head_z, hf); sill_top = _math(g, 'SUBTRACT', sill_z, _half(g, sill_t))
    mid = _half(g, _math(g, 'ADD', head_bottom, sill_top))                                     # the clear opening's centre: halfway between the sill's top and the head's bottom
    clear_h = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', sill_top, head_bottom), 0.002)
    n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', o['Mullions']), 0.0); pitch = _math(g, 'DIVIDE', inner, _math(g, 'ADD', n, 1.0))
    x0 = _math(g, 'MULTIPLY', _half(g, inner), -1.0)
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); g.links.new(_xyz(g, _math(g, 'ADD', x0, pitch), 0, mid), line.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), line.inputs['Offset'])   # mullions one pitch in: between the lights
    mull = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(_inst(g, line.outputs['Mesh'], _cube(g, F, td, clear_h)), mull.inputs['Geometry']); parts.append(mull.outputs['Geometry'])
    lights = _mk(g, 'GeometryNodeMeshLine'); g.links.new(_math(g, 'ADD', n, 1.0), lights.inputs['Count']); g.links.new(_xyz(g, _math(g, 'ADD', x0, _half(g, pitch)), 0, mid), lights.inputs['Start Location']); g.links.new(_xyz(g, pitch, 0, 0), lights.inputs['Offset'])
    panes = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(_inst(g, lights.outputs['Mesh'], _cube(g, _math(g, 'SUBTRACT', pitch, _math(g, 'ADD', F, 0.002)), o['PaneT'], clear_h)), panes.inputs['Geometry']); parts.append(panes.outputs['Geometry'])
    g.links.new(_join(g, parts), go.inputs[0])
    return g

GROUPS = dict(shingle=gn_tile_slope, plank=gn_planks, frame=gn_framed_wall, rail=gn_railing, window=gn_opening, door=gn_opening)
RELATIONS = dict(shingle='faces', tile='faces', plank='detail', frame='detail', rail='detail', walls='shell', stair='shell', block='exact', gable='exact', carve='cut')
"""the relation of an asset to its block (the owner, 27 Dec: "the relation and correlation of the blockout with its actual
asset differs asset to asset"): exact = the block is the asset; detail = added on the surface, the block stays; faces = the
block's faces become instances, the block goes to wire; shell = the block's faces become panels with booleans and the block's
own geometry is replaced (the modifier sits ON the block object); cut = the block stays and the network carves it."""

def _int(g, name, v):
    s = g.interface.new_socket(name, in_out='INPUT', socket_type='NodeSocketInt'); s.default_value = v; return s

def _obj(g, name):
    return g.interface.new_socket(name, in_out='INPUT', socket_type='NodeSocketObject')

def _attr(g, name, dtype):
    n = _mk(g, 'GeometryNodeInputNamedAttribute', data_type=dtype); n.inputs['Name'].default_value = name; return n.outputs['Attribute']

def _gn_sub(g, group, **inputs):
    n = _mk(g, 'GeometryNodeGroup', node_tree=group)
    for k, v in inputs.items():
        if isinstance(v, bool): n.inputs[k].default_value = int(v)
        elif isinstance(v, int): n.inputs[k].default_value = v
        elif isinstance(v, float): n.inputs[k].default_value = v
        else: g.links.new(v, n.inputs[k])
    return n

def _transform(g, geo, translation=(0, 0, 0), rot_z=0.0):
    t = _mk(g, 'GeometryNodeTransform'); g.links.new(geo, t.inputs['Geometry'])
    if all(isinstance(v, (int, float)) for v in translation): t.inputs['Translation'].default_value = translation
    else: g.links.new(_xyz(g, *translation), t.inputs['Translation'])
    t.inputs['Rotation'].default_value = (0, 0, rot_z); return t.outputs['Geometry']

def gn_wall_panel():
    """WallPanel (local: x across W, y the thickness t with -y OUTWARD, z up H): the panel, the openings of this face cut
    out of it by a boolean (points with attributes face, u, v, w, h from the Openings object), the frame on the outer surface."""
    g = bpy.data.node_groups.get('WallPanel')
    if g is not None:
        go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
        if go and go[0].inputs[0].is_linked: return g
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('WallPanel', 'GeometryNodeTree')
    for k, (v, lo, hi) in dict(W=(7.0, 0.5, 60.0), H=(3.0, 0.5, 12.0), t=(0.2, 0.05, 1.0), Post=(0.2, 0.08, 0.6)).items():
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    _int(g, 'Face', 2); _int(g, 'N', 4); _int(g, 'FlipU', 0); _obj(g, 'Openings')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput'); o = gi.outputs
    panel = _cube(g, o['W'], o['t'], o['H'])
    info = _mk(g, 'GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.links.new(o['Openings'], info.inputs['Object'])
    pts = _mk(g, 'GeometryNodeMeshToPoints'); g.links.new(info.outputs['Geometry'], pts.inputs['Mesh'])
    cmp_ = _mk(g, 'FunctionNodeCompare', data_type='INT', operation='NOT_EQUAL'); g.links.new(_attr(g, 'face', 'INT'), cmp_.inputs['A']); g.links.new(o['Face'], cmp_.inputs['B'])
    dele = _mk(g, 'GeometryNodeDeleteGeometry', domain='POINT', mode='ALL'); g.links.new(pts.outputs['Points'], dele.inputs['Geometry']); g.links.new(cmp_.outputs['Result'], dele.inputs['Selection'])
    u, v = _attr(g, 'u', 'FLOAT'), _attr(g, 'v', 'FLOAT'); w, h = _attr(g, 'w', 'FLOAT'), _attr(g, 'h', 'FLOAT')
    x = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', u, 0.5), _math(g, 'MULTIPLY', o['W'], _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['FlipU'], 2.0))))
    z = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', v, 0.5), o['H'])
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(dele.outputs['Geometry'], sp.inputs['Geometry']); g.links.new(_xyz(g, x, 0, z), sp.inputs['Position'])
    inst = _inst(g, sp.outputs['Geometry'], _cube(g, 1.0, 1.0, 1.0)); g.links.new(_xyz(g, w, _math(g, 'MULTIPLY', o['t'], 3.0), h), inst.node.inputs['Scale']) if hasattr(inst, 'node') else None
    real = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(inst, real.inputs['Geometry'])
    bool_ = _mk(g, 'GeometryNodeMeshBoolean', operation='DIFFERENCE'); g.links.new(panel, bool_.inputs['Mesh 1']); g.links.new(real.outputs['Geometry'], bool_.inputs['Mesh 2'])
    for nm in ('Self Intersection', 'Hole Tolerant'):
        if nm in bool_.inputs: bool_.inputs[nm].default_value = True
    # this face's openings as points at their horizontal position on the post line (the clearance test for the frame's posts)
    flat = _mk(g, 'GeometryNodeSetPosition'); g.links.new(dele.outputs['Geometry'], flat.inputs['Geometry']); g.links.new(_xyz(g, x, 0, 0), flat.inputs['Position'])
    fr = _gn_sub(g, gn_framed_wall(), L=o['W'], H=o['H'], Post=o['Post'], N=o['N'], KeepClear=0.6)
    g.links.new(flat.outputs['Geometry'], fr.inputs['Openings'])
    frame = _transform(g, fr.outputs[0], (0, _math(g, 'MULTIALLY' if False else 'MULTIPLY', _math(g, 'ADD', _math(g, 'ADD', _half(g, o['t']), _math(g, 'MULTIPLY', o['Post'], 0.35)), 0.001), -1.0), 0))
    g.links.new(_join(g, [bool_.outputs['Mesh'], frame]), go.inputs[0])
    return g

def gn_walls():
    """Walls (a shell ON the block object): the block's box (centre, L, D, H) gives four face panels cut inward by t, with the
    openings of each face cut out, each framed; the block's own geometry is not passed, so the block IS replaced by its asset."""
    g = bpy.data.node_groups.get('Walls')
    if g is not None:
        go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
        if go and go[0].inputs[0].is_linked: return g
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('Walls', 'GeometryNodeTree')
    for k, (v, lo, hi) in dict(Cx=(7.0, -100.0, 100.0), Cy=(15.0, -100.0, 100.0), Cz=(2.0, -10.0, 50.0), L=(7.8, 0.5, 60.0), D=(5.0, 0.5, 60.0), H=(3.5, 0.5, 12.0), t=(0.2, 0.05, 1.0), Post=(0.2, 0.08, 0.6)).items():
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    _int(g, 'N', 4); _obj(g, 'Openings')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput'); o = gi.outputs; P = gn_wall_panel()
    halfL, halfD = _half(g, o['L']), _half(g, o['D']); ht = _half(g, o['t'])
    faces = []
    for name, W, face, flip, rot, pos in (
        ('front', o['L'], 2, 0, 0.0, (o['Cx'], _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', o['Cy'], halfD), _math(g, 'MULTIPLY', ht, -1.0)), o['Cz'])),
        ('back', o['L'], 3, 0, math.pi, (o['Cx'], _math(g, 'SUBTRACT', _math(g, 'ADD', o['Cy'], halfD), ht), o['Cz'])),
        ('left', _math(g, 'SUBTRACT', o['D'], _math(g, 'ADD', _math(g, 'MULTIPLY', o['t'], 2.0), 0.002)), 0, 1, -math.pi / 2, (_math(g, 'ADD', _math(g, 'SUBTRACT', o['Cx'], halfL), ht), o['Cy'], o['Cz'])),      # the end panels run BETWEEN the front and back panels, a millimetre clear
        ('right', _math(g, 'SUBTRACT', o['D'], _math(g, 'ADD', _math(g, 'MULTIPLY', o['t'], 2.0), 0.002)), 1, 1, math.pi / 2, (_math(g, 'SUBTRACT', _math(g, 'ADD', o['Cx'], halfL), ht), o['Cy'], o['Cz']))):
        p = _gn_sub(g, P, W=W, H=o['H'], t=o['t'], Post=o['Post'], Face=face, N=o['N'], FlipU=flip)
        g.links.new(o['Openings'], p.inputs['Openings'])
        faces.append(_transform(g, p.outputs[0], pos, rot))
    g.links.new(_join(g, faces), go.inputs[0])
    return g

def make_openings(mass, claims):
    """the openings of a mass from its claims (windows and doors on its faces): one mesh, a vertex per opening with attributes
    face, u, v, w, h; hidden in the viewport and the render, read by the Walls group"""
    me = bpy.data.meshes.get('openings_' + mass) or bpy.data.meshes.new('openings_' + mass); me.clear_geometry()
    rows = [c for c in claims if c.get('on', '').startswith(mass + '/f') and c.get('asset') in ('window', 'door') and c.get('at') and 'u' in c['at']]   # every window and door claim cuts (27 Dec: the old filter took only non-constructions, so no wall was ever cut)
    me.from_pydata([(0, 0, 0)] * len(rows), [], [])
    clear = 0.02                                                      # the cut is 2 cm larger than the opening's frame all round, so the window asset sits in it without intersecting
    for name, dtype, vals in (('face', 'INT', [int(c['on'].split('/f')[1].split('/')[0]) for c in rows]), ('u', 'FLOAT', [c['at']['u'] for c in rows]), ('v', 'FLOAT', [c['at']['v'] for c in rows]),
                              ('w', 'FLOAT', [c['size']['w'] + 2 * clear for c in rows]), ('h', 'FLOAT', [c['size']['h'] + 2 * clear for c in rows])):
        a = me.attributes.get(name) or me.attributes.new(name, dtype, 'POINT'); a.data.foreach_set('value', vals)
    ob = bpy.data.objects.get('openings_' + mass)
    if ob is None:
        ob = bpy.data.objects.new('openings_' + mass, me); bpy.data.scenes['Room'].collection.objects.link(ob); ob['on'] = mass + '/f2'; ob['asset'] = 'openings'; ob['kind'] = 'data'
    ob.hide_viewport = True; ob.hide_render = True
    return ob.name, len(rows)

def attach_shell(mass, inputs, openings):
    """the Walls (or another shell/cut/exact relation) as the block object's own modifier: the block's box is its parameters"""
    ob = bpy.data.objects[mass]; g = gn_walls(); ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    kinds = {it.name: it.socket_type for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for m in [m for m in ob.modifiers if m.name == 'GN']: ob.modifiers.remove(m)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    for k, v in inputs.items(): getattr(mod.properties.inputs, ids[k]).value = int(v) if kinds.get(k) == 'NodeSocketInt' else float(v)
    getattr(mod.properties.inputs, ids['Openings']).value = bpy.data.objects[openings]
    ob['asset'] = 'walls'; ob['kind'] = 'block'; ob.display_type = 'TEXTURED'
    return ob.name

def make_gable(mass, spec):
    """the gable block IS the asset (relation exact) and it is a WALL: a pentagon standing on its wall's top, as wide as the wall
    (spec: base), from the wall top (z0) up to the roof's height at the wall's edges (zc), then to the ridge (zr); its edges lie
    on the roof's slopes. Thickness along the ridge; placed at the wall's end plane, a millimetre above the wall."""
    ob = bpy.data.objects[mass]; me = ob.data; me.clear_geometry()
    base, z0, zc, zr, t, yaw = spec['base'], spec['z0'], spec['zc'], spec['zr'], spec.get('t', 0.2), spec.get('yaw', 0)
    c0, c1 = spec['c0'], spec['c1']                                                  # the two ends of the wall's width, across the ridge
    along0, along1 = spec['along0'], spec['along1']                                  # the thickness range along the ridge
    poly = [(c0, z0), (c1, z0), (c1, zc), ((c0 + c1) / 2, zr), (c0, zc)]
    if yaw == 0: verts = [(a, c, z) for a in (along0, along1) for (c, z) in poly]      # the ridge along x
    else: verts = [(c, a, z) for a in (along0, along1) for (c, z) in poly]              # the ridge along y
    n = len(poly); faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    me.from_pydata(verts, [], faces); me.update()
    if not me.materials: me.materials.append(_material('#5e524a'))
    ob['asset'] = 'gable'; ob['kind'] = 'block'; ob.display_type = 'TEXTURED'
    return ob.name

def gn_stair():
    """Stair (a shell ON the steps block; local origin at the bottom-front-left corner, the run along +x ascending, the width
    along +y, z up): Steps solid boxes rising to the deck, two stringers slanted under the edges, a railing on the open (-y) side."""
    g = bpy.data.node_groups.get('Stair'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # rebuilt when its builder's text changed (a stale Stair was reused through every rebuild once)
        else:
            go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go and go[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('Stair', 'GeometryNodeTree')
    if sha: g['sha'] = sha
    for k, (v, l, h) in dict(Run=(1.95, 0.5, 8.0), Rise=(1.5, 0.3, 4.0), Width=(1.65, 0.5, 4.0), Steps=(8.0, 2.0, 24.0), Rail=(0.95, 0.5, 1.5), Thick=(0.08, 0.02, 0.3)).items():
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = l; s.max_value = h
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput'); o = gi.outputs
    # the steps: one box per tread (never stacked solids), a millimetre short of the next riser and a millimetre inside each stringer
    n = _math(g, 'MAXIMUM', _math(g, 'ROUND', o['Steps']), 2.0); tread = _math(g, 'DIVIDE', o['Run'], n); riser = _math(g, 'DIVIDE', o['Rise'], n)
    line = _mk(g, 'GeometryNodeMeshLine'); g.links.new(n, line.inputs['Count']); line.inputs['Start Location'].default_value = (0, 0, 0); line.inputs['Offset'].default_value = (1, 0, 0)
    idx = _mk(g, 'GeometryNodeInputIndex'); i1 = _math(g, 'ADD', idx.outputs[0], 1.0)
    x_front = _math(g, 'ADD', _math(g, 'MULTIPLY', idx.outputs[0], tread), 0.001)      # each step's front at i treads from the bottom
    length = _math(g, 'SUBTRACT', tread, 0.002); height = _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', i1, riser), 0.001)
    step_w = _math(g, 'SUBTRACT', o['Width'], _math(g, 'ADD', _math(g, 'MULTIPLY', o['Thick'], 2.0), 0.002))
    cx = _math(g, 'ADD', x_front, _half(g, length)); cz = _half(g, height)
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(line.outputs['Mesh'], sp.inputs['Geometry']); g.links.new(_xyz(g, cx, _math(g, 'ADD', _half(g, step_w), _math(g, 'ADD', o['Thick'], 0.001)), cz), sp.inputs['Position'])
    st = _inst(g, sp.outputs['Geometry'], _cube(g, 1.0, 1.0, 1.0)); g.links.new(_xyz(g, length, step_w, height), st.node.inputs['Scale']) if hasattr(st, 'node') else None
    # the stringers: a box a little shorter than the slant, tilted by the stair's angle, at each edge a millimetre outside the steps' width
    slant = _math(g, 'SQRT', _math(g, 'ADD', _math(g, 'MULTIPLY', o['Run'], o['Run']), _math(g, 'MULTIPLY', o['Rise'], o['Rise'])))
    ang = _math(g, 'ARCTAN2', o['Rise'], o['Run']); thick = o['Thick']
    tilt = _xyz(g, 0, _math(g, 'MULTIPLY', ang, -1.0), 0)
    geos = [st]
    for side in (0.0, 1.0):
        yy = _math(g, 'ADD', _math(g, 'MULTIPLY', side, _math(g, 'SUBTRACT', o['Width'], thick)), _half(g, thick))
        tr = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'SUBTRACT', slant, _math(g, 'MULTIPLY', riser, 2.0)), thick, riser), tr.inputs['Geometry'])
        g.links.new(tilt, tr.inputs['Rotation']); g.links.new(_xyz(g, _half(g, o['Run']), yy, _math(g, 'SUBTRACT', _half(g, o['Rise']), _math(g, 'MULTIPLY', riser, 0.6))), tr.inputs['Translation'])
        geos.append(tr.outputs['Geometry'])
    # the railing on the open (-y) side, ON the treads inside the stringer: a baluster at every step's centre, its foot a millimetre above the
    # tread and its head a millimetre under the handrail's underside; the rail's centre line runs a Rail above the nosing line, so both are constant
    rail_y = _math(g, 'ADD', _math(g, 'MULTIPLY', o['Thick'], 2.0), 0.002)        # clear of the stringer (which ends at Thick) and on the tread (which begins at Thick + 1 mm)
    half_rail = _math(g, 'DIVIDE', _math(g, 'MULTIPLY', o['Thick'], 0.6), _math(g, 'COSINE', ang))   # the rail's half thickness, vertically
    bpos = _mk(g, 'GeometryNodeSetPosition'); g.links.new(line.outputs['Mesh'], bpos.inputs['Geometry'])
    g.links.new(_xyz(g, _math(g, 'ADD', x_front, _math(g, 'MULTIPLY', tread, 0.5)), rail_y, _math(g, 'ADD', height, 0.001)), bpos.inputs['Position'])
    bh = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', _math(g, 'ADD', o['Rail'], _math(g, 'MULTIPLY', riser, 0.5)), half_rail), 0.002)
    geos.append(_inst(g, bpos.outputs['Geometry'], _lift(g, _cube(g, o['Thick'], o['Thick'], bh), _half(g, bh))))
    hr = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'SUBTRACT', slant, _math(g, 'MULTIPLY', riser, 2.0)), _math(g, 'MULTIPLY', thick, 1.2), _math(g, 'MULTIPLY', thick, 1.2)), hr.inputs['Geometry'])
    g.links.new(tilt, hr.inputs['Rotation']); g.links.new(_xyz(g, _half(g, o['Run']), rail_y, _math(g, 'ADD', _math(g, 'ADD', _half(g, o['Rise']), _math(g, 'MULTIPLY', riser, 0.5)), o['Rail'])), hr.inputs['Translation'])   # the nosing line at mid-run is Rise/2 + riser/2
    geos.append(hr.outputs['Geometry'])
    g.links.new(_join(g, geos), go.inputs[0])
    return g

def attach_stair(mass, lo, inputs):
    """the Stair shell on the steps block: the object's matrix at the box's bottom-front-left corner, the run along +x"""
    ob = bpy.data.objects[mass]; g = gn_stair(); ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for m in [m for m in ob.modifiers if m.name == 'GN']: ob.modifiers.remove(m)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    for k, v in inputs.items(): getattr(mod.properties.inputs, ids[k]).value = float(v)
    ob.matrix_world = Matrix.Translation(lo); ob['asset'] = 'stair'; ob['kind'] = 'block'; ob.display_type = 'TEXTURED'
    return ob.name

def roof_solid(name, lo, hi, yaw):
    """the solid prism under a roof's two slopes (its valley partner cuts against it); hidden, read by TileSlope's Carve"""
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name)); bpy.data.scenes['Room'].collection.objects.link(ob); ob['kind'] = 'data'; ob['on'] = name.replace('roof_solid_', '') + '/f5'; ob['asset'] = 'roof_solid'
    me = ob.data; me.clear_geometry()
    if yaw == 0:
        y0, y1, ym = lo[1], hi[1], (lo[1] + hi[1]) / 2; x0, x1 = lo[0], hi[0]
        tri = [(y0, lo[2]), (y1, lo[2]), (ym, hi[2])]; verts = [(x, y, z) for x in (x0, x1) for (y, z) in tri]
    else:
        x0, x1, xm = lo[0], hi[0], (lo[0] + hi[0]) / 2; y0, y1 = lo[1], hi[1]
        tri = [(x0, lo[2]), (x1, lo[2]), (xm, hi[2])]; verts = [(x, y, z) for y in (y0, y1) for (x, z) in tri]
    me.from_pydata(verts, [], [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]); me.update()
    ob.hide_set(True); ob.display_type = 'WIRE'                                        # the eye, never the monitor: hide_viewport drops it from evaluation and the carve reads an empty mesh
    return ob.name

def set_carve(part_name, solid_name):
    """a shingled slope's modifier: which roof solid it is cut by (the valley)"""
    ob = bpy.data.objects[part_name]; g = ob.modifiers[0].node_group; ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    getattr(ob.modifiers[0].properties.inputs, ids['Carve']).value = bpy.data.objects.get(solid_name)
    return part_name

def apply_shells(shells, claims, parts=()):
    """shell claims ([{on: <mass>/fN, inputs}]) -> the openings of each mass from ALL its claims, the Walls modifier on the block;
    a stair shell -> the Stair modifier on its block; an exact claim (a gable) -> the block's own mesh"""
    boxes = {p['id']: p for p in parts}
    import numpy as np
    out = []
    for s in shells:
        mass = s['on'].split('/')[0]; asset = s.get('asset', 'walls')
        if asset == 'stair':
            out.append(dict(mass=attach_stair(mass, list(s['lo']), s['inputs']))); continue
        if asset == 'gable':
            out.append(dict(mass=make_gable(mass, s['gable']))); continue
        name, n = make_openings(mass, claims)
        out.append(dict(mass=attach_shell(mass, s['inputs'], name), openings=n))
    return out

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
