import bpy, json, os, math, sys
from mathutils import Vector, Matrix
import os
_HERE = globals().get('__file__')            # absent when a snippet is exec'd (lane.py, the tests): the repo root is the cwd then
_ROOT = os.environ.get('HITCH_ROOT') or (_HERE and os.path.join(os.path.dirname(os.path.abspath(_HERE)), '..', '..', '..', '..')) or os.getcwd()
ROOM = os.path.join(_ROOT, 'out', 'room')
"""Level two: the constructions as geometry-node assets, ONE object per element. Each group is built here in code (once; a
group that exists is reused), each object is an empty mesh plus the modifier with its inputs set, and carries 'on' and
'asset' so organize() files it. Local frames: x across (L), y the normal (depth), z up (H); a slope's origin is its eave
centre with +y toward the ridge. The objects use the material of their first slot for every instance."""

# THE TOLERANCE POLICY (the owner, 27 Dec: small enough to be realistic, never colliding, never a huge gap); every clearance in the assets and
# the audit reads these, never a number written per fix
TOL = dict(cut=0.003,          # an opening's cut is this much larger than its asset all round: the installation clearance a frame is shimmed into; the frame's faces project past the wall and cover it
           member=0.001,       # members that meet keep this gap (no shared face or volume)
           contact=0.0005,     # the audit's line between a contact (an overlap shallower than this in every axis: a rounding, a shim) and a collision
           hinge_gap=0.002, latch_gap=0.003, floor_gap=0.005, head_gap=0.002, sill_gap=0.003,   # how a leaf and a sash hang and sit
           board_gap=0.004, pane_gap=0.001)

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

def _member(g, geo, axis):
    """stamp the member's own length axis on its points (member_axis, VECTOR): the Wood stage takes the grain along it (a post stands, a rail runs)"""
    return _store(g, geo, 'member_axis', _xyz(g, *axis), dtype='FLOAT_VECTOR')

def _wood(g, geo, axis=None, level=4, length=1.0):
    """the Wood stage on a member's OWN mesh before it is instanced or placed (room W2b: a stair's treads, stringers, handrail and
    balusters carry wood like the frame does): the grain along `axis` in the mesh's local frame (None: along x, the member's length);
    the pith 0.6 m off so the rings show; the members are short, so Level 4"""
    if axis is not None: geo = _member(g, geo, axis)
    w = _gn_sub(g, gn_wood(), QuarterEvery=0, Level=level, Length=length); w.inputs['LogPith'].default_value = (0.0, 0.6, 0.0); w.inputs['LogAxis'].default_value = (1.0, 0.0, 0.0)
    g.links.new(geo, w.inputs['Geometry']); return w.outputs[0]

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

def _inst(g, points, inst, rot=None, scale=None):
    i = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(points, i.inputs['Points']); g.links.new(inst, i.inputs['Instance'])
    if rot is not None: g.links.new(rot, i.inputs['Rotation'])
    if scale is not None: g.links.new(scale, i.inputs['Scale'])                                               # a field: per point (Blender 5.3: the Cube's Size takes no field, a member's size goes here)
    return i.outputs['Instances']

def _join(g, geos):
    j = _mk(g, 'GeometryNodeJoinGeometry')
    for geo in geos: g.links.new(geo, j.inputs[0])
    return j.outputs[0]

def _half(g, x):
    if isinstance(x, (int, float)): return x / 2.0
    n = _mk(g, 'ShaderNodeMath', operation='DIVIDE'); g.links.new(x, n.inputs[0]); n.inputs[1].default_value = 2.0; return n.outputs[0]

def _slope_top(g, geo, width, slope):
    """the top face of a post cut at a slope rising along +x: its -x edge stays, its +x edge rises by width * slope (a handrail's
    underside is tilted; a flat-topped post either runs into it or leaves a wedge of daylight under it)"""
    pos = _mk(g, 'GeometryNodeInputPosition'); sep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos.outputs[0], sep.inputs[0])
    top = _math(g, 'GREATER_THAN', sep.outputs['Z'], 0.0)
    rise = _math(g, 'MULTIPLY', _math(g, 'ADD', sep.outputs['X'], _half(g, width)), slope)
    p = _mk(g, 'GeometryNodeSetPosition'); g.links.new(geo, p.inputs['Geometry']); g.links.new(top, p.inputs['Selection']); g.links.new(_xyz(g, 0, 0, rise), p.inputs['Offset']); return p.outputs[0]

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
    pitch = _math(g, 'DIVIDE', o['L'], cols)                                                  # a tile is exactly one column wide: edge to edge, no gap (the owner, 27 Dec: a uniform gap lets water and light through); the rows overlap 30 percent as before
    tile = _cube(g, pitch, tile_len, o['Thick'])
    # a shingle RESTS on the course below (the owner, 27 Dec: the rows overlapped in plan but the meshes met nothing): its lower end sits
    # on the top of the course below, 1 mm into it, and it tilts just enough that its upper end returns to the slope: tan(loft) = Thick / step
    loft = _math(g, 'ARCTAN2', o['Thick'], step)
    tilt = _math(g, 'SUBTRACT', ang, loft)
    raise_ = _math(g, 'ADD', _math(g, 'SUBTRACT', o['Thick'], 0.001), _math(g, 'ADD', _math(g, 'MULTIPLY', _math(g, 'SINE', loft), _math(g, 'MULTIPLY', tile_len, 0.5)), _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Thick'], 0.5), _math(g, 'COSINE', loft))))
    off = _mk(g, 'GeometryNodeSetPosition'); g.links.new(sp.outputs['Geometry'], off.inputs['Geometry']); g.links.new(_xyz(g, 0, 0, raise_), off.inputs['Offset'])
    if o.get('Carve') is None:
        g.links.new(_inst(g, off.outputs['Geometry'], tile, _xyz(g, tilt, 0, 0)), go.inputs[0]); return g
    # the valley, per tile, EXACT: the other roof's near slope as a plane (origin, outward normal), its box and its ridge side are passed in
    # this object's local frame (a pure translation); a tile goes when any of its EIGHT corners lies inside that solid (below the slope's
    # surface, above its base, within its box and on the near side of its ridge). A tile whose body does not cross stays; the gap that
    # remains is where the slopes cross, closed by a flashing strip along the planes' intersection line (the owner, 27 Dec: no 5 or 10 cm gaps)
    if 'CarveOrigin' not in [it.name for it in g.interface.items_tree if it.item_type == 'SOCKET']:
        for pre in ('Carve', 'Carve2'):
            for nm in ('Origin', 'Normal', 'Min', 'Max'): g.interface.new_socket(pre + nm, in_out='INPUT', socket_type='NodeSocketVector')
            for nm in ('Axis', 'Sign', 'Ridge'): g.interface.new_socket(pre + nm, in_out='INPUT', socket_type='NodeSocketFloat')
        for nm in ('CarveAx0', 'CarveAx1', 'CarveAx2', 'CarveObj'): g.interface.new_socket(nm, in_out='INPUT', socket_type='NodeSocketVector')   # this claim's local frame (rotated or mirrored) and its origin
        g.interface.new_socket('Carve2On', in_out='INPUT', socket_type='NodeSocketFloat')
        g.interface.new_socket('CarveOn', in_out='INPUT', socket_type='NodeSocketFloat').default_value = 1.0   # the first plane's switch (room V): on unless a claim says otherwise
        g.interface.new_socket('CarveSlabT', in_out='INPUT', socket_type='NodeSocketFloat')   # a roof is a SLAB of this thickness under its slope surface, not the blockout prism: tiles deeper than this under a partner's eave are in the air, kept (the owner, 27 Dec)
        for nm in ('CarveAbove', 'Carve2Above'): g.interface.new_socket(nm, in_out='INPUT', socket_type='NodeSocketFloat')   # room V: 1 = a tile OVER the partner slope's surface (inside its box, on its ridge side) goes too: the lower roof's ridge may not poke through the higher slope
    pos = _mk(g, 'GeometryNodeInputPosition'); tile_w = pitch
    def inside(P, pre, above=False):                                       # P inside the solid of one slope: below its surface, above its base, within its box, on its side of the ridge; above=True: over its surface instead
        rel = _mk(g, 'ShaderNodeVectorMath', operation='SUBTRACT'); g.links.new(P, rel.inputs[0]); g.links.new(o[pre + 'Origin'], rel.inputs[1])
        dot = _mk(g, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); g.links.new(rel.outputs['Vector'], dot.inputs[0]); g.links.new(o[pre + 'Normal'], dot.inputs[1])
        below = _math(g, 'GREATER_THAN', dot.outputs['Value'], 0.0) if above else _math(g, 'MULTIPLY', _math(g, 'LESS_THAN', dot.outputs['Value'], 0.0), _math(g, 'GREATER_THAN', dot.outputs['Value'], _math(g, 'MULTIPLY', o['CarveSlabT'], -1.0)))   # inside the slab: under its surface and no deeper than its thickness
        sepP = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(P, sepP.inputs[0]); sepLo = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(o[pre + 'Min'], sepLo.inputs[0]); sepHi = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(o[pre + 'Max'], sepHi.inputs[0])
        inbox = 1.0
        for ax in ('X', 'Y', 'Z'):
            inbox = _math(g, 'MULTIPLY', inbox, _math(g, 'MULTIPLY', _math(g, 'GREATER_THAN', sepP.outputs[ax], sepLo.outputs[ax]), _math(g, 'LESS_THAN', sepP.outputs[ax], sepHi.outputs[ax])))
        along = _math(g, 'ADD', _math(g, 'MULTIPLY', sepP.outputs['X'], _math(g, 'SUBTRACT', 1.0, o[pre + 'Axis'])), _math(g, 'MULTIPLY', sepP.outputs['Y'], o[pre + 'Axis']))
        side = _math(g, 'LESS_THAN', _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', along, o[pre + 'Ridge']), o[pre + 'Sign']), 0.0)
        return _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', below, inbox), side)
    any_in = None
    for sx in (-0.5, 0.5):
        for sy in (-0.5, 0.5):
            for sz in (-0.5, 0.5):
                scaled = _mk(g, 'ShaderNodeVectorMath', operation='MULTIPLY'); scaled.inputs[0].default_value = (sx, sy, sz); g.links.new(_xyz(g, tile_w, tile_len, o['Thick']), scaled.inputs[1])
                rot = _mk(g, 'ShaderNodeVectorRotate', rotation_type='X_AXIS'); g.links.new(scaled.outputs['Vector'], rot.inputs['Vector']); g.links.new(tilt, rot.inputs['Angle'])   # the tile's tilt about x
                plus = _mk(g, 'ShaderNodeVectorMath', operation='ADD'); g.links.new(rot.outputs['Vector'], plus.inputs[0]); g.links.new(pos.outputs['Position'], plus.inputs[1])
                sepL = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(plus.outputs['Vector'], sepL.inputs[0]); wf = o['CarveObj']     # world = x*ax0 + y*ax1 + z*ax2 + origin (the claim's frame may be rotated 90 or mirrored)
                for k, ax in enumerate(('CarveAx0', 'CarveAx1', 'CarveAx2')):
                    sc = _mk(g, 'ShaderNodeVectorMath', operation='SCALE'); g.links.new(o[ax], sc.inputs[0]); g.links.new(sepL.outputs['XYZ'[k]], sc.inputs['Scale'])
                    ad = _mk(g, 'ShaderNodeVectorMath', operation='ADD'); g.links.new(wf, ad.inputs[0]); g.links.new(sc.outputs['Vector'], ad.inputs[1]); wf = ad.outputs['Vector']
                P = wf   # the corner in WORLD coordinates
                ins = _math(g, 'MULTIPLY', inside(P, 'Carve'), o['CarveOn']); ins2 = _math(g, 'MULTIPLY', inside(P, 'Carve2'), o['Carve2On'])   # a second slope of the partner (the tall roof over both slopes of the long one)
                ab = _math(g, 'MULTIPLY', inside(P, 'Carve', True), o['CarveAbove']); ab2 = _math(g, 'MULTIPLY', inside(P, 'Carve2', True), _math(g, 'MULTIPLY', o['Carve2On'], o['Carve2Above']))   # over the partner's surface: the lower roof's ridge through the higher slope (room V)
                ins = _math(g, 'MAXIMUM', _math(g, 'MAXIMUM', ins, ins2), _math(g, 'MAXIMUM', ab, ab2))
                any_in = ins if any_in is None else _math(g, 'MAXIMUM', any_in, ins)
    sel = _math(g, 'SUBTRACT', 1.0, any_in)                                                            # the tile stays unless a corner is inside the other roof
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
    # the posts are PLANNED around the openings (the owner, 27 Dec: a beam never crosses a door or a window): each post reads its nearest
    # opening's position and width (sampled on the openings' points), and a post that would stand inside the opening moves to that opening's
    # jamb line and becomes its stud; the rails are cut by the openings' cutters in the panel group, so the opening's own head and sill
    # are the rails there. KeepClear stays as a last guard for an opening without a width (a point without attributes)
    size = _mk(g, 'GeometryNodeAttributeDomainSize', component='POINTCLOUD'); g.links.new(o['Openings'], size.inputs['Geometry'])
    has_open = _math(g, 'GREATER_THAN', size.outputs[0], 0.5)
    prox = _mk(g, 'GeometryNodeProximity', target_element='POINTS'); g.links.new(o['Openings'], prox.inputs['Target']); g.links.new(line.outputs['Mesh'], prox.inputs['Geometry'])
    near = _mk(g, 'FunctionNodeCompare', data_type='FLOAT', operation='LESS_THAN'); g.links.new(prox.outputs['Distance'], near.inputs['A']); g.links.new(o['KeepClear'], near.inputs['B'])
    dele = _mk(g, 'GeometryNodeDeleteGeometry', domain='POINT', mode='ALL'); g.links.new(line.outputs['Mesh'], dele.inputs['Geometry']); g.links.new(near.outputs['Result'], dele.inputs['Selection'])
    # a post inside its nearest opening moves to the jamb line: x = x_o + sign(x - x_o) * (w_o/2 + Post/2 + 1 mm)
    sn = _mk(g, 'GeometryNodeSampleNearest'); g.links.new(o['Openings'], sn.inputs['Geometry'])
    for attr in ('domain', 'sample_domain'):
        if hasattr(sn, attr): setattr(sn, attr, 'POINT')
    pos = _mk(g, 'GeometryNodeInputPosition'); g.links.new(pos.outputs['Position'], sn.inputs['Sample Position'])
    si = _mk(g, 'GeometryNodeSampleIndex', data_type='FLOAT'); g.links.new(o['Openings'], si.inputs['Geometry']); g.links.new(_attr(g, 'w', 'FLOAT'), si.inputs['Value']); g.links.new(sn.outputs['Index'], si.inputs['Index'])
    sp_ = _mk(g, 'GeometryNodeSampleIndex', data_type='FLOAT_VECTOR'); g.links.new(o['Openings'], sp_.inputs['Geometry']); g.links.new(pos.outputs['Position'], sp_.inputs['Value']); g.links.new(sn.outputs['Index'], sp_.inputs['Index'])
    sep_p = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(sp_.outputs['Value'], sep_p.inputs[0]); sep_x = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos.outputs['Position'], sep_x.inputs[0])
    dx = _math(g, 'SUBTRACT', sep_x.outputs['X'], sep_p.outputs['X']); adx = _math(g, 'ABSOLUTE', dx)
    inside = _math(g, 'MULTIPLY', has_open, _math(g, 'LESS_THAN', adx, _math(g, 'ADD', _math(g, 'MULTIPLY', si.outputs['Value'], 0.5), _half(g, o['Post']))))
    sgn = _math(g, 'SIGN', dx); newx = _math(g, 'ADD', sep_p.outputs['X'], _math(g, 'MULTIPLY', sgn, _math(g, 'ADD', _math(g, 'MULTIPLY', si.outputs['Value'], 0.5), _math(g, 'ADD', _half(g, o['Post']), 0.001))))
    x_final = _math(g, 'ADD', sep_x.outputs['X'], _math(g, 'MULTIPLY', inside, _math(g, 'SUBTRACT', newx, sep_x.outputs['X'])))
    mv = _mk(g, 'GeometryNodeSetPosition'); g.links.new(dele.outputs['Geometry'], mv.inputs['Geometry']); g.links.new(_xyz(g, x_final, 0, 0), mv.inputs['Position'])
    dele = mv
    # the posts run in three segments BETWEEN the horizontal members, a millimetre clear of each (no shared face or volume)
    half_post = _half(g, o['Post']); rail_t = _math(g, 'MULTIPLY', o['Post'], 0.8); half_H = _half(g, o['H']); m = TOL['member']
    sill_z = _math(g, 'SUBTRACT', half_H, half_post); plate_z = _math(g, 'SUBTRACT', half_post, half_H)          # local +z is the bottom edge, -z the top
    # the mid rail runs at the WINDOWS' sill: the lowest sill of the windows whose span contains mid-height (the owner, 27 Dec: a beam
    # never crosses a window; before, the upper windows half-cut the rail). Doors do not count (they reach the floor); no such window: mid-height
    kind, vv, hh = _attr(g, 'kind', 'FLOAT'), _attr(g, 'v', 'FLOAT'), _attr(g, 'h', 'FLOAT')
    sill_v = _math(g, 'SUBTRACT', vv, _math(g, 'MULTIPLY', hh, 0.5))
    in_span = _math(g, 'MULTIPLY', _math(g, 'GREATER_THAN', kind, 0.5), _math(g, 'MULTIPLY', _math(g, 'LESS_THAN', sill_v, 0.5), _math(g, 'GREATER_THAN', _math(g, 'ADD', vv, _math(g, 'MULTIPLY', hh, 0.5)), 0.5)))
    pick_v = _math(g, 'ADD', sill_v, _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, in_span), _math(g, 'SUBTRACT', 2.0, sill_v)))      # 2.0 where it does not count
    stat = _mk(g, 'GeometryNodeAttributeStatistic', data_type='FLOAT', domain='POINT'); g.links.new(o['Openings'], stat.inputs['Geometry']); g.links.new(pick_v, stat.inputs['Attribute'])
    rail_v = _math(g, 'ADD', 0.5, _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', has_open, _math(g, 'LESS_THAN', stat.outputs['Min'], 1.5)), _math(g, 'SUBTRACT', stat.outputs['Min'], 0.5)))   # v from the face's bottom
    rail_z = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 0.5, rail_v), o['H'])                                                  # local z (up is -z): the rail's foot
    seg = [(_math(g, 'ADD', sill_z, _math(g, 'ADD', half_post, m)), _math(g, 'SUBTRACT', rail_z, m)),                       # sill top to the rail's foot
           (_math(g, 'ADD', _math(g, 'ADD', rail_z, rail_t), m), _math(g, 'SUBTRACT', plate_z, _math(g, 'ADD', half_post, m)))]   # the rail's top to the plate's bottom
    posts = []
    for z0, z1 in seg:
        h = _math(g, 'SUBTRACT', z1, z0); cz = _math(g, 'MULTIPLY', _math(g, 'ADD', z0, z1), 0.5)
        posts.append(_inst(g, dele.outputs['Geometry'], _member(g, _lift(g, _cube(g, o['Post'], _math(g, 'MULTIPLY', o['Post'], 0.7), _math(g, 'MAXIMUM', h, 0.01)), cz), (0, 0, 1))))
    sill = _member(g, _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 2 * m), _math(g, 'MULTIPLY', o['Post'], 0.7), _math(g, 'SUBTRACT', o['Post'], 2 * m)), sill_z), (1, 0, 0))
    plate = _member(g, _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 2 * m), _math(g, 'MULTIPLY', o['Post'], 0.7), _math(g, 'SUBTRACT', o['Post'], 2 * m)), plate_z), (1, 0, 0))
    rail = _member(g, _lift(g, _cube(g, _math(g, 'SUBTRACT', o['L'], 2 * m), _math(g, 'MULTIPLY', o['Post'], 0.5), _math(g, 'SUBTRACT', rail_t, 2 * m)), rail_z), (1, 0, 0))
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

def _opening_frame(g, W, H, t, F, sill):
    """the outer frame every opening shares: two jambs a millimetre inside the cut's sides, a head a millimetre clear of them at the top
    (up is -z), a sill for a window only; every member projects a centimetre past each wall face (no coplanar face)"""
    hf = _half(g, F); td = _math(g, 'ADD', t, 0.02)
    def member(sx, sz, x, y, z):
        n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, sx, td, sz), n.inputs['Geometry']); g.links.new(_xyz(g, x, 0, z), n.inputs['Translation']); return n.outputs['Geometry']
    m = TOL['member']
    jamb_h = _math(g, 'SUBTRACT', H, 2 * m)
    jx = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', _half(g, W), hf), m)
    inner = _math(g, 'SUBTRACT', W, _math(g, 'ADD', _math(g, 'MULTIPLY', F, 2.0), 4 * m))
    head_z = _math(g, 'ADD', _math(g, 'MULTIPLY', _half(g, H), -1.0), _math(g, 'ADD', hf, m))
    parts = [member(F, jamb_h, _math(g, 'MULTIPLY', jx, -1.0), 0, 0), member(F, jamb_h, jx, 0, 0), member(inner, F, 0, 0, head_z)]
    sill_t = _math(g, 'MULTIPLY', F, 1.5); sill_z = _math(g, 'SUBTRACT', _half(g, H), _math(g, 'ADD', _half(g, sill_t), m))
    if sill: parts.append(member(inner, sill_t, 0, 0, sill_z))
    return parts, dict(jx=jx, inner=inner, head_z=head_z, td=td, hf=hf, sill_t=sill_t, sill_z=sill_z)

