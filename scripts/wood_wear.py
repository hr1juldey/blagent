"""Geometry-level wear on the wood: the silhouette (the owner's word, 29 Dec 2026: it still shows perfect because of the
silhouette; the reference frames show fibres exposed, ends checked, arrises gone).

The material already carries the weathering (bleach, valleys, algae, checks, damp, polish). What it cannot do is change the
outline. So each wood member gets, at the end of its stack, a small Geometry Nodes group 'BL_WoodWear' that moves the
EXISTING vertices: a fine noise along the normals (the plane is no longer a plane), and at the board ends a stretched noise
along the grain (checks opening between the fibres). Members with too few vertices to carry a 1 mm wave (the posts, decks,
floor masses at 218 vertices; the ridge beams and doors at 8 to 64) get a simple subdivision first (no smoothing, no new
silhouette) and the boxes a 5 mm bevel so the arris is a worn round instead of a line. Faces added stay in the thousands.

    PYTHONPATH=src .venv/bin/python scripts/wood_wear.py out/room/lab/materials_v44.blend
"""
import os, sys
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1]
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']
name = 'BL_WoodWear'
ng = bpy.data.node_groups.get(name) or bpy.data.node_groups.new(name, 'GeometryNodeTree')
if name in bpy.data.node_groups: bpy.data.node_groups.remove(bpy.data.node_groups[name]); ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
for nm, st, dv in (('Amp mm', 'NodeSocketFloat', 1.2), ('Warp mm', 'NodeSocketFloat', 4.0), ('Warp Scale', 'NodeSocketFloat', 4.0), ('Grain', 'NodeSocketInt', 0), ('End Zone m', 'NodeSocketFloat', 0.06), ('End Amp mm', 'NodeSocketFloat', 3.0), ('Scale', 'NodeSocketFloat', 28.0), ('Splinters', 'NodeSocketFloat', 1.0), ('Splinter Len mm', 'NodeSocketFloat', 30.0)):
    s = ng.interface.new_socket(name=nm, in_out='INPUT', socket_type=st); s.default_value = dv
s = [x for x in ng.interface.items_tree if x.name == 'Grain'][0]; s.description = '0 x, 1 y, 2 z: the fibre direction; checks open across it at the ends'
N = ng.nodes; L = ng.links
gin = N.new('NodeGroupInput'); gout = N.new('NodeGroupOutput')
pos = N.new('GeometryNodeInputPosition'); nrm = N.new('GeometryNodeInputNormal')
def math(op, a=None, b=None, v=None, c=None, vc=None):
    n = N.new('ShaderNodeMath'); n.operation = op
    if a is not None: L.new(a, n.inputs[0])
    elif v is not None: n.inputs[0].default_value = v
    if b is not None and hasattr(b, 'links'): L.new(b, n.inputs[1])
    elif b is not None: n.inputs[1].default_value = b
    if c is not None: L.new(c, n.inputs[2])
    elif vc is not None: n.inputs[2].default_value = vc
    return n.outputs[0]
def vmath(op, a=None, b=None, v=None):
    n = N.new('ShaderNodeVectorMath'); n.operation = op
    if a is not None: L.new(a, n.inputs[0])
    if v is not None: n.inputs[1].default_value = v
    elif b is not None: L.new(b, n.inputs[1])
    return n.outputs['Vector'] if op in ('MULTIPLY', 'ADD', 'SCALE') else n.outputs[0]
def noise(vec, scale, detail=6.0, rough=0.65):
    n = N.new('ShaderNodeTexNoise'); n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
    if hasattr(scale, 'links'): L.new(scale, n.inputs['Scale'])
    else: n.inputs['Scale'].default_value = scale
    L.new(vec, n.inputs['Vector']); return n.outputs['Fac']
def mapr(val, a, b, c, d):
    n = N.new('ShaderNodeMapRange'); L.new(val, n.inputs['Value'])
    for sock, v in (('From Min', a), ('From Max', b), ('To Min', c), ('To Max', d)):
        if hasattr(v, 'links'): L.new(v, n.inputs[sock])
        else: n.inputs[sock].default_value = v
    return n.outputs['Result']
