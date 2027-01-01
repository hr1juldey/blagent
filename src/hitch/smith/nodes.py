"""Library assets as geometry-node groups with metre parameters. No vertex data and no scene knowledge.

Contract every asset keeps, so a detail asset can replace a blockout one with the same parameters: local origin at
the centre of the footprint at the part's base, length along local X, geometry inside the parameters' envelope."""
import bpy


class Graph:
    """node writing helper: node() adds a node and wires its inputs by name or index"""

    def __init__(s, name, params):
        s.t = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        s.t.is_modifier = True
        for p, v in params.items():
            kind = 'NodeSocketInt' if isinstance(v, int) else 'NodeSocketFloat'
            s.t.interface.new_socket(p, in_out='INPUT', socket_type=kind).default_value = v
        s.t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        s.i = s.node('NodeGroupInput')

    def node(s, kind, inputs=None, **props):
        node = s.t.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            if isinstance(v, bpy.types.NodeSocket):
                s.t.links.new(v, node.inputs[k])
            else:
                node.inputs[k].default_value = v
        return node

    def p(s, name):
        return s.i.outputs[name]

    def math(s, op, a, b=None):
        return s.node('ShaderNodeMath', {0: a} if b is None else {0: a, 1: b}, operation=op).outputs[0]

    def xyz(s, x=0.0, y=0.0, z=0.0):
        return s.node('ShaderNodeCombineXYZ', {'X': x, 'Y': y, 'Z': z}).outputs[0]

    def cube(s, size):
        return s.node('GeometryNodeMeshCube', {'Size': size}).outputs['Mesh']

    def move(s, geo, t=None, r=None):
        inputs = {'Geometry': geo}
        if t is not None:
            inputs['Translation'] = t
        if r is not None:
            inputs['Rotation'] = r
        return s.node('GeometryNodeTransform', inputs).outputs[0]

    def join(s, *geos):
        j = s.node('GeometryNodeJoinGeometry')
        for g in geos:
            s.t.links.new(g, j.inputs[0])
        return j.outputs[0]

    def out(s, geo):
        s.node('NodeGroupOutput', {'Geometry': geo})
        return s.t


def mass():
    g = Graph('mass', dict(w=1.0, d=1.0, h=1.0))
    return g.out(g.move(g.cube(g.xyz(g.p('w'), g.p('d'), g.p('h'))), g.xyz(z=g.math('MULTIPLY', g.p('h'), 0.5))))


def gable():
    """triangular infill under a roof: a box whose top edge is pinched to the ridge line"""
    g = Graph('gable', dict(length=0.2, span=2.0, rise=1.0))
    box = g.cube(g.xyz(g.p('length'), g.p('span'), g.p('rise')))
    sep = g.node('ShaderNodeSeparateXYZ', {0: g.node('GeometryNodeInputPosition').outputs[0]})
    top = g.node('FunctionNodeCompare', {0: sep.outputs['Z'], 1: 0.0}, operation='GREATER_THAN').outputs[0]
    pinch = g.node('GeometryNodeSetPosition', {'Geometry': box, 'Selection': top,
                                               'Position': g.xyz(sep.outputs['X'], 0.0, sep.outputs['Z'])}).outputs[0]
    weld = g.node('GeometryNodeMergeByDistance', {'Geometry': pinch}).outputs[0]
    return g.out(g.move(weld, g.xyz(z=g.math('MULTIPLY', g.p('rise'), 0.5))))


def _slopes(g, side_geometry):
    """two mirrored slopes about a ridge along X; side_geometry(sign, slope_length) builds one slope lying flat"""
    half = g.math('MULTIPLY', g.p('span'), 0.5)
    angle = g.math('ARCTAN2', g.p('rise'), half)
    slope = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', half, half), g.math('MULTIPLY', g.p('rise'), g.p('rise'))))
    return g.join(*[g.move(side_geometry(sign, slope),
                           g.xyz(y=g.math('MULTIPLY', half, 0.5 * sign), z=g.math('MULTIPLY', g.p('rise'), 0.5)),
                           g.xyz(x=g.math('MULTIPLY', angle, -sign))) for sign in (1.0, -1.0)])


def roof_slab():
    g = Graph('roof_slab', dict(length=1.0, span=2.0, rise=1.0, thick=0.18))
    return g.out(_slopes(g, lambda sign, slope: g.cube(g.xyz(g.p('length'), slope, g.p('thick')))))


def roof_shingled():
    """the detail asset for roof_slab: same parameters, shingles instanced in courses with seeded jitter"""
    g = Graph('roof_shingled', dict(length=1.0, span=2.0, rise=1.0, thick=0.18, shingle_w=0.4, shingle_h=0.35))

    def side(sign, slope):
        def count(total, piece):
            return g.node('FunctionNodeFloatToInt', {0: g.math('MAXIMUM', g.math('DIVIDE', total, piece), 2.0)}).outputs[0]
        nu, nv = count(g.p('length'), g.p('shingle_w')), count(slope, g.p('shingle_h'))
        pu, pv = g.math('DIVIDE', g.p('length'), nu), g.math('DIVIDE', slope, nv)
        grid = g.node('GeometryNodeMeshGrid', {'Size X': g.math('SUBTRACT', g.p('length'), pu),
                                               'Size Y': g.math('SUBTRACT', slope, pv),
                                               'Vertices X': nu, 'Vertices Y': nv}).outputs['Mesh']
        index = g.node('GeometryNodeInputIndex').outputs[0]

        def jitter(reach, seed):
            return g.node('FunctionNodeRandomValue', {'Min': -reach, 'Max': reach, 'ID': index, 'Seed': seed},
                          data_type='FLOAT').outputs[0]
        seed = 0 if sign > 0 else 7
        points = g.node('GeometryNodeSetPosition',
                        {'Geometry': grid, 'Offset': g.xyz(jitter(0.03, seed), jitter(0.02, seed + 1), 0.07)}).outputs[0]
        shingle = g.cube(g.xyz(g.math('MULTIPLY', pu, 0.92), g.math('MULTIPLY', pv, 1.2), 0.05))
        laid = g.node('GeometryNodeInstanceOnPoints',
                      {'Points': points, 'Instance': shingle,
                       'Rotation': g.xyz(-0.07 * sign, 0.0, jitter(0.025, seed + 2))}).outputs[0]
        return g.join(g.cube(g.xyz(g.p('length'), slope, 0.06)), laid)
    return g.out(_slopes(g, side))


def stair():
    """open flight climbing along local +X, centred on its run"""
    g = Graph('stair', dict(run=2.0, width=1.0, rise=1.0, steps=6))
    tread, riser = g.math('DIVIDE', g.p('run'), g.p('steps')), g.math('DIVIDE', g.p('rise'), g.p('steps'))
    start = g.xyz(g.math('SUBTRACT', g.math('MULTIPLY', tread, 0.5), g.math('MULTIPLY', g.p('run'), 0.5)), 0.0, riser)
    line = g.node('GeometryNodeMeshLine', {'Count': g.p('steps'), 'Start Location': start,
                                           'Offset': g.xyz(tread, 0.0, riser)}, mode='OFFSET').outputs[0]
    board = g.cube(g.xyz(tread, g.p('width'), 0.08))
    return g.out(g.node('GeometryNodeInstanceOnPoints', {'Points': line, 'Instance': board}).outputs[0])


LIBRARY = dict(mass=mass, gable=gable, roof_slab=roof_slab, roof_shingled=roof_shingled, stair=stair)
