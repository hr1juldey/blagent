"""Geometry-node kits for the film blockout (master prompt section 7.4): KIT_array and KIT_scatter.
KIT_array(Object, Count, A, B, Scale, Rand Rot, Rand Scale): Count instances of Object on the line A->B.
KIT_scatter(Surface, Object, Density, Seed): instances of Object scattered on the Surface object's faces.
KIT_merge(Geometry A, Geometry B): joins two instance sets into one object (section 7.4.3).
Run: .venv/bin/python scripts/film_kits.py   (builds the groups, smoke test: prints instance counts)
"""
import bpy, math
from mathutils import Vector

def _new_group(name, inputs):
    ng = bpy.data.node_groups.get(name)
    if ng: bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for nm, st, default in inputs:
        s = ng.interface.new_socket(name=nm, in_out='INPUT', socket_type=st)
        if default is not None and hasattr(s, 'default_value'): s.default_value = default
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = ng.nodes.new('NodeGroupInput'); go = ng.nodes.new('NodeGroupOutput'); gi.location = (-700, 0); go.location = (700, 0)
    return ng, gi, go

def _math(ng, op, a=None, b=None, v=None):
    n = ng.nodes.new('ShaderNodeMath'); n.operation = op
    for idx, x in enumerate((a, b)):
        if x is None: continue
        if hasattr(x, 'links'): ng.links.new(x, n.inputs[idx])
        elif idx == 0: n.inputs[0].default_value = x
        else: n.inputs[1].default_value = x
    if a is None and b is None and v is not None: n.inputs[0].default_value = v
    return n.outputs[0]

def _obj(ng, sock):
    oi = ng.nodes.new('GeometryNodeObjectInfo'); oi.transform_space = 'ORIGINAL'
    ng.links.new(sock, oi.inputs['Object']); return oi.outputs['Geometry']

def _rand(ng, lo, hi, seed_sock):
    r = ng.nodes.new('FunctionNodeRandomValue'); r.data_type = 'FLOAT'
    r.inputs['Min'].default_value = lo; r.inputs['Max'].default_value = hi
    ng.links.new(seed_sock, r.inputs['Seed'])
    return r.outputs['Value']

def build_kit_array():
    ng, gi, go = _new_group('KIT_array', [('Object', 'NodeSocketObject', None), ('Count', 'NodeSocketInt', 10),
                                          ('A', 'NodeSocketVector', (0, 0, 0)), ('B', 'NodeSocketVector', (1, 0, 0)),
                                          ('Scale', 'NodeSocketVector', (1, 1, 1)), ('Rand Rot', 'NodeSocketFloat', 0.0),
                                          ('Rand Scale', 'NodeSocketFloat', 0.0)])
    idx = ng.nodes.new('GeometryNodeInputIndex')
    n1 = _math(ng, 'MAXIMUM', _math(ng, 'SUBTRACT', gi.outputs['Count'], 1.0), 1.0)
    t = _math(ng, 'DIVIDE', idx.outputs['Index'], n1)
    pos = ng.nodes.new('ShaderNodeMix'); pos.data_type = 'VECTOR'
    ng.links.new(t, pos.inputs['Factor']); ng.links.new(gi.outputs['A'], pos.inputs['A']); ng.links.new(gi.outputs['B'], pos.inputs['B'])
    pts = ng.nodes.new('GeometryNodePoints'); ng.links.new(gi.outputs['Count'], pts.inputs['Count'])
    sp = ng.nodes.new('GeometryNodeSetPosition'); ng.links.new(pts.outputs['Points'], sp.inputs['Geometry']); ng.links.new(pos.outputs['Result'], sp.inputs['Position'])
    inst = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ng.links.new(sp.outputs['Geometry'], inst.inputs['Points']); ng.links.new(_obj(ng, gi.outputs['Object']), inst.inputs['Instance'])
    # random rotation (z-axis spin by default; Rand Rot is the half-range in turns) and random scale
    rr = ng.nodes.new('FunctionNodeRandomValue'); rr.data_type = 'FLOAT_VECTOR'
    rr.inputs['Min'].default_value = (-1, -1, -1); rr.inputs['Max'].default_value = (1, 1, 1)
    ng.links.new(idx.outputs['Index'], rr.inputs['Seed'])
    mul = ng.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'
    ng.links.new(rr.outputs['Value'], mul.inputs[0]); ng.links.new(gi.outputs['Rand Rot'], mul.inputs['Scale'])
    ng.links.new(mul.outputs['Vector'], inst.inputs['Rotation'])
    r = _rand(ng, 0.0, 1.0, idx.outputs['Index'])
    centred = _math(ng, 'SUBTRACT', r, 0.5)
    dev_s = _math(ng, 'MULTIPLY', centred, gi.outputs['Rand Scale'])
    # scale per axis = Scale * (1 + deviation)
    dev = ng.nodes.new('ShaderNodeCombineXYZ')
    for s in ('X', 'Y', 'Z'): ng.links.new(dev_s, dev.inputs[s])
    add = ng.nodes.new('ShaderNodeVectorMath'); add.operation = 'ADD'; add.inputs[0].default_value = (1, 1, 1)
    ng.links.new(dev.outputs['Vector'], add.inputs[1])
    sc = ng.nodes.new('ShaderNodeVectorMath'); sc.operation = 'MULTIPLY'
    ng.links.new(gi.outputs['Scale'], sc.inputs[0]); ng.links.new(add.outputs['Vector'], sc.inputs[1])
    ng.links.new(sc.outputs['Vector'], inst.inputs['Scale'])
    ng.links.new(inst.outputs['Instances'], go.inputs['Geometry'])
    return ng