def gn_door():
    """Door: a frame (jambs and a head, NO sill: the passage is clear to the floor) and a plank LEAF hung on one jamb (Hinge: 0 left, 1 right),
    a 2 mm gap at the hinge side and 3 mm at the latch side, 5 mm over the floor and 2 mm under the head; the leaf's outer face flush with the
    wall's outer face (+y is outward; the door opens inward), a stop strip on the closing side only, two hinges on the hinge jamb, a handle on
    the latch side. Local: x across, y the normal, up is -z."""
    g, gi, go = _group('Door', dict(W=(0.9, 0.5, 2.0), H=(2.0, 1.6, 3.2), t=(0.2, 0.05, 1.0), Frame=(0.06, 0.03, 0.15), Leaf=(0.045, 0.03, 0.1), Hinge=(0.0, 0.0, 1.0), Boards=(6.0, 3.0, 16.0)))
    if gi is None: return g
    o = gi.outputs; W, H, t, F, Leaf, Hinge, n = o['W'], o['H'], o['t'], o['Frame'], o['Leaf'], o['Hinge'], o['Boards']
    parts, fr = _opening_frame(g, W, H, t, F, sill=False)
    # the leaf: from the floor (the opening's bottom, +H/2) with a 5 mm gap, to the head's bottom with a 2 mm gap; x from the hinge jamb's
    # inner face + 2 mm to the latch jamb's inner face - 3 mm (the hinge side chosen: 0 = left (-x), 1 = right (+x))
    leaf_h = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', H, F), TOL['head_gap'] + TOL['floor_gap'])
    gap_h, gap_l = TOL['hinge_gap'], TOL['latch_gap']
    x_hinge = _math(g, 'ADD', _math(g, 'MULTIPLY', fr['jx'], -1.0), _math(g, 'ADD', fr['hf'], gap_h))         # the left jamb's inner face + 2 mm
    x_latch = _math(g, 'SUBTRACT', fr['jx'], _math(g, 'ADD', fr['hf'], gap_l))                                 # the right jamb's inner face - 3 mm
    hinge_left = _math(g, 'LESS_THAN', Hinge, 0.5)
    def pick(if_left, if_right): return _math(g, 'ADD', _math(g, 'MULTIPLY', if_left, hinge_left), _math(g, 'MULTIPLY', if_right, _math(g, 'SUBTRACT', 1.0, hinge_left)))
    x0 = pick(x_hinge, _math(g, 'MULTIPLY', x_latch, -1.0)); x1 = pick(x_latch, _math(g, 'MULTIPLY', x_hinge, -1.0))   # the leaf's hinge edge and latch edge
    leaf_w = _math(g, 'SUBTRACT', x1, x0); cx = _half(g, _math(g, 'ADD', x0, x1))
    y_face = _half(g, t)                                                                                       # the leaf's outer face: flush with the wall's outer face
    leaf_cy = _math(g, 'SUBTRACT', y_face, _half(g, Leaf))
    z_bot = _math(g, 'SUBTRACT', _half(g, H), TOL['floor_gap']); cz = _math(g, 'SUBTRACT', z_bot, _half(g, leaf_h))
    # the leaf as vertical boards with 4 mm gaps, the outermost board a millimetre narrower at the latch edge (a planed edge)
    nb = _math(g, 'MAXIMUM', _math(g, 'ROUND', n), 3.0); bw = _math(g, 'SUBTRACT', _math(g, 'DIVIDE', leaf_w, nb), TOL['board_gap'])
    bl = _mk(g, 'GeometryNodeMeshLine'); g.links.new(nb, bl.inputs['Count']); g.links.new(_xyz(g, _math(g, 'ADD', x0, _math(g, 'MULTIPLY', bw, 0.5)), leaf_cy, cz), bl.inputs['Start Location']); g.links.new(_xyz(g, _math(g, 'ADD', bw, TOL['board_gap']), 0, 0), bl.inputs['Offset'])
    parts.append(_inst(g, bl.outputs['Mesh'], _cube(g, bw, Leaf, leaf_h)))
    # the stop: a 2 x 1 cm strip on the closing side only (the latch jamb's inner edge and along the head), on the outer face, a millimetre proud
    stop_y = _math(g, 'ADD', y_face, 0.001); stop_d = 0.01; stop_w = 0.02
    def stop(sx, sz, x, z):
        n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, sx, stop_d, sz), n.inputs['Geometry']); g.links.new(_xyz(g, x, _math(g, 'ADD', stop_y, 0.005), z), n.inputs['Translation']); return n.outputs['Geometry']
    sx_latch = pick(_math(g, 'ADD', fr['jx'], _math(g, 'MULTIPLY', fr['hf'], -1.0)), _math(g, 'ADD', _math(g, 'MULTIPLY', fr['jx'], -1.0), fr['hf']))
    latch_edge = pick(fr['jx'], _math(g, 'MULTIPLY', fr['jx'], -1.0))                  # the latch jamb's centre; its inner face is a half frame inward
    latch_inner = pick(_math(g, 'SUBTRACT', latch_edge, fr['hf']), _math(g, 'ADD', latch_edge, fr['hf']))
    parts.append(stop(stop_w, _math(g, 'SUBTRACT', leaf_h, 0.002), pick(_math(g, 'SUBTRACT', latch_inner, _math(g, 'ADD', stop_w, 0.001)), _math(g, 'ADD', latch_inner, _math(g, 'ADD', stop_w, 0.001))), cz))
    # the head stop runs from the hinge edge to a millimetre short of the latch stop (one strip, never crossing at the corner), below the head's bottom edge
    hs_w = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', leaf_w, stop_w), 0.004); hs_cx = pick(_math(g, 'ADD', x0, _math(g, 'MULTIPLY', hs_w, 0.5)), _math(g, 'SUBTRACT', x1, _math(g, 'MULTIPLY', hs_w, 0.5)))
    parts.append(stop(hs_w, stop_w, hs_cx, _math(g, 'ADD', _math(g, 'ADD', fr['head_z'], fr['hf']), _math(g, 'ADD', stop_w, 0.001))))
    # hinges: two blocks on the hinge jamb's inner edge, straddling jamb and leaf, on the outer face a millimetre proud
    hx = pick(_math(g, 'ADD', _math(g, 'MULTIPLY', fr['jx'], -1.0), fr['hf']), _math(g, 'SUBTRACT', fr['jx'], fr['hf']))
    for frac in (0.22, 0.78):
        hz = _math(g, 'SUBTRACT', z_bot, _math(g, 'MULTIPLY', leaf_h, frac))
        n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, 0.06, 0.004, 0.08), n.inputs['Geometry']); g.links.new(_xyz(g, hx, _math(g, 'ADD', _math(g, 'ADD', y_face, 0.01), TOL['member'] + 0.002), hz), n.inputs['Translation']); parts.append(n.outputs['Geometry'])   # a plate on the frame's outer face (which projects a centimetre past the wall), a millimetre proud, its centre half its thickness further out
    # the handle: a knob on the latch side, on the leaf's inner face, 1.05 m up from its bottom
    kx = pick(_math(g, 'SUBTRACT', x1, 0.07), _math(g, 'ADD', x0, 0.07))
    n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, 0.04, 0.03, 0.04), n.inputs['Geometry']); g.links.new(_xyz(g, kx, _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', y_face, Leaf), TOL['member'] + 0.015), _math(g, 'SUBTRACT', z_bot, 1.05)), n.inputs['Translation']); parts.append(n.outputs['Geometry'])   # a millimetre proud of the leaf's inner face
    g.links.new(_join(g, parts), go.inputs[0])
    return g

def gn_window():
    """Casement window: the outer frame with a sill; a SASH hung on one jamb (Hinge: 0 left, 1 right) with a 2 mm gap at the hinge side,
    3 mm at the latch side, 2 mm under the head and 3 mm over the sill, set 1.5 cm back into the frame's rebate; the glazing bars INSIDE the
    sash (Mullions), a pane per light 1 mm clear of the sash; a stop strip on the closing side only; two hinges on the hinge jamb."""
    g, gi, go = _group('Window', dict(W=(0.9, 0.3, 3.0), H=(1.1, 0.3, 3.0), t=(0.2, 0.05, 1.0), Frame=(0.08, 0.03, 0.2), Mullions=(1.0, 0.0, 6.0), PaneT=(0.006, 0.0, 0.05), Hinge=(0.0, 0.0, 1.0), BarAt=(0.5, 0.1, 0.9)))
    if gi is None: return g
    o = gi.outputs; W, H, t, F, Mull, PaneT, Hinge = o['W'], o['H'], o['t'], o['Frame'], o['Mullions'], o['PaneT'], o['Hinge']
    parts, fr = _opening_frame(g, W, H, t, F, sill=True)
    Fs = _math(g, 'MULTIPLY', F, 0.6); sd = 0.04; hfs = _half(g, Fs)                          # the sash's member and its depth
    hinge_left = _math(g, 'LESS_THAN', Hinge, 0.5)
    def pick(l, r): return _math(g, 'ADD', _math(g, 'MULTIPLY', l, hinge_left), _math(g, 'MULTIPLY', r, _math(g, 'SUBTRACT', 1.0, hinge_left)))
    # the sash's opening: between the outer frame's jambs (2 mm at the hinge side, 3 mm at the latch), 2 mm under the head, 3 mm over the sill
    jx_in = _math(g, 'SUBTRACT', fr['jx'], fr['hf']); head_b = _math(g, 'ADD', fr['head_z'], fr['hf']); sill_t_ = _math(g, 'SUBTRACT', fr['sill_z'], _half(g, fr['sill_t']))
    x_h = _math(g, 'MULTIPLY', _math(g, 'ADD', _math(g, 'MULTIPLY', jx_in, -1.0), TOL['hinge_gap']), 1.0); x_l = _math(g, 'SUBTRACT', jx_in, TOL['latch_gap'])
    sx0 = pick(x_h, _math(g, 'MULTIPLY', x_l, -1.0)); sx1 = pick(x_l, _math(g, 'MULTIPLY', x_h, -1.0))
    sz0 = _math(g, 'ADD', head_b, TOL['head_gap']); sz1 = _math(g, 'SUBTRACT', sill_t_, TOL['sill_gap'])            # up is -z: sz0 the top, sz1 the bottom
    sw = _math(g, 'SUBTRACT', sx1, sx0); sh = _math(g, 'SUBTRACT', sz1, sz0); scx = _half(g, _math(g, 'ADD', sx0, sx1)); scz = _half(g, _math(g, 'ADD', sz0, sz1))
    y_out = _math(g, 'SUBTRACT', _math(g, 'ADD', _half(g, t), 0.01), 0.015); y_c = _math(g, 'SUBTRACT', y_out, 0.02)   # 1.5 cm behind the frame's outer face
    def sash(sx, sz, x, z):
        n = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, sx, sd, sz), n.inputs['Geometry']); g.links.new(_xyz(g, x, y_c, z), n.inputs['Translation']); return n.outputs['Geometry']
    parts += [sash(Fs, sh, _math(g, 'ADD', sx0, hfs), scz), sash(Fs, sh, _math(g, 'SUBTRACT', sx1, hfs), scz), sash(_math(g, 'SUBTRACT', sw, _math(g, 'MULTIPLY', Fs, 2.0)), Fs, scx, _math(g, 'ADD', sz0, hfs)), sash(_math(g, 'SUBTRACT', sw, _math(g, 'MULTIPLY', Fs, 2.0)), Fs, scx, _math(g, 'SUBTRACT', sz1, hfs))]
    # the lights: between the sash's members, split by the glazing bars (Mullions vertical), each a pane 1 mm clear, in the sash's inner third
    lw = _math(g, 'SUBTRACT', sw, _math(g, 'MULTIPLY', Fs, 2.0)); lh = _math(g, 'SUBTRACT', sh, _math(g, 'MULTIPLY', Fs, 2.0))
    # the glazing bar's place is PLANNING (BarAt: its fraction along the sash's light, 0.5 the middle, 0.8 a wide and a narrow light); the lights
    # are the two spans either side of it (one light when Mullions is 0), each a pane a millimetre clear, against the sash's inner face
    n = _math(g, 'MAXIMUM', _math(g, 'FLOOR', Mull), 0.0); bx = 0.04; BarAt = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', o['BarAt'], 0.1), 0.9)
    lx0 = _math(g, 'ADD', sx0, Fs); bar_x = _math(g, 'ADD', lx0, _math(g, 'MULTIPLY', lw, BarAt))
    has_bar = _math(g, 'GREATER_THAN', n, 0.5); bar_len = _math(g, 'MULTIPLY', lh, has_bar)
    bar = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'MULTIPLY', bx, has_bar), sd, bar_len), bar.inputs['Geometry']); g.links.new(_xyz(g, bar_x, y_c, scz), bar.inputs['Translation']); parts.append(bar.outputs['Geometry'])
    wA = _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', lw, BarAt), _math(g, 'MULTIPLY', _half(g, bx), has_bar)); wB = _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', lw, _math(g, 'SUBTRACT', 1.0, BarAt)), _math(g, 'MULTIPLY', _half(g, bx), has_bar))
    y_pane = _math(g, 'SUBTRACT', y_c, _math(g, 'SUBTRACT', 0.02, _math(g, 'ADD', PaneT, TOL['pane_gap'])))   # against the sash's inner face, a millimetre clear
    for wx, cx_ in ((wA, _math(g, 'ADD', lx0, _half(g, wA))), (wB, _math(g, 'SUBTRACT', _math(g, 'ADD', lx0, lw), _half(g, wB)))):
        pn = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'SUBTRACT', wx, 2 * TOL['pane_gap']), PaneT, _math(g, 'SUBTRACT', lh, 2 * TOL['pane_gap'])), pn.inputs['Geometry']); g.links.new(_xyz(g, cx_, y_pane, scz), pn.inputs['Translation']); parts.append(pn.outputs['Geometry'])
    # the stop on the closing side only (the latch jamb and the head and the sill of the outer frame, at the sash's outer face + 1 mm)
    st_y = _math(g, 'ADD', y_out, 0.001); st_d = 0.01
    def stop(sx, sz, x, z):
        nn = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, sx, st_d, sz), nn.inputs['Geometry']); g.links.new(_xyz(g, x, _math(g, 'ADD', st_y, _half(g, st_d)), z), nn.inputs['Translation']); return nn.outputs['Geometry']
    # the stop sits beside the latch jamb's inner face, under the head's bottom edge and over the sill's top edge, a millimetre clear of each
    st_x = pick(_math(g, 'SUBTRACT', jx_in, 0.011), _math(g, 'ADD', _math(g, 'MULTIPLY', jx_in, -1.0), 0.011))   # beside the latch jamb's inner face, toward the opening (it sat inside the jamb once)
    hs_w = _math(g, 'SUBTRACT', sw, 0.023); hs_cx = pick(_math(g, 'ADD', sx0, _math(g, 'MULTIPLY', hs_w, 0.5)), _math(g, 'SUBTRACT', sx1, _math(g, 'MULTIPLY', hs_w, 0.5)))   # the head and sill stops stop a millimetre short of the latch stop
    parts += [stop(0.02, sh, st_x, scz), stop(hs_w, 0.02, hs_cx, _math(g, 'ADD', sz0, 0.011)), stop(hs_w, 0.02, hs_cx, _math(g, 'SUBTRACT', sz1, 0.011))]
    hx = pick(_math(g, 'ADD', _math(g, 'MULTIPLY', jx_in, -1.0), 0.025), _math(g, 'SUBTRACT', jx_in, 0.025))
    for frac in (0.15, 0.85):
        hz = _math(g, 'ADD', sz0, _math(g, 'MULTIPLY', sh, frac))
        nn = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, 0.05, 0.004, 0.06), nn.inputs['Geometry']); g.links.new(_xyz(g, hx, _math(g, 'ADD', _math(g, 'ADD', y_out, 0.015), TOL['member'] + 0.002), hz), nn.inputs['Translation']); parts.append(nn.outputs['Geometry'])   # a plate on the frame's outer face, a millimetre proud
    g.links.new(_join(g, parts), go.inputs[0])
    return g

def _int(g, name, v):
    s = g.interface.new_socket(name, in_out='INPUT', socket_type='NodeSocketInt'); s.default_value = v; return s


def _vmath(g, op, a, b=None, scale=None):
    """Vector Math with the MATH-NODE TRAP avoided: a number or a socket for either operand; the Scale socket by name"""
    n = _mk(g, 'ShaderNodeVectorMath', operation=op)
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = (float(v),) * 3
        elif isinstance(v, (tuple, list)): n.inputs[i].default_value = tuple(float(x) for x in v)
        else: g.links.new(v, n.inputs[i])
    if scale is not None:
        if isinstance(scale, (int, float)): n.inputs['Scale'].default_value = float(scale)
        else: g.links.new(scale, n.inputs['Scale'])
    return n


def _store(g, geo, name, value, dtype='FLOAT', domain='POINT'):
    """Store Named Attribute in a geometry chain: the geometry in, the named attribute out; returns the next geometry"""
    n = _mk(g, 'GeometryNodeStoreNamedAttribute', data_type=dtype, domain=domain); n.inputs['Name'].default_value = name
    g.links.new(geo, n.inputs['Geometry']); g.links.new(value, n.inputs['Value']); return n.outputs['Geometry']


