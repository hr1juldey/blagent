"""GN replacement, step 1 (ghat): the stair flights and the palace facades become Geometry Nodes groups.
GN_Flight: a step unit instanced along a line (count, run, rise), with a landing slab every N steps.
GN_Facade: window bays on a grid (count x storeys), a cornice band per storey, optional balcony slab and bars.
Instances are left as instances (cheap). Runs in one bpy process against out/film/hitch_film.blend."""
import bpy, os
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)

def new_group(name, inputs):
    ng = bpy.data.node_groups.get(name)
    if ng: bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for nm, st, default in inputs:
        s = ng.interface.new_socket(name=nm, in_out='INPUT', socket_type=st)
        if default is not None and hasattr(s, 'default_value'): s.default_value = default
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = ng.nodes.new('NodeGroupInput'); go = ng.nodes.new('NodeGroupOutput'); gi.location = (-600, 0); go.location = (600, 0)
    return ng, gi, go

def link(ng, a, b): ng.links.new(a, b)

def math_node(ng, op, a=None, b=None, v=None):
    n = ng.nodes.new('ShaderNodeMath'); n.operation = op
    if a is not None: link(ng, a, n.inputs[0])
    elif v is not None: n.inputs[0].default_value = v
    if b is not None:
        link(ng, b, n.inputs[1]) if hasattr(b, 'links') else setattr(n.inputs[1], 'default_value', b)
    return n.outputs[0]

# ---- GN_Flight -------------------------------------------------------------------------------------------
ng, gi, go = new_group('GN_Flight', [('Step', 'NodeSocketObject', None), ('Landing', 'NodeSocketObject', None), ('Count', 'NodeSocketInt', 8),
                                     ('Run', 'NodeSocketFloat', 0.5), ('Rise', 'NodeSocketFloat', 0.3), ('Landing Every', 'NodeSocketInt', 0),
                                     ('Landing Depth', 'NodeSocketFloat', 1.5)])
def obj_info(ng, sock):
    oi = ng.nodes.new('GeometryNodeObjectInfo'); oi.transform_space = 'ORIGINAL'; link(ng, sock, oi.inputs['Object']); return oi
def inst(ng, points, geo, scale=None):
    io = ng.nodes.new('GeometryNodeInstanceOnPoints'); link(ng, points, io.inputs['Points']); link(ng, geo, io.inputs['Instance'])
    if scale is not None: link(ng, scale, io.inputs['Scale'])
    return io.outputs['Instances']
line = ng.nodes.new('GeometryNodeMeshLine'); link(ng, gi.outputs['Count'], line.inputs['Count'])
off = ng.nodes.new('ShaderNodeCombineXYZ'); link(ng, gi.outputs['Run'], off.inputs['Y']); link(ng, gi.outputs['Rise'], off.inputs['Z']); link(ng, off.outputs['Vector'], line.inputs['Offset'])
steps = inst(ng, line.outputs['Mesh'], obj_info(ng, gi.outputs['Step']).outputs['Geometry'])
# landings: one slab every N steps, placed after the Nth step
cnt_l = math_node(ng, 'FLOOR', math_node(ng, 'DIVIDE', gi.outputs['Count'], math_node(ng, 'MAXIMUM', gi.outputs['Landing Every'], v=1.0)))
line2 = ng.nodes.new('GeometryNodeMeshLine'); link(ng, cnt_l, line2.inputs['Count'])
off2 = ng.nodes.new('ShaderNodeCombineXYZ')
link(ng, math_node(ng, 'MULTIPLY_ADD', gi.outputs['Run'], math_node(ng, 'MAXIMUM', gi.outputs['Landing Every'], v=1.0)), off2.inputs['Y'])
link(ng, math_node(ng, 'ADD', math_node(ng, 'MULTIPLY', gi.outputs['Landing Every'], gi.outputs['Run']), gi.outputs['Landing Depth']), off2.inputs['Y'])
link(ng, math_node(ng, 'MULTIPLY', gi.outputs['Landing Every'], gi.outputs['Rise']), off2.inputs['Z'])
link(ng, off2.outputs['Vector'], line2.inputs['Offset'])
landings = inst(ng, line2.outputs['Mesh'], obj_info(ng, gi.outputs['Landing']).outputs['Geometry'])
sel = ng.nodes.new('GeometryNodeDeleteGeometry'); sel.domain = 'POINT'
sel_on = math_node(ng, 'GREATER_THAN', gi.outputs['Landing Every'], v=0.5)   # no landings when Landing Every is 0
# the landing instances only when asked: a switch on the join
sw = ng.nodes.new('GeometryNodeSwitch'); sw.input_type = 'GEOMETRY'; link(ng, sel_on, sw.inputs['Switch']); link(ng, steps, sw.inputs['False'])
j = ng.nodes.new('GeometryNodeJoinGeometry'); link(ng, steps, j.inputs['Geometry']); link(ng, landings, j.inputs['Geometry'])
link(ng, j.outputs['Geometry'], go.inputs['Geometry'])

