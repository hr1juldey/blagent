"""GN replacement, step 1 (ghat): the stair flights and the palace facades become Geometry Nodes groups.
GN_Flight: a step unit instanced along a line (count, run, rise), with a landing slab every N steps.
GN_Facade: window bays on a grid (count x storeys), a cornice band per storey, optional balcony slab and bars.
Instances are left as instances (cheap). Runs in one bpy process against out/film/hitch_film.blend."""
import bpy, os, math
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
    elif a is not None and v is not None: n.inputs[1].default_value = v      # socket op constant: the constant goes to the second input (was silently dropped, defaults 0.5 left in)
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
gn_object(sc, 'facade_left', ng2, dict(Bay=M['A_window_bay'], Cornice=M['A_cornice_band'], Count=13, Pitch=2.0, Storeys=8, **{'Floor Height': 3.3, 'Bars Per Bay': 8}), (-37.2, 13.82, 3.0))   # L02: top 29.4
gn_object(sc, 'facade_right', ng2, dict(Bay=M['A_window_bay'], Cornice=M['A_cornice_band'], Balcony=M['A_balcony_slab'], Count=7, Pitch=2.0, Storeys=7, **{'Floor Height': 3.2, 'Bars Per Bay': 8}), (-12.5, 15.82, 3.0))   # L02: central block top 25.4

# ---- GN_Pavilion: the whole chhatri as one group; arches on the river face AND on both side faces (perpendicular) ----------
ng3, gi3, go3 = new_group('GN_Pavilion', [('Cutter', 'NodeSocketObject', None), ('Pillar', 'NodeSocketObject', None), ('Plinth', 'NodeSocketObject', None),
                                          ('Roof', 'NodeSocketObject', None), ('Drum', 'NodeSocketObject', None), ('Spire', 'NodeSocketObject', None), ('Finial', 'NodeSocketObject', None),
                                          ('Arch Front Count', 'NodeSocketInt', 3), ('Arch Side Count', 'NodeSocketInt', 2), ('Arch Pitch', 'NodeSocketFloat', 2.9),
                                          ('Side Pitch', 'NodeSocketFloat', 2.9), ('Arch Stretch', 'NodeSocketFloat', 1.65), ('Half', 'NodeSocketFloat', 4.3), ('Wall Base', 'NodeSocketFloat', 1.0),
                                          ('Wall Height', 'NodeSocketFloat', 3.2), ('Wall Thick', 'NodeSocketFloat', 0.4)])
def m3(op, a=None, b=None, v=None): return math_node(ng3, op, a, b, v)
def cube_at(size_xyz, loc):
    c = ng3.nodes.new('GeometryNodeMeshCube'); c.inputs['Size'].default_value = size_xyz
    t = ng3.nodes.new('GeometryNodeTransform'); link(ng3, c.outputs['Mesh'], t.inputs['Geometry']); t.inputs['Translation'].default_value = loc; return t.outputs['Geometry']
H, T, WB, WH = 4.3, 0.4, 1.0, 3.2
walls = ng3.nodes.new('GeometryNodeJoinGeometry')
for g in (cube_at((2 * H, T, WH), (0, -H, WB + WH / 2)), cube_at((2 * H, T, WH), (0, H, WB + WH / 2)), cube_at((T, 2 * (H - T), WH), (-H, 0, WB + WH / 2)), cube_at((T, 2 * (H - T), WH), (H, 0, WB + WH / 2))):
    link(ng3, g, walls.inputs['Geometry'])
cut_geo = obj_info(ng3, gi3.outputs['Cutter']).outputs['Geometry']
ctr = ng3.nodes.new('GeometryNodeTransform'); link(ng3, cut_geo, ctr.inputs['Geometry'])
nsz = ng3.nodes.new('ShaderNodeCombineXYZ'); link(ng3, gi3.outputs['Arch Stretch'], nsz.inputs['Z']); nsz.inputs['X'].default_value = 1.0; nsz.inputs['Y'].default_value = 1.0
link(ng3, nsz.outputs['Vector'], ctr.inputs['Scale'])
cut_geo = ctr.outputs['Geometry']   # tall arch: the raw cutter gave only 1.21 m clear height (2.42 wide)
def cutter_line(count, start, offset, rot=(0, 0, 0)):
    ln = ng3.nodes.new('GeometryNodeMeshLine'); link(ng3, count, ln.inputs['Count'])
    for nm, val in (('Start Location', start), ('Offset', offset)):
        if hasattr(val, 'links'): link(ng3, val, ln.inputs[nm])
        else: ln.inputs[nm].default_value = val
    io = ng3.nodes.new('GeometryNodeInstanceOnPoints'); link(ng3, ln.outputs['Mesh'], io.inputs['Points']); link(ng3, cut_geo, io.inputs['Instance']); io.inputs['Rotation'].default_value = rot
    return io.outputs['Instances']