def _smooth(g, x, lo, hi, flip=False):
    """S(x): the smoothstep 3x² − 2x³ of x mapped from [lo, hi] to [0, 1], clamped (Map Range, smooth step); flip: the ramp DOWN from
    1 at lo to 0 at hi (S(hi - x), the latewood's exit at a ring boundary)"""
    n = _mk(g, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
    g.links.new(x, n.inputs['Value']); n.inputs['From Min'].default_value = float(lo); n.inputs['From Max'].default_value = float(hi)
    n.inputs['To Min'].default_value = 1.0 if flip else 0.0; n.inputs['To Max'].default_value = 0.0 if flip else 1.0; return n.outputs['Result']


def _frac(g, x):
    return _math(g, 'FRACT', x)


WOOD = dict(LogPith=('NodeSocketVector', (0.0, 0.45, -0.02)), LogAxis=('NodeSocketVector', (1.0, 0.0, 0.0)),
            RingW=(0.004, 0.0005, 0.05), RingPhase0=(0.0, 0.0, 1.0), SawAngle=(0.0, 0.0, 1.5708), GrainTilt=(0.0, -1.0, 1.0),
            A_Ring=(0.0012, 0.0, 0.01), A_Fibre=(0.0006, 0.0, 0.01), A_Check=(0.0, 0.0, 0.01), FibreScale=(0.002, 0.0002, 0.02),
            Thick=(0.04, 0.005, 0.3), Length=(2.0, 0.1, 30.0), BoardPitch=(0.172, 0.05, 0.6))

def gn_wood():
    """Wood (a modifier stage AFTER Planks or FramedWall on the same object; the geometry passes through): every point gets the grain as
    named attributes and the surface is displaced along its normal. Plank-local metres: x along the length (the grain), y through the
    thickness (the wide face's normal), z across the width. The log is a straight pith axis (LogPith, LogAxis) with conical rings (taper
    0.006 m/m) and the ring width's slow drift along the axis; the board was turned by SawAngle about the axis before sawing (0: plain
    sawn, the face tangent to the rings; pi/2: quarter sawn, the rings cross the face), or by its index in the deck when QuarterEvery > 0
    (every QuarterEvery-th board quarter sawn, read from z / BoardPitch). STORED on POINT: ring_phase, ring_radius, earlywood, end_grain,
    log_rho, wood_disp (FLOAT; wood_disp is D itself, the displacement the surface moves by, metres) and grain_dir (VECTOR). D = A_Ring (latewood − its mean) + A_Fibre noise in grain-stretched coordinates − A_Check C,
    C the radial check field, open only within 5 cm of an end or on end grain; Set Position Offset = Normal . D (WOOD_MATHEMATICS 1 to 5).
    The boards arrive as instances and are realized, then subdivided 2^Level per edge (Level 4) so the surface can carry the grain."""
    g = bpy.data.node_groups.get('Wood'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # rebuilt when its builder's text changed
        else:
            go_ = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go_ and go_[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('Wood', 'GeometryNodeTree')
    if sha: g['sha'] = sha
    # THE GEOMETRY INPUT GOES FIRST: a modifier feeds the object's geometry to the group's geometry input only when it is the FIRST input
    # socket (measured 27 Dec: a float before it and the group receives nothing; the earlier groups never read their input, so it never showed)
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for k, spec in WOOD.items():
        if k in ('LogPith', 'LogAxis'): continue
        v, lo, hi = spec
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    for k in ('LogPith', 'LogAxis'):
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketVector'); s.default_value = WOOD[k][1]
    _int(g, 'Seed', 0); _int(g, 'QuarterEvery', 4); _int(g, 'Level', 5)
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput'); o = gi.outputs
    pos = _mk(g, 'GeometryNodeInputPosition'); nrm = _mk(g, 'GeometryNodeInputNormal')
    # the log frame: a = the grain axis (the member's own length axis when FramedWall stamped one, else LogAxis), b = (0, 1, 0) made
    # orthogonal to a (the thickness direction: the pith lies beyond the wide face), n = a x b
    ma = _mk(g, 'GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR'); ma.inputs['Name'].default_value = 'member_axis'
    # the Mix node's sockets answer to one name three times (A, B, Result): the VECTOR ones are inputs 4, 5 and output 1
    mix = _mk(g, 'ShaderNodeMix', data_type='VECTOR'); g.links.new(ma.outputs['Exists'], mix.inputs[0]); g.links.new(o['LogAxis'], mix.inputs[4]); g.links.new(ma.outputs['Attribute'], mix.inputs[5])
    a = _vmath(g, 'NORMALIZE', mix.outputs[1]).outputs['Vector']
    b0 = _vmath(g, 'SUBTRACT', (0.0, 1.0, 0.0), _vmath(g, 'SCALE', a, scale=_vmath(g, 'DOT_PRODUCT', (0.0, 1.0, 0.0), a).outputs['Value']).outputs['Vector']).outputs['Vector']
    # a grain axis parallel to (0, 1, 0) (a yaw 90 gable: its ridge along y) leaves b0 zero and the whole frame NaN (28 Dec: both tall gables vanished); then (1, 0, 0) is the reference
    b1 = _vmath(g, 'SUBTRACT', (1.0, 0.0, 0.0), _vmath(g, 'SCALE', a, scale=_vmath(g, 'DOT_PRODUCT', (1.0, 0.0, 0.0), a).outputs['Value']).outputs['Vector']).outputs['Vector']
    bsel = _mk(g, 'ShaderNodeMix', data_type='VECTOR'); g.links.new(_math(g, 'LESS_THAN', _vmath(g, 'LENGTH', b0).outputs['Value'], 0.5), bsel.inputs[0]); g.links.new(b0, bsel.inputs[4]); g.links.new(b1, bsel.inputs[5])
    b = _vmath(g, 'NORMALIZE', bsel.outputs[1]).outputs['Vector']; n_ = _vmath(g, 'CROSS_PRODUCT', a, b).outputs['Vector']
    # the board turned by SawAngle about the axis through the pith (plain sawn: the face tangent to the rings; quarter sawn: the pith in the
    # width direction); with QuarterEvery > 0 the angle comes from the board's index in the deck (every QuarterEvery-th board quarter sawn)
    sep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos.outputs['Position'], sep.inputs[0])
    idx = _math(g, 'ROUND', _math(g, 'DIVIDE', sep.outputs['Z'], o['BoardPitch']))
    quarter = _math(g, 'LESS_THAN', _math(g, 'FLOORED_MODULO', idx, o['QuarterEvery']), 0.5)
    has_q = _math(g, 'GREATER_THAN', o['QuarterEvery'], 0.5)
    saw = _math(g, 'ADD', _math(g, 'MULTIPLY', o['SawAngle'], _math(g, 'SUBTRACT', 1.0, has_q)), _math(g, 'MULTIPLY', has_q, _math(g, 'MULTIPLY', quarter, 1.5708)))
    # the sawing turns the LOG about the board's own length axis through the board's centre (never about the pith: the rings are cylinders
    # around the pith, so a turn about the pith's own axis changes nothing, measured): plain sawn the pith lies beyond the wide face
    # (LogPith's y), quarter sawn it lies in the face plane along the width (the offset turned a quarter). The board's centre is z = idx BoardPitch
    centre = _xyz(g, 0.0, 0.0, _math(g, 'MULTIPLY', idx, o['BoardPitch']))
    poff = _vmath(g, 'SUBTRACT', o['LogPith'], centre).outputs['Vector']
    rot = _mk(g, 'ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE'); g.links.new(poff, rot.inputs['Vector']); g.links.new(a, rot.inputs['Axis']); g.links.new(saw, rot.inputs['Angle'])
    pith = _vmath(g, 'ADD', centre, rot.outputs['Vector']).outputs['Vector']               # the pith as this board was sawn from the log
    rel = _vmath(g, 'SUBTRACT', pos.outputs['Position'], pith).outputs['Vector']
    s = _vmath(g, 'DOT_PRODUCT', rel, a).outputs['Value']; d = _vmath(g, 'DOT_PRODUCT', rel, b).outputs['Value']; u = _vmath(g, 'DOT_PRODUCT', rel, n_).outputs['Value']
    rho = _vmath(g, 'LENGTH', _xyz(g, d, u, 0.0)).outputs['Value']; theta = _math(g, 'ARCTAN2', u, d)
    # the rings: cones around the pith (taper k_t), the ring width's drift along the axis g(s) = 1 + a_s sin(2 pi s / lambda), counted from the
    # plank's centre (rho_c0 = |LogPith|): n = (rho_c / g − rho_c0) / RingW; phi = frac(n + RingPhase0)
    rho_c = _math(g, 'ADD', rho, _math(g, 'MULTIPLY', s, 0.006))
    gs = _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', 0.03, _math(g, 'SINE', _math(g, 'MULTIPLY', s, 2.0944))))          # 2 pi / 3.0 m
    rho_c0 = _vmath(g, 'LENGTH', poff).outputs['Value']                   # |LogPith - the board's centre|: the cone radius at the board's centre
    # the ring count is the integral of d rho / w with the ring width's trend across the radius (drift_r = -0.15, narrower toward the bark):
    # G(x) = (1 + a) rho_c0 / a . ln(1 + a x / rho_c0), the one logarithm of the model (2.2); n = (G(rho_c) / g(s) - G(rho_c0)) / RingW
    ar = -0.15
    Gc = _math(g, 'MULTIPLY', _math(g, 'DIVIDE', _math(g, 'MULTIPLY', _math(g, 'ADD', 1.0, ar), rho_c0), ar), _math(g, 'LOGARITHM', _math(g, 'ADD', 1.0, _math(g, 'DIVIDE', _math(g, 'MULTIPLY', ar, rho_c), rho_c0)), 2.718281828))
    G0 = _math(g, 'MULTIPLY', _math(g, 'DIVIDE', _math(g, 'MULTIPLY', _math(g, 'ADD', 1.0, ar), rho_c0), ar), _math(g, 'LOGARITHM', _math(g, 'ADD', 1.0, ar), 2.718281828))
    nring = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', _math(g, 'DIVIDE', Gc, gs), G0), o['RingW'])
    phi = _frac(g, _math(g, 'ADD', nring, o['RingPhase0']))
    # the latewood mask: a band of 0.25 entered through a smoothstep of 0.08 at phi = 0.75, left through a half one at the boundary
    # (the density jump is real); its mean 0.25 − 3 . 0.08 / 32 = 0.2425; earlywood = 1 − L
    L = _math(g, 'MULTIPLY', _smooth(g, phi, 0.75 - 0.04, 0.75 + 0.04), _smooth(g, phi, 1.0 - 0.04, 1.0 + 0.04, flip=True))   # entered at phi = 1 - f_lw = 0.75, left at the boundary (a ramp DOWN)
    ew = _math(g, 'SUBTRACT', 1.0, L)
    # the fibre direction: the axis tilted by GrainTilt about the thickness direction (spiral grain in the ring's tangent plane); end grain
    # where the face normal is within 20 degrees of it.
    # A realized cube is FLAT shaded: the Normal node on POINT averages the faces at a corner (54.7 degrees everywhere), so the flag is
    # taken on the FACE domain (the face normal, exact), captured there, and a POINT is end grain when any of its faces is (a box: 8 per board)
    # the tilt is ABOUT the thickness direction b (the document: grain_dir = cos(tilt) e_s + sin(tilt) e_theta, e_theta = e_s x e_rho;
    # turning the axis about ITSELF would change nothing, measured in the group's test)
    gd = _mk(g, 'ShaderNodeVectorRotate', rotation_type='AXIS_ANGLE'); g.links.new(a, gd.inputs['Vector']); g.links.new(b, gd.inputs['Axis']); g.links.new(o['GrainTilt'], gd.inputs['Angle'])
    gdv = _vmath(g, 'NORMALIZE', gd.outputs['Vector']).outputs['Vector']
    nrm_f = _mk(g, 'GeometryNodeInputNormal')                                  # the face normal when the field is evaluated on FACE
    cosg = _math(g, 'ABSOLUTE', _vmath(g, 'DOT_PRODUCT', nrm_f.outputs['Normal'], gdv).outputs['Value'])
    endg_face = _math(g, 'LESS_THAN', _math(g, 'ARCCOSINE', _math(g, 'MINIMUM', cosg, 1.0)), 0.3491)      # 20 degrees
    # the boards arrive as INSTANCES from Planks (Instance on Points): realize them so every board's own points carry the grain; the
    # end-grain flag is captured on FACE right after (a field's domain is where it is evaluated), and read on POINT as the share of the
    # point's faces that are ends (any: 1)
    real = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(gi.outputs['Geometry'], real.inputs['Geometry'])
    # a board of 8 corners cannot carry a surface: subdivide each edge 2^Level (Level 5: 32 segments; a 2 m board every 6 cm along, a
    # 16 cm board every 5 mm across, 1.2 mm through a 4 cm thickness) so the grain lines are drawn on the surface and the end faces own
    # interior points; the ring phase is stored per point and a shader interpolates it, so the lines themselves are exact between points
    sub = _mk(g, 'GeometryNodeSubdivideMesh'); g.links.new(real.outputs['Geometry'], sub.inputs['Mesh']); g.links.new(o['Level'], sub.inputs['Level'])
    cap = _mk(g, 'GeometryNodeCaptureAttribute', domain='FACE'); cap.capture_items.new('FLOAT', 'Value'); g.links.new(sub.outputs['Mesh'], cap.inputs['Geometry']); g.links.new(endg_face, cap.inputs['Value'])
    endg = _math(g, 'GREATER_THAN', cap.outputs['Value'], 0.0)
    geo = cap.outputs['Geometry']
    # D(p) = A_Ring (L − mean) + A_Fibre noise(q) − A_Check C(p); q = (s / (0.05 k), d / k, u / k): a noise cell 2 mm across the grain,
    # 40 mm along it; the texture's [0, 1] remapped to [−1, 1]; the seed offsets the lattice
    q = _vmath(g, 'DIVIDE', _xyz(g, s, d, u), _xyz(g, _math(g, 'MULTIPLY', o['FibreScale'], 0.05), o['FibreScale'], o['FibreScale'])).outputs['Vector']
    off = _xyz(g, _math(g, 'MULTIPLY', o['Seed'], 17.0), _math(g, 'MULTIPLY', o['Seed'], 7.0), _math(g, 'MULTIPLY', o['Seed'], 3.0))
    noise = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D'); g.links.new(_vmath(g, 'ADD', q, off).outputs['Vector'], noise.inputs['Vector'])
    noise.inputs['Scale'].default_value = 1.0; noise.inputs['Detail'].default_value = 3.0; noise.inputs['Roughness'].default_value = 0.5
    fib = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', noise.outputs['Factor'], 2.0), 1.0), o['A_Fibre'])
    ring = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', L, 0.2425), o['A_Ring'])
    # the check field: a radial plane through the plank's centre, a V-groove in the tangential distance rho sin(theta − theta_0) of half-width
    # 1.5 mm (full plain sawn, a quarter of it quarter sawn), open within 5 cm of an end (exp(−d_end / T)) and on end grain or a plain sawn
    # face (sin² beta, beta the angle of the face's normal to the ring tangent)
    d_end = _math(g, 'SUBTRACT', _math(g, 'DIVIDE', o['Length'], 2.0), _math(g, 'ABSOLUTE', sep.outputs['X']))
    opening = _math(g, 'EXPONENT', _math(g, 'DIVIDE', _math(g, 'MULTIPLY', d_end, -1.0), o['Thick']))
    near_end = _math(g, 'LESS_THAN', d_end, 0.05)
    e_rho = _vmath(g, 'NORMALIZE', _vmath(g, 'ADD', _vmath(g, 'SCALE', b, scale=_math(g, 'COSINE', theta)).outputs['Vector'], _vmath(g, 'SCALE', n_, scale=_math(g, 'SINE', theta)).outputs['Vector']).outputs['Vector']).outputs['Vector']
    e_th = _vmath(g, 'CROSS_PRODUCT', a, e_rho).outputs['Vector']
    beta = _math(g, 'ARCTAN2', _math(g, 'ABSOLUTE', _vmath(g, 'DOT_PRODUCT', nrm.outputs['Normal'], e_rho).outputs['Value']), _math(g, 'ABSOLUTE', _vmath(g, 'DOT_PRODUCT', nrm.outputs['Normal'], e_th).outputs['Value']))
    plain = _math(g, 'MULTIPLY', _math(g, 'SINE', beta), _math(g, 'SINE', beta))
    m_face = _math(g, 'MAXIMUM', endg, plain)
    pc = _vmath(g, 'SCALE', pith, scale=-1.0).outputs['Vector']                          # the plank's centre in the log frame
    theta0 = _math(g, 'ARCTAN2', _vmath(g, 'DOT_PRODUCT', pc, n_).outputs['Value'], _vmath(g, 'DOT_PRODUCT', pc, b).outputs['Value'])
    d_k = _math(g, 'MULTIPLY', rho, _math(g, 'SINE', _math(g, 'SUBTRACT', theta, theta0)))
    w_c = _math(g, 'MULTIPLY', 0.0015, _math(g, 'ADD', 0.25, _math(g, 'MULTIPLY', 0.75, _math(g, 'SINE', saw))))
    groove = _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', 1.0, _math(g, 'DIVIDE', _math(g, 'ABSOLUTE', d_k), w_c)), 0.0)
    C = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', groove, opening), _math(g, 'MULTIPLY', near_end, m_face))
    D = _math(g, 'SUBTRACT', _math(g, 'ADD', ring, fib), _math(g, 'MULTIPLY', C, o['A_Check']))
    # store on POINT, then displace along the normal; wood_disp is D itself (metres, the displacement the
    # surface moves by) so a material's relief can read the measured geometry instead of re-noising (I6)
    geo = _store(g, geo, 'ring_phase', phi); geo = _store(g, geo, 'ring_radius', rho); geo = _store(g, geo, 'earlywood', ew)
    geo = _store(g, geo, 'end_grain', endg); geo = _store(g, geo, 'log_rho', rho); geo = _store(g, geo, 'grain_dir', gdv, dtype='FLOAT_VECTOR')
    geo = _store(g, geo, 'wood_disp', D)
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(geo, sp.inputs['Geometry']); g.links.new(_vmath(g, 'SCALE', nrm.outputs['Normal'], scale=D).outputs['Vector'], sp.inputs['Offset'])
    g.links.new(sp.outputs['Geometry'], go.inputs[0])
    return g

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
    g = bpy.data.node_groups.get('WallPanel'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # rebuilt when its builder's text changed
        else:
            go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go and go[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('WallPanel', 'GeometryNodeTree')
    if sha: g['sha'] = sha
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
    # the frame (posts, sill, plate, rail) is planned around the openings and then passes under the SAME cutters as the panel: the
    # cutters span 3t across the wall, the frame on the outer surface lies within that; a rail crossing an opening is removed there
    # and the opening's own head and sill are the rails (the owner, 27 Dec: the beams were never cut)
    flat = _mk(g, 'GeometryNodeSetPosition'); g.links.new(dele.outputs['Geometry'], flat.inputs['Geometry']); g.links.new(_xyz(g, x, 0, 0), flat.inputs['Position'])
    fr = _gn_sub(g, gn_framed_wall(), L=o['W'], H=o['H'], Post=o['Post'], N=o['N'], KeepClear=0.0)
    g.links.new(flat.outputs['Geometry'], fr.inputs['Openings'])
    frame = _transform(g, fr.outputs[0], (0, _math(g, 'MULTIPLY', _math(g, 'ADD', _math(g, 'ADD', _half(g, o['t']), _math(g, 'MULTIPLY', o['Post'], 0.35)), 0.001), -1.0), 0))
    freal = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(frame, freal.inputs['Geometry'])
    # the beams carry their wood: the Wood stage on the realized frame (the pith at (0, 0.6, 0), the grain along each member's own axis as
    # FramedWall stamped it; Level 4: the members are short), BEFORE the openings' cutters so a cut member keeps its grain on the cut faces
    fw = _gn_sub(g, gn_wood(), QuarterEvery=0, Level=4, Length=o['W']); fw.inputs['LogPith'].default_value = (0.0, 0.6, 0.0); fw.inputs['LogAxis'].default_value = (1.0, 0.0, 0.0)
    g.links.new(freal.outputs['Geometry'], fw.inputs['Geometry'])
    both = _join(g, [panel, fw.outputs[0]])
    bool_ = _mk(g, 'GeometryNodeMeshBoolean', operation='DIFFERENCE'); g.links.new(both, bool_.inputs['Mesh 1']); g.links.new(real.outputs['Geometry'], bool_.inputs['Mesh 2'])
    for nm in ('Self Intersection', 'Hole Tolerant'):
        if nm in bool_.inputs: bool_.inputs[nm].default_value = True
    g.links.new(bool_.outputs['Mesh'], go.inputs[0])
    return g

def gn_strip():
    """Strip: a thin slab L along x, W across y, T along z, centred at the origin (a valley flashing along the planes' intersection line, a ridge cap)"""
    g, gi, go = _group('Strip', dict(L=(1.0, 0.05, 50.0), W=(0.3, 0.02, 2.0), T=(0.004, 0.001, 0.05)))
    if gi is None: return g
    o = gi.outputs; g.links.new(_cube(g, o['L'], o['W'], o['T']), go.inputs[0]); return g


def _panels(g, spec):
    """the inputs grouped by FAMILY (the owner, 28 Dec: one long list and nobody finds what to do with what): each family a panel
    in the group's interface, the named sockets moved into it in that order; a family may sit inside another (Erosion > Water)"""
    made = {}
    for name, sockets, closed, parent in spec:
        pan = g.interface.new_panel(name, description=name, default_closed=closed)
        if parent and parent in made: g.interface.move_to_parent(pan, made[parent], len(made[parent].interface_items))
        made[name] = pan
        for k in sockets:
            item = next((it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == k), None)
            if item is not None: g.interface.move_to_parent(item, pan, len(pan.interface_items))
    return made


def _toint(g, sock):
    n = _mk(g, 'FunctionNodeFloatToInt'); n.rounding_mode = 'ROUND'; g.links.new(sock, n.inputs[0]); return n.outputs[0]


def _samplef(g, geo, name, index, dtype='FLOAT'):
    """Sample Index of a named attribute of `geo` at a flat index (a float socket, rounded); clamped at the ends"""
    s_ = _mk(g, 'GeometryNodeSampleIndex', data_type=dtype, domain='POINT', clamp=True); g.links.new(geo, s_.inputs['Geometry']); g.links.new(_attr(g, name, dtype), s_.inputs['Value']); g.links.new(_toint(g, index), s_.inputs['Index']); return s_.outputs['Value']


def _feed(g, sock, v):
    """a number sets a socket's default, a socket links to it"""
    if isinstance(v, (int, float)): sock.default_value = float(v)
    else: g.links.new(v, sock)


def _bilinear(g, geo, name, pos, extent, res, dtype='FLOAT'):
    """a named attribute of a square lattice (x-major, index = ix x res + iy, centred on the origin, `extent` wide) read at `pos` by
    bilinear interpolation of its four cells (simulate at the lattice, apply smoothly)"""
    half = _math(g, 'MULTIPLY', extent, 0.5); cell = _math(g, 'DIVIDE', extent, _math(g, 'SUBTRACT', res, 1.0)); sep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos, sep.inputs[0])
    fx = _math(g, 'DIVIDE', _math(g, 'ADD', sep.outputs['X'], half), cell); fy = _math(g, 'DIVIDE', _math(g, 'ADD', sep.outputs['Y'], half), cell)
    ix = _math(g, 'MINIMUM', _math(g, 'FLOOR', fx), _math(g, 'SUBTRACT', res, 2.0)); iy = _math(g, 'MINIMUM', _math(g, 'FLOOR', fy), _math(g, 'SUBTRACT', res, 2.0))
    tx = _math(g, 'SUBTRACT', fx, ix); ty = _math(g, 'SUBTRACT', fy, iy)
    n00 = _math(g, 'ADD', _math(g, 'MULTIPLY', ix, res), iy)
    v00 = _samplef(g, geo, name, n00, dtype); v10 = _samplef(g, geo, name, _math(g, 'ADD', n00, res), dtype); v01 = _samplef(g, geo, name, _math(g, 'ADD', n00, 1.0), dtype); v11 = _samplef(g, geo, name, _math(g, 'ADD', n00, _math(g, 'ADD', res, 1.0)), dtype)
    def mix(a, b, t): return _math(g, 'ADD', _math(g, 'MULTIPLY', a, _math(g, 'SUBTRACT', 1.0, t)), _math(g, 'MULTIPLY', b, t))
    return mix(mix(v00, v10, tx), mix(v01, v11, tx), ty)


def gn_terrain_erosion():
    """TerrainErosion (room C6; docs/research/TERRAIN_EROSION.md): the erosion system as a group of its own, modular and reusable on
    any heightfield, holding the SIMULATION zone (the frame is the stage, the bake the cache; the owner, 28 Dec). Input: the
    lattice, a square grid mesh whose vertex z is the height. Output: the eroded lattice (its z moved) with er_wear (all the
    erosion), er_deposit (all the deposition), er_flow (the droplet traffic) and er_inctot (wear minus deposit). Per frame:
    1. HYDRAULIC, droplets (Houdini's precipitation, Hans Beyer's method): each droplet has a velocity with Inertia, water and
       sediment; it follows the lattice gradient (no lattice direction), pushed a little by the Wind; capacity = Capacity x speed x
       (1 + Joint x joint); it erodes Rate x (capacity - sediment) and deposits Deposit x (sediment - capacity) along its path
       through a brush of Brush metres; its water evaporates; in a pit, at the border, dry or of Age it deposits what it carries
       and rains again elsewhere, in SUBSTEPS a frame (a repeat zone, four by default: a quarter of the travel, the rate and the
       deposition each, so no channel is jumped). Vegetation takes where sediment lies on gentle ground and its roots bind it: the
       erosion and the weathering at a cell multiply by (1 - VegBind x vegetation). The deposits reach the lattice per cell (the Accumulate Field sums a cell's droplets; the lattice
       reads its cell through droplets snapped to the cell centres), smoothed by a 3 x 3 pass: the anti-aliased application.
    2. THERMAL weathering (Houdini's rule): the heights box-filtered at FeatureSize metres (a separable mean over the lattice),
       read shifted upwind by Wind (Gaea's anisotropy: windward faces weather more); a cell higher than that blur by the Repose angle
       over the feature size moves Weather x the excess downhill, where the debris lands (the deposit sampled downhill of the
       cell), less the WindRemoval the wind carries off.
    3. JOINTS (freeze-thaw cracks): a Voronoi edge distance at JointScale metres is the weakness map; capacity, erosion and
       weathering multiply by (1 + Joint x joint), so water enters the cracks and the plates round off into ridges."""
    g = bpy.data.node_groups.get('TerrainErosion'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None
        else:
            go_ = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go_ and go_[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('TerrainErosion', 'GeometryNodeTree')
    if sha: g['sha'] = sha
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for name, v in (('Particles', 20000), ('Life', 80), ('Resolution', 61), ('Seed', 0)): _int(g, name, v)
    for k, spec in dict(Extent=(120.0, 1.0, 4000.0), Erosion=(0.5, 0.0, 20.0), Rate=(0.5, 0.0, 5.0), Deposit=(0.3, 0.0, 5.0), Capacity=(0.02, 0.0, 2.0), Inertia=(0.3, 0.0, 1.0), Speed=(6.0, 0.1, 100.0),
                        Evaporation=(0.02, 0.0, 1.0), Brush=(1.5, 0.05, 50.0), Repose=(32.0, 0.0, 90.0), Weather=(0.05, 0.0, 2.0), FeatureSize=(6.0, 0.5, 200.0),
                        Wind=(0.0, 0.0, 2.0), WindDir=(0.0, -360.0, 360.0), WindRemoval=(0.3, 0.0, 1.0), Joint=(1.5, 0.0, 8.0), JointScale=(9.0, 0.5, 400.0), VegBind=(0.6, 0.0, 1.0), Substeps=(4.0, 1.0, 16.0)).items():
        v, lo, hi = spec; s_ = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s_.default_value = v; s_.min_value = lo; s_.max_value = hi
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Droplets', in_out='OUTPUT', socket_type='NodeSocketGeometry')   # the lattice, and the droplets (for the debris layer's specks)
    gi = _mk(g, 'NodeGroupInput'); go = _mk(g, 'NodeGroupOutput'); o = gi.outputs
    E, Rf = o['Extent'], o['Resolution']; cellg = _math(g, 'DIVIDE', E, _math(g, 'SUBTRACT', Rf, 1.0)); half = _math(g, 'MULTIPLY', E, 0.5); inner = _math(g, 'MULTIPLY', half, 0.98)
    zero = _math(g, 'ADD', 0.0, 0.0); one = _math(g, 'ADD', 1.0, 0.0)
    # the lattice's first state: the heights, no wear, no deposit
    posL = _mk(g, 'GeometryNodeInputPosition'); sepL = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(posL.outputs['Position'], sepL.inputs[0])
    L0 = _store(g, gi.outputs['Geometry'], 'er_z', sepL.outputs['Z']); L0 = _store(g, L0, 'er_z0', sepL.outputs['Z']); L0 = _store(g, L0, 'er_wear', zero); L0 = _store(g, L0, 'er_deposit', zero)
    # the droplets' first state: random rain over the extent, still, full of water, empty of sediment
    pts = _mk(g, 'GeometryNodePoints'); g.links.new(o['Particles'], pts.inputs['Count'])
    rv = _mk(g, 'FunctionNodeRandomValue', data_type='FLOAT_VECTOR'); rv.inputs['Min'].default_value = (-1.0, -1.0, 0.0); rv.inputs['Max'].default_value = (1.0, 1.0, 0.0); g.links.new(o['Seed'], rv.inputs['Seed'])
    rvs = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(rv.outputs['Value'], rvs.inputs[0]); rnd = _xyz(g, _math(g, 'MULTIPLY', rvs.outputs['X'], inner), _math(g, 'MULTIPLY', rvs.outputs['Y'], inner), 0.0)
    g.links.new(rnd, pts.inputs['Position'])
    P0 = _store(g, pts.outputs['Points'], 'er_v', _xyz(g, 0.0, 0.0, 0.0), dtype='FLOAT_VECTOR'); P0 = _store(g, P0, 'er_sed', zero); P0 = _store(g, P0, 'er_water', one); P0 = _store(g, P0, 'er_age', zero)
    sim_in = _mk(g, 'GeometryNodeSimulationInput'); sim_out = _mk(g, 'GeometryNodeSimulationOutput'); sim_in.pair_with_output(sim_out)
    it = sim_out.state_items.new('GEOMETRY', 'Particles')
    g.links.new(L0, sim_in.inputs['Geometry']); g.links.new(P0, sim_in.inputs['Particles'])
    L = sim_in.outputs['Geometry']; P = sim_in.outputs['Particles']
    idx = _mk(g, 'GeometryNodeInputIndex').outputs['Index']
    zc = _attr(g, 'er_z', 'FLOAT')
    # the lattice's gradient (x-major: x-neighbours at +-Resolution, y-neighbours at +-1), central differences, clamped at the border
    gx = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', _samplef(g, L, 'er_z', _math(g, 'ADD', idx, Rf)), _samplef(g, L, 'er_z', _math(g, 'SUBTRACT', idx, Rf))), _math(g, 'MULTIPLY', 2.0, cellg))
    gy = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', _samplef(g, L, 'er_z', _math(g, 'ADD', idx, 1.0)), _samplef(g, L, 'er_z', _math(g, 'SUBTRACT', idx, 1.0))), _math(g, 'MULTIPLY', 2.0, cellg))
    L = _store(g, L, 'er_gx', gx); L = _store(g, L, 'er_gy', gy)
    # the joints: a Voronoi edge distance at JointScale metres, a crack of about 0.12 of the cell unit wide
    vor = _mk(g, 'ShaderNodeTexVoronoi', voronoi_dimensions='2D', feature='DISTANCE_TO_EDGE'); g.links.new(_xyz(g, sepL.outputs['X'], sepL.outputs['Y'], 0.0), vor.inputs['Vector']); g.links.new(_math(g, 'DIVIDE', 1.0, o['JointScale']), vor.inputs['Scale'])
    joint = _smooth(g, vor.outputs['Distance'], 0.0, 0.12, flip=True); L = _store(g, L, 'er_joint', joint)
    gmagL = _vmath(g, 'LENGTH', _xyz(g, gx, gy, 0.0)).outputs['Value']; depL = _attr(g, 'er_deposit', 'FLOAT')
    gentle = _math(g, 'SUBTRACT', 1.0, _smooth(g, gmagL, 0.08, 0.16))                                                            # a slope under about 23 degrees, gone by 33
    veg = _math(g, 'MULTIPLY', _smooth(g, depL, 0.02, 0.12), gentle)                                                            # vegetation takes where sediment lies on gentle ground (the roots bind it: VegBind below)
    L = _store(g, L, 'er_veg', veg)
    # the droplets: position, velocity, water, sediment, age; the nearest lattice cell's gradient and joint. SUBSTEPS (the owner, 28 Dec:
    # four a frame, a repeat zone): the step, the exchange and the deaths run four times a frame at a quarter of the speed, rate and
    # deposition, so a droplet cannot jump a channel; the frame's deposit piles up per droplet (er_depacc) and reaches the lattice once
    SUB = o['Substeps']; inv = _math(g, 'DIVIDE', 1.0, SUB)
    Pz = _store(g, P, 'er_depacc', zero)
    rep_in = _mk(g, 'GeometryNodeRepeatInput'); rep_out = _mk(g, 'GeometryNodeRepeatOutput'); rep_in.pair_with_output(rep_out)
    g.links.new(_toint(g, SUB), rep_in.inputs['Iterations']); g.links.new(Pz, rep_in.inputs['Geometry']); P = rep_in.outputs['Geometry']
    posP = _mk(g, 'GeometryNodeInputPosition'); sepP = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(posP.outputs['Position'], sepP.inputs[0])
    near = _mk(g, 'GeometryNodeSampleNearest', domain='POINT'); g.links.new(L, near.inputs['Geometry']); g.links.new(posP.outputs['Position'], near.inputs['Sample Position']); n = near.outputs['Index']
    gxn = _samplef(g, L, 'er_gx', n); gyn = _samplef(g, L, 'er_gy', n); jn = _samplef(g, L, 'er_joint', n); vn = _samplef(g, L, 'er_veg', n)
    gmag = _vmath(g, 'LENGTH', _xyz(g, gxn, gyn, 0.0)).outputs['Value']; safe = _math(g, 'MAXIMUM', gmag, 1e-6)
    downhill = _xyz(g, _math(g, 'DIVIDE', _math(g, 'MULTIPLY', gxn, -1.0), safe), _math(g, 'DIVIDE', _math(g, 'MULTIPLY', gyn, -1.0), safe), 0.0)
    wdir = _math(g, 'MULTIPLY', o['WindDir'], math.pi / 180.0); windv = _xyz(g, _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Wind'], 0.5), _math(g, 'COSINE', wdir)), _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Wind'], 0.5), _math(g, 'SINE', wdir)), 0.0)
    target = _vmath(g, 'NORMALIZE', _vmath(g, 'ADD', downhill, windv).outputs['Vector']).outputs['Vector']
    v_old = _attr(g, 'er_v', 'FLOAT_VECTOR')
    v_new = _vmath(g, 'NORMALIZE', _vmath(g, 'ADD', _vmath(g, 'SCALE', v_old, scale=_math(g, 'SUBTRACT', 1.0, o['Inertia'])).outputs['Vector'], _vmath(g, 'SCALE', target, scale=o['Inertia']).outputs['Vector']).outputs['Vector']).outputs['Vector']
    speed = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', o['Speed'], gmag), 0.25), 3.0)                  # cells a frame
    step = _vmath(g, 'SCALE', v_new, scale=_math(g, 'MULTIPLY', _math(g, 'MULTIPLY', speed, cellg), inv)).outputs['Vector']   # a quarter of the frame's travel a substep
    moved = _vmath(g, 'ADD', _xyz(g, sepP.outputs['X'], sepP.outputs['Y'], 0.0), step).outputs['Vector']; msepm = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(moved, msepm.inputs[0]); movedxy = moved
    # sediment: capacity by speed and the joint under the droplet; erode the deficit, deposit the excess
    sed = _attr(g, 'er_sed', 'FLOAT'); water = _attr(g, 'er_water', 'FLOAT'); age = _attr(g, 'er_age', 'FLOAT')
    speed_h = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', o['Speed'], gmag), 0.0), 3.0)                  # the water's own speed: zero on flat ground (no flow, no erosion; the droplet may still drift by wind)
    cap = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Capacity'], speed_h), _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', o['Joint'], jn)))
    bound = _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['VegBind'], vn))                                                   # roots bind the ground: vegetated cells erode less
    take = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Rate'], inv), _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', cap, sed), 0.0)), bound), _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', 0.5, _math(g, 'MULTIPLY', o['Joint'], jn))))
    drop_ = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Deposit'], inv), _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', sed, cap), 0.0))
    dep = _math(g, 'SUBTRACT', take, drop_); sed1 = _math(g, 'ADD', sed, dep); water1 = _math(g, 'MULTIPLY', water, _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['Evaporation'], inv))); age1 = _math(g, 'ADD', age, inv)
    # deaths: a pit it has sat in, the border, dry, old; a dead droplet deposits what it carries and rains again elsewhere
    pit = _math(g, 'MULTIPLY', _math(g, 'LESS_THAN', gmag, 0.004), _math(g, 'GREATER_THAN', age1, 3.0))
    border = _math(g, 'MAXIMUM', _math(g, 'GREATER_THAN', _math(g, 'ABSOLUTE', msepm.outputs['X']), inner), _math(g, 'GREATER_THAN', _math(g, 'ABSOLUTE', msepm.outputs['Y']), inner))
    old = _math(g, 'GREATER_THAN', age1, o['Life']); dry = _math(g, 'LESS_THAN', water1, 0.05)
    dead = _math(g, 'MAXIMUM', _math(g, 'MAXIMUM', pit, border), _math(g, 'MAXIMUM', old, dry))
    stime = _mk(g, 'GeometryNodeInputSceneTime'); fseed = _toint(g, _math(g, 'ADD', _math(g, 'MULTIPLY', stime.outputs['Frame'], 7919.0), _math(g, 'MULTIPLY', o['Seed'], 104729.0)))
    rv2 = _mk(g, 'FunctionNodeRandomValue', data_type='FLOAT_VECTOR'); rv2.inputs['Min'].default_value = (-1.0, -1.0, 0.0); rv2.inputs['Max'].default_value = (1.0, 1.0, 0.0); g.links.new(fseed, rv2.inputs['Seed']); g.links.new(_toint(g, _mk(g, 'GeometryNodeInputIndex').outputs['Index']), rv2.inputs['ID'])
    rv2s = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(rv2.outputs['Value'], rv2s.inputs[0]); rnd2 = _xyz(g, _math(g, 'MULTIPLY', rv2s.outputs['X'], inner), _math(g, 'MULTIPLY', rv2s.outputs['Y'], inner), 0.0)
    def _mix(a, b, t): return _math(g, 'ADD', _math(g, 'MULTIPLY', a, _math(g, 'SUBTRACT', 1.0, dead)), _math(g, 'MULTIPLY', b, dead))
    pos_new = _vmath(g, 'ADD', _vmath(g, 'SCALE', movedxy, scale=_math(g, 'SUBTRACT', 1.0, dead)).outputs['Vector'], _vmath(g, 'SCALE', rnd2, scale=dead).outputs['Vector']).outputs['Vector']
    v1 = _vmath(g, 'ADD', _vmath(g, 'SCALE', v_new, scale=_math(g, 'SUBTRACT', 1.0, dead)).outputs['Vector'], _vmath(g, 'SCALE', _xyz(g, 0.0, 0.0, 0.0), scale=dead).outputs['Vector']).outputs['Vector']
    sed_new = _mix(sed1, zero, dead); water_new = _mix(water1, one, dead); age_new = _mix(age1, zero, dead)
    dep_final = _math(g, 'ADD', _math(g, 'MULTIPLY', dep, _math(g, 'SUBTRACT', 1.0, dead)), _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', sed, -0.5), dead))   # dead: it lays down half its sediment (the fine half leaves with the water)
    sp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(P, sp.inputs['Geometry']); g.links.new(pos_new, sp.inputs['Position'])
    P1 = sp.outputs['Geometry']; P1 = _store(g, P1, 'er_v', v1, dtype='FLOAT_VECTOR'); P1 = _store(g, P1, 'er_sed', sed_new); P1 = _store(g, P1, 'er_water', water_new); P1 = _store(g, P1, 'er_age', age_new)
    P1 = _store(g, P1, 'er_depacc', _math(g, 'ADD', _attr(g, 'er_depacc', 'FLOAT'), dep_final))                                                    # the frame's deposit so far
    g.links.new(P1, rep_out.inputs['Geometry']); P1 = rep_out.outputs['Geometry']; dep_final = _attr(g, 'er_depacc', 'FLOAT')   # after the substeps: the frame's deposit per droplet
    posP2 = _mk(g, 'GeometryNodeInputPosition'); pos_new = posP2.outputs['Position']                                                              # where the droplets ended the frame
    # the droplets' deposits onto the lattice, PER CELL (measured 28 Dec: in 5.3 Points to Volume takes a single density, not a
    # field): each droplet's cell from its position, the Accumulate Field sums the cell's droplets, the lattice reads its cell's
    # total through the droplets snapped to their cell centres (exact: distance 0 where the cell has droplets), then one 3 x 3 pass
    onsheet = _xyz(g, sepL.outputs['X'], sepL.outputs['Y'], 0.0)
    sepN = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(pos_new, sepN.inputs[0])
    cix = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', _math(g, 'ROUND', _math(g, 'DIVIDE', _math(g, 'ADD', sepN.outputs['X'], half), cellg)), 0.0), _math(g, 'SUBTRACT', Rf, 1.0))   # the nearest lattice VERTEX
    ciy = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', _math(g, 'ROUND', _math(g, 'DIVIDE', _math(g, 'ADD', sepN.outputs['Y'], half), cellg)), 0.0), _math(g, 'SUBTRACT', Rf, 1.0))
    cell = _math(g, 'ADD', _math(g, 'MULTIPLY', cix, Rf), ciy)
    acc = _mk(g, 'GeometryNodeAccumulateField'); g.links.new(_toint(g, cell), acc.inputs['Group ID']); g.links.new(_math(g, 'MAXIMUM', dep_final, 0.0), acc.inputs['Value'])        # the gross erosion of the cell
    accD = _mk(g, 'GeometryNodeAccumulateField'); g.links.new(_toint(g, cell), accD.inputs['Group ID']); g.links.new(_math(g, 'MAXIMUM', _math(g, 'MULTIPLY', dep_final, -1.0), 0.0), accD.inputs['Value'])   # the gross deposition of the cell
    P1 = _store(g, P1, 'er_cell', cell); P1 = _store(g, P1, 'er_total', acc.outputs['Total']); P1 = _store(g, P1, 'er_totalD', accD.outputs['Total'])
    ccx = _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', cix, cellg), half); ccy = _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', ciy, cellg), half)
    snap = _mk(g, 'GeometryNodeSetPosition'); g.links.new(P1, snap.inputs['Geometry']); g.links.new(_xyz(g, ccx, ccy, 0.0), snap.inputs['Position']); Psnap = snap.outputs['Geometry']
    prox = _mk(g, 'GeometryNodeProximity', target_element='POINTS'); g.links.new(Psnap, prox.inputs['Target']); g.links.new(onsheet, prox.inputs['Sample Position'])
    nearD = _mk(g, 'GeometryNodeSampleNearest', domain='POINT'); g.links.new(Psnap, nearD.inputs['Geometry']); g.links.new(onsheet, nearD.inputs['Sample Position'])
    hasD = _math(g, 'LESS_THAN', prox.outputs['Distance'], _math(g, 'MULTIPLY', cellg, 0.25))
    eH0 = _math(g, 'MULTIPLY', hasD, _samplef(g, Psnap, 'er_total', nearD.outputs['Index'])); dH0 = _math(g, 'MULTIPLY', hasD, _samplef(g, Psnap, 'er_totalD', nearD.outputs['Index']))
    def _blur(A, name):
        """one 3 x 3 pass on the lattice (the border samples clamp)"""
        Lb = _store(g, L, name, A); tot = _samplef(g, Lb, name, idx)
        for dx, dy in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
            tot = _math(g, 'ADD', tot, _samplef(g, Lb, name, _math(g, 'ADD', idx, _math(g, 'ADD', _math(g, 'MULTIPLY', Rf, float(dx)), float(dy)))))
        return _math(g, 'DIVIDE', tot, 9.0)
    eH = _blur(eH0, 'er_eh'); dH = _blur(dH0, 'er_dh')                                                                 # the gross flows, smoothed: the net that moves the ground is eH - dH
    # thermal weathering (Houdini's rule): the heights blurred at the feature size (a separable box mean over the lattice, twice
    # along each axis), sampled upwind by the Wind; the excess over the Repose angle moves downhill, where the debris lands
    wz = _math(g, 'MAXIMUM', _math(g, 'FLOOR', _math(g, 'DIVIDE', o['FeatureSize'], _math(g, 'MULTIPLY', cellg, 2.0))), 0.0)   # the half window in cells
    Lz = _store(g, L, 'er_zb', zc); Lz = _store(g, Lz, 'er_z', zc)
    def _box(A, name, axis, halfw):
        """a box mean along one lattice axis (x-major: x at +-Resolution, y at +-1), a float half width"""
        Lb = _store(g, L, name, A); step = Rf if axis == 'x' else 1.0; tot = _samplef(g, Lb, name, idx); cnt = one
        k = 0.0
        while k < 64.0:                                                                                                        # unrolled to the largest window a feature size can ask (64 cells), masked by the half width
            m = _math(g, 'LESS_THAN', _math(g, 'ADD', k, 0.5), halfw)
            for sgn in (1.0, -1.0):
                tot = _math(g, 'ADD', tot, _math(g, 'MULTIPLY', m, _samplef(g, Lb, name, _math(g, 'ADD', idx, _math(g, 'MULTIPLY', step, sgn * (k + 1.0)))))); cnt = _math(g, 'ADD', cnt, m)
            k += 1.0
        return _math(g, 'DIVIDE', tot, cnt)
    zb = _box(_box(zc, 'er_bx', 'x', wz), 'er_by', 'y', wz)
    zblur = zb                                                                                                                  # (the upwind shift is a second read below when Wind is on)
    wcells = _math(g, 'MULTIPLY', o['Wind'], _math(g, 'DIVIDE', o['FeatureSize'], cellg))                        # the upwind shift in cells
    upi = _math(g, 'ADD', idx, _math(g, 'MULTIPLY', Rf, _math(g, 'MULTIPLY', -1.0, _math(g, 'ROUND', _math(g, 'MULTIPLY', wcells, _math(g, 'COSINE', wdir))))))
    upi = _math(g, 'ADD', upi, _math(g, 'MULTIPLY', -1.0, _math(g, 'ROUND', _math(g, 'MULTIPLY', wcells, _math(g, 'SINE', wdir)))))
    upi = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', upi, 0.0), _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', Rf, Rf), 1.0))
    Lzb = _store(g, L, 'er_zb', zb); zblurW = _samplef(g, Lzb, 'er_zb', upi)                                                   # the same cell's height read upwind of it
    threshold = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Repose'], math.pi / 180.0), o['FeatureSize']), 0.5)
    excess = _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', zc, zblurW), threshold), 0.0)
    wexp = _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', -1.0, _math(g, 'ADD', _math(g, 'MULTIPLY', gxn, _math(g, 'COSINE', wdir)), _math(g, 'MULTIPLY', gyn, _math(g, 'SINE', wdir)))), 0.0)   # the slope descending along the wind: the windward face
    wearT = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['Weather'], excess), _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', 0.5, _math(g, 'MULTIPLY', o['Joint'], joint)))), _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', o['Wind'], wexp))), _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', o['VegBind'], veg)))
    debris = _blur(wearT, 'er_db')
    Ldb = _store(g, L, 'er_db2', debris)
    dstep = _xyz(g, _math(g, 'MULTIPLY', gxn, -1.0), _math(g, 'MULTIPLY', gyn, -1.0), 0.0)
    downc = _vmath(g, 'NORMALIZE', dstep).outputs['Vector']; dcs = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(downc, dcs.inputs[0])
    dshift = _math(g, 'ADD', _math(g, 'MULTIPLY', Rf, _math(g, 'ROUND', _math(g, 'MULTIPLY', dcs.outputs['X'], 1.5))), _math(g, 'ROUND', _math(g, 'MULTIPLY', dcs.outputs['Y'], 1.5)))   # one or two cells downhill
    depT = _math(g, 'MULTIPLY', _samplef(g, Ldb, 'er_db2', _math(g, 'ADD', idx, dshift)), _math(g, 'SUBTRACT', 1.0, _math(g, 'MINIMUM', _math(g, 'MULTIPLY', o['Wind'], o['WindRemoval']), 1.0)))
    # the lattice moves: the hydraulic erosion, the weathering, the debris
    znew = _math(g, 'ADD', _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', zc, _math(g, 'MULTIPLY', o['Erosion'], _math(g, 'SUBTRACT', eH, dH))), wearT), depT)
    wear1 = _math(g, 'ADD', _attr(g, 'er_wear', 'FLOAT'), _math(g, 'ADD', _math(g, 'MULTIPLY', o['Erosion'], eH), wearT))   # the gross erosion so far (hydraulic and thermal)
    dep1 = _math(g, 'ADD', _attr(g, 'er_deposit', 'FLOAT'), _math(g, 'ADD', _math(g, 'MULTIPLY', o['Erosion'], dH), depT))   # the gross deposition so far
    L1 = _store(g, Ldb, 'er_z', znew); L1 = _store(g, L1, 'er_wear', wear1); L1 = _store(g, L1, 'er_deposit', dep1)
    L1 = _store(g, L1, 'er_inctot', _math(g, 'SUBTRACT', _attr(g, 'er_z0', 'FLOAT'), znew))   # the cut so far: the first heights minus the current (no dependence on the wear store's order)
    L1 = _store(g, L1, 'er_flow', _math(g, 'ADD', _attr(g, 'er_flow', 'FLOAT'), _math(g, 'ADD', eH, dH)))   # the droplet traffic: everything that moved through
    L1 = _store(g, L1, 'er_therm', _math(g, 'ADD', _attr(g, 'er_therm', 'FLOAT'), wearT))   # the thermal share of the wear (the rock classes read it)
    spL = _mk(g, 'GeometryNodeSetPosition'); g.links.new(L1, spL.inputs['Geometry']); g.links.new(_xyz(g, sepL.outputs['X'], sepL.outputs['Y'], znew), spL.inputs['Position']); Lnext = spL.outputs['Geometry']
    g.links.new(Lnext, sim_out.inputs['Geometry']); g.links.new(P1, sim_out.inputs['Particles'])
    st2 = _mk(g, 'GeometryNodeInputSceneTime'); skip1 = _mk(g, 'FunctionNodeCompare', data_type='FLOAT', operation='LESS_EQUAL'); g.links.new(st2.outputs['Frame'], skip1.inputs['A']); skip1.inputs['B'].default_value = 1.5; g.links.new(skip1.outputs['Result'], sim_out.inputs['Skip'])   # frame 1: the uncut state
    g.links.new(sim_out.outputs['Geometry'], go.inputs['Geometry']); g.links.new(sim_out.outputs['Particles'], go.inputs['Droplets'])
    _panels(g, [('Domain', ['Extent', 'Resolution', 'Seed', 'Erosion'], False, None), ('Water', ['Particles', 'Life', 'Rate', 'Deposit', 'Capacity', 'Inertia', 'Speed', 'Evaporation', 'Brush'], False, None),
                ('Weathering', ['Repose', 'Weather', 'FeatureSize'], True, None), ('Wind', ['Wind', 'WindDir', 'WindRemoval'], True, None), ('Joints', ['Joint', 'JointScale'], True, None),
                ('Vegetation', ['VegBind'], True, None)])
    return g


def gn_terrain():
    """Terrain (room C2; the macro relief of room C3): the ground DISPLACED, a surface the harness can spawn vegetation on. The object's
    origin sits at the box's centre on z 0 (the claim places it there), so a grid of Extent by Extent centred on the local origin IS
    centred on the box, and the field is evaluated in WORLD coordinates (the local position plus the box centre).
    THE GATE (the house's flat ground, C2): d = the xy distance to the box (0 inside); mask = 1 - smoothstep(Margin, Margin + Blend, d);
    growth = smoothstep(Margin, Margin + 3 Blend + 10, d); gate = (1 - mask) growth: exactly 0 under the box and out to the margin,
    rising over the blend, full far out, so the far field's amplitude grows with the distance as before. Inside: waves = WaveAmp
    (sin(2.1 x + 0.3) cos(1.7 y - 0.2) + 0.5 sin(3.3 (x + y))) / 1.5, the reference field of room/terrain.py unchanged to the metre.
    Far out, EVERY stage below is multiplied by the gate (the 4D fbm of C2, its W from Seed x 0.01, centred, as the noise was):
    1. domain warp: Q = P + the seed's lattice offset + WarpStrength (Noise3D(P).colour - 0.5) x 2, a 3-octave fbm at the macro scale
       (the warp's peak is WarpStrength; the ridge lines bend with it);
    2. ridged macro: Noise RIDGED_MULTIFRACTAL (normalize off, detail 6, roughness 0.52, lacunarity 2.1) at MacroScale (a frequency:
       1 / the wavelength), remapped by a smoothstep from 0 to RIDGE_TOP into a 0..1 mountain mask, x MaxHeight. MEASURED in the live
       5.3 on this site (27 Dec): the raw ridge noise spans 0 to 0.29 (median 0.03, p90 0.125, p99 0.233), so RIDGE_TOP 0.22 puts the
       crest lines at MaxHeight and leaves the plains near 0 (the note's 0.15..1.65 was written for another build: here 0.6 m hills);
    3. masked crags: HYBRID_MULTIFRACTAL (detail 8, roughness 0.6) at 6.5 x the macro scale, centred already (measured -0.68..0.86),
       x DetailStrength x the mountain mask: the valleys stay sediment-flat, the peaks get rock;
    4. slope-cut gullies: a FIRST Set Position of the field, then steepness = (1 - N.up) / (1 - cos 30 deg) clamped (a 30 degree slope
       cuts at full depth: the raw 1 - N.up is 0.06 on a 20 degree flank and would cut 9 cm), a Voronoi DISTANCE_TO_EDGE at 10 x the
       macro scale (cells 10 to 14 m at the default, measured) at the warped position, inverted by a smoothstep (1 on the cell edge,
       0 at 0.08 of its distance unit: about 2 m each side, a groove 4 m wide, the walls resolved by the 0.5 m grid) and kept only
       where the edge RUNS DOWN the slope (its direction, perpendicular to the gradient of its distance, against the normal's xy:
       an edge across the slope is a contour and cuts nothing; the first build carved the whole cellular network and read as cracked
       plates), depth = steepness x edge x GullyErosion x the gate, subtracted along z by a SECOND Set Position;
    5. attributes after the last displacement: terrain_height (the final z) and terrain_slope (1 - N.up after it: 0 flat, 0.29 at 45
       degrees), besides terrain_mask, terrain_curv (the Laplacian of the SAME field at four offsets of 0.1 m, the reference's stencil:
       positive on hill tops) and terrain_wild (the growth). Relation detail: the flat ground mass stays as the audit's reference plane."""
    g = bpy.data.node_groups.get('Terrain'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # rebuilt when its builder's text changed
        else:
            go_ = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go_ and go_[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('Terrain', 'GeometryNodeTree')
    if sha: g['sha'] = sha
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')                                 # FIRST: Blender 5.3 feeds the object's mesh only to a geometry input that is the first socket (measured 28 Dec: behind the knobs it arrives empty and the group always fell back to its own grid)
    for k, spec in dict(Extent=(120.0, 1.0, 4000.0)).items():
        v, lo, hi = spec; s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    _int(g, 'Resolution', 241)
    for k, v in (('BoxMin', (-10.0, -10.0, 0.0)), ('BoxMax', (10.0, 10.0, 6.0))):
        s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketVector'); s.default_value = v
    for k, spec in dict(Margin=(4.0, 0.0, 200.0), Blend=(12.0, 0.1, 400.0), WaveAmp=(0.02, 0.0, 1.0), NoiseAmp=(1.5, 0.0, 50.0), NoiseScale=(18.0, 0.1, 2000.0),
                        WarpStrength=(1.5, 0.0, 50.0), MacroScale=(0.012, 0.0005, 1.0), MaxHeight=(6.0, 0.0, 100.0), DetailStrength=(1.2, 0.0, 20.0), GullyErosion=(1.5, 0.0, 20.0),
                        MidScale=(0.038, 0.002, 2.0), MidAmp=(0.22, 0.0, 1.0), NearScale=(0.11, 0.01, 4.0), NearAmp=(0.06, 0.0, 1.0),
                        Tilt=(0.0, -1.0, 1.0), TiltDir=(0.0, -360.0, 360.0), Rise=(0.0, -50.0, 50.0),
                        BaseCell=(3.75, 0.5, 60.0), MinCell=(0.25, 0.05, 10.0), SlopeTol=(0.25, 0.01, 5.0), CurvTol=(0.08, 0.001, 2.0), NearRadius=(12.0, 0.0, 200.0), NearCell=(1.0, 0.1, 30.0)).items():   # the landform controls (room C5) and the adaptive grid's knobs (room C4b: the grid is built by terrain_base from these, the group consumes the mesh)
        v, lo, hi = spec; s = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v; s.min_value = lo; s.max_value = hi
    _int(g, 'Seed', 0); _int(g, 'Adaptive', 1)                                                                               # 1: the adaptive grid on the base mesh (room C4b); 0: the uniform Resolution grid
    for k, spec in dict(Erosion=(1.0, 0.0, 20.0), ErosionRange=(3.0, 0.1, 20.0), ErosionRate=(0.5, 0.0, 5.0), ErosionDeposit=(0.3, 0.0, 5.0), ErosionCapacity=(0.02, 0.0, 2.0), ErosionInertia=(0.3, 0.0, 1.0), ErosionSpeed=(6.0, 0.1, 100.0),
                        ErosionRepose=(32.0, 0.0, 90.0), ErosionWeather=(0.05, 0.0, 2.0), ErosionFeature=(6.0, 0.5, 200.0), ErosionWind=(0.0, 0.0, 2.0), ErosionWindDir=(0.0, -360.0, 360.0),
                        ErosionJoint=(1.5, 0.0, 8.0), ErosionJointScale=(9.0, 0.5, 400.0), DebrisDensity=(4.0, 0.0, 200.0), VegBind=(0.6, 0.0, 1.0), VegGrass=(0.4, 0.0, 50.0), VegTrees=(0.02, 0.0, 5.0)).items():   # room C6: the erosion system's knobs (the TerrainErosion group), the debris layer's density, the vegetation's
        v, lo, hi = spec; s_ = g.interface.new_socket(k, in_out='INPUT', socket_type='NodeSocketFloat'); s_.default_value = v; s_.min_value = lo; s_.max_value = hi
    _int(g, 'ErosionStage', 40); _int(g, 'ErosionRes', 61); _int(g, 'ErosionParticles', 20000); _int(g, 'Debris', 0); _int(g, 'Vegetation', 0)   # the frame the harness bakes to and evaluates at (the stage; 1 = uncut); the lattice's resolution; the droplets; the debris and vegetation layers' switches
    _panels(g, [('Domain', ['Extent', 'Resolution', 'Seed', 'Adaptive'], False, None), ('Landform', ['BoxMin', 'BoxMax', 'Margin', 'Blend', 'WaveAmp', 'NoiseAmp', 'NoiseScale', 'WarpStrength', 'MacroScale', 'MaxHeight', 'DetailStrength', 'GullyErosion',
                                                                                                            'MidScale', 'MidAmp', 'NearScale', 'NearAmp', 'Tilt', 'TiltDir', 'Rise'], False, None),
                ('Grid', ['BaseCell', 'MinCell', 'SlopeTol', 'CurvTol', 'NearRadius', 'NearCell'], True, None),
                ('Erosion', ['Erosion', 'ErosionRange', 'ErosionStage', 'ErosionRes', 'ErosionParticles'], False, None), ('Water', ['ErosionRate', 'ErosionDeposit', 'ErosionCapacity', 'ErosionInertia', 'ErosionSpeed'], True, 'Erosion'),
                ('Weathering', ['ErosionRepose', 'ErosionWeather', 'ErosionFeature'], True, 'Erosion'), ('Wind', ['ErosionWind', 'ErosionWindDir'], True, 'Erosion'), ('Joints', ['ErosionJoint', 'ErosionJointScale'], True, 'Erosion'),
                ('Debris', ['Debris', 'DebrisDensity'], True, None), ('Vegetation', ['Vegetation', 'VegBind', 'VegGrass', 'VegTrees'], True, None)])
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = _mk(g, 'NodeGroupInput'), _mk(g, 'NodeGroupOutput'); o = gi.outputs
    def feed(sock, v):
        if isinstance(v, (int, float)): sock.default_value = float(v)
        else: g.links.new(v, sock)
    def sm(value, a, b, flip=False):
        """smoothstep(a, b, value), clamped: a Map Range in smoothstep interpolation from 0 to 1; flip: the ramp DOWN from 1 at a to 0 at b;
        a and b are numbers or sockets"""
        mr = _mk(g, 'ShaderNodeMapRange', data_type='FLOAT', interpolation_type='SMOOTHSTEP', clamp=True)
        feed(mr.inputs['Value'], value); feed(mr.inputs['From Min'], a); feed(mr.inputs['From Max'], b)
        mr.inputs['To Min'].default_value = 1.0 if flip else 0.0; mr.inputs['To Max'].default_value = 0.0 if flip else 1.0; return mr.outputs['Result']
    centre = _mk(g, 'ShaderNodeVectorMath', operation='ADD'); g.links.new(o['BoxMin'], centre.inputs[0]); g.links.new(o['BoxMax'], centre.inputs[1])   # the box centre: the world position of the local origin
    halfc = _mk(g, 'ShaderNodeVectorMath', operation='SCALE'); g.links.new(centre.outputs['Vector'], halfc.inputs[0]); halfc.inputs['Scale'].default_value = 0.5
    sc = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(halfc.outputs['Vector'], sc.inputs[0])
    smin = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(o['BoxMin'], smin.inputs[0])
    smax = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(o['BoxMax'], smax.inputs[0])
    w_seed = _mk(g, 'ShaderNodeMath', operation='MULTIPLY'); g.links.new(o['Seed'], w_seed.inputs[0]); w_seed.inputs[1].default_value = 0.01    # the noise's fourth dimension: seeds differ
    n_scale = _math(g, 'DIVIDE', 1.0, o['NoiseScale'])                                                                        # the node's scale is a frequency: 1 / the wavelength in metres
    grow_far = _math(g, 'ADD', _math(g, 'MULTIPLY', o['Blend'], 3.0), _math(g, 'ADD', o['Margin'], 10.0))
    offx = _math(g, 'MULTIPLY', o['Seed'], 13.17); offy = _math(g, 'MULTIPLY', o['Seed'], 7.31)                               # the macro textures' lattice offset (metres): seeds differ
    RIDGE_TOP = 0.22                                                                                                           # measured (the docstring): the raw ridge noise's p99 on this site
    def world(P):
        """a LOCAL position P on the flat grid -> (its Separate XYZ, world x, world y)"""
        spp = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(P, spp.inputs[0])
        return spp, _math(g, 'ADD', spp.outputs['X'], sc.outputs['X']), _math(g, 'ADD', spp.outputs['Y'], sc.outputs['Y'])
    def warp(wx, wy, mult=1.0):
        """stage 1: the warped WORLD position (z 0) of a world xy: the fbm's colour channels centred, doubled, x WarpStrength (x mult: the
        gully lattice takes three times the warp so its cells never read as plates)"""
        px = _math(g, 'ADD', wx, offx); py = _math(g, 'ADD', wy, offy)
        wn = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D', noise_type='FBM')
        g.links.new(_xyz(g, px, py, 0.0), wn.inputs['Vector']); g.links.new(o['MacroScale'], wn.inputs['Scale'])
        wn.inputs['Detail'].default_value = 3.0; wn.inputs['Roughness'].default_value = 0.5
        wc = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(wn.outputs['Color'], wc.inputs[0])
        ws = _math(g, 'MULTIPLY', o['WarpStrength'], mult)
        qx = _math(g, 'ADD', px, _math(g, 'MULTIPLY', ws, _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', wc.outputs['X'], 0.5), 2.0)))
        qy = _math(g, 'ADD', py, _math(g, 'MULTIPLY', ws, _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', wc.outputs['Y'], 0.5), 2.0)))
        return _xyz(g, qx, qy, 0.0)
    def layer(Q, scale, amp):
        """a soft layer of the landscape at a warped position: an fbm centred and doubled (signed: hollows as well as rises) at its own
        wavelength x its amplitude in metres. NOT the mountain noise: the ridged type's creases, at 9 to 26 m, read as a web of low walls
        across the near ground (28 Dec, the owner: cracked plates); ridged stays the far mountains' own"""
        fn = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D', noise_type='FBM')
        g.links.new(Q, fn.inputs['Vector']); g.links.new(scale, fn.inputs['Scale'])
        fn.inputs['Detail'].default_value = 4.0; fn.inputs['Roughness'].default_value = 0.5
        return _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', fn.outputs['Factor'], 0.5), 2.0), amp)
    def macro(Q):
        """stages 2 and 3 at a warped world position Q: the stack in metres (the mountain x MaxHeight + the crags) and the mountain mask"""
        rn = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D', noise_type='RIDGED_MULTIFRACTAL', normalize=False)
        g.links.new(Q, rn.inputs['Vector']); g.links.new(o['MacroScale'], rn.inputs['Scale'])
        rn.inputs['Detail'].default_value = 6.0; rn.inputs['Roughness'].default_value = 0.52; rn.inputs['Lacunarity'].default_value = 2.1
        mountain = sm(rn.outputs['Factor'], 0.0, RIDGE_TOP)
        hn = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D', noise_type='HYBRID_MULTIFRACTAL')
        g.links.new(Q, hn.inputs['Vector']); g.links.new(_math(g, 'MULTIPLY', o['MacroScale'], 6.5), hn.inputs['Scale'])
        hn.inputs['Detail'].default_value = 8.0; hn.inputs['Roughness'].default_value = 0.6
        crag = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', hn.outputs['Factor'], o['DetailStrength']), mountain)
        return _math(g, 'ADD', _math(g, 'MULTIPLY', mountain, o['MaxHeight']), crag), mountain
    def field(P):
        """z, mask and growth of the WHOLE field at a LOCAL position P on the flat grid (z 0): the waves x mask + the gate x (the macro
        stack + NoiseAmp x the centred noise) - the centimetre under the floors"""
        spp, wx, wy = world(P)
        dx = _math(g, 'MAXIMUM', _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', smin.outputs['X'], wx), 0.0), _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', wx, smax.outputs['X']), 0.0))
        dy = _math(g, 'MAXIMUM', _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', smin.outputs['Y'], wy), 0.0), _math(g, 'MAXIMUM', _math(g, 'SUBTRACT', wy, smax.outputs['Y']), 0.0))
        d = _math(g, 'SQRT', _math(g, 'ADD', _math(g, 'MULTIPLY', dx, dx), _math(g, 'MULTIPLY', dy, dy)))                          # the xy distance to the box, 0 inside
        mask = _math(g, 'SUBTRACT', 1.0, sm(d, o['Margin'], _math(g, 'ADD', o['Margin'], o['Blend'])))
        growth = sm(d, o['Margin'], grow_far)
        waves = _math(g, 'MULTIPLY', o['WaveAmp'], _math(g, 'DIVIDE', _math(g, 'ADD', _math(g, 'MULTIPLY', _math(g, 'SINE', _math(g, 'ADD', _math(g, 'MULTIPLY', wx, 2.1), 0.3)), _math(g, 'COSINE', _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', wy, 1.7), 0.2))),
                                                              _math(g, 'MULTIPLY', 0.5, _math(g, 'SINE', _math(g, 'MULTIPLY', _math(g, 'ADD', wx, wy), 3.3)))), 1.5))
        stack, _ = macro(warp(wx, wy))                                                                                            # stages 1 to 3 at the warped position
        nz = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='4D', noise_type='FBM')
        g.links.new(_xyz(g, wx, wy, 0.0), nz.inputs['Vector']); g.links.new(w_seed.outputs[0], nz.inputs['W']); g.links.new(n_scale, nz.inputs['Scale'])
        nz.inputs['Detail'].default_value = 4.0; nz.inputs['Roughness'].default_value = 0.5
        noise = _math(g, 'SUBTRACT', nz.outputs['Factor'], 0.5)                                                                   # centred
        gate = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask), growth)                                                     # 0 under the box, 1 far out
        far = _math(g, 'ADD', stack, _math(g, 'MULTIPLY', o['NoiseAmp'], noise))
        # the layers (room C3): a mid layer (26 m waves, 22 percent of MaxHeight) growing in by Margin + 1.6 Blend, a near layer (9 m waves,
        # 6 percent) by Margin + 0.6 Blend, so the ground moves from the margin outward instead of lying flat to 24 m (the owner, 28 Dec)
        Q = warp(wx, wy)
        mid = layer(Q, o['MidScale'], _math(g, 'MULTIPLY', o['MidAmp'], o['MaxHeight'])); near = layer(Q, o['NearScale'], _math(g, 'MULTIPLY', o['NearAmp'], o['MaxHeight']))
        gate_mid = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask), sm(d, o['Margin'], _math(g, 'ADD', o['Margin'], _math(g, 'MULTIPLY', o['Blend'], 1.6))))
        gate_near = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask), sm(d, o['Margin'], _math(g, 'ADD', o['Margin'], _math(g, 'MULTIPLY', o['Blend'], 0.6))))
        z = _math(g, 'SUBTRACT', _math(g, 'ADD', _math(g, 'ADD', _math(g, 'MULTIPLY', mask, waves), _math(g, 'MULTIPLY', gate, far)), _math(g, 'ADD', _math(g, 'MULTIPLY', gate_mid, mid), _math(g, 'MULTIPLY', gate_near, near))),
                  _math(g, 'MULTIPLY', 0.01, _math(g, 'SUBTRACT', 1.0, sm(d, 0.0, 0.5))))                                       # the centimetre under the floors
        # the landform controls (room C5): a plane tilt across the site and a radial ramp, both by the gate (the house's ground stays)
        dir_ = _math(g, 'MULTIPLY', o['TiltDir'], math.pi / 180.0)
        tilt = _math(g, 'MULTIPLY', o['Tilt'], _math(g, 'ADD', _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', wx, sc.outputs['X']), _math(g, 'COSINE', dir_)), _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', wy, sc.outputs['Y']), _math(g, 'SINE', dir_))))
        ramp = _math(g, 'MULTIPLY', o['Rise'], sm(d, o['Margin'], _math(g, 'ADD', o['Margin'], _math(g, 'MULTIPLY', 0.45, o['Extent']))))
        z = _math(g, 'ADD', z, _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask), _math(g, 'ADD', tilt, ramp)))
        return z, mask, growth
    grid = _mk(g, 'GeometryNodeMeshGrid')
    g.links.new(o['Extent'], grid.inputs['Size X']); g.links.new(o['Extent'], grid.inputs['Size Y'])
    g.links.new(o['Resolution'], grid.inputs['Vertices X']); g.links.new(o['Resolution'], grid.inputs['Vertices Y'])
    # room C4b: the group CONSUMES a mesh when one comes in (the adaptive all-quad grid of terrain_grid.py on the object's base mesh);
    # an empty base mesh falls back to the uniform grid (the criterion's own sampling pass and the tests)
    dsize = _mk(g, 'GeometryNodeAttributeDomainSize', component='MESH'); g.links.new(gi.outputs['Geometry'], dsize.inputs['Geometry'])
    has = _mk(g, 'FunctionNodeCompare', data_type='FLOAT', operation='GREATER_THAN'); g.links.new(dsize.outputs['Face Count'], has.inputs['A']); has.inputs['B'].default_value = 0.0   # a boolean, not a float into a bool socket
    sw = _mk(g, 'GeometryNodeSwitch', input_type='GEOMETRY'); g.links.new(has.outputs['Result'], sw.inputs['Switch']); g.links.new(grid.outputs['Mesh'], sw.inputs['False']); g.links.new(gi.outputs['Geometry'], sw.inputs['True'])
    pos = _mk(g, 'GeometryNodeInputPosition')
    z0, mask0, growth0 = field(pos.outputs['Position'])
    # THE EROSION LAYER (room C6; docs/research/TERRAIN_EROSION.md): the TerrainErosion group (its own simulation zone: the frame is the
    # stage, the bake the cache) runs on a lattice of ErosionRes vertices carrying this field's heights; the mesh reads the result
    # BILINEARLY (simulate at the lattice, apply smoothly: no jaggies), by the gate, capped at ErosionRange. The readings go onto the
    # mesh as named attributes, each separate and recombined for the material (the owner, 28 Dec): terrain_wear (the erosion so far),
    # terrain_deposit (the deposition), terrain_flow (the water's traffic), terrain_joint (the crack set), and the shader masks
    # terrain_bedrock, terrain_sediment, terrain_wetness, terrain_crack. The DEBRIS layer (a switch, Debris): rocks instanced where
    # material was deposited or broken off (Instance on Points, gravel to boulders by a random class, density by the deposit and
    # DebrisDensity) and the droplets themselves as specks; off by default so the viewport stays light.
    latt = _mk(g, 'GeometryNodeMeshGrid')                                                                                     # the erosion lattice at its own resolution
    g.links.new(o['Extent'], latt.inputs['Size X']); g.links.new(o['Extent'], latt.inputs['Size Y']); g.links.new(o['ErosionRes'], latt.inputs['Vertices X']); g.links.new(o['ErosionRes'], latt.inputs['Vertices Y'])
    lpos = _mk(g, 'GeometryNodeInputPosition'); zl, _, _ = field(lpos.outputs['Position'])
    lset = _mk(g, 'GeometryNodeSetPosition'); g.links.new(latt.outputs['Mesh'], lset.inputs['Geometry']); g.links.new(_xyz(g, 0.0, 0.0, zl), lset.inputs['Offset'])
    ero = _gn_sub(g, gn_terrain_erosion(), Geometry=lset.outputs['Geometry'], Particles=o['ErosionParticles'], Life=80, Resolution=o['ErosionRes'], Seed=o['Seed'], Extent=o['Extent'], Erosion=o['Erosion'],
                  Rate=o['ErosionRate'], Deposit=o['ErosionDeposit'], Capacity=o['ErosionCapacity'], Inertia=o['ErosionInertia'], Speed=o['ErosionSpeed'], Evaporation=0.02, Brush=1.5, Repose=o['ErosionRepose'], Weather=o['ErosionWeather'],
                  FeatureSize=o['ErosionFeature'], Wind=o['ErosionWind'], WindDir=o['ErosionWindDir'], WindRemoval=0.3, Joint=o['ErosionJoint'], JointScale=o['ErosionJointScale'], VegBind=o['VegBind'], Substeps=4.0)
    EL = ero.outputs['Geometry']; ED = ero.outputs['Droplets']
    inc_mesh = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', _bilinear(g, EL, 'er_inctot', pos.outputs['Position'], o['Extent'], o['ErosionRes']), 0.0), o['ErosionRange'])
    inc_mesh = _math(g, 'MULTIPLY', o['Erosion'], inc_mesh)
    wear_mesh = _math(g, 'MULTIPLY', o['Erosion'], _bilinear(g, EL, 'er_wear', pos.outputs['Position'], o['Extent'], o['ErosionRes']))
    dep_mesh = _math(g, 'MULTIPLY', o['Erosion'], _bilinear(g, EL, 'er_deposit', pos.outputs['Position'], o['Extent'], o['ErosionRes']))
    flow_mesh = _math(g, 'MULTIPLY', o['Erosion'], _bilinear(g, EL, 'er_flow', pos.outputs['Position'], o['Extent'], o['ErosionRes']))
    joint_mesh = _bilinear(g, EL, 'er_joint', pos.outputs['Position'], o['Extent'], o['ErosionRes'])
    veg_mesh = _bilinear(g, EL, 'er_veg', pos.outputs['Position'], o['Extent'], o['ErosionRes'])
    share_mesh = _math(g, 'DIVIDE', _bilinear(g, EL, 'er_therm', pos.outputs['Position'], o['Extent'], o['ErosionRes']), _math(g, 'MAXIMUM', _bilinear(g, EL, 'er_wear', pos.outputs['Position'], o['Extent'], o['ErosionRes']), 1e-6))   # the thermal share of the wear
    wdirT2 = _math(g, 'MULTIPLY', o['ErosionWindDir'], math.pi / 180.0)
    windex_mesh = _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', -1.0, _math(g, 'ADD', _math(g, 'MULTIPLY', _bilinear(g, EL, 'er_gx', pos.outputs['Position'], o['Extent'], o['ErosionRes']), _math(g, 'COSINE', wdirT2)), _math(g, 'MULTIPLY', _bilinear(g, EL, 'er_gy', pos.outputs['Position'], o['Extent'], o['ErosionRes']), _math(g, 'SINE', wdirT2)))), 0.0)   # the slope descending along the wind: the windward face
    gate0 = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask0), growth0)
    z0 = _math(g, 'SUBTRACT', z0, _math(g, 'MULTIPLY', inc_mesh, gate0))                                                      # the cut off the far field; the house's ground untouched
    h = 0.1; acc = None                                                                                                           # the Laplacian: the SAME field at the four offsets
    for ax, sign in (('X', 1.0), ('X', -1.0), ('Y', 1.0), ('Y', -1.0)):
        off = _mk(g, 'ShaderNodeVectorMath', operation='ADD'); g.links.new(pos.outputs['Position'], off.inputs[0])
        off.inputs[1].default_value = (sign * h if ax == 'X' else 0.0, sign * h if ax == 'Y' else 0.0, 0.0)
        zi = field(off.outputs['Vector'])[0]; acc = zi if acc is None else _math(g, 'ADD', acc, zi)
    curv = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', z0, 4.0), acc), h * h)
    geo = sw.outputs['Output']                                                                                                # the incoming mesh, or the uniform grid when there is none
    for name, value in (('terrain_mask', mask0), ('terrain_curv', curv), ('terrain_wild', growth0), ('terrain_incision', _math(g, 'MULTIPLY', inc_mesh, gate0))):   # the field's own readings, stored on the flat grid (the incision for the audit)
        geo = _store(g, geo, name, value)
    setp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(geo, setp.inputs['Geometry']); g.links.new(_xyz(g, 0.0, 0.0, z0), setp.inputs['Offset'])
    geo = setp.outputs['Geometry']                                                                                                # the FIRST Set Position: the surface now has the real slopes
    # stage 4: the gullies, cut where the displaced surface is steep, along the Voronoi cell edges of the warped position that RUN DOWN
    # the slope (the edge's direction is perpendicular to the gradient of its distance, taken at two offsets of 0.3 m; the downslope
    # direction is the normal's xy), by the gate
    nrm = _mk(g, 'GeometryNodeInputNormal'); sepN = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(nrm.outputs['Normal'], sepN.inputs[0])
    steep = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', 1.0, _vmath(g, 'DOT_PRODUCT', nrm.outputs['Normal'], (0.0, 0.0, 1.0)).outputs['Value']), 1.0 - math.cos(math.radians(30.0)))
    steep = _math(g, 'MINIMUM', _math(g, 'MAXIMUM', steep, 0.0), 1.0)                                                            # clamped: full depth from a 30 degree slope
    steep = _math(g, 'POWER', steep, 1.5)                                                                                        # gentle flanks hardly cut (a 10 degree slope a twenty fifth, a 20 degree one a third): the grooves sit on the steep ground
    spp_, wx_, wy_ = world(pos.outputs['Position'])
    Q = warp(wx_, wy_, 3.0); qs = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(Q, qs.inputs[0])                                # the lattice at three times the warp
    GULLY_SCALE = 10.0; EDGE_W = 0.04; hg = 0.3                                                                                 # the gully lattice at 10 x the macro scale; the groove's half width in the edge distance (about 1 m each side)
    def edge_distance(qx, qy):
        vor = _mk(g, 'ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE')
        g.links.new(_xyz(g, qx, qy, 0.0), vor.inputs['Vector']); g.links.new(_math(g, 'MULTIPLY', o['MacroScale'], GULLY_SCALE), vor.inputs['Scale']); return vor.outputs['Distance']
    e0 = edge_distance(qs.outputs['X'], qs.outputs['Y'])
    gx = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', edge_distance(_math(g, 'ADD', qs.outputs['X'], hg), qs.outputs['Y']), e0), hg)       # the gradient of the edge distance
    gy = _math(g, 'DIVIDE', _math(g, 'SUBTRACT', edge_distance(qs.outputs['X'], _math(g, 'ADD', qs.outputs['Y'], hg)), e0), hg)
    along = _math(g, 'DIVIDE', _math(g, 'ABSOLUTE', _math(g, 'SUBTRACT', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', gy, -1.0), sepN.outputs['X']), _math(g, 'MULTIPLY', gx, sepN.outputs['Y']))),
                  _math(g, 'ADD', _math(g, 'MULTIPLY', _vmath(g, 'LENGTH', _xyz(g, gx, gy, 0.0)).outputs['Value'], _vmath(g, 'LENGTH', _xyz(g, sepN.outputs['X'], sepN.outputs['Y'], 0.0)).outputs['Value']), 1e-6))
    along = _math(g, 'MULTIPLY', along, along)                                                                                  # an edge across the slope (a contour) cuts nothing; one down the slope cuts fully; a diagonal a quarter
    edge = _math(g, 'MULTIPLY', sm(e0, 0.0, EDGE_W, flip=True), along)                                                           # 1 on the cell edge, 0 at EDGE_W of its distance unit
    gate = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, mask0), growth0)
    gully = _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', steep, edge), _math(g, 'MULTIPLY', o['GullyErosion'], gate))
    setp2 = _mk(g, 'GeometryNodeSetPosition'); g.links.new(geo, setp2.inputs['Geometry']); g.links.new(_xyz(g, 0.0, 0.0, _math(g, 'MULTIPLY', gully, -1.0)), setp2.inputs['Offset'])
    geo = setp2.outputs['Geometry']                                                                                               # the SECOND Set Position: the carve
    # stage 5: the readings of the FINAL surface
    posF = _mk(g, 'GeometryNodeInputPosition'); sepF = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(posF.outputs['Position'], sepF.inputs[0])
    geo = _store(g, geo, 'terrain_height', sepF.outputs['Z'])
    nrmF = _mk(g, 'GeometryNodeInputNormal')
    geo = _store(g, geo, 'terrain_slope', _math(g, 'SUBTRACT', 1.0, _vmath(g, 'DOT_PRODUCT', nrmF.outputs['Normal'], (0.0, 0.0, 1.0)).outputs['Value']))
    for name, value in (('terrain_incision', _math(g, 'MULTIPLY', inc_mesh, gate0)), ('terrain_wear', _math(g, 'MULTIPLY', wear_mesh, gate0)), ('terrain_deposit', _math(g, 'MULTIPLY', dep_mesh, gate0)),
                        ('terrain_flow', _math(g, 'MULTIPLY', flow_mesh, gate0)), ('terrain_joint', joint_mesh), ('terrain_thermal', share_mesh), ('terrain_windex', windex_mesh), ('terrain_veg', _math(g, 'MULTIPLY', veg_mesh, gate0))):   # the erosion's readings, separated (metres; the joint, the thermal share, the windward exposure and the vegetation suitability 0 to 1)
        geo = _store(g, geo, name, value)
    for name, value in (('terrain_bedrock', _smooth(g, _math(g, 'SUBTRACT', wear_mesh, dep_mesh), 0.0, 0.5)), ('terrain_sediment', _smooth(g, dep_mesh, 0.0, 0.5)),
                        ('terrain_wetness', _smooth(g, flow_mesh, 0.0, 20.0)), ('terrain_crack', joint_mesh)):          # recombined for the material: 0 to 1 masks (roughness, occlusion, edge masks)
        geo = _store(g, geo, name, value)
    smooth = _mk(g, 'GeometryNodeSetShadeSmooth'); smooth.inputs['Shade Smooth'].default_value = True; g.links.new(geo, smooth.inputs['Geometry']); geo = smooth.outputs['Geometry']   # the ground shades smooth: flat 0.5 m cells read as a faint square grid at eye level (28 Dec)
    # the debris layer (the owner, 28 Dec: switchable): rocks where material was deposited, the droplets as specks
    def _rock(subdiv, amp, zscale, smooth_shade):
        """a rock prototype: an icosphere with noise displacement (the secondary erosion FAKED by class, never simulated per stone)"""
        ico = _mk(g, 'GeometryNodeMeshIcoSphere'); ico.inputs['Radius'].default_value = 1.0; ico.inputs['Subdivisions'].default_value = subdiv
        ip = _mk(g, 'GeometryNodeInputPosition'); nz = _mk(g, 'ShaderNodeTexNoise', noise_dimensions='3D', noise_type='FBM'); g.links.new(ip.outputs['Position'], nz.inputs['Vector']); nz.inputs['Scale'].default_value = 1.3; nz.inputs['Detail'].default_value = 3.0
        dsz = _mk(g, 'GeometryNodeSetPosition'); g.links.new(ico.outputs['Mesh'], dsz.inputs['Geometry'])
        g.links.new(_vmath(g, 'SCALE', _vmath(g, 'NORMALIZE', ip.outputs['Position']).outputs['Vector'], scale=_math(g, 'MULTIPLY', _math(g, 'SUBTRACT', nz.outputs['Factor'], 0.5), amp)).outputs['Vector'], dsz.inputs['Offset'])
        sq = _mk(g, 'GeometryNodeTransform'); g.links.new(dsz.outputs['Geometry'], sq.inputs['Geometry']); sq.inputs['Scale'].default_value = (1.0, 1.0, zscale)
        sh = _mk(g, 'GeometryNodeSetShadeSmooth'); sh.inputs['Shade Smooth'].default_value = smooth_shade; g.links.new(sq.outputs['Geometry'], sh.inputs['Geometry']); return sh.outputs['Geometry']
    scree, worn, ventifact, boulder = _rock(1, 0.9, 0.7, False), _rock(2, 0.25, 0.75, True), _rock(1, 0.5, 0.45, False), _rock(2, 0.35, 0.7, True)
    g2i = _mk(g, 'GeometryNodeGeometryToInstance'); [g.links.new(r, g2i.inputs[0]) for r in (scree, worn, ventifact, boulder)]; protos = g2i.outputs['Instances']   # the classes by index: 0 scree, 1 worn, 2 ventifact, 3 boulder (Pick Instance wants instances, measured 28 Dec: a plain join gives none)
    # THE SCATTER (the owner, 28 Dec: the mask says approximately which pebbles go where, the scattering system says how to apply
    # them; colliding things scatter OUTWARD; and the PHYSICS of a stone on a slope: static friction holds it below its class's
    # ANGLE OF REPOSE, above it the stone rolls or slides until the slope falls under the dynamic angle (a few degrees less) and
    # settles there as talus at the foot). Repose by class (dry): scree 38, boulder 34, ventifact 36, water-worn 32 degrees; wet
    # ground lowers them by up to a sixth. So: the BIG stones (scree, boulders) and the SMALL ones (worn, ventifacts) each get a
    # density on the lattice: where the mask calls for them AND the slope is under the repose they STAY; where it is steeper they
    # ROLL, and their density is handed one cell downhill until it lands on ground under the dynamic angle (a 3 x 3 downhill pass).
    # Then two Poisson packings on the real terrain mesh: big stones first, spaced by their diameter; small stones everywhere
    # sediment lies outside the big stones' radius, spaced by theirs. Every stone sits on the surface, sunk a quarter of its size.
    def _le(a, b): return _math(g, 'LESS_THAN', a, b)
    def _gt(a, b): return _math(g, 'GREATER_THAN', a, b)
    gxL = _attr(g, 'er_gx', 'FLOAT'); gyL = _attr(g, 'er_gy', 'FLOAT'); gmagL = _vmath(g, 'LENGTH', _xyz(g, gxL, gyL, 0.0)).outputs['Value']
    depL = _attr(g, 'er_deposit', 'FLOAT'); flowL = _attr(g, 'er_flow', 'FLOAT'); shareL = _attr(g, 'er_therm', 'FLOAT') and _math(g, 'DIVIDE', _attr(g, 'er_therm', 'FLOAT'), _math(g, 'MAXIMUM', _attr(g, 'er_wear', 'FLOAT'), 1e-6)); jointL = _attr(g, 'er_joint', 'FLOAT')
    energy = _smooth(g, flowL, 1.5, 8.0); settled = _smooth(g, depL, 0.02, 0.3); wetf = _math(g, 'SUBTRACT', 1.0, _math(g, 'MULTIPLY', 0.17, _smooth(g, flowL, 1.0, 10.0)))   # the water's energy; where material lies; the wet ground's lowering of the repose
    bigmask = _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', _gt(energy, 0.45), _smooth(g, depL, 0.05, 0.2)), _math(g, 'MULTIPLY', _gt(shareL, 0.5), settled))   # boulders and scree
    def _downhill_pass(value, name):
        """a 3 x 3 pass one cell downhill (along the gradient) on the lattice: where a rolling stone's density lands"""
        ELs = _store(g, EL, name, value); idxL = _mk(g, 'GeometryNodeInputIndex').outputs['Index']; RfL = o['ErosionRes']
        dn = _vmath(g, 'NORMALIZE', _xyz(g, gxL, gyL, 0.0)).outputs['Vector']; dns = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(dn, dns.inputs[0])
        dx = _math(g, 'ROUND', _math(g, 'MULTIPLY', dns.outputs['X'], -1.0)); dy = _math(g, 'ROUND', _math(g, 'MULTIPLY', dns.outputs['Y'], -1.0))
        base = _math(g, 'ADD', idxL, _math(g, 'ADD', _math(g, 'MULTIPLY', RfL, dx), dy)); tot = None
        for ax, ay in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            v = _samplef(g, ELs, name, _math(g, 'ADD', base, _math(g, 'ADD', _math(g, 'MULTIPLY', RfL, float(ax)), float(ay)))); tot = v if tot is None else _math(g, 'ADD', tot, v)
        return _math(g, 'DIVIDE', tot, 9.0)
    PHI = dict(big=(0.78, 0.70), small=(0.62, 0.55))                                                                                 # tan of the static and dynamic angles
    stay_big = _math(g, 'MULTIPLY', bigmask, _le(gmagL, _math(g, 'MULTIPLY', PHI['big'][0], wetf))); rolls_big = _math(g, 'MULTIPLY', bigmask, _gt(gmagL, _math(g, 'MULTIPLY', PHI['big'][0], wetf)))
    acc_big = _math(g, 'MULTIPLY', _downhill_pass(rolls_big, 'er_rb'), _le(gmagL, _math(g, 'MULTIPLY', PHI['big'][1], wetf)))
    stay_small = _math(g, 'MULTIPLY', settled, _le(gmagL, _math(g, 'MULTIPLY', PHI['small'][0], wetf))); rolls_small = _math(g, 'MULTIPLY', settled, _gt(gmagL, _math(g, 'MULTIPLY', PHI['small'][0], wetf)))
    acc_small = _math(g, 'MULTIPLY', _downhill_pass(rolls_small, 'er_rs'), _le(gmagL, _math(g, 'MULTIPLY', PHI['small'][1], wetf)))
    ELd = _store(g, EL, 'er_dbig', _math(g, 'ADD', stay_big, _math(g, 'MULTIPLY', 0.9, acc_big))); ELd = _store(g, ELd, 'er_dsmall', _math(g, 'ADD', stay_small, _math(g, 'MULTIPLY', 0.9, acc_small)))
    dbig = _bilinear(g, ELd, 'er_dbig', pos.outputs['Position'], o['Extent'], o['ErosionRes']); dsmall = _bilinear(g, ELd, 'er_dsmall', pos.outputs['Position'], o['Extent'], o['ErosionRes'])
    def _poisson(density, dmin, seed):
        d = _mk(g, 'GeometryNodeDistributePointsOnFaces'); d.distribute_method = 'POISSON'; g.links.new(geo, d.inputs['Mesh'])
        g.links.new(_math(g, 'MINIMUM', _math(g, 'MULTIPLY', density, 0.6), 1.0), d.inputs['Density Factor']); _feed(g, d.inputs['Distance Min'], dmin); d.inputs['Seed'].default_value = seed   # Poisson packs by Distance Min; the factor (0 to 1 of the packing) is the density's share
        return d.outputs['Points']
    bigs = _poisson(_math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['DebrisDensity'], 0.35), dbig), 1.8, 11)              # spaced by the biggest stone's diameter (a boulder's radius is 0.9): no two stones meet
    prox = _mk(g, 'GeometryNodeProximity', target_element='POINTS'); g.links.new(bigs, prox.inputs['Target']); g.links.new(_mk(g, 'GeometryNodeInputPosition').outputs['Position'], prox.inputs['Sample Position'])
    nb = _mk(g, 'GeometryNodeAttributeDomainSize', component='POINTCLOUD'); g.links.new(bigs, nb.inputs['Geometry'])
    outside = _math(g, 'MAXIMUM', _gt(prox.outputs['Distance'], 1.15), _le(nb.outputs['Point Count'], 0.5))                      # outside every big stone's radius plus the small stone's own (all of it when there are no big stones)
    smalls = _poisson(_math(g, 'MULTIPLY', _math(g, 'MULTIPLY', o['DebrisDensity'], dsmall), outside), 0.46, 12)        # spaced by the biggest small stone's diameter (its radius 0.22)
    # the class: 0 scree (frost), 1 worn, 2 ventifact (exposed windward face, little joint cover), 3 boulder (the flow ran hard)
    wdirT3 = _math(g, 'MULTIPLY', o['ErosionWindDir'], math.pi / 180.0); wexpL = _math(g, 'MAXIMUM', _math(g, 'MULTIPLY', -1.0, _math(g, 'ADD', _math(g, 'MULTIPLY', gxL, _math(g, 'COSINE', wdirT3)), _math(g, 'MULTIPLY', gyL, _math(g, 'SINE', wdirT3)))), 0.0)
    windy = _math(g, 'MULTIPLY', _gt(wexpL, 0.15), _le(jointL, 0.15))
    def _cls():
        c = _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', 2.0, _gt(energy, 0.45)))
        sw2 = _mk(g, 'GeometryNodeSwitch', input_type='FLOAT'); g.links.new(windy, sw2.inputs['Switch']); g.links.new(c, sw2.inputs['False']); sw2.inputs['True'].default_value = 2.0; c = sw2.outputs['Output']
        sw0 = _mk(g, 'GeometryNodeSwitch', input_type='FLOAT'); g.links.new(_gt(shareL, 0.5), sw0.inputs['Switch']); g.links.new(c, sw0.inputs['False']); sw0.inputs['True'].default_value = 0.0; return sw0.outputs['Output']
    clsL = _store(g, ELd, 'er_class', _cls())
    def _rand(lo, hi, seed, kind='FLOAT', vec=None):
        r = _mk(g, 'FunctionNodeRandomValue', data_type=kind)
        if kind == 'FLOAT': r.inputs['Min'].default_value = lo; r.inputs['Max'].default_value = hi
        else: r.inputs['Min'].default_value = vec[0]; r.inputs['Max'].default_value = vec[1]
        g.links.new(_mk(g, 'GeometryNodeInputIndex').outputs['Index'], r.inputs['ID']); g.links.new(o['Seed'], r.inputs['Seed']); return r.outputs['Value']
    def _inst(pts, lo, hi, seed):
        sc_ = _rand(lo, hi, seed); rt = _rand(0.0, 0.0, seed, 'FLOAT_VECTOR', ((0.0, 0.0, 0.0), (0.5, 0.5, 6.283)))
        sink = _mk(g, 'GeometryNodeSetPosition'); g.links.new(pts, sink.inputs['Geometry']); g.links.new(_xyz(g, 0.0, 0.0, _math(g, 'MULTIPLY', sc_, -0.25)), sink.inputs['Offset']); sunk = sink.outputs['Geometry']   # a quarter of its size into the ground
        nearc = _mk(g, 'GeometryNodeSampleNearest', domain='POINT'); g.links.new(ELd, nearc.inputs['Geometry']); g.links.new(_mk(g, 'GeometryNodeInputPosition').outputs['Position'], nearc.inputs['Sample Position'])
        i = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(sunk, i.inputs['Points']); g.links.new(protos, i.inputs['Instance']); i.inputs['Pick Instance'].default_value = True
        g.links.new(_toint(g, _samplef(g, ELd, 'er_class', nearc.outputs['Index'])), i.inputs['Instance Index']); g.links.new(rt, i.inputs['Rotation']); g.links.new(sc_, i.inputs['Scale']); return i.outputs['Instances']
    rocks = _join(g, [_inst(smalls, 0.05, 0.22, 13), _inst(bigs, 0.35, 0.9, 14)])
    speck = _mk(g, 'GeometryNodeMeshIcoSphere'); speck.inputs['Radius'].default_value = 0.12; speck.inputs['Subdivisions'].default_value = 1
    dpos = _mk(g, 'GeometryNodeInputPosition'); dsep = _mk(g, 'ShaderNodeSeparateXYZ'); g.links.new(dpos.outputs['Position'], dsep.inputs[0])
    dz = _bilinear(g, EL, 'er_z', dpos.outputs['Position'], o['Extent'], o['ErosionRes'])                                                              # a droplet sits on the ground it is over, not on the lattice's plane
    dsp = _mk(g, 'GeometryNodeSetPosition'); g.links.new(ED, dsp.inputs['Geometry']); g.links.new(_xyz(g, dsep.outputs['X'], dsep.outputs['Y'], _math(g, 'ADD', dz, 0.08)), dsp.inputs['Position'])
    specks = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(dsp.outputs['Geometry'], specks.inputs['Points']); g.links.new(speck.outputs['Mesh'], specks.inputs['Instance'])
    sel = _math(g, 'GREATER_THAN', _attr(g, 'er_sed', 'FLOAT'), 0.002); g.links.new(sel, specks.inputs['Selection'])            # only the droplets that carry sediment show
    deb = _join(g, [rocks, specks.outputs['Instances']])
    swd = _mk(g, 'GeometryNodeSwitch', input_type='GEOMETRY'); g.links.new(o['Debris'], swd.inputs['Switch']); g.links.new(deb, swd.inputs['True'])
    # the vegetation proxies (the owner, 28 Dec: standing trees and grass, their roots feeding the erosion): grass where sediment lies on
    # gentle ground, trees where it is thicker with water passing and not too steep, a bonus along the joints; instanced on the final
    # terrain mesh from its own attributes; the feedback is VegBind inside the erosion group
    sedm = _attr(g, 'terrain_sediment', 'FLOAT'); slopem = _attr(g, 'terrain_slope', 'FLOAT'); wetm = _attr(g, 'terrain_wetness', 'FLOAT'); bedm = _attr(g, 'terrain_bedrock', 'FLOAT'); jointm = _attr(g, 'terrain_joint', 'FLOAT'); gatem = _attr(g, 'terrain_wild', 'FLOAT')
    soil = _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, bedm), gatem)                                                        # not bare rock, not under the house
    gdens = _math(g, 'MULTIPLY', o['VegGrass'], _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', sedm, _math(g, 'SUBTRACT', 1.0, _smooth(g, slopem, 0.08, 0.16))), soil))
    tdens = _math(g, 'MULTIPLY', o['VegTrees'], _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _math(g, 'MULTIPLY', _smooth(g, sedm, 0.1, 0.5), _math(g, 'MULTIPLY', _smooth(g, wetm, 0.02, 0.1), _math(g, 'SUBTRACT', 1.0, _smooth(g, wetm, 0.4, 0.8)))), _math(g, 'MULTIPLY', _math(g, 'SUBTRACT', 1.0, _smooth(g, slopem, 0.1, 0.2)), soil)), _math(g, 'ADD', 1.0, _math(g, 'MULTIPLY', 0.5, jointm))))
    def _proto(density_field, seed, proto, smin, smax):
        d = _mk(g, 'GeometryNodeDistributePointsOnFaces'); d.distribute_method = 'RANDOM'; g.links.new(geo, d.inputs['Mesh']); g.links.new(density_field, d.inputs['Density']); d.inputs['Seed'].default_value = seed
        sc_ = _mk(g, 'FunctionNodeRandomValue', data_type='FLOAT'); sc_.inputs['Min'].default_value = smin; sc_.inputs['Max'].default_value = smax; g.links.new(_mk(g, 'GeometryNodeInputIndex').outputs['Index'], sc_.inputs['ID']); g.links.new(o['Seed'], sc_.inputs['Seed'])
        rt = _mk(g, 'FunctionNodeRandomValue', data_type='FLOAT_VECTOR'); rt.inputs['Min'].default_value = (0.0, 0.0, 0.0); rt.inputs['Max'].default_value = (0.0, 0.0, 6.283); g.links.new(_mk(g, 'GeometryNodeInputIndex').outputs['Index'], rt.inputs['ID']); g.links.new(o['Seed'], rt.inputs['Seed'])
        i = _mk(g, 'GeometryNodeInstanceOnPoints'); g.links.new(d.outputs['Points'], i.inputs['Points']); g.links.new(proto, i.inputs['Instance']); g.links.new(rt.outputs['Value'], i.inputs['Rotation']); g.links.new(sc_.outputs['Value'], i.inputs['Scale']); return i.outputs['Instances']
    trunk = _mk(g, 'GeometryNodeMeshCylinder'); trunk.inputs['Vertices'].default_value = 6; trunk.inputs['Radius'].default_value = 0.12; trunk.inputs['Depth'].default_value = 3.0
    trs = _mk(g, 'GeometryNodeTransform'); g.links.new(trunk.outputs['Mesh'], trs.inputs['Geometry']); trs.inputs['Translation'].default_value = (0.0, 0.0, 1.5)
    canopy = _mk(g, 'GeometryNodeMeshIcoSphere'); canopy.inputs['Radius'].default_value = 1.6; canopy.inputs['Subdivisions'].default_value = 1
    cns = _mk(g, 'GeometryNodeTransform'); g.links.new(canopy.outputs['Mesh'], cns.inputs['Geometry']); cns.inputs['Translation'].default_value = (0.0, 0.0, 4.0); cns.inputs['Scale'].default_value = (1.0, 1.0, 1.3)
    tree = _join(g, [trs.outputs['Geometry'], cns.outputs['Geometry']])
    tuft = _mk(g, 'GeometryNodeMeshCone'); tuft.inputs['Vertices'].default_value = 4; tuft.inputs['Radius Top'].default_value = 0.0; tuft.inputs['Radius Bottom'].default_value = 0.14; tuft.inputs['Depth'].default_value = 0.55
    tfs = _mk(g, 'GeometryNodeTransform'); g.links.new(tuft.outputs['Mesh'], tfs.inputs['Geometry']); tfs.inputs['Translation'].default_value = (0.0, 0.0, 0.27); tuftm = tfs.outputs['Geometry']
    vegi = _join(g, [_proto(gdens, 3, tuftm, 0.5, 1.2), _proto(tdens, 5, tree, 0.7, 1.5)])
    swv = _mk(g, 'GeometryNodeSwitch', input_type='GEOMETRY'); g.links.new(o['Vegetation'], swv.inputs['Switch']); g.links.new(vegi, swv.inputs['True'])
    g.links.new(_join(g, [geo, swd.outputs['Output'], swv.outputs['Output']]), go.inputs[0])
    return g