def build_kit_scatter():
    ng, gi, go = _new_group('KIT_scatter', [('Surface', 'NodeSocketObject', None), ('Object', 'NodeSocketObject', None),
                                            ('Density', 'NodeSocketFloat', 1.0), ('Seed', 'NodeSocketInt', 0)])
    dist = ng.nodes.new('GeometryNodeDistributePointsOnFaces'); dist.distribute_method = 'RANDOM'
    ng.links.new(_obj(ng, gi.outputs['Surface']), dist.inputs['Mesh']); ng.links.new(gi.outputs['Density'], dist.inputs['Density'])
    ng.links.new(gi.outputs['Seed'], dist.inputs['Seed'])
    inst = ng.nodes.new('GeometryNodeInstanceOnPoints')
    ng.links.new(dist.outputs['Points'], inst.inputs['Points']); ng.links.new(_obj(ng, gi.outputs['Object']), inst.inputs['Instance'])
    ng.links.new(inst.outputs['Instances'], go.inputs['Geometry'])
    return ng

def build_kit_merge():
    ng, gi, go = _new_group('KIT_merge', [('A', 'NodeSocketGeometry', None), ('B', 'NodeSocketGeometry', None)])
    j = ng.nodes.new('GeometryNodeJoinGeometry')
    ng.links.new(gi.outputs[0], j.inputs['Geometry']); ng.links.new(gi.outputs[1], j.inputs['Geometry'])
    ng.links.new(j.outputs['Geometry'], go.inputs['Geometry'])
    return ng

def build_kits():
    return build_kit_array(), build_kit_scatter(), build_kit_merge()

if __name__ == '__main__':
    bpy.ops.wm.read_homefile(use_empty=True)
    arr, scat, merg = build_kits()
    col = bpy.data.collections.new('kits_test'); bpy.context.scene.collection.children.link(col)
    # a small part to instance
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(30, 0, 0)); ball = bpy.context.object; ball.name = 'ball'
    for c in list(ball.users_collection): c.objects.unlink(ball)
    col.objects.link(ball)
    bpy.ops.mesh.primitive_plane_add(size=4, location=(30, 5, 0)); plane = bpy.context.object; plane.name = 'surface'
    for c in list(plane.users_collection): c.objects.unlink(plane)
    col.objects.link(plane)
    # carrier A: array 12 along 6 m
    ca = bpy.data.meshes.new('carrier_array_me'); ca_obj = bpy.data.objects.new('carrier_array', ca); col.objects.link(ca_obj)
    md = ca_obj.modifiers.new('KIT_array', 'NODES'); md.node_group = arr
    ids = {s.name: s.identifier for s in arr.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in (('Object', ball), ('Count', 12), ('A', (30, 0, 0)), ('B', (36, 0, 0))):
        md.properties.inputs[ids[k]]['value'] = v
    # carrier B: scatter on the plane
    cb = bpy.data.meshes.new('carrier_scatter_me'); cb_obj = bpy.data.objects.new('carrier_scatter', cb); col.objects.link(cb_obj)
    md2 = cb_obj.modifiers.new('KIT_scatter', 'NODES'); md2.node_group = scat
    ids2 = {s.name: s.identifier for s in scat.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in (('Surface', plane), ('Object', ball), ('Density', 3.0)):
        md2.properties.inputs[ids2[k]]['value'] = v
    dg = bpy.context.evaluated_depsgraph_get()
    n_a = sum(1 for oi in dg.object_instances if oi.is_instance and oi.parent and oi.parent.name == 'carrier_array')
    n_b = sum(1 for oi in dg.object_instances if oi.is_instance and oi.parent and oi.parent.name == 'carrier_scatter')
    print('KIT_array instances %d (expected 12); KIT_scatter instances %d (density 3 on 4x4 m plane, expected about 48); KIT_merge built %s' % (n_a, n_b, merg.name))
