"""Geometry Nodes primitives (taken from stairwell_scene.py). Every vertex comes from a node tree."""
import bpy, math

# ------------------------------------------------------------------ node helpers
def sock(sockets, key):
    if isinstance(key, int):
        return sockets[key]
    for s in sockets:                        # prefer the enabled socket of that name
        if s.name == key and s.enabled:
            return s
    for s in sockets:
        if s.identifier == key or s.name == key:
            return s
    raise KeyError(key)


def N(t, kind, inputs=None, **props):
    n = t.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        s = sock(n.inputs, k)
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, s)
        else:
            s.default_value = v
    return n


def O(n, key=0):
    return sock(n.outputs, key)


def M(t, op, a, b=None, c=None):
    inp = {0: a}
    if b is not None:
        inp[1] = b
    if c is not None:
        inp[2] = c
    return O(N(t, 'ShaderNodeMath', inp, operation=op))


def VM(t, op, a, b=None, scale=None):
    n = N(t, 'ShaderNodeVectorMath', operation=op)
    for i, v in ((0, a), (1, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    if scale is not None:
        if isinstance(scale, bpy.types.NodeSocket):
            t.links.new(scale, sock(n.inputs, 'Scale'))
        else:
            sock(n.inputs, 'Scale').default_value = scale
    return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else 'Vector']


def SEP(t, v):
    return N(t, 'ShaderNodeSeparateXYZ', {0: v}).outputs


def XYZ(t, x=0.0, y=0.0, z=0.0):
    return O(N(t, 'ShaderNodeCombineXYZ', {0: x, 1: y, 2: z}))


def new_group(name, sockets, geo_in=False):
    """sockets: list of (name, type, default)."""
    t = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    if geo_in:
        t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for nm, ty, dflt in sockets:
        s = t.interface.new_socket(nm, in_out='INPUT', socket_type='NodeSocket' + ty)
        if dflt is not None:
            s.default_value = dflt
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = t.nodes.new('NodeGroupInput')
    go = t.nodes.new('NodeGroupOutput')
    return t, gi.outputs, go.inputs[0]


def finish_look(t, geo, I, smooth=False):
    """colour attributes + material + shading, shared by every primitive group"""
    for nm in ('col', 'col2'):
        geo = O(N(t, 'GeometryNodeStoreNamedAttribute',
                  {'Geometry': geo, 'Name': nm, 'Value': I[nm]},
                  data_type='FLOAT_COLOR', domain='POINT'))
    geo = O(N(t, 'GeometryNodeSetMaterial', {'Geometry': geo, 'Material': I['Material']}))
    geo = O(N(t, 'GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': smooth}))
    return geo


LOOK = [('col', 'Color', (0.5, 0.5, 0.5, 1)), ('col2', 'Color', (0.2, 0.2, 0.2, 1)),
        ('Material', 'Material', None)]
XFORM = [('Location', 'Vector', None), ('Rotation', 'Rotation', None)]


def place(t, geo, I):
    return O(N(t, 'GeometryNodeTransform', {'Geometry': geo, 'Translation': I['Location'],
                                            'Rotation': I['Rotation']}))


# ------------------------------------------------------------------ primitive groups
def g_rounded_box():
    t, I, out = new_group('GN_RoundedBox', [
        ('Size', 'Vector', (1, 1, 1)), ('Radius', 'Float', 0.01), ('Wobble', 'Float', 0.0),
        ('Res', 'Int', 8)] + XFORM + LOOK)
    cube = N(t, 'GeometryNodeMeshCube', {'Size': I['Size'], 'Vertices X': I['Res'],
                                         'Vertices Y': I['Res'], 'Vertices Z': I['Res']})
    pos = O(N(t, 'GeometryNodeInputPosition'))
    half = VM(t, 'SCALE', I['Size'], scale=0.5)
    r3 = XYZ(t, I['Radius'], I['Radius'], I['Radius'])
    inner = VM(t, 'MAXIMUM', VM(t, 'SUBTRACT', half, r3), (0, 0, 0))
    q = VM(t, 'MINIMUM', VM(t, 'MAXIMUM', pos, VM(t, 'SCALE', inner, scale=-1)), inner)
    newp = VM(t, 'ADD', q, VM(t, 'SCALE', VM(t, 'NORMALIZE', VM(t, 'SUBTRACT', pos, q)),
                              scale=I['Radius']))
    noise = N(t, 'ShaderNodeTexNoise', {'Vector': VM(t, 'ADD', newp, I['Location']),
                                        'Scale': 9.0, 'Detail': 3.0})
    wob = VM(t, 'SCALE', VM(t, 'SUBTRACT', O(noise, 'Color'), (0.5, 0.5, 0.5)), scale=I['Wobble'])
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': O(cube, 'Mesh'),
                                             'Position': VM(t, 'ADD', newp, wob)}))
    geo = place(t, geo, I)
    t.links.new(finish_look(t, geo, I), out)
    return t