GROUPS = dict(shingle=gn_tile_slope, plank=gn_planks, frame=gn_framed_wall, rail=gn_railing, window=gn_window, door=gn_door, strip=gn_strip, wood=gn_wood, terrain=gn_terrain)
RELATIONS = dict(shingle='faces', tile='faces', plank='detail', frame='detail', rail='detail', walls='shell', stair='shell', block='exact', gable='exact', carve='cut', strip='detail', wood='detail', terrain='detail')

WOOD_INPUTS = dict(plank=dict(LogPith=(0.0, 0.45, -0.02), LogAxis=(1.0, 0.0, 0.0), RingW=0.004, RingPhase0=0.0, SawAngle=0.0, GrainTilt=0.02, A_Ring=0.0012, A_Fibre=0.0006),
                   frame=dict(LogPith=(0.0, 0.6, 0.0), LogAxis=(1.0, 0.0, 0.0), RingW=0.004, RingPhase0=0.0, SawAngle=0.0, GrainTilt=0.02, A_Ring=0.0012, A_Fibre=0.0006))

def attach_wood(name, asset, claim):
    """the Wood stage as a SECOND modifier after Planks or FramedWall on the object (the geometry passes through it): the pith below the
    boards' plane for a deck (plain sawn for the floor boards, every fourth board quarter sawn), the pith at (0, 0.6, 0) and the axis along
    the member's length for a beam; the seed from the claim's id (a stable crc32); sizes from the claim's own inputs"""
    import zlib
    ob = bpy.data.objects[name]; g = gn_wood()
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    kinds = {it.name: it.socket_type for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for m in [m for m in ob.modifiers if m.name == 'Wood']: ob.modifiers.remove(m)
    mod = ob.modifiers.new('Wood', 'NODES'); mod.node_group = g            # appended: after the construction in the stack
    vals = dict(WOOD_INPUTS['plank' if asset == 'plank' else 'frame'])
    vals.update({k: (tuple(v) if isinstance(v, list) else v) for k, v in (claim.get('wood') or {}).items()})      # the claim's wood wins
    inp = claim.get('inputs') or {}
    seed = zlib.crc32(claim['id'].encode()) % 100000
    if asset == 'plank':
        vals.update(QuarterEvery=4, BoardPitch=round(float(inp.get('PlankW', 0.16)) + float(inp.get('Gap', 0.012)), 4), Length=float(inp.get('L', 2.0)), Thick=float(inp.get('Thick', 0.04)), Seed=seed)
    else:
        vals.update(QuarterEvery=0, Length=float(inp.get('L', 2.0)), Thick=float(inp.get('Post', 0.2)), Seed=seed)
    for k, v in vals.items():
        if k not in ids: continue
        sock = next(it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.identifier == ids[k])
        getattr(mod.properties.inputs, ids[k]).value = tuple(float(x) for x in v) if kinds.get(k) == 'NodeSocketVector' else (int(v) if kinds.get(k) == 'NodeSocketInt' else float(v))
    return mod.name

def gn_walls():
    """Walls (a shell ON the block object): the block's box (centre, L, D, H) gives four face panels cut inward by t, with the
    openings of each face cut out, each framed; the block's own geometry is not passed, so the block IS replaced by its asset."""
    g = bpy.data.node_groups.get('Walls'); sha = globals().get('TEMPLATES_SHA')
    if g is not None:
        if sha and g.get('sha') != sha: bpy.data.node_groups.remove(g); g = None          # rebuilt when its builder's text changed
        else:
            go = [n for n in g.nodes if n.bl_idname == 'NodeGroupOutput']
            if go and go[0].inputs[0].is_linked: return g
            bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('Walls', 'GeometryNodeTree')
    if sha: g['sha'] = sha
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
    clear = TOL['cut']                                                 # the cut is the asset's box plus the installation clearance (TOL)
    # the cutters come from the assets' OWN built boxes (local x across, z up/down), the asset's blockout box as its Boolean stand-in (the owner);
    # a claim whose asset is not built yet falls back to its stated size
    sizes = []
    for c in rows:
        ob = bpy.data.objects.get('P_' + c['id'])
        if ob is not None and ob.type == 'MESH':
            bb = [Vector(v) for v in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]; # an asset Blender has not evaluated (another scene active, a hidden collection) reports an empty box and cut a 6 mm hole: never cut less than claimed
            sizes.append((max(max(v.x for v in bb) - min(v.x for v in bb), c['size']['w']), max(max(v.z for v in bb) - min(v.z for v in bb), c['size']['h'])))
        else: sizes.append((c['size']['w'], c['size']['h']))
    for name, dtype, vals in (('kind', 'FLOAT', [1.0 if c.get('asset') == 'window' else 0.0 for c in rows]), ('face', 'INT', [int(c['on'].split('/f')[1].split('/')[0]) for c in rows]), ('u', 'FLOAT', [c['at']['u'] for c in rows]), ('v', 'FLOAT', [c['at']['v'] for c in rows]),
                              ('w', 'FLOAT', [sz[0] + 2 * clear for sz in sizes]), ('h', 'FLOAT', [sz[1] + 2 * clear for sz in sizes])):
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

def _prism(lo, hi, yaw):
    """a triangular prism as 6 vertices and 5 faces in world coordinates: the triangle with its base corners at the box's bottom corners
    across the ridge and its apex at the top centre, extruded over the box along the ridge (yaw 0: the ridge along x, the triangle in the
    y-z plane; else the ridge along y, the triangle in the x-z plane). Faces: the two triangles, the base, the two slopes."""
    if yaw == 0:
        y0, y1, ym = lo[1], hi[1], (lo[1] + hi[1]) / 2; x0, x1 = lo[0], hi[0]
        tri = [(y0, lo[2]), (y1, lo[2]), (ym, hi[2])]; verts = [(x, y, z) for x in (x0, x1) for (y, z) in tri]
    else:
        x0, x1, xm = lo[0], hi[0], (lo[0] + hi[0]) / 2; y0, y1 = lo[1], hi[1]
        tri = [(x0, lo[2]), (x1, lo[2]), (xm, hi[2])]; verts = [(x, y, z) for y in (y0, y1) for (x, z) in tri]
    return verts, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]

