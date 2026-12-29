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
for nm, st, dv in (('Amp mm', 'NodeSocketFloat', 1.2), ('Warp mm', 'NodeSocketFloat', 4.0), ('Warp Scale', 'NodeSocketFloat', 4.0), ('Grain', 'NodeSocketInt', 0), ('End Zone m', 'NodeSocketFloat', 0.06), ('End Amp mm', 'NodeSocketFloat', 3.0), ('Scale', 'NodeSocketFloat', 28.0), ('Splinters', 'NodeSocketFloat', 1.0), ('Splinter Len mm', 'NodeSocketFloat', 30.0), ('Material', 'NodeSocketMaterial', None), ('Moss', 'NodeSocketFloat', 1.0), ('Moss Zone m', 'NodeSocketFloat', 0.55), ('Moss Material', 'NodeSocketMaterial', None)):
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
# torn ends (owner, 30 Dec): where fibres tore out of an end. Static, nothing of the timeline. The end zone becomes a closed
# cap; the cap goes to an SDF grid (5 mm voxels); wedge cutters carrying grain-stretched noise are booleaned out of it
# (SDF booleans never fail); a fillet rounds the torn lips the way weather does; back to a mesh, joined with the body
# under a 2 cm overlap that hides the seam. Thin wedges stand around each notch as instances (the fibres still attached).
# Cost: about 3k faces a cap; the materials use object coordinates, so no UV is lost.
def cmp(sa, op, vb):
    c = N.new('FunctionNodeCompare'); c.operation = op; L.new(sa, c.inputs['A']); c.inputs['B'].default_value = vb; return c.outputs['Result']
def grain_factor(g, on, off):
    sws = []
    for i in range(3):
        s = N.new('GeometryNodeSwitch'); s.input_type = 'FLOAT'; L.new(cmp(g, 'EQUAL', i), s.inputs['Switch']); s.inputs['True'].default_value = on; s.inputs['False'].default_value = off; sws.append(s)
    v = N.new('ShaderNodeCombineXYZ'); [L.new(s.outputs[0], v.inputs[i]) for i, s in enumerate(sws)]; return v