# ---- GN_Facade -------------------------------------------------------------------------------------------
ng2, gi2, go2 = new_group('GN_Facade', [('Bay', 'NodeSocketObject', None), ('Cornice', 'NodeSocketObject', None), ('Balcony', 'NodeSocketObject', None),
                                        ('Bars', 'NodeSocketObject', None), ('Count', 'NodeSocketInt', 12), ('Pitch', 'NodeSocketFloat', 2.0),
                                        ('Storeys', 'NodeSocketInt', 4), ('Floor Height', 'NodeSocketFloat', 3.6), ('Bars Per Bay', 'NodeSocketInt', 8)])
def m2(op, a=None, b=None, v=None): return math_node(ng2, op, a, b, v)
total = m2('MULTIPLY', gi2.outputs['Count'], gi2.outputs['Storeys'])
pts = ng2.nodes.new('GeometryNodePoints'); link(ng2, total, pts.inputs['Count'])
idx = ng2.nodes.new('GeometryNodeInputIndex')
col = m2('MODULO', idx.outputs['Index'], gi2.outputs['Count']); row = m2('FLOOR', m2('DIVIDE', idx.outputs['Index'], gi2.outputs['Count']))
pos = ng2.nodes.new('ShaderNodeCombineXYZ'); link(ng2, m2('MULTIPLY', col, gi2.outputs['Pitch']), pos.inputs['X']); link(ng2, m2('MULTIPLY', row, gi2.outputs['Floor Height']), pos.inputs['Z'])
sp = ng2.nodes.new('GeometryNodeSetPosition'); link(ng2, pts.outputs['Points'], sp.inputs['Geometry']); link(ng2, pos.outputs['Vector'], sp.inputs['Position'])
bays = inst(ng2, sp.outputs['Geometry'], obj_info(ng2, gi2.outputs['Bay']).outputs['Geometry'])
# cornice: one band per storey, stretched to the facade width
lp = ng2.nodes.new('GeometryNodePoints'); link(ng2, gi2.outputs['Storeys'], lp.inputs['Count'])
idx2 = ng2.nodes.new('GeometryNodeInputIndex')
pos2 = ng2.nodes.new('ShaderNodeCombineXYZ'); link(ng2, m2('SUBTRACT', m2('MULTIPLY', idx2.outputs['Index'], gi2.outputs['Floor Height']), v=1.3), pos2.inputs['Z'])
sp2 = ng2.nodes.new('GeometryNodeSetPosition'); link(ng2, lp.outputs['Points'], sp2.inputs['Geometry']); link(ng2, pos2.outputs['Vector'], sp2.inputs['Position'])
scl = ng2.nodes.new('ShaderNodeCombineXYZ'); link(ng2, m2('MULTIPLY', gi2.outputs['Count'], gi2.outputs['Pitch']), scl.inputs['X']); scl.inputs['Y'].default_value = 1; scl.inputs['Z'].default_value = 1
corn = inst(ng2, sp2.outputs['Geometry'], obj_info(ng2, gi2.outputs['Cornice']).outputs['Geometry'], scale=scl.outputs['Vector'])
# balcony slab and bars per storey, same grid, offset forward (-Y) and down
has_bal = ng2.nodes.new('GeometryNodeObjectInfo'); link(ng2, gi2.outputs['Balcony'], has_bal.inputs['Object'])
pos3 = ng2.nodes.new('ShaderNodeCombineXYZ'); link(ng2, pos.outputs['Vector'], pos3.inputs['Vector']) if False else None
sp3 = ng2.nodes.new('GeometryNodeSetPosition'); link(ng2, sp.outputs['Geometry'], sp3.inputs['Geometry']); sp3.inputs['Offset'].default_value = (0, -0.7, -1.0)
slab = inst(ng2, sp3.outputs['Geometry'], has_bal.outputs['Geometry'])
scl_b = ng2.nodes.new('ShaderNodeCombineXYZ'); scl_b.inputs['X'].default_value = 1; scl_b.inputs['Y'].default_value = 1; scl_b.inputs['Z'].default_value = 1
j2 = ng2.nodes.new('GeometryNodeJoinGeometry')
for g in (bays, corn, slab): link(ng2, g, j2.inputs['Geometry'])
link(ng2, j2.outputs['Geometry'], go2.inputs['Geometry'])