def gable_box(part):
    """a part's box as the resolver derives it (ControlMesh.from_parts; pinned equal by test_gable_box_is_the_resolvers_own_box): a
    gable's or a roof's length along the ridge, span across, rise up, at the centre of its end plane on the eave. -> (lo, hi, yaw)"""
    a, q, yaw = part['at'], part['params'], part.get('yaw', 0)
    if part['asset'] in ('roof_slab', 'gable'):
        L, S = q['length'], q.get('span', 0.2); w, d = (L, S) if yaw == 0 else (S, L); h, z0 = q['rise'], a[2]
    elif part['asset'] == 'mass': w, d, h, z0 = q['w'], q['d'], q['h'], a[2]
    elif part['asset'] == 'stair':
        w, d = (q['run'], q['width']) if yaw in (0, 180) else (q['width'], q['run']); h, z0 = q['rise'], a[2]
    else: w, d, h, z0 = 1.0, 1.0, 1.0, a[2]
    return (a[0] - w / 2, a[1] - d / 2, z0), (a[0] + w / 2, a[1] + d / 2, z0 + h), yaw

def make_gable(mass, lo, hi, yaw):
    """the gable block IS the asset (relation exact): a TRIANGULAR PRISM closing its roof's end (the owner, 27 Dec: "a triangle proper",
    never a plank): the roof's cross-section triangle over the part's own box, the eave corners at the box's width on its bottom, the
    ridge at the top centre, extruded over the part's length along the ridge, centred on the part's position; 6 vertices, 5 faces.
    Its sloped edges lie in the roof's slopes, so no corner stands above them. The mesh is in world coordinates; the object keeps its
    name, material and lo/hi (the audit's envelope). A hand duplicate that shared another block's mesh gets its own (both showed the
    front gable's geometry)."""
    ob = bpy.data.objects[mass]
    if ob.data.users > 1: ob.data = ob.data.copy()
    me = ob.data; me.clear_geometry()
    verts, faces = _prism([float(v) for v in lo], [float(v) for v in hi], yaw)
    me.from_pydata(verts, [], faces); me.update()
    if not me.materials: me.materials.append(_material('#5e524a'))
    ob['asset'] = 'gable'; ob['kind'] = 'block'; ob.display_type = 'TEXTURED'
    # the gable is wood too (room W2b): the Wood stage as its modifier, the grain along the ridge, the pith 0.6 m beside its eave so the
    # rings show on its faces; the prism's own mesh is in world coordinates and the object's frame is the world's, so the inputs are world
    g = gn_wood(); ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for m in [m for m in ob.modifiers if m.name == 'Wood']: ob.modifiers.remove(m)
    mod = ob.modifiers.new('Wood', 'NODES'); mod.node_group = g
    getattr(mod.properties.inputs, ids['LogAxis']).value = (1.0, 0.0, 0.0) if yaw == 0 else (0.0, 1.0, 0.0)
    getattr(mod.properties.inputs, ids['LogPith']).value = (((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2 - 0.6, (lo[2] + hi[2]) / 2) if yaw == 0 else ((lo[0] + hi[0]) / 2 - 0.6, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))   # the pith beside the FACE'S CENTRE: a gable is 8 m wide, a pith at its eave corner put the far side 9 m from the axis and the ring width's trend left its domain (NaN, 28 Dec: the tall gables vanished)
    # the Wood stage measures a board's ends from the OBJECT'S ORIGIN (Length / 2 minus |x|): a gable's mesh is in world coordinates, so its
    # Length is its full extent from the origin (otherwise every point sits past the end, the check field opens to infinity and the mesh is NaN;
    # 28 Dec, the tall gables vanished); its faces read as boards 0.2 m wide, every fourth quarter sawn
    reach = max(abs(float(v)) for v in (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    for k, v in dict(QuarterEvery=4, Level=4, Length=round(2 * reach + 0.2, 3), BoardPitch=0.2).items(): getattr(mod.properties.inputs, ids[k]).value = v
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
    # a tread is a UNIT cube scaled per point to its own board (Blender 5.3 measured: a field into the Cube's Size is an invalid link, the
    # treads fell away on the first rebuild; 28 Dec), realized so the wood is cut on the real board, its grain along the stair's width
    unit = _cube(g, 1.0, 1.0, 1.0)
    st_i = _inst(g, sp.outputs['Geometry'], unit, scale=_xyz(g, length, step_w, height))
    st_r = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(st_i, st_r.inputs['Geometry'])
    st = _wood(g, st_r.outputs['Geometry'], axis=(0, 1, 0), level=3, length=step_w)
    # the stringers: a box a little shorter than the slant, tilted by the stair's angle, at each edge a millimetre outside the steps' width
    slant = _math(g, 'SQRT', _math(g, 'ADD', _math(g, 'MULTIPLY', o['Run'], o['Run']), _math(g, 'MULTIPLY', o['Rise'], o['Rise'])))
    ang = _math(g, 'ARCTAN2', o['Rise'], o['Run']); thick = o['Thick']
    tilt = _xyz(g, 0, _math(g, 'MULTIPLY', ang, -1.0), 0)
    geos = [st]
    for side in (0.0, 1.0):
        yy = _math(g, 'ADD', _math(g, 'MULTIPLY', side, _math(g, 'SUBTRACT', o['Width'], thick)), _half(g, thick))
        tr = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'SUBTRACT', slant, _math(g, 'MULTIPLY', riser, 2.0)), thick, riser), tr.inputs['Geometry'])
        g.links.new(tilt, tr.inputs['Rotation']); g.links.new(_xyz(g, _half(g, o['Run']), yy, _math(g, 'SUBTRACT', _half(g, o['Rise']), _math(g, 'MULTIPLY', riser, 0.6))), tr.inputs['Translation'])
        geos.append(_wood(g, tr.outputs['Geometry'], axis=(_math(g, 'COSINE', ang), 0, _math(g, 'SINE', ang)), level=4, length=slant))   # a stringer's wood AFTER its tilt: the grain along the slant, in the stair's own frame (a Transform never turns an attribute)
    # the railing on the open (-y) side, ON the treads inside the stringer: a baluster at every step's centre, its foot a millimetre above the
    # tread and its head a millimetre under the handrail's underside; the rail's centre line runs a Rail above the nosing line, so both are constant
    rail_y = _math(g, 'ADD', _math(g, 'MULTIPLY', o['Thick'], 2.0), 0.002)        # clear of the stringer (which ends at Thick) and on the tread (which begins at Thick + 1 mm)
    half_rail = _math(g, 'DIVIDE', _math(g, 'MULTIPLY', o['Thick'], 0.6), _math(g, 'COSINE', ang))   # the rail's half thickness, vertically
    bpos = _mk(g, 'GeometryNodeSetPosition'); g.links.new(line.outputs['Mesh'], bpos.inputs['Geometry'])
    g.links.new(_xyz(g, _math(g, 'ADD', x_front, _math(g, 'MULTIPLY', tread, 0.5)), rail_y, _math(g, 'ADD', height, 0.001)), bpos.inputs['Position'])
    bh = _math(g, 'SUBTRACT', _math(g, 'SUBTRACT', _math(g, 'ADD', o['Rail'], _math(g, 'MULTIPLY', riser, 0.5)), half_rail), 0.002)
    bh = _math(g, 'SUBTRACT', bh, _math(g, 'MULTIPLY', _half(g, o['Thick']), _math(g, 'DIVIDE', o['Rise'], o['Run'])))      # the top's downhill corner (at -x, where the rail's underside is lowest) clears it
    geos.append(_inst(g, bpos.outputs['Geometry'], _lift(g, _wood(g, _slope_top(g, _cube(g, o['Thick'], o['Thick'], bh), o['Thick'], _math(g, 'DIVIDE', o['Rise'], o['Run'])), axis=(0, 0, 1), level=4, length=bh), _half(g, bh))))   # the rest of the top rises with the slope: 2 mm under the handrail all along; a baluster stands: its grain along its height (the cube's z)
    hr = _mk(g, 'GeometryNodeTransform'); g.links.new(_cube(g, _math(g, 'SUBTRACT', slant, _math(g, 'MULTIPLY', riser, 2.0)), _math(g, 'MULTIPLY', thick, 1.2), _math(g, 'MULTIPLY', thick, 1.2)), hr.inputs['Geometry'])
    g.links.new(tilt, hr.inputs['Rotation']); g.links.new(_xyz(g, _half(g, o['Run']), rail_y, _math(g, 'ADD', _math(g, 'ADD', _half(g, o['Rise']), riser), o['Rail'])), hr.inputs['Translation'])   # the nosing line at mid-run is Rise/2 + riser (nosing i at x = i treads, z = (i + 1) risers)
    geos.append(_wood(g, hr.outputs['Geometry'], axis=(_math(g, 'COSINE', ang), 0, _math(g, 'SINE', ang)), level=4, length=slant))   # the handrail's wood after its tilt: the grain along the slant
    # the members are REALIZED here (room W2b): an object-level mesh conversion drops instances and with them every attribute the Wood
    # stage stored on the treads and the balusters; realized inside the group the grain travels with them (as FramedWall's frame does)
    real = _mk(g, 'GeometryNodeRealizeInstances'); g.links.new(_join(g, geos), real.inputs[0]); g.links.new(real.outputs[0], go.inputs[0])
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
    verts, faces = _prism([float(v) for v in lo], [float(v) for v in hi], yaw)
    me.from_pydata(verts, [], faces); me.update()
    ob.hide_set(True); ob.display_type = 'WIRE'                                        # the eye, never the monitor: hide_viewport drops it from evaluation and the carve reads an empty mesh
    return ob.name