spl_noise = noise(pos.outputs['Position'], 90.0, 4.0, 0.6)
capm = mapr(dend, 0.0, math('ADD', gin.outputs['End Zone m'], 0.02), 1.0, 0.0)
# the cut only when the end zone is set: with End Zone 0 the mask divided by zero, the body selection came out empty and the
# floorboards kept only their 1 cm caps (a huge gap, the board floating: owner's viewport, 30 Dec)
_ezen = cmp(gin.outputs['End Zone m'], 'GREATER_THAN', 0.001)
_cap_on = math('MULTIPLY', cmp(capm, 'GREATER_THAN', 0.5), _ezen)
_ezen_inv = N.new('FunctionNodeCompare'); _ezen_inv.operation = 'GREATER_THAN'; L.new(math('SUBTRACT', b=_ezen, v=1.0), _ezen_inv.inputs['A']); _ezen_inv.inputs['B'].default_value = 0.5
_body_on = N.new('FunctionNodeCompare'); _body_on.operation = 'GREATER_THAN'; L.new(math('MAXIMUM', cmp(endmask, 'LESS_THAN', 0.5), _ezen_inv.outputs['Result']), _body_on.inputs['A']); _body_on.inputs['B'].default_value = 0.5
sep_cap = N.new('GeometryNodeSeparateGeometry'); sep_cap.domain = 'POINT'; L.new(sp.outputs['Geometry'], sep_cap.inputs['Geometry']); L.new(cmp(_cap_on, 'GREATER_THAN', 0.5), sep_cap.inputs['Selection'])
sep_body = N.new('GeometryNodeSeparateGeometry'); sep_body.domain = 'POINT'; L.new(sp.outputs['Geometry'], sep_body.inputs['Geometry']); L.new(_body_on.outputs['Result'], sep_body.inputs['Selection'])
# close the body's cut (the body was open at the end-zone plane: boundary edges = non-manifold, owner 30 Dec found the floorboards)
_bedge = N.new('GeometryNodeInputMeshEdgeNeighbors'); _bm2c = N.new('GeometryNodeMeshToCurve'); L.new(sep_body.outputs['Selection'], _bm2c.inputs['Mesh']); L.new(cmp(_bedge.outputs['Face Count'], 'EQUAL', 1), _bm2c.inputs['Selection'])
_bfill = N.new('GeometryNodeFillCurve'); L.new(_bm2c.outputs['Curve'], _bfill.inputs['Curve'])
_bodyj = N.new('GeometryNodeJoinGeometry'); L.new(sep_body.outputs['Selection'], _bodyj.inputs['Geometry']); L.new(_bfill.outputs['Mesh'], _bodyj.inputs['Geometry'])
_mrg = N.new('GeometryNodeMergeByDistance'); L.new(_bodyj.outputs['Geometry'], _mrg.inputs['Geometry']); _mrg.inputs['Distance'].default_value = 0.00002   # weld the closing wall: exact-position copies, 0.02 mm is enough; 0.2 mm collapsed bevel vertices (P_door 2043 non-manifold, 30 Dec)
# only weld when there is a cut: on a member with no cut the merge collapsed beveled corners (doors, floors)
_swm = N.new('GeometryNodeSwitch'); _swm.input_type = 'GEOMETRY'; L.new(_ezen, _swm.inputs['Switch']); L.new(sep_body.outputs['Selection'], _swm.inputs['False']); L.new(_mrg.outputs['Geometry'], _swm.inputs['True'])
_body_closed = _swm.outputs[0]
bedge = N.new('GeometryNodeInputMeshEdgeNeighbors'); m2c = N.new('GeometryNodeMeshToCurve'); L.new(sep_cap.outputs['Selection'], m2c.inputs['Mesh']); L.new(cmp(bedge.outputs['Face Count'], 'EQUAL', 1), m2c.inputs['Selection'])
fill = N.new('GeometryNodeFillCurve'); L.new(m2c.outputs['Curve'], fill.inputs['Curve'])
capj = N.new('GeometryNodeJoinGeometry'); L.new(sep_cap.outputs['Selection'], capj.inputs['Geometry']); L.new(fill.outputs['Mesh'], capj.inputs['Geometry'])
sdf1 = N.new('GeometryNodeMeshToSDFGrid'); L.new(capj.outputs['Geometry'], sdf1.inputs['Mesh']); sdf1.inputs['Voxel Size'].default_value = 0.005; sdf1.inputs['Band Width'].default_value = 4
# the cutters: wedges at the extreme end face, their sides ruffled by noise stretched along the grain, sunk 2 cm in
dpn = N.new('GeometryNodeDistributePointsOnFaces'); dpn.distribute_method = 'POISSON'; dpn.inputs['Distance Min'].default_value = 0.02; dpn.inputs['Density Max'].default_value = 150.0
L.new(capj.outputs['Geometry'], dpn.inputs['Mesh']); L.new(cmp(math('MULTIPLY', mapr(dend, 0.0, 0.012, 1.0, 0.0), spl_noise), 'GREATER_THAN', 0.25), dpn.inputs['Selection'])
cut = N.new('GeometryNodeMeshCone'); cut.inputs['Vertices'].default_value = 6; cut.inputs['Radius Bottom'].default_value = 0.018; cut.inputs['Radius Top'].default_value = 0.004; cut.inputs['Depth'].default_value = 0.05
cpos = N.new('GeometryNodeInputPosition'); cst = N.new('ShaderNodeVectorMath'); cst.operation = 'MULTIPLY'; L.new(cpos.outputs['Position'], cst.inputs[0]); L.new(grain_factor(gin.outputs['Grain'], 0.2, 1.0).outputs['Vector'], cst.inputs[1])
cn = noise(cst.outputs['Vector'], 60.0, 3.0, 0.6); cnrm = N.new('GeometryNodeInputNormal'); csd = N.new('GeometryNodeSetPosition'); L.new(cut.outputs['Mesh'], csd.inputs['Geometry'])
cnsc = N.new('ShaderNodeVectorMath'); cnsc.operation = 'SCALE'; L.new(cnrm.outputs['Normal'], cnsc.inputs[0]); L.new(math('MULTIPLY_ADD', cn, 0.012, vc=-0.006), cnsc.inputs['Scale']); L.new(cnsc.outputs['Vector'], csd.inputs['Offset'])
cio = N.new('GeometryNodeInstanceOnPoints'); L.new(dpn.outputs['Points'], cio.inputs['Points']); L.new(csd.outputs['Geometry'], cio.inputs['Instance'])
cal = N.new('FunctionNodeAlignEulerToVector'); cal.axis = 'Z'; L.new(dpn.outputs['Normal'], cal.inputs['Vector']); L.new(cal.outputs['Rotation'], cio.inputs['Rotation'])
csr = N.new('FunctionNodeRandomValue'); csr.data_type = 'FLOAT'; csr.inputs['Min'].default_value = 0.4; csr.inputs['Max'].default_value = 1.5   # irregular: one radius at a regular spacing cut a scallop (the deck rim, 30 Dec)
L.new(csr.outputs['Value'], cio.inputs['Scale'])
# sink the cutters into the end BEFORE instancing, along the end-face normal (the points' normal), 1 to 3 cm at random; after
# realizing, the Normal input is each cone face's own normal and sinks nothing
ptsunk = N.new('GeometryNodeSetPosition'); L.new(dpn.outputs['Points'], ptsunk.inputs['Geometry'])
srand = N.new('FunctionNodeRandomValue'); srand.data_type = 'FLOAT'; srand.inputs['Min'].default_value = -0.03; srand.inputs['Max'].default_value = -0.01
ssc = N.new('ShaderNodeVectorMath'); ssc.operation = 'SCALE'; L.new(dpn.outputs['Normal'], ssc.inputs[0]); L.new(srand.outputs['Value'], ssc.inputs['Scale']); L.new(ssc.outputs['Vector'], ptsunk.inputs['Offset'])
L.new(ptsunk.outputs['Geometry'], cio.inputs['Points'])
creal = N.new('GeometryNodeRealizeInstances'); L.new(cio.outputs['Instances'], creal.inputs['Geometry'])
sdf2 = N.new('GeometryNodeMeshToSDFGrid'); L.new(creal.outputs['Geometry'], sdf2.inputs['Mesh']); sdf2.inputs['Voxel Size'].default_value = 0.005; sdf2.inputs['Band Width'].default_value = 4
boo = N.new('GeometryNodeSDFGridBoolean'); boo.operation = 'DIFFERENCE'; L.new(sdf1.outputs['SDF Grid'], boo.inputs['Grid 1']); L.new(sdf2.outputs['SDF Grid'], boo.inputs['Grid 2'])
fil = N.new('GeometryNodeSDFGridFillet'); L.new(boo.outputs['Grid'], fil.inputs['Grid']); fil.inputs['Iterations'].default_value = 2
g2m = N.new('GeometryNodeGridToMesh'); L.new(fil.outputs['Grid'], g2m.inputs['Grid']); g2m.inputs['Threshold'].default_value = 0.0; g2m.inputs['Adaptivity'].default_value = 0.0
setc = N.new('GeometryNodeSetMaterial'); L.new(g2m.outputs['Mesh'], setc.inputs['Geometry']); L.new(gin.outputs['Material'], setc.inputs['Material'])
# the fibres still attached: thin wedges around each notch, jittered 2.5 cm, tilted, and the general end fuzz on the body
jit = N.new('GeometryNodeSetPosition'); L.new(dpn.outputs['Points'], jit.inputs['Geometry']); jrv = N.new('FunctionNodeRandomValue'); jrv.data_type = 'FLOAT_VECTOR'; jrv.inputs['Min'].default_value = (-0.025, -0.025, -0.01); jrv.inputs['Max'].default_value = (0.025, 0.025, 0.01); L.new(jrv.outputs['Value'], jit.inputs['Offset'])
cone = N.new('GeometryNodeMeshCone'); cone.inputs['Vertices'].default_value = 3; cone.inputs['Radius Top'].default_value = 0.0005; cone.inputs['Radius Bottom'].default_value = 0.003
L.new(math('MULTIPLY', gin.outputs['Splinter Len mm'], 0.001), cone.inputs['Depth'])
setm = N.new('GeometryNodeSetMaterial'); L.new(cone.outputs['Mesh'], setm.inputs['Geometry']); L.new(gin.outputs['Material'], setm.inputs['Material'])
sna_m = N.new('GeometryNodeStoreNamedAttribute'); sna_m.data_type = 'FLOAT'; sna_m.domain = 'POINT'; sna_m.inputs['Name'].default_value = 'torn'; sna_m.inputs['Value'].default_value = 1.0
L.new(setm.outputs['Geometry'], sna_m.inputs['Geometry']); setm_out = sna_m.outputs['Geometry']
def fibres(points_geo, normal_src, tilt):
    io = N.new('GeometryNodeInstanceOnPoints'); L.new(points_geo, io.inputs['Points']); L.new(setm_out, io.inputs['Instance'])
    al = N.new('FunctionNodeAlignEulerToVector'); al.axis = 'Z'; L.new(normal_src, al.inputs['Vector'])
    rv = N.new('FunctionNodeRandomValue'); rv.data_type = 'FLOAT_VECTOR'; rv.inputs['Min'].default_value = (-tilt, -tilt, -3.14); rv.inputs['Max'].default_value = (tilt, tilt, 3.14)
    ra = N.new('ShaderNodeVectorMath'); ra.operation = 'ADD'; L.new(al.outputs['Rotation'], ra.inputs[0]); L.new(rv.outputs['Value'], ra.inputs[1]); L.new(ra.outputs['Vector'], io.inputs['Rotation'])
    sc = N.new('FunctionNodeRandomValue'); sc.data_type = 'FLOAT'; sc.inputs['Min'].default_value = 0.5; sc.inputs['Max'].default_value = 1.4; L.new(sc.outputs['Value'], io.inputs['Scale'])
    return io.outputs['Instances']