# the plane is no longer a plane: signed fine noise along the normal
fine = noise(pos.outputs['Position'], gin.outputs['Scale'], 8.0, 0.7)
fine_s = math('MULTIPLY', math('MULTIPLY_ADD', fine, math('MULTIPLY', gin.outputs['Amp mm'], 0.004), vc=-math('MULTIPLY', gin.outputs['Amp mm'], 0.002)), 1.0) if False else None
# signed: (noise - 0.5) x amp x 2 in metres
amp2 = math('MULTIPLY', gin.outputs['Amp mm'], 0.004); half = math('MULTIPLY', gin.outputs['Amp mm'], 0.002)
fine_s = math('MULTIPLY_ADD', fine, amp2, vc=0.0); fine_s = math('SUBTRACT', fine_s, half)
off1 = vmath('SCALE', nrm.outputs['Normal'], None); L.new(fine_s, off1.node.inputs['Scale']) if False else None
sc1 = N.new('ShaderNodeVectorMath'); sc1.operation = 'SCALE'; L.new(nrm.outputs['Normal'], sc1.inputs[0]); L.new(fine_s, sc1.inputs['Scale'])
# the ends: the fibre direction's bounding box ends, a stretched noise across the fibres, grooves opening
sep = N.new('ShaderNodeSeparateXYZ'); L.new(pos.outputs['Position'], sep.inputs[0])
bb = N.new('GeometryNodeBoundBox'); L.new(gin.outputs['Geometry'], bb.inputs['Geometry'])
bmin = N.new('ShaderNodeSeparateXYZ'); L.new(bb.outputs['Min'], bmin.inputs[0]); bmax = N.new('ShaderNodeSeparateXYZ'); L.new(bb.outputs['Max'], bmax.inputs[0])
def axis(lo, hi):
    # distance of each vertex to the nearest end along the grain axis (chosen by the Grain switch)
    outs = []
    for i in range(3):
        d1 = math('ABSOLUTE', math('SUBTRACT', sep.outputs[i], bmin.outputs[i])); d2 = math('ABSOLUTE', math('SUBTRACT', bmax.outputs[i], sep.outputs[i]))
        outs.append(math('MINIMUM', d1, d2))
    idx = N.new('FunctionNodeCompare'); idx.operation = 'EQUAL'; L.new(gin.outputs['Grain'], idx.inputs['A'])
    chain = outs[0]
    for i in (1, 2):
        idx.inputs['B'].default_value = i; sw = N.new('GeometryNodeSwitch'); sw.input_type = 'FLOAT'; L.new(idx.outputs['Result'], sw.inputs['Switch']); L.new(chain, sw.inputs['False']); L.new(outs[i], sw.inputs['True']); chain = sw.outputs[0]
    return chain
dend = axis(bmin, bmax)
endmask = mapr(dend, 0.0, gin.outputs['End Zone m'], 1.0, 0.0)
stretch = N.new('ShaderNodeCombineXYZ')
gs = N.new('ShaderNodeCombineXYZ'); L.new(gin.outputs['Grain'], gs.inputs['X'])
# across = 60/m, along = 1.5/m: the fibre grooves run with the grain
mulv = N.new('ShaderNodeVectorMath'); mulv.operation = 'MULTIPLY'; L.new(pos.outputs['Position'], mulv.inputs[0])
along = N.new('ShaderNodeCombineXYZ')
for ax in range(3):
    cmp_ = N.new('FunctionNodeCompare'); cmp_.operation = 'EQUAL'; L.new(gin.outputs['Grain'], cmp_.inputs['A']); cmp_.inputs['B'].default_value = ax
    sw = N.new('GeometryNodeSwitch'); sw.input_type = 'FLOAT'; L.new(cmp_.outputs['Result'], sw.inputs['Switch']); sw.inputs['False'].default_value = 60.0; sw.inputs['True'].default_value = 1.5
    L.new(sw.outputs[0], [along.inputs['X'], along.inputs['Y'], along.inputs['Z']][ax])