def set_carve(part_name, solid_name):
    """a shingled slope's modifier: which roof solid it is cut by (the valley)"""
    ob = bpy.data.objects[part_name]; g = ob.modifiers[0].node_group; ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    getattr(ob.modifiers[0].properties.inputs, ids['Carve']).value = bpy.data.objects.get(solid_name)
    return part_name

def apply_shells(shells, claims, parts=()):
    """shell claims ([{on: <mass>/fN, inputs}]) -> the openings of each mass from ALL its claims, the Walls modifier on the block;
    a stair shell -> the Stair modifier on its block; an exact claim (a gable) -> the block's own mesh, the triangular prism over the
    part's box (the block loop of rebuild builds the same prism for every gable part)"""
    boxes = {p['id']: p for p in parts}
    import numpy as np
    out = []
    for s in shells:
        mass = s['on'].split('/')[0]; asset = s.get('asset', 'walls')
        if asset == 'stair':
            out.append(dict(mass=attach_stair(mass, list(s['lo']), s['inputs']))); continue
        if asset == 'gable':
            ob = bpy.data.objects[mass]
            lo, hi, yaw = gable_box(boxes[mass]) if mass in boxes else (ob['lo'], ob['hi'], (s.get('gable') or {}).get('yaw', 0))      # the part's own box; a block without a part: its live box and the claim's yaw
            out.append(dict(mass=make_gable(mass, lo, hi, yaw))); continue
        name, n = make_openings(mass, claims)
        out.append(dict(mass=attach_shell(mass, s['inputs'], name), openings=n))
    return out