fib1 = fibres(jit.outputs['Geometry'], dpn.outputs['Normal'], 0.45)
dp = N.new('GeometryNodeDistributePointsOnFaces'); dp.distribute_method = 'POISSON'; dp.inputs['Distance Min'].default_value = 0.035; dp.inputs['Density Max'].default_value = 40.0
L.new(sep_body.outputs['Selection'], dp.inputs['Mesh'])
# the general end fuzz only on faces that look along the fibre (+-1.2 cm of the end AND normal along the grain): without the
# normal check the bottom faces near the end sprouted wedges down into the soil (foot view, 30 Dec)
_gax = []
for _i in range(3):
    _s = N.new('FunctionNodeCompare'); _s.operation = 'EQUAL'; L.new(gin.outputs['Grain'], _s.inputs['A']); _s.inputs['B'].default_value = _i
    _w = N.new('GeometryNodeSwitch'); _w.input_type = 'FLOAT'; L.new(_s.outputs['Result'], _w.inputs['Switch']); _w.inputs['True'].default_value = 1.0; _w.inputs['False'].default_value = 0.0; _gax.append(_w)
_gv = N.new('ShaderNodeCombineXYZ'); [L.new(w.outputs[0], _gv.inputs[i]) for i, w in enumerate(_gax)]
_nrmv = N.new('GeometryNodeInputNormal'); _dot = N.new('ShaderNodeVectorMath'); _dot.operation = 'DOT_PRODUCT'; L.new(_nrmv.outputs['Normal'], _dot.inputs[0]); L.new(_gv.outputs['Vector'], _dot.inputs[1])
_abs = N.new('ShaderNodeMath'); _abs.operation = 'ABSOLUTE'; L.new(_dot.outputs['Value'], _abs.inputs[0])
_along = N.new('FunctionNodeCompare'); _along.operation = 'GREATER_THAN'; L.new(_abs.outputs['Value'], _along.inputs['A']); _along.inputs['B'].default_value = 0.65
_sel0 = cmp(math('MULTIPLY', endmask, spl_noise), 'GREATER_THAN', 0.2)
_sel = N.new('FunctionNodeCompare'); _sel.operation = 'GREATER_THAN'; L.new(math('MULTIPLY', _sel0, _along.outputs['Result']), _sel.inputs['A']); _sel.inputs['B'].default_value = 0.5
L.new(_sel.outputs['Result'], dp.inputs['Selection'])
fib2 = fibres(dp.outputs['Points'], dp.outputs['Normal'], 0.3)
# moss tufts (owner, 30 Dec, third pass): a mask-driven scatter of short hair strands, Geometry Nodes instances of a 3-sided
# curved strand 3 to 8 mm long, leaning with the face normal: the cushion reads as hair, not as paint. Mask: low (below the
# moss zone), a broad patch noise and a tuft noise; the material is own_moss (Set Material).
_gp = N.new('GeometryNodeInputPosition'); _gs = N.new('ShaderNodeSeparateXYZ'); L.new(_gp.outputs['Position'], _gs.inputs[0])
_mz = N.new('GeometryNodeSwitch'); _mz.input_type = 'FLOAT'; _zcmp = cmp(gin.outputs['Moss Zone m'], 'GREATER_THAN', 0.001); L.new(_zcmp, _mz.inputs['Switch'])
_low = mapr(_gs.outputs['Z'], gin.outputs['Moss Zone m'], 0.05, 0.0, 1.0); L.new(_low, _mz.inputs['True']); _mz.inputs['False'].default_value = 0.0   # was wired to False with True=0: the zone ON zeroed the whole moss mask, so no tuft ever appeared (owner, 31 Dec)
_pn = noise(pos.outputs['Position'], 2.2, 3.0, 0.55); _patch = mapr(_pn, 0.44, 0.54, 0.0, 1.0)
_tn = noise(pos.outputs['Position'], 14.0, 2.0, 0.5); _tuft = mapr(_tn, 0.55, 0.61, 0.0, 1.0)   # narrow ramp: clumps of ~4 cm, not a spread
# sun reachability (owner, 31 Dec): too much sun kills moss, too little inhibits it. No moss on faces looking up (floors, deck tops,
# tread tops: full sun) and none on faces looking down (undersides: no light); vertical and side faces keep the damp.
_mn = N.new('GeometryNodeInputNormal'); _mnz = N.new('ShaderNodeSeparateXYZ'); L.new(_mn.outputs['Normal'], _mnz.inputs[0])
_upf = mapr(_mnz.outputs['Z'], 0.35, 0.75, 1.0, 0.0); _dnf = mapr(_mnz.outputs['Z'], -0.45, -0.1, 0.0, 1.0)
_m1 = math('MULTIPLY', _mz.outputs[0], _patch); _m1b = math('MULTIPLY', _m1, _upf); _m1c = math('MULTIPLY', _m1b, _dnf)
# the sun direction (the lab_sun light's +Z): a face turned to it gets no moss. Measured on the build before this mask: 39 percent of the
# tufts sat on faces with dot(N, sun) > 0.35 (the sunny side of the stair foot), which is "too much sun" (owner, 31 Dec)
_sunv = N.new('ShaderNodeCombineXYZ'); _sunv.inputs['X'].default_value = -0.492; _sunv.inputs['Y'].default_value = 0.839; _sunv.inputs['Z'].default_value = 0.229
_sdot = N.new('ShaderNodeVectorMath'); _sdot.operation = 'DOT_PRODUCT'; L.new(_mn.outputs['Normal'], _sdot.inputs[0]); L.new(_sunv.outputs['Vector'], _sdot.inputs[1])
_suns = mapr(_sdot.outputs['Value'], 0.15, 0.55, 1.0, 0.0)
_m2 = math('MULTIPLY', _m1c, _tuft); _m3 = math('MULTIPLY', _m2, gin.outputs['Moss'])
_msel = cmp(_m3, 'GREATER_THAN', 0.34)
_dpm = N.new('GeometryNodeDistributePointsOnFaces'); _dpm.distribute_method = 'POISSON'; _dpm.inputs['Distance Min'].default_value = 0.0012; _dpm.inputs['Density Max'].default_value = 60000.0   # dense inside a clump
L.new(gin.outputs['Geometry'], _dpm.inputs['Mesh']); L.new(_msel, _dpm.inputs['Selection'])
# sun-facing points deleted on the distributed FACE normal: the mesh-domain Normal input gave vertex-averaged (diagonal) normals at the bevels
# and the mask did not correlate with where the strands went (measured: 39 percent still on dot > 0.35 after the mask, 31 Dec)
_pdv = N.new('ShaderNodeVectorMath'); _pdv.operation = 'DOT_PRODUCT'; L.new(_dpm.outputs['Normal'], _pdv.inputs[0]); L.new(_sunv.outputs['Vector'], _pdv.inputs[1])
_pdel = N.new('GeometryNodeDeleteGeometry'); _pdel.domain = 'POINT'; _pdel.mode = 'ALL'
L.new(_dpm.outputs['Points'], _pdel.inputs['Geometry']); L.new(cmp(_pdv.outputs['Value'], 'GREATER_THAN', 0.35), _pdel.inputs['Selection'])
# the strand: a 3-sided tapered needle 6 mm long (base 0.45 mm, tip 0.12 mm) kinked once above the middle so it bends
_cn = N.new('GeometryNodeMeshCone'); _cn.inputs['Vertices'].default_value = 3; _cn.inputs['Radius Top'].default_value = 0.0003; _cn.inputs['Radius Bottom'].default_value = 0.0009; _cn.inputs['Depth'].default_value = 0.006   # 1.8 mm wide, 6 mm tall setae, packed: a moss cushion, not leaf blades (owner, 31 Dec)   # 11 mm strands, near 1 mm thick: a 6 mm 0.4 mm needle is sub-pixel at 1.25 m (render 30 Dec)
_cp = N.new('GeometryNodeInputPosition'); _cs = N.new('ShaderNodeSeparateXYZ'); L.new(_cp.outputs['Position'], _cs.inputs[0])
_csel = N.new('FunctionNodeCompare'); _csel.operation = 'GREATER_THAN'; L.new(_cs.outputs['Z'], _csel.inputs['A']); _csel.inputs['B'].default_value = 0.001
_cb = N.new('GeometryNodeSetPosition'); L.new(_cn.outputs['Mesh'], _cb.inputs['Geometry']); L.new(_csel.outputs['Result'], _cb.inputs['Selection']); _cb.inputs['Offset'].default_value = (0.0006, 0.0004, 0.0)
_setm = N.new('GeometryNodeSetMaterial'); L.new(_cb.outputs['Geometry'], _setm.inputs['Geometry']); L.new(gin.outputs['Moss Material'], _setm.inputs['Material'])
_mio = N.new('GeometryNodeInstanceOnPoints'); L.new(_dpm.outputs['Points'], _mio.inputs['Points']); L.new(_setm.outputs['Geometry'], _mio.inputs['Instance']); # sun reachability by raycast (owner, 31 Dec): from each point cast a ray toward the sun; a hit = something blocks the sun = shade,
# moss stays; no hit = full sun, the point drops. The normal-dot test never matched the faces (render: moss still on the lit risers).
_rc = N.new('GeometryNodeRaycast'); L.new(gin.outputs['Geometry'], _rc.inputs['Target Geometry'])
_rp0 = N.new('GeometryNodeInputPosition'); _rsc = N.new('ShaderNodeVectorMath'); _rsc.operation = 'SCALE'
L.new(_dpm.outputs['Normal'], _rsc.inputs[0]); _rsc.inputs['Scale'].default_value = 0.004
_radd = N.new('ShaderNodeVectorMath'); _radd.operation = 'ADD'; L.new(_rp0.outputs['Position'], _radd.inputs[0]); L.new(_rsc.outputs['Vector'], _radd.inputs[1])
L.new(_radd.outputs['Vector'], _rc.inputs['Source Position'])
L.new(_sunv.outputs['Vector'], _rc.inputs['Ray Direction']); _rc.inputs['Ray Length'].default_value = 6.0
L.new(_rc.outputs['Is Hit'], _mio.inputs['Selection'])
_mal = N.new('FunctionNodeAlignEulerToVector'); _mal.axis = 'Z'; L.new(_dpm.outputs['Normal'], _mal.inputs['Vector'])
_mr = N.new('FunctionNodeRandomValue'); _mr.data_type = 'FLOAT_VECTOR'; _mr.inputs['Min'].default_value = (-0.22, -0.22, -3.14); _mr.inputs['Max'].default_value = (0.22, 0.22, 3.14)
_mra = N.new('ShaderNodeVectorMath'); _mra.operation = 'ADD'; L.new(_mal.outputs['Rotation'], _mra.inputs[0]); L.new(_mr.outputs['Value'], _mra.inputs[1]); L.new(_mra.outputs['Vector'], _mio.inputs['Rotation'])
_msc = N.new('FunctionNodeRandomValue'); _msc.data_type = 'FLOAT_VECTOR'; _msc.inputs['Min'].default_value = (0.7, 0.7, 0.6); _msc.inputs['Max'].default_value = (1.3, 1.3, 1.8)
L.new(_msc.outputs['Value'], _mio.inputs['Scale'])
moss_tufts = _mio.outputs['Instances']
join = N.new('GeometryNodeJoinGeometry')
# 'torn': the material reads it (grounding.wood_weathering): the cap the SDF cut and the fibres are fresh wood, the body weathered
def torn(geo_in, value):
    sa = N.new('GeometryNodeStoreNamedAttribute'); sa.data_type = 'FLOAT'; sa.domain = 'POINT'; sa.inputs['Name'].default_value = 'torn'
    L.new(geo_in, sa.inputs['Geometry']); sa.inputs['Value'].default_value = value; return sa.outputs['Geometry']