def g_frustum():
    """open or capped cone frustum, centred on its location"""
    t, I, out = new_group('GN_Frustum', [
        ('R Bottom', 'Float', 0.1), ('R Top', 'Float', 0.1), ('Height', 'Float', 0.2),
        ('Segments', 'Int', 40), ('Cap Bottom', 'Bool', True), ('Cap Top', 'Bool', True)]
        + XFORM + LOOK)
    cone = N(t, 'GeometryNodeMeshCone', {'Vertices': I['Segments'], 'Radius Top': I['R Top'],
                                         'Radius Bottom': I['R Bottom'], 'Depth': I['Height']},
             fill_type='NGON')
    geo = O(cone, 'Mesh')
    for flag, sel in (('Cap Bottom', O(cone, 'Bottom')), ('Cap Top', O(cone, 'Top'))):
        drop = O(N(t, 'FunctionNodeBooleanMath', {0: sel, 1: O(N(t, 'FunctionNodeBooleanMath',
                 {0: I[flag]}, operation='NOT'))}, operation='AND'))
        geo = O(N(t, 'GeometryNodeDeleteGeometry', {'Geometry': geo, 'Selection': drop},
                  domain='FACE', mode='ONLY_FACE'))
    geo = O(N(t, 'GeometryNodeTransform', {'Geometry': geo, 'Translation': XYZ(
        t, 0, 0, M(t, 'MULTIPLY', I['Height'], -0.5))}))
    geo = place(t, geo, I)
    t.links.new(finish_look(t, geo, I), out)
    return t


def g_tube():
    """quadratic bezier swept with a circle: ropes, straps, handles, pipes"""
    t, I, out = new_group('GN_Tube', [
        ('Start', 'Vector', None), ('Middle', 'Vector', None), ('End', 'Vector', None),
        ('Radius', 'Float', 0.01), ('Sides', 'Int', 10), ('Points', 'Int', 24)] + LOOK)
    bez = N(t, 'GeometryNodeCurveQuadraticBezier', {'Resolution': I['Points'], 'Start': I['Start'],
                                                    'Middle': I['Middle'], 'End': I['End']})
    circ = N(t, 'GeometryNodeCurvePrimitiveCircle', {'Resolution': I['Sides'], 'Radius': I['Radius']})
    mesh = O(N(t, 'GeometryNodeCurveToMesh', {'Curve': O(bez), 'Profile Curve': O(circ),
                                              'Fill Caps': True}))
    t.links.new(finish_look(t, mesh, I, True), out)
    return t


def g_quad_slab():
    """slab with four arbitrary plan corners (floor tiles, shelf board)"""
    t, I, out = new_group('GN_QuadSlab', [
        ('A', 'Vector', None), ('B', 'Vector', None), ('C', 'Vector', None), ('D', 'Vector', None),
        ('Thickness', 'Float', 0.02), ('Wobble', 'Float', 0.008)] + LOOK)
    cube = N(t, 'GeometryNodeMeshCube', {'Size': (1, 1, 1), 'Vertices X': 8,
                                         'Vertices Y': 8, 'Vertices Z': 2})
    p = SEP(t, O(N(t, 'GeometryNodeInputPosition')))
    u = M(t, 'ADD', p[0], 0.5)
    v = M(t, 'ADD', p[1], 0.5)

    def lerp(a, b, f):
        return VM(t, 'ADD', a, VM(t, 'SCALE', VM(t, 'SUBTRACT', b, a), scale=f))
    pt = lerp(lerp(I['A'], I['B'], u), lerp(I['D'], I['C'], u), v)
    pt = VM(t, 'ADD', pt, XYZ(t, 0, 0, M(t, 'MULTIPLY', p[2], I['Thickness'])))
    nz = N(t, 'ShaderNodeTexNoise', {'Vector': pt, 'Scale': 7.0})
    off = VM(t, 'MULTIPLY', VM(t, 'SUBTRACT', O(nz, 'Color'), (.5, .5, .5)), (1, 1, 0.15))
    pt = VM(t, 'ADD', pt, VM(t, 'SCALE', off, scale=I['Wobble']))
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': O(cube, 'Mesh'), 'Position': pt}))
    t.links.new(finish_look(t, geo, I), out)
    return t