def _material(color):
    col = color or '#8f7e6c'; rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    m = bpy.data.materials.get('Room_' + col) or bpy.data.materials.new('Room_' + col); m.diffuse_color = (*rgb, 1.0); return m

def wood_material(color):
    """the wood shader of a plank or a beam: the base colour by the stored ring_phase (the latewood band of every ring darker, the earlywood
    light), the fibre noise as a faint roughness, so a look in MATERIAL preview shows the grain lines the geometry carries"""
    m = bpy.data.materials.get('Wood_' + (color or '8f7e6c'))
    if m is not None and m.use_nodes and m.node_tree.nodes.get('WoodRings') is not None: return m
    col = color or '#a89a82'; rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    m = m or bpy.data.materials.new('Wood_' + col); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.location = (300, 0); bsdf.inputs['Roughness'].default_value = 0.75
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.name = 'WoodRings'; attr.attribute_name = 'ring_phase'; attr.location = (-400, 100)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-100, 100); ramp.color_ramp.interpolation = 'EASE'
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (rgb[0] * 0.55, rgb[1] * 0.5, rgb[2] * 0.45, 1.0)
    ramp.color_ramp.elements[1].position = 0.78; ramp.color_ramp.elements[1].color = (*rgb, 1.0)
    e = ramp.color_ramp.elements.new(0.72); e.color = (rgb[0] * 0.85, rgb[1] * 0.8, rgb[2] * 0.72, 1.0)
    nt.links.new(attr.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    m.diffuse_color = (*rgb, 1.0)
    return m

def _gn_object(name, asset, inputs, on, origin, axes, color):
    """one object: empty mesh, the modifier with its inputs by socket identifier, its material in slot 0, 'on' and 'asset'"""
    g = GROUPS[asset]() if callable(GROUPS[asset]) else GROUPS[asset]
    old = bpy.data.objects.get(name)
    if old: bpy.data.objects.remove(old, do_unlink=True)
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); bpy.data.scenes['Room'].collection.objects.link(ob)
    mod = ob.modifiers.new('GN', 'NODES'); mod.node_group = g
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in inputs.items():
        if k not in ids: continue                                                     # an input the group does not have (a window key on a door) is ignored, never a KeyError
        sock = next(it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.identifier == ids[k])
        val = tuple(float(x) for x in v) if sock.socket_type == 'NodeSocketVector' else (int(v) if sock.socket_type == 'NodeSocketInt' else float(v))
        getattr(mod.properties.inputs, ids[k]).value = val              # Blender 5: mod.properties.inputs.<identifier>.value (floats, ints, vectors)
    me.materials.append(wood_material(color) if asset in ('plank', 'frame') else _material(color)); ob['on'] = on; ob['asset'] = asset; ob['kind'] = 'construction'
    ax, ay, az = axes
    ob.matrix_world = Matrix(((ax.x, ay.x, az.x, origin[0]), (ax.y, ay.y, az.y, origin[1]), (ax.z, ay.z, az.z, origin[2]), (0, 0, 0, 1)))
    if asset == 'terrain' and int(inputs.get('Adaptive', 0)): terrain_base(ob, inputs)                                 # room C4b: the adaptive all-quad grid as the ground's base mesh
    return ob