body_t = torn(_body_closed, 0.0); cap_t = torn(setc.outputs['Geometry'], 1.0)
for s in (body_t, cap_t, fib1, fib2, moss_tufts): L.new(s, join.inputs['Geometry'])
L.new(join.outputs['Geometry'], gout.inputs['Geometry'])

for n in N: n.location = (n.location.x if n.location.x else 0, 0)
N['Group Input'].location = (-900, 0); N['Group Output'].location = (700, 0)

PLAN = {  # object: (grain axis, simple subdivision levels, bevel mm or None, amp mm, end amp mm, warp mm)
    'steps': (0, 1, 8.0, 2.0, 4.0, 12.0, 0.0), 'post1': (2, 2, None, 2.0, 0.0, 10.0, 0.0), 'post2': (2, 2, None, 2.0, 0.0, 10.0, 0.0), 'post3': (2, 2, None, 2.0, 0.0, 10.0, 0.0),
    # end zone 0 on 'steps': its 19 pieces share one bounding box, so the slab cut punched cutters through every baluster, rail and tread lying in it (owner's viewport, 31 Dec). The cut must be per member before it is used again.
    'porch_deck': (0, 2, None, 2.0, 4.0, 10.0, 0.0), 'side_deck': (0, 2, None, 2.0, 4.0, 10.0, 0.0), 'floor_long': (0, 2, None, 1.5, 0.0, 6.0, 0.0), 'floor_tall': (0, 2, None, 1.5, 0.0, 6.0, 0.0), 'floor_upper': (0, 2, None, 1.5, 0.0, 6.0, 0.0),   # 0 end zone: interior joinery gets no torn-end cut (it left the floorboards non-manifold, owner 30 Dec)
    'P_plank_porch_deck_f5': (0, 0, None, 1.2, 0.0, 5.0, 0.0), 'P_plank_side_deck_f5': (0, 0, None, 1.2, 0.0, 5.0, 0.0), 'P_plank_floor_long': (0, 0, None, 1.0, 0.0, 4.0, 0.0), 'P_plank_floor_tall': (0, 0, None, 1.0, 0.0, 4.0, 0.0), 'P_plank_floor_upper': (0, 0, None, 1.0, 0.0, 4.0, 0.0),
    'P_ridge_long_roof_A': (0, 3, 8.0, 2.0, 0.0, 8.0, 0.0), 'P_ridge_long_roof_B': (0, 3, 8.0, 2.0, 0.0, 8.0, 0.0), 'P_ridge_tall_roof_A': (1, 3, 8.0, 2.0, 0.0, 8.0, 0.0), 'P_ridge_tall_roof_B': (1, 3, 8.0, 2.0, 0.0, 8.0, 0.0),
    'P_door_long': (2, 3, 8.0, 1.5, 0.0, 6.0, 0.0), 'P_door_tall': (2, 3, 8.0, 1.5, 0.0, 6.0, 0.0),
}
faces_before = 0
_MOSS = [None]
def moss_material():
    """The tufts' own material: a dark to yellow-green noise ramp, roughness 0.9, a fine bump; created once in the file."""
    if _MOSS[0] and _MOSS[0].name in bpy.data.materials: return _MOSS[0]   # build once per run: rebuilding per member removed the material the earlier members had just been given (Moss Material read None, 31 Dec)
    m = bpy.data.materials.get('own_moss')
    if m: bpy.data.materials.remove(m)   # rebuild every run: an existing own_moss kept the old colours
    m = bpy.data.materials.new('own_moss'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 90.0; n.inputs['Detail'].default_value = 4.0; n.inputs['Roughness'].default_value = 0.6
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.32; ramp.color_ramp.elements[0].color = (0.010, 0.036, 0.007, 1.0)
    ramp.color_ramp.elements[1].position = 0.66; ramp.color_ramp.elements[1].color = (0.060, 0.150, 0.026, 1.0)   # DARK green (owner 31 Dec: the bright ramp read as video-game light green)   # saturated yellow-green top (owner, 31 Dec: more saturation, colour variation)
    vs = bpy.data.materials.get('own_moss')
    oi = nt.nodes.new('ShaderNodeObjectInfo')   # each tuft a little different: Random shifts the noise value
    m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; m1.inputs[1].default_value = 0.62
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.42
    m3 = nt.nodes.new('ShaderNodeMath'); m3.operation = 'ADD'
    nt.links.new(n.outputs['Fac'], m1.inputs[0]); nt.links.new(oi.outputs['Random'], m2.inputs[0]); nt.links.new(m1.outputs[0], m3.inputs[0]); nt.links.new(m2.outputs[0], m3.inputs[1])
    nt.links.new(m3.outputs[0], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.5; nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    _MOSS[0] = m
    return m


for oname, t in PLAN.items():
    grain, subdiv, bevel, amp, eamp, warp = t[:6]; ez = t[6] if len(t) > 6 else 0.06   # the 7th: the end zone, 0 on a bearing end (the posts' feet and heads: a torn cap there reads as floating, owner 30 Dec)
    o = scn.objects.get(oname)
    if o is None: continue
    for m in [m for m in o.modifiers if m.name in ('WW sub', 'WW bev', 'WW wear')]: o.modifiers.remove(m)
    if bevel is not None and not any(m.type == 'BEVEL' for m in o.modifiers):
        b = o.modifiers.new('WW bev', 'BEVEL'); b.width = bevel / 1000.0; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = 0.6
    if subdiv:
        sd = o.modifiers.new('WW sub', 'SUBSURF'); sd.subdivision_type = 'SIMPLE'; sd.levels = subdiv; sd.render_levels = subdiv
    w = o.modifiers.new('WW wear', 'NODES'); w.node_group = ng
    ids = {s.name: s.identifier for s in ng.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in (('Grain', grain), ('Amp mm', amp), ('End Amp mm', eamp), ('Warp mm', warp), ('Warp Scale', 3.0 if subdiv or oname == 'steps' else 8.0), ('End Zone m', ez), ('Splinter Len mm', 22.0)):
        w.properties.inputs[ids[k]]['value'] = v
    if ids.get('Material'):
        mat = o.active_material
        if mat is None:   # a network sets the materials itself (the decks): the object has no slot, so take the evaluated mesh's first material, or the cap and fibres render unmatted (black and white, 30 Dec)
            dg0 = bpy.context.evaluated_depsgraph_get(); ev0 = o.evaluated_get(dg0); me0 = ev0.to_mesh(); mats0 = [mm for mm in me0.materials if mm]; mat = mats0[0] if mats0 else None; ev0.to_mesh_clear()
        if mat: w.properties.inputs[ids['Material']]['value'] = mat
    if ids.get('Moss Material'):
        w.properties.inputs[ids['Moss Material']]['value'] = moss_material(); w.properties.inputs[ids['Moss']]['value'] = 1.0; w.properties.inputs[ids['Moss Zone m']]['value'] = 0.55
    o.update_tag()
scn.frame_set(120); dg = bpy.context.evaluated_depsgraph_get(); tot = 0
for oname in PLAN:
    o = scn.objects.get(oname)
    if o is None: continue
    ev = o.evaluated_get(dg); me = ev.to_mesh(); tot += len(me.polygons); ev.to_mesh_clear()
print('WEAR applied to', len([o for o in PLAN if scn.objects.get(o)]), 'wood members | their evaluated faces now', tot, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('WEAR saved', path, flush=True)