L.new(along.outputs['Vector'], mulv.inputs[1])
groove = noise(mulv.outputs['Vector'], 1.0, 4.0, 0.6)
gamp2 = math('MULTIPLY', gin.outputs['End Amp mm'], 0.004); ghalf = math('MULTIPLY', gin.outputs['End Amp mm'], 0.002)
groove_s = math('SUBTRACT', math('MULTIPLY_ADD', groove, gamp2, vc=0.0), ghalf); groove_s = math('MULTIPLY', groove_s, endmask)
sc2 = N.new('ShaderNodeVectorMath'); sc2.operation = 'SCALE'; L.new(nrm.outputs['Normal'], sc2.inputs[0]); L.new(groove_s, sc2.inputs['Scale'])
warp = noise(pos.outputs['Position'], gin.outputs['Warp Scale'], 3.0, 0.5)
wamp2 = math('MULTIPLY', gin.outputs['Warp mm'], 0.004); whalf = math('MULTIPLY', gin.outputs['Warp mm'], 0.002)
warp_s = math('SUBTRACT', math('MULTIPLY_ADD', warp, wamp2, vc=0.0), whalf)
sc3 = N.new('ShaderNodeVectorMath'); sc3.operation = 'SCALE'; L.new(nrm.outputs['Normal'], sc3.inputs[0]); L.new(warp_s, sc3.inputs['Scale'])
total = N.new('ShaderNodeVectorMath'); total.operation = 'ADD'; L.new(sc1.outputs['Vector'], total.inputs[0]); L.new(sc2.outputs['Vector'], total.inputs[1])
total2 = N.new('ShaderNodeVectorMath'); total2.operation = 'ADD'; L.new(total.outputs['Vector'], total2.inputs[0]); L.new(sc3.outputs['Vector'], total2.inputs[1])
sp = N.new('GeometryNodeSetPosition'); L.new(gin.outputs['Geometry'], sp.inputs['Geometry']); L.new(total2.outputs['Vector'], sp.inputs['Offset'])
# fibres that tore out of the ends: a few wedges per end, distributed on the end-zone faces with a minimum spacing,
# each aligned to the end face's normal (outward along the grain) with a random tilt (instances: cheap)
spl_noise = noise(pos.outputs['Position'], 90.0, 4.0, 0.6)
dp = N.new('GeometryNodeDistributePointsOnFaces'); dp.distribute_method = 'POISSON'; dp.inputs['Distance Min'].default_value = 0.025; dp.inputs['Density Max'].default_value = 60.0
L.new(sp.outputs['Geometry'], dp.inputs['Mesh'])
selc = N.new('FunctionNodeCompare'); selc.operation = 'GREATER_THAN'
L.new(math('MULTIPLY', endmask, spl_noise), selc.inputs['A']); selc.inputs['B'].default_value = 0.3
L.new(selc.outputs['Result'], dp.inputs['Selection'])
cone = N.new('GeometryNodeMeshCone'); cone.inputs['Vertices'].default_value = 3; cone.inputs['Radius Top'].default_value = 0.0005; cone.inputs['Radius Bottom'].default_value = 0.003
L.new(math('MULTIPLY', gin.outputs['Splinter Len mm'], 0.001), cone.inputs['Depth'])
iop = N.new('GeometryNodeInstanceOnPoints'); L.new(dp.outputs['Points'], iop.inputs['Points']); L.new(cone.outputs['Mesh'], iop.inputs['Instance'])
align = N.new('FunctionNodeAlignEulerToVector'); align.axis = 'Z'; L.new(dp.outputs['Normal'], align.inputs['Vector'])
rs = N.new('FunctionNodeRandomValue'); rs.data_type = 'FLOAT_VECTOR'; rs.inputs['Min'].default_value = (-0.3, -0.3, -3.14); rs.inputs['Max'].default_value = (0.3, 0.3, 3.14)
radd = N.new('ShaderNodeVectorMath'); radd.operation = 'ADD'; L.new(align.outputs['Rotation'], radd.inputs[0]); L.new(rs.outputs['Value'], radd.inputs[1]); L.new(radd.outputs['Vector'], iop.inputs['Rotation'])
sc = N.new('FunctionNodeRandomValue'); sc.data_type = 'FLOAT'; sc.inputs['Min'].default_value = 0.4; sc.inputs['Max'].default_value = 1.3
L.new(sc.outputs['Value'], iop.inputs['Scale'])
join = N.new('GeometryNodeJoinGeometry'); L.new(sp.outputs['Geometry'], join.inputs['Geometry']); L.new(iop.outputs['Instances'], join.inputs['Geometry'])
L.new(join.outputs['Geometry'], gout.inputs['Geometry'])
for n in N: n.location = (n.location.x if n.location.x else 0, 0)
N['Group Input'].location = (-900, 0); N['Group Output'].location = (700, 0)