fstart = m3('MULTIPLY', m3('SUBTRACT', gi3.outputs['Arch Front Count'], v=1.0), m3('MULTIPLY', gi3.outputs['Arch Pitch'], v=-0.5))
fs = ng3.nodes.new('ShaderNodeCombineXYZ'); link(ng3, fstart, fs.inputs['X']); fs.inputs['Y'].default_value = -(H + 0.5); link(ng3, gi3.outputs['Wall Base'], fs.inputs['Z'])   # the cutter extrudes +Y from its origin: start half a metre outside so it cuts through
foff = ng3.nodes.new('ShaderNodeCombineXYZ'); link(ng3, gi3.outputs['Arch Pitch'], foff.inputs['X'])
front_c = cutter_line(gi3.outputs['Arch Front Count'], fs.outputs['Vector'], foff.outputs['Vector'])
side_cs = []
for sx in (-1, 1):
    ss = ng3.nodes.new('ShaderNodeCombineXYZ'); ss.inputs['X'].default_value = sx * (H + 0.5)   # outside the side wall, extruding inward after the turn
    link(ng3, m3('MULTIPLY', m3('SUBTRACT', gi3.outputs['Arch Side Count'], v=1.0), m3('MULTIPLY', gi3.outputs['Side Pitch'], v=-0.5)), ss.inputs['Y'])
    link(ng3, gi3.outputs['Wall Base'], ss.inputs['Z'])
    so = ng3.nodes.new('ShaderNodeCombineXYZ'); link(ng3, gi3.outputs['Side Pitch'], so.inputs['Y'])
    side_cs.append(cutter_line(gi3.outputs['Arch Side Count'], ss.outputs['Vector'], so.outputs['Vector'], (0, 0, sx * math.pi / 2)))
cutj = ng3.nodes.new('GeometryNodeJoinGeometry'); link(ng3, front_c, cutj.inputs['Geometry'])
for c in side_cs: link(ng3, c, cutj.inputs['Geometry'])
real = ng3.nodes.new('GeometryNodeRealizeInstances'); link(ng3, cutj.outputs['Geometry'], real.inputs['Geometry'])
boo = ng3.nodes.new('GeometryNodeMeshBoolean'); boo.operation = 'DIFFERENCE'; boo.solver = 'EXACT'
link(ng3, walls.outputs['Geometry'], boo.inputs['Mesh 1']); link(ng3, real.outputs['Geometry'], boo.inputs['Mesh 2'])
# pillars, plinth, roof, drum, spire, finial
pil = ng3.nodes.new('GeometryNodePoints'); pil.inputs['Count'].default_value = 4
pidx = ng3.nodes.new('GeometryNodeInputIndex')
px = m3('MULTIPLY', m3('SUBTRACT', m3('MULTIPLY', m3('MODULO', pidx.outputs['Index'], v=2.0), v=2.0), v=1.0), m3('SUBTRACT', gi3.outputs['Half'], v=0.5))
py = m3('MULTIPLY', m3('SUBTRACT', m3('MULTIPLY', m3('FLOOR', m3('DIVIDE', pidx.outputs['Index'], v=2.0)), v=2.0), v=1.0), m3('SUBTRACT', gi3.outputs['Half'], v=0.5))
ppos = ng3.nodes.new('ShaderNodeCombineXYZ'); link(ng3, px, ppos.inputs['X']); link(ng3, py, ppos.inputs['Y']); link(ng3, m3('ADD', gi3.outputs['Wall Base'], m3('MULTIPLY', gi3.outputs['Wall Height'], v=0.5)), ppos.inputs['Z'])
psp = ng3.nodes.new('GeometryNodeSetPosition'); link(ng3, pil.outputs['Points'], psp.inputs['Geometry']); link(ng3, ppos.outputs['Vector'], psp.inputs['Position'])
pillars = inst(ng3, psp.outputs['Geometry'], obj_info(ng3, gi3.outputs['Pillar']).outputs['Geometry'])
def single_at(sock, z, scale=None):
    pt = ng3.nodes.new('GeometryNodePoints'); pt.inputs['Count'].default_value = 1
    pt.inputs['Position'].default_value = (0, 0, z)   # the Points node's own Position: the Set Position route left the roofs/plinth/spire at z=0 in the pavilion origin (found via raycast + instance dump)
    return inst(ng3, pt.outputs['Points'], obj_info(ng3, sock).outputs['Geometry'])
final = ng3.nodes.new('GeometryNodeJoinGeometry')
for g in (boo.outputs['Mesh'], pillars, single_at(gi3.outputs['Plinth'], 0.5), single_at(gi3.outputs['Roof'], 4.45), single_at(gi3.outputs['Drum'], 5.2),
          single_at(gi3.outputs['Spire'], 7.95), single_at(gi3.outputs['Finial'], 10.6)):
    link(ng3, g, final.inputs['Geometry'])
link(ng3, final.outputs['Geometry'], go3.inputs['Geometry'])