def g_corrugated():
    """corrugated sheet in local XY, ridges run along local Y"""
    t, I, out = new_group('GN_Corrugated', [
        ('Width', 'Float', 2.0), ('Length', 'Float', 2.0), ('Waves', 'Float', 20.0),
        ('Amplitude', 'Float', 0.02)] + XFORM + LOOK)
    grid = N(t, 'GeometryNodeMeshGrid', {'Size X': I['Width'], 'Size Y': I['Length'],
                                         'Vertices X': 260, 'Vertices Y': 6})
    p = SEP(t, O(N(t, 'GeometryNodeInputPosition')))
    ph = M(t, 'MULTIPLY', M(t, 'DIVIDE', p[0], I['Width']), M(t, 'MULTIPLY', I['Waves'], math.tau))
    z = M(t, 'MULTIPLY', M(t, 'SINE', ph), I['Amplitude'])
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': O(grid, 'Mesh'),
                                             'Offset': XYZ(t, 0, 0, z)}))
    geo = place(t, geo, I)
    t.links.new(finish_look(t, geo, I, True), out)
    return t


def g_blob():
    """noisy ellipsoid: bags, shoe uppers, clutter"""
    t, I, out = new_group('GN_Blob', [
        ('Scale', 'Vector', (0.1, 0.1, 0.1)), ('Lumps', 'Float', 0.0),
        ('Lump Scale', 'Float', 3.0)] + XFORM + LOOK)
    ico = N(t, 'GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4})
    pos = O(N(t, 'GeometryNodeInputPosition'))
    nz = N(t, 'ShaderNodeTexNoise', {'Vector': VM(t, 'ADD', pos, I['Location']),
                                     'Scale': I['Lump Scale'], 'Detail': 2.0})
    k = M(t, 'ADD', 1.0, M(t, 'MULTIPLY', M(t, 'SUBTRACT', O(nz, 'Fac'), 0.5), I['Lumps']))
    p2 = VM(t, 'MULTIPLY', VM(t, 'SCALE', pos, scale=k), I['Scale'])
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': O(ico, 'Mesh'), 'Position': p2}))
    geo = place(t, geo, I)
    t.links.new(finish_look(t, geo, I, True), out)
    return t


def g_straws():
    """many thin sticks between two random discs (broom, loose fibres)"""
    t, I, out = new_group('GN_Straws', [
        ('Count', 'Int', 100), ('Base', 'Vector', None), ('Tip', 'Vector', None),
        ('Base Radius', 'Float', 0.08), ('Tip Radius', 'Float', 0.01),
        ('Thickness', 'Float', 0.002), ('Seed', 'Int', 1)] + LOOK)
    pts = N(t, 'GeometryNodePoints', {'Count': I['Count']})

    def rnd(seed_off, lo, hi):
        return O(N(t, 'FunctionNodeRandomValue',
                   {'Min': lo, 'Max': hi, 'Seed': M_int(seed_off)}, data_type='FLOAT'), 'Value')

    def M_int(off):
        return O(N(t, 'FunctionNodeIntegerMath', {0: I['Seed'], 1: off}, operation='ADD'))
    ang = rnd(0, 0.0, math.tau)
    rr = M(t, 'SQRT', rnd(1, 0.0, 1.0))
    disc = XYZ(t, M(t, 'MULTIPLY', M(t, 'COSINE', ang), rr), M(t, 'MULTIPLY', M(t, 'SINE', ang), rr), 0)
    a = VM(t, 'ADD', I['Base'], VM(t, 'SCALE', disc, scale=I['Base Radius']))
    jit = XYZ(t, 0, 0, rnd(2, -0.035, 0.015))
    b = VM(t, 'ADD', VM(t, 'ADD', I['Tip'], VM(t, 'SCALE', disc, scale=I['Tip Radius'])), jit)
    d = VM(t, 'SUBTRACT', b, a)
    mid = VM(t, 'SCALE', VM(t, 'ADD', a, b), scale=0.5)
    pts2 = O(N(t, 'GeometryNodeSetPosition', {'Geometry': O(pts), 'Position': mid}))
    cyl = N(t, 'GeometryNodeMeshCylinder', {'Vertices': 5, 'Radius': 1.0, 'Depth': 1.0})
    rot = O(N(t, 'FunctionNodeAlignRotationToVector', {'Vector': d}, axis='Z'))
    scl = XYZ(t, I['Thickness'], I['Thickness'], VM(t, 'LENGTH', d))
    inst = O(N(t, 'GeometryNodeInstanceOnPoints', {'Points': pts2, 'Instance': O(cyl, 'Mesh'),
                                                   'Rotation': rot, 'Scale': scl}))
    geo = O(N(t, 'GeometryNodeRealizeInstances', {'Geometry': inst}))
    t.links.new(finish_look(t, geo, I, True), out)
    return t


def g_label():
    """text -> curves -> filled faces, bent around a vertical cylinder"""
    t, I, out = new_group('GN_WrapText', [
        ('Text', 'String', 'A'), ('Size', 'Float', 0.05), ('Center', 'Vector', None),
        ('Radius', 'Float', 0.25), ('Angle', 'Float', 0.0), ('Height', 'Float', 0.5)] + LOOK)
    s2c = N(t, 'GeometryNodeStringToCurves', {'String': I['Text'], 'Size': I['Size']})
    for prop, sname, val in (('align_x', 'Align X', 'CENTER'), ('align_y', 'Align Y', 'MIDDLE')):
        if hasattr(s2c, prop):
            setattr(s2c, prop, val)
        else:
            sock(s2c.inputs, sname).default_value = val.title()
    real = O(N(t, 'GeometryNodeRealizeInstances', {'Geometry': O(s2c, 'Curve Instances')}))
    fill = O(N(t, 'GeometryNodeFillCurve', {'Curve': real}))
    p = SEP(t, O(N(t, 'GeometryNodeInputPosition')))
    th = M(t, 'ADD', I['Angle'], M(t, 'DIVIDE', p[0], I['Radius']))
    off = XYZ(t, M(t, 'MULTIPLY', M(t, 'SINE', th), I['Radius']),
              M(t, 'MULTIPLY', M(t, 'COSINE', th), M(t, 'MULTIPLY', I['Radius'], -1.0)),
              M(t, 'ADD', I['Height'], p[1]))
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': fill,
                                             'Position': VM(t, 'ADD', I['Center'], off)}))
    t.links.new(finish_look(t, geo, I), out)
    return t