PLAN = {  # object: (grain axis, simple subdivision levels, bevel mm or None, amp mm, end amp mm, warp mm)
    'steps': (0, 0, 8.0, 2.0, 4.0, 12.0), 'post1': (2, 2, None, 2.0, 0.0, 10.0), 'post2': (2, 2, None, 2.0, 0.0, 10.0), 'post3': (2, 2, None, 2.0, 0.0, 10.0),
    'porch_deck': (0, 2, None, 2.0, 4.0, 10.0), 'side_deck': (0, 2, None, 2.0, 4.0, 10.0), 'floor_long': (0, 2, None, 1.5, 0.0, 6.0), 'floor_tall': (0, 2, None, 1.5, 0.0, 6.0), 'floor_upper': (0, 2, None, 1.5, 0.0, 6.0),
    'P_plank_porch_deck_f5': (0, 0, None, 1.2, 0.0, 5.0), 'P_plank_side_deck_f5': (0, 0, None, 1.2, 0.0, 5.0), 'P_plank_floor_long': (0, 0, None, 1.0, 0.0, 4.0), 'P_plank_floor_tall': (0, 0, None, 1.0, 0.0, 4.0), 'P_plank_floor_upper': (0, 0, None, 1.0, 0.0, 4.0),
    'P_ridge_long_roof_A': (0, 3, 8.0, 2.0, 0.0, 8.0), 'P_ridge_long_roof_B': (0, 3, 8.0, 2.0, 0.0, 8.0), 'P_ridge_tall_roof_A': (1, 3, 8.0, 2.0, 0.0, 8.0), 'P_ridge_tall_roof_B': (1, 3, 8.0, 2.0, 0.0, 8.0),
    'P_door_long': (2, 3, 8.0, 1.5, 0.0, 6.0), 'P_door_tall': (2, 3, 8.0, 1.5, 0.0, 6.0),
}
faces_before = 0
for oname, (grain, subdiv, bevel, amp, eamp, warp) in PLAN.items():
    o = scn.objects.get(oname)
    if o is None: continue
    for m in [m for m in o.modifiers if m.name in ('WW sub', 'WW bev', 'WW wear')]: o.modifiers.remove(m)
    if bevel is not None and not any(m.type == 'BEVEL' for m in o.modifiers):
        b = o.modifiers.new('WW bev', 'BEVEL'); b.width = bevel / 1000.0; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = 0.6
    if subdiv:
        sd = o.modifiers.new('WW sub', 'SUBSURF'); sd.subdivision_type = 'SIMPLE'; sd.levels = subdiv; sd.render_levels = subdiv
    w = o.modifiers.new('WW wear', 'NODES'); w.node_group = ng
    ids = {s.name: s.identifier for s in ng.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in (('Grain', grain), ('Amp mm', amp), ('End Amp mm', eamp), ('Warp mm', warp), ('Warp Scale', 3.0 if subdiv or oname == 'steps' else 8.0)):
        w.properties.inputs[ids[k]]['value'] = v
    o.update_tag()
scn.frame_set(120); dg = bpy.context.evaluated_depsgraph_get(); tot = 0
for oname in PLAN:
    o = scn.objects.get(oname)
    if o is None: continue
    ev = o.evaluated_get(dg); me = ev.to_mesh(); tot += len(me.polygons); ev.to_mesh_clear()
print('WEAR applied to', len([o for o in PLAN if scn.objects.get(o)]), 'wood members | their evaluated faces now', tot, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('WEAR saved', path, flush=True)