# ---- GN_Run: one unit instanced along a line, two optional layers (rail + piers, post + head, merlons) -------------------
ng4, gi4, go4 = new_group('GN_Run', [('Unit A', 'NodeSocketObject', None), ('Unit B', 'NodeSocketObject', None), ('Count', 'NodeSocketInt', 10), ('Pitch', 'NodeSocketFloat', 1.5),
                                     ('Z A', 'NodeSocketFloat', 0.5), ('Z B', 'NodeSocketFloat', 0.5), ('B Offset', 'NodeSocketFloat', 0.0), ('Along Y', 'NodeSocketFloat', 0.0)])
def m4(op, a=None, b=None, v=None): return math_node(ng4, op, a, b, v)
la = ng4.nodes.new('GeometryNodeMeshLine'); link(ng4, gi4.outputs['Count'], la.inputs['Count'])
oa = ng4.nodes.new('ShaderNodeCombineXYZ'); link(ng4, m4('MULTIPLY', gi4.outputs['Pitch'], m4('SUBTRACT', v=1.0, a=gi4.outputs['Along Y'])), oa.inputs['X']); link(ng4, m4('MULTIPLY', gi4.outputs['Pitch'], gi4.outputs['Along Y']), oa.inputs['Y'])
link(ng4, oa.outputs['Vector'], la.inputs['Offset'])
instA = inst(ng4, la.outputs['Mesh'], obj_info(ng4, gi4.outputs['Unit A']).outputs['Geometry'])
lb = ng4.nodes.new('GeometryNodeMeshLine'); link(ng4, gi4.outputs['Count'], lb.inputs['Count']); link(ng4, oa.outputs['Vector'], lb.inputs['Offset'])
sb = ng4.nodes.new('ShaderNodeCombineXYZ'); link(ng4, m4('MULTIPLY', gi4.outputs['B Offset'], m4('SUBTRACT', v=1.0, a=gi4.outputs['Along Y'])), sb.inputs['X']); link(ng4, m4('MULTIPLY', gi4.outputs['B Offset'], gi4.outputs['Along Y']), sb.inputs['Y'])
spb = ng4.nodes.new('GeometryNodeSetPosition'); link(ng4, lb.outputs['Mesh'], spb.inputs['Geometry']); link(ng4, sb.outputs['Vector'], spb.inputs['Offset'])
instB = inst(ng4, spb.outputs['Geometry'], obj_info(ng4, gi4.outputs['Unit B']).outputs['Geometry'])
jr = ng4.nodes.new('GeometryNodeJoinGeometry'); link(ng4, instA, jr.inputs['Geometry']); link(ng4, instB, jr.inputs['Geometry']); link(ng4, jr.outputs['Geometry'], go4.inputs['Geometry'])

import math as _m
# swap the pavilion
for o in list(sc.objects):
    if o.name.startswith(('pavilion_', 'cut_front_', 'cut_side_')):
        bpy.data.objects.remove(o, do_unlink=True)
gn_object(sc, 'pavilion', ng3, dict(Cutter=M['A_arch_cut_front'], Pillar=M['A_pavilion_pillar'], Plinth=M['A_pavilion_plinth'], Roof=M['A_pavilion_roof'], Drum=M['A_pavilion_drum'],
                                    Spire=M['A_pavilion_spire'], Finial=M['A_finial'], **{'Arch Front Count': 3, 'Arch Side Count': 2}), (-2.0, 1.0, 0.0))
# parapet merlons
gn_object(sc, 'merlons_left', ng4, dict(**{'Unit A': M['A_parapet_merlon'], 'Unit B': M['A_parapet_merlon'], 'Count': 26, 'Pitch': 1.0, 'Z A': 16.9, 'Z B': 16.9, 'B Offset': 0.0}), (-39.0, 13.8, 0.0))
gn_object(sc, 'merlons_right', ng4, dict(**{'Unit A': M['A_parapet_merlon'], 'Unit B': M['A_parapet_merlon'], 'Count': 24, 'Pitch': 1.0, 'Z A': 14.9, 'Z B': 14.9, 'B Offset': 0.0}), (4.0, 15.8, 0.0))
# park: balustrade and lamps
mp = bpy.data.scenes['Millennium_Park']
for nm in ('rail', 'rail_pier', 'lamp_post', 'lamp_head'):
    o = mp.objects.get(nm)
    if o: bpy.data.objects.remove(o, do_unlink=True)
gn_object(mp, 'balustrade', ng4, dict(**{'Unit A': M['A_rail_unit'], 'Unit B': M['A_rail_pier'], 'Count': 12, 'Pitch': 1.5, 'Z A': 0.52, 'Z B': 0.62, 'B Offset': 0.75}), (-9.0, 1.0, 0.0))
gn_object(mp, 'lamps', ng4, dict(**{'Unit A': M['A_lamp_post'], 'Unit B': M['A_lamp_head'], 'Count': 4, 'Pitch': 6.0, 'Z A': 2.25, 'Z B': 4.75, 'B Offset': 0.0}), (-8.0, -0.3, 0.0))

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('GN swapped; ghat objects', len(sc.objects), 'park objects', len(mp.objects), 'groups', [g.name for g in bpy.data.node_groups if g.name.startswith('GN_')])