def g_cloth_panel():
    """pleated sheet hung between two top corners; writes 'pinmask', 'hem', 'uvm'"""
    t, I, out = new_group('GN_ClothPanel', [
        ('Top Left', 'Vector', None), ('Top Right', 'Vector', None), ('Length', 'Float', 1.0),
        ('Flare', 'Float', 1.0), ('Folds', 'Float', 3.0), ('Depth', 'Float', 0.03),
        ('Ragged', 'Float', 0.02), ('Res X', 'Int', 30), ('Res Y', 'Int', 40)] + LOOK)
    grid = N(t, 'GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0,
                                         'Vertices X': I['Res X'], 'Vertices Y': I['Res Y']})
    p = SEP(t, O(N(t, 'GeometryNodeInputPosition')))
    u = M(t, 'ADD', p[0], 0.5)
    tt = M(t, 'SUBTRACT', 0.5, p[1])                       # 0 at top, 1 at hem
    span = VM(t, 'SUBTRACT', I['Top Right'], I['Top Left'])
    wid = VM(t, 'LENGTH', span)
    k = M(t, 'ADD', 1.0, M(t, 'MULTIPLY', tt, M(t, 'SUBTRACT', I['Flare'], 1.0)))
    across = M(t, 'ADD', 0.5, M(t, 'MULTIPLY', M(t, 'SUBTRACT', u, 0.5), k))
    base = VM(t, 'ADD', I['Top Left'], VM(t, 'SCALE', span, scale=across))
    nz = N(t, 'ShaderNodeTexNoise', {'Vector': VM(t, 'ADD', XYZ(t, u, 0, 0), I['Top Left']),
                                     'Scale': 3.0})
    ln = M(t, 'ADD', I['Length'], M(t, 'MULTIPLY', M(t, 'SUBTRACT', O(nz, 'Fac'), 0.5),
                                    M(t, 'MULTIPLY', I['Ragged'], 4.0)))
    wave = M(t, 'SINE', M(t, 'MULTIPLY', u, M(t, 'MULTIPLY', I['Folds'], math.tau)))
    dy = M(t, 'MULTIPLY', wave, M(t, 'MULTIPLY', I['Depth'], M(t, 'ADD', 0.45, M(t, 'MULTIPLY', tt, 0.55))))
    # secondary creases, side edges that wander, and a soft waist below the line
    cr = N(t, 'ShaderNodeTexNoise', {'Vector': VM(t, 'ADD', XYZ(t, M(t, 'MULTIPLY', u, 2.6),
           M(t, 'MULTIPLY', tt, 1.4), 0), I['Top Left']), 'Scale': 1.7, 'Detail': 2.0})
    crv = SEP(t, VM(t, 'SUBTRACT', O(cr, 'Color'), (0.5, 0.5, 0.5)))
    belly = M(t, 'SINE', M(t, 'MULTIPLY', tt, math.pi))
    pinch = M(t, 'MULTIPLY', M(t, 'SUBTRACT', u, 0.5), M(t, 'MULTIPLY', belly, -0.14))
    dx = M(t, 'MULTIPLY', M(t, 'ADD', pinch, M(t, 'MULTIPLY', crv[0], M(t, 'MULTIPLY', tt, 0.32))), wid)
    dy = M(t, 'ADD', dy, M(t, 'MULTIPLY', crv[1], M(t, 'MULTIPLY', tt, 0.11)))
    pos = VM(t, 'ADD', base, XYZ(t, dx, dy, M(t, 'MULTIPLY', M(t, 'MULTIPLY', tt, ln), -1.0)))
    geo = O(grid, 'Mesh')
    uvm = XYZ(t, M(t, 'MULTIPLY', u, wid), M(t, 'MULTIPLY', tt, I['Length']), tt)
    for nm, ty, val in (('uvm', 'FLOAT_VECTOR', uvm),
                        ('pinmask', 'FLOAT', M(t, 'LESS_THAN', tt, 0.012)),
                        ('hem', 'FLOAT', M(t, 'GREATER_THAN', tt, 0.999))):
        geo = O(N(t, 'GeometryNodeStoreNamedAttribute', {'Geometry': geo, 'Name': nm, 'Value': val},
                  data_type=ty, domain='POINT'))
    geo = O(N(t, 'GeometryNodeSetPosition', {'Geometry': geo, 'Position': pos}))
    t.links.new(finish_look(t, geo, I, True), out)
    return t