def terrain_base(ob, inputs):
    """room C4b: the terrain's base mesh is the adaptive all-quad grid (terrain_grid.py), built from the field's OWN slope and curvature:
    pass one evaluates this object while its base mesh is still empty (the group falls back to the uniform grid) and reads terrain_slope
    and terrain_curv on it; the criterion interpolates them; the grid is welded on the half-finest-cell lattice, every face a quad, no
    T-junction; the object's local frame is the claim's origin, so the vertices are world minus origin. Cached by the landscape inputs
    and the templates sha (out/room/terrain_grid_cache.npz): the same site and the same knobs give the same mesh. The vertices carry
    terrain_detail (the finest face's cell size), terrain_lod (its level) and terrain_detail_grad (the level jump across their faces).
    room C6: the erosion lives in the group itself (its law's knobs are part of the key)"""
    import numpy as np, importlib, hashlib
    from hitch.smith.room import terrain_grid as TG; importlib.reload(TG)
    E = float(inputs['Extent']); R = int(inputs.get('Resolution', 241)); org = ob.matrix_world.translation
    room = os.environ.get('BLAGENT_ROOM', os.path.join(_ROOT, 'out', 'room'))
    keys = ('Extent', 'Resolution', 'BoxMin', 'BoxMax', 'Margin', 'Blend', 'WaveAmp', 'NoiseAmp', 'NoiseScale', 'Seed', 'WarpStrength', 'MacroScale', 'MaxHeight', 'DetailStrength', 'GullyErosion',
            'MidScale', 'MidAmp', 'NearScale', 'NearAmp', 'Tilt', 'TiltDir', 'Rise', 'BaseCell', 'MinCell', 'SlopeTol', 'CurvTol', 'NearRadius', 'NearCell',
            'ErosionK', 'ErosionM', 'ErosionN', 'ErosionRange')                                                    # the erosion law's knobs too: the map is baked with the grid
    key = json.dumps({k: inputs.get(k) for k in keys}, sort_keys=True, default=float) + '|' + str(globals().get('TEMPLATES_SHA'))
    tag = hashlib.sha1(key.encode()).hexdigest()[:12]
    cache = os.path.join(room, 'terrain_grid_cache.npz')
    g = None
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=False)
        if str(z['key']) == key: g = dict(xy=z['xy'], quads=z['quads'], cell=z['cell'], level=z['level'], levels=json.loads(str(z['levels'])), leaves=int(z['leaves']), split=int(z['split']), extent=float(z['extent']))
    if g is None:
        if float(inputs.get('Erosion', 0.0)) > 0.0: bpy.data.scenes['Room'].frame_set(1)                                   # the sampling pass reads the uncut lattice (the zone starts at its first evaluation)
        with bpy.context.temp_override(scene=bpy.data.scenes['Room'], view_layer=bpy.data.scenes['Room'].view_layers[0]):
            dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices)
            co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); co = co + np.array(org)         # world
            sl = np.empty(n); me.attributes['terrain_slope'].data.foreach_get('value', sl); cv = np.empty(n); me.attributes['terrain_curv'].data.foreach_get('value', cv)
            ev.to_mesh_clear()
        xs = np.unique(np.round(co[:, 0], 6)); ys = np.unique(np.round(co[:, 1], 6)); ix = np.searchsorted(xs, np.round(co[:, 0], 6)); iy = np.searchsorted(ys, np.round(co[:, 1], 6))
        S = np.full((len(ys), len(xs)), 0.0); C = np.full((len(ys), len(xs)), 0.0); S[iy, ix] = sl; C[iy, ix] = cv
        if g is None:
            def bilinear(A, x, y):
                fx = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1 - 1e-6); fy = np.clip((y - ys[0]) / (ys[1] - ys[0]), 0, len(ys) - 1 - 1e-6)
                j0 = fx.astype(int); i0 = fy.astype(int); tx = fx - j0; ty = fy - i0
                return (A[i0, j0] * (1 - tx) * (1 - ty) + A[i0, j0 + 1] * tx * (1 - ty) + A[i0 + 1, j0] * (1 - tx) * ty + A[i0 + 1, j0 + 1] * tx * ty)
            bmin, bmax = inputs['BoxMin'], inputs['BoxMax']
            def score(x, y):
                dist = np.maximum(np.maximum(bmin[0] + org.x - x, x - (bmax[0] + org.x)), 0) + np.maximum(np.maximum(bmin[1] + org.y - y, y - (bmax[1] + org.y)), 0)
                return dict(slope=bilinear(S, x, y), curv=bilinear(C, x, y), dist=dist)
            g = TG.adaptive_grid(score, centre=(float(org.x), float(org.y)), extent=E, base_cell=float(inputs.get('BaseCell', 3.75)), min_cell=float(inputs.get('MinCell', 0.25)),
                                 slope_tol=float(inputs.get('SlopeTol', 0.25)), curv_tol=float(inputs.get('CurvTol', 0.08)), near_radius=float(inputs.get('NearRadius', 12.0)), near_cell=float(inputs.get('NearCell', 1.0)))
            np.savez(cache, xy=g['xy'], quads=g['quads'], cell=g['cell'], level=g['level'], levels=json.dumps(g['levels']), leaves=g['leaves'], split=g['split'], key=key, extent=E)
    issues = TG.check(g); ob['grid_issues'] = json.dumps(issues[:3]); ob['grid'] = json.dumps(dict(faces=int(len(g['quads'])), leaves=g['leaves'], split=g['split'], **g['levels']))
    q = g['quads']; nv = len(g['xy']); detail = np.full(nv, np.inf); lod = np.zeros(nv); grad = np.zeros(nv)
    np.minimum.at(detail, q.ravel(), np.repeat(g['cell'], 4)); np.maximum.at(lod, q.ravel(), np.repeat(np.round(np.log2(E / g['cell'])), 4))
    lv = np.round(np.log2(E / g['cell'])); lmin = np.full(nv, np.inf); np.maximum.at(grad, q.ravel(), np.repeat(lv, 4)); np.minimum.at(lmin, q.ravel(), np.repeat(lv, 4)); grad = grad - lmin
    me = ob.data; me.clear_geometry()
    me.from_pydata([(float(x - org.x), float(y - org.y), 0.0) for x, y in g['xy']], [], [list(map(int, f)) for f in q]); me.update()
    for name, arr in (('terrain_detail', detail), ('terrain_lod', lod), ('terrain_detail_grad', grad)):
        a = me.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', arr.astype(np.float32))
    if float(inputs.get('Erosion', 0.0)) > 0.0:                                                                   # room C6: the zone baked to the stage, the scene left on that frame (the look is locked)
        import time; t0 = time.time(); scene = bpy.data.scenes['Room']; stage = int(inputs.get('ErosionStage', 40)); mod = ob.modifiers[0]
        scene.frame_set(1); bake = mod.bakes[0]; bake.bake_mode = 'ANIMATION'; bake.frame_start = 1; bake.frame_end = max(stage, 2)
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0], object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
            bpy.context.view_layer.objects.active = ob; res = bpy.ops.object.simulation_nodes_cache_bake(selected=False)
        scene.frame_set(stage); ob['erosion'] = json.dumps(dict(stage=stage, baked=str(res), seconds=round(time.time() - t0, 1), res=int(inputs.get('ErosionRes', 121))))
    return ob


def apply_constructions(constructions):
    """constructions: [{id, asset (shingle | plank | frame | rail), on, inputs, origin, axes, color}] -> one object each; a plank or a
    frame object gets the Wood stage as its second modifier (the grain as attributes and the surface displaced)"""
    made = []
    for c in constructions:
        ob = _gn_object('P_' + c['id'], c['asset'], c['inputs'], c['on'], c['origin'], [Vector(a) for a in c['axes']], c.get('color'))
        if c['asset'] in ('plank', 'frame'): attach_wood(ob.name, c['asset'], c)
        made.append(ob.name)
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