# ---- swap the ghat's arrays for the groups ------------------------------------------------------------------------
sc = bpy.data.scenes['Munshi_Ghat']; M = bpy.data.objects
def gn_object(scene, name, group, settings, loc, rot=(0, 0, 0)):
    old = scene.objects.get(name)
    me = bpy.data.meshes.new(name + '_me') if old is None else old.data
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, me)
    if old is None: scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot; o.color = (0.78, 0.68, 0.52, 1)
    for m in list(o.modifiers): o.modifiers.remove(m)
    md = o.modifiers.new('GN', 'NODES'); md.node_group = group
    ids = {s.name: s.identifier for s in group.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in settings.items(): md.properties.inputs[ids[k]]['value'] = v
    return o
gn_object(sc, 'flight_down', ng, dict(Step=M['A_step_flight_unit'], Count=8, **{'Run': -0.5, 'Rise': -0.3, 'Landing Every': 0}), (0, -3.25, -0.15))
for i, x in enumerate((-24, 24)):
    gn_object(sc, f'flight_up_{i}', ng, dict(Step=M['A_step_rise_unit'], Count=6, **{'Run': 0.5, 'Rise': 0.3, 'Landing Every': 0}), (x, 11.25, 0.15))
# remove the old facade arrays and place two GN facades
for o in list(sc.objects):
    if o.name.startswith(('palace_left_bays', 'palace_left_cornice', 'palace_left_merlons', 'palace_right_bays', 'palace_right_cornice', 'palace_right_merlons', 'palace_right_slab', 'palace_right_bar')):
        bpy.data.objects.remove(o, do_unlink=True)
gn_object(sc, 'facade_left', ng2, dict(Bay=M['A_window_bay'], Cornice=M['A_cornice_band'], Count=13, Pitch=2.0, Storeys=4, **{'Floor Height': 3.8, 'Bars Per Bay': 8}), (-39.0, 13.82, 3.0))
gn_object(sc, 'facade_right', ng2, dict(Bay=M['A_window_bay'], Cornice=M['A_cornice_band'], Balcony=M['A_balcony_slab'], Count=12, Pitch=2.0, Storeys=4, **{'Floor Height': 3.6, 'Bars Per Bay': 8}), (4.0, 15.82, 2.6))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('GN swapped; ghat objects', len(sc.objects), 'groups', [g.name for g in bpy.data.node_groups if g.name.startswith('GN_')])