def g_fringe():
    """post-simulation modifier: tassels that follow the simulated hem"""
    t, I, out = new_group('GN_Fringe', [('Length', 'Float', 0.05), ('Material', 'Material', None),
                                        ('col', 'Color', (1, 1, 1, 1))], geo_in=True)
    hem = O(N(t, 'GeometryNodeInputNamedAttribute', {'Name': 'hem'}, data_type='FLOAT'), 'Attribute')
    sel = O(N(t, 'FunctionNodeCompare', {0: hem, 1: 0.5}, data_type='FLOAT', operation='GREATER_THAN'))
    ln = N(t, 'GeometryNodeCurvePrimitiveLine', {'Start': (0, 0, 0), 'End': (0, 0, -1)})
    circ = N(t, 'GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 0.0022})
    strand = O(N(t, 'GeometryNodeCurveToMesh', {'Curve': O(ln), 'Profile Curve': O(circ)}))
    rl = O(N(t, 'FunctionNodeRandomValue', {'Min': 0.6, 'Max': 1.2}, data_type='FLOAT'), 'Value')
    inst = O(N(t, 'GeometryNodeInstanceOnPoints', {
        'Points': I['Geometry'], 'Selection': sel, 'Instance': strand,
        'Scale': XYZ(t, 1, 1, M(t, 'MULTIPLY', rl, I['Length']))}))
    geo = O(N(t, 'GeometryNodeRealizeInstances', {'Geometry': inst}))
    geo = O(N(t, 'GeometryNodeStoreNamedAttribute', {'Geometry': geo, 'Name': 'col', 'Value': I['col']},
              data_type='FLOAT_COLOR', domain='POINT'))
    geo = O(N(t, 'GeometryNodeSetMaterial', {'Geometry': geo, 'Material': I['Material']}))
    j = N(t, 'GeometryNodeJoinGeometry')
    t.links.new(I['Geometry'], j.inputs[0])
    t.links.new(geo, j.inputs[0])
    t.links.new(O(j), out)
    return t


