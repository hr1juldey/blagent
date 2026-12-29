"""The plinth stones as GN instances (the owner's word, 29 Dec 2026; the scene cost law): 16 candidate meshes (4 outline
draws x 4 length classes, 12-vert wobbled polygons extruded 45 mm, 14 faces each), laid by ONE Geometry Nodes group over a
point cloud that carries per point the scale, the bed rotation and the candidate id. Nothing realized, nothing parented:
800 stones cost 800 points. Per-stone value, hue, roughness, arris radius and bump strength are read in the shader from the
world position on a 5 cm grid (White Noise), so the stones vary without 800 objects. Arris: Cycles Bevel node. Face: Bump.
Mortar cores: BL_Inset on long_base and the footings (as v41). Runs on materials_v44.blend after stacks_to_relief.py."""
import math, pathlib, random, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
from mathutils import Vector
from blagent.scene import save as safe_save

LAB = ROOT / 'out' / 'room' / 'lab'
PROUD, DEPTH = 0.030, 0.045          # m: the stone stands 22-38 mm proud of the mortar, 45 mm deep into it
JOINTS = (0.010, 0.024)              # joint width drawn per gap (the first draw at 12-32 mm opened triangular mortar wedges at the corners)
RNG = random.Random(44)
SHAPES, CLASSES = 4, 4               # outline draws x length classes
LENGTHS, HEIGHT = (0.18, 0.28, 0.42, 0.60), 0.17   # nominal metres of a candidate; the instance scale sets the real size
COLS = ('stone_field', 'StoneCandidates')


def inset_group():
    ng = bpy.data.node_groups.get('BL_Inset')
    if ng: return ng
    ng = bpy.data.node_groups.new('BL_Inset', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')          # geometry input FIRST (5.2)
    s = ng.interface.new_socket('Inset', in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = 0.014
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, L = ng.nodes, ng.links
    gi, go = n.new('NodeGroupInput'), n.new('NodeGroupOutput')
    nm, vm, sp = n.new('GeometryNodeInputNormal'), n.new('ShaderNodeVectorMath'), n.new('GeometryNodeSetPosition')
    vm.operation = 'SCALE'; vm.inputs['Scale'].default_value = -1.0
    L.new(nm.outputs[0], vm.inputs[0]); L.new(gi.outputs['Inset'], vm.inputs['Scale'])
    L.new(gi.outputs['Geometry'], sp.inputs['Geometry']); L.new(vm.outputs[0], sp.inputs['Offset']); L.new(sp.outputs['Geometry'], go.inputs['Geometry'])
    return ng


def candidate(shape, cls, col):
    """One stone: an angular outline, 8 points (4 corners + 4 edge midpoints of a L0 x H0 rectangle) with +-8% corner offsets,
    +-12% midpoint offsets (bent edges) and a 3-10% shorter top (trapezoid bias), extruded DEPTH along -Y. The face is the
    y=0 ring, so an instance sits on the mortar face with its +Y side out. (The first draw was a 12-point ellipse: it read
    as river cobbles, not rubble.)"""
    L0, H0 = LENGTHS[cls], HEIGHT; shrink = RNG.uniform(0.90, 0.97); pts = []
    for cx, cz, kx, kz in ((1, 1, 0.05, 0.06), (0, 1, 0.04, 0.08), (-1, 1, 0.05, 0.06), (-1, 0, 0.07, 0.04),
                           (-1, -1, 0.05, 0.06), (0, -1, 0.04, 0.08), (1, -1, 0.05, 0.06), (1, 0, 0.07, 0.04)):
        x, z = cx * L0 / 2 + RNG.uniform(-kx, kx) * L0, cz * H0 / 2 + RNG.uniform(-kz, kz) * H0
        pts.append((x * (shrink if z > 0 else 1.0), z))
    verts = [(x, 0.0, z) for x, z in pts] + [(x, -DEPTH, z) for x, z in pts]
    n = len(pts)
    front = list(range(n))[::-1]; back = list(range(n, 2 * n))              # the increasing-angle ring faces -Y; the face ring is reversed to +Y
    sides = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(f'cand_{shape}_{cls}')
    for faces in ([front, back[::-1]] + sides, ([front[::-1], back] + [s[::-1] for s in sides])):   # bmesh is not in this bpy build: wind by check
        me.clear_geometry(); me.from_pydata(verts, [], faces); me.update()
        if me.polygons[0].normal.y > 0: break
    o = bpy.data.objects.new(f'cand_{shape}_{cls}', me); col.objects.link(o); return o


def stone_material():
    """One material for every stone: value, hue, roughness, arris radius and bump strength from the INSTANCE attribute
    'stone_rand' (one random a stone, set by the field and stored on the instance domain), arris by Bevel, relief by Bump.
    (The first draw took the random from the shading point snapped to 5 cm: a stone is bigger than the cell, so every face
    read as a mosaic of cells.)"""
    m = bpy.data.materials.new('stone_rubble_v44'); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links; bsdf = n['Principled BSDF']
    attr = n.new('ShaderNodeAttribute'); attr.attribute_type = 'INSTANCER'; attr.attribute_name = 'stone_rand'
    r1 = attr.outputs['Fac']
    r2 = n.new('ShaderNodeTexWhiteNoise'); r2.noise_dimensions = '3D'
    v1 = n.new('ShaderNodeCombineXYZ'); L.new(r1, v1.inputs['X']); v1.inputs['Y'].default_value = 0.37; v1.inputs['Z'].default_value = 0.11
    L.new(v1.outputs['Vector'], r2.inputs['Vector'])                                                 # a second random from the first
    ramp = n.new('ShaderNodeValToRGB')
    for c in [(0.28, 0.26, 0.24), (0.36, 0.33, 0.29), (0.42, 0.38, 0.33), (0.46, 0.42, 0.37), (0.52, 0.48, 0.42), (0.55, 0.50, 0.44)]:
        e = ramp.color_ramp.elements.new(0.5); e.color = (*c, 1.0)
    ramp.color_ramp.elements[0].color = (0.30, 0.27, 0.24, 1.0)
    for i, e in enumerate(ramp.color_ramp.elements): e.position = i / (len(ramp.color_ramp.elements) - 1)
    L.new(r1, ramp.inputs['Fac'])
    grain = n.new('ShaderNodeTexNoise'); grain.inputs['Scale'].default_value = 150.0; grain.inputs['Detail'].default_value = 6.0
    gmix = n.new('ShaderNodeMix'); gmix.data_type = 'RGBA'; gmix.blend_type = 'MULTIPLY'; gmix.inputs['Factor'].default_value = 0.25
    L.new(ramp.outputs['Color'], gmix.inputs['A']); L.new(grain.outputs['Color'], gmix.inputs['B']); L.new(gmix.outputs['Result'], bsdf.inputs['Base Color'])
    rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.68; rr.inputs['To Max'].default_value = 0.90
    L.new(r2.outputs['Value'], rr.inputs['Value']); L.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    face = n.new('ShaderNodeTexNoise'); face.inputs['Scale'].default_value = 20.0; face.inputs['Detail'].default_value = 3.0    # 5 cm relief, +-2 cm
    b1 = n.new('ShaderNodeBump'); b1.inputs['Distance'].default_value = 0.02; b1.inputs['Strength'].default_value = 0.5
    L.new(face.outputs['Fac'], b1.inputs['Height'])
    fine = n.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 110.0; fine.inputs['Detail'].default_value = 4.0   # 9 mm grain
    b2 = n.new('ShaderNodeBump'); b2.inputs['Distance'].default_value = 0.004; b2.inputs['Strength'].default_value = 0.4
    L.new(fine.outputs['Fac'], b2.inputs['Height']); L.new(b1.outputs['Normal'], b2.inputs['Normal'])
    mr = n.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.012; mr.inputs['To Max'].default_value = 0.035         # arris radius per stone
    L.new(r2.outputs['Value'], mr.inputs['Value'])
    bev = n.new('ShaderNodeBevel'); bev.samples = 6
    L.new(mr.outputs['Result'], bev.inputs['Radius']); L.new(b2.outputs['Normal'], bev.inputs['Normal']); L.new(bev.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def mortar_material():
    m = bpy.data.materials.new('mortar_lime_v44'); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links; b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.50, 0.47, 0.41, 1.0); b.inputs['Roughness'].default_value = 0.92
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 14.0; nz.inputs['Detail'].default_value = 4.0
    bp = n.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = 0.003; bp.inputs['Strength'].default_value = 0.6
    L.new(nz.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def stone_set_group(col):
    """BL_StoneSet: Instance on Points over the object's own vertices; the candidate chosen by the int attribute 'cand'
    (Pick Instance), the size by 'scale', the bed by 'rot' (Euler). The collection is wired inside: the modifier interface
    of Blender 5.3 takes no per-modifier values from Python."""
    ng = bpy.data.node_groups.new('BL_StoneSet', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, L = ng.nodes, ng.links
    gi, go = n.new('NodeGroupInput'), n.new('NodeGroupOutput')
    ci = n.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = col
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    sc = n.new('GeometryNodeInputNamedAttribute'); sc.data_type = 'FLOAT_VECTOR'; sc.inputs['Name'].default_value = 'scale'
    rt = n.new('GeometryNodeInputNamedAttribute'); rt.data_type = 'FLOAT_VECTOR'; rt.inputs['Name'].default_value = 'rot'
    e2r = n.new('FunctionNodeEulerToRotation'); L.new(rt.outputs['Attribute'], e2r.inputs['Euler'])
    cd = n.new('GeometryNodeInputNamedAttribute'); cd.data_type = 'INT'; cd.inputs['Name'].default_value = 'cand'
    iop = n.new('GeometryNodeInstanceOnPoints'); iop.inputs['Pick Instance'].default_value = True
    L.new(gi.outputs['Geometry'], iop.inputs['Points']); L.new(ci.outputs['Instances'], iop.inputs['Instance'])
    L.new(cd.outputs['Attribute'], iop.inputs['Instance Index']); L.new(e2r.outputs['Rotation'], iop.inputs['Rotation']); L.new(sc.outputs['Attribute'], iop.inputs['Scale'])
    # the field's random, carried onto the instance domain so the shader reads one value a stone (Attribute node, Instancer)
    rnd = n.new('GeometryNodeInputNamedAttribute'); rnd.data_type = 'FLOAT'; rnd.inputs['Name'].default_value = 'rand'
    st = n.new('GeometryNodeStoreNamedAttribute'); st.data_type = 'FLOAT'; st.domain = 'INSTANCE'; st.inputs['Name'].default_value = 'stone_rand'
    L.new(iop.outputs['Instances'], st.inputs['Geometry']); L.new(rnd.outputs['Attribute'], st.inputs['Value'])
    L.new(st.outputs['Geometry'], go.inputs['Geometry']); return ng


def lay_courses(lo, hi, hmin, hmax):
    total = hi - lo; hs = []
    while sum(hs) < total: hs.append(RNG.uniform(hmin, hmax))
    k = total / sum(hs); cuts = [lo]
    for h in hs: cuts.append(cuts[-1] + h * k)
    cuts[-1] = hi; return list(zip(cuts[:-1], cuts[1:]))


def lay_stones(lo, hi, h):
    total = hi - lo; ls = []; js = []
    while sum(ls) + sum(js) < total: ls.append(RNG.uniform(1.4, 2.4) * h); js.append(RNG.uniform(*JOINTS))
    k = (total - sum(js)) / sum(ls); cuts = [lo]
    for i, x in enumerate(ls): cuts.append(cuts[-1] + x * k + (js[i] if i + 1 < len(ls) else 0.0))
    cuts[-1] = hi; return list(zip(cuts[:-1], cuts[1:]))


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v44.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    for name in COLS:                                                                        # idempotent: a rerun rebuilds the set
        o = scn.objects.get(name)
        if o: bpy.data.objects.remove(o)
        c = bpy.data.collections.get(name)
        if c: bpy.data.collections.remove(c)
    ccol = bpy.data.collections.new('StoneCandidates'); scn.collection.children.link(ccol)
    ccol.hide_render = True; ccol.hide_viewport = True                                      # the library never renders on its own
    cands = [candidate(s, c, ccol) for s in range(SHAPES) for c in range(CLASSES)]
    smat = stone_material()
    for o in cands: o.data.materials.append(smat)
    mortar = mortar_material(); ng_inset = inset_group(); pts = []
    cores = [o for o in scn.objects if o.type == 'MESH' and (o.name == 'long_base' or o.name.startswith(('footing', 'side_footing')))]
    for core in cores:
        if 'BL_Inset' not in core.modifiers:
            mi = core.modifiers.new('BL_Inset', 'NODES'); mi.node_group = ng_inset           # the mortar core sits 14 mm behind the stones
        for s in core.material_slots: s.material = mortar
        bb = [core.matrix_world @ Vector(c) for c in core.bound_box]
        mn = [min(v[i] for v in bb) for i in range(3)]; mx = [max(v[i] for v in bb) for i in range(3)]
        z0, z1 = mn[2] + 0.02, mx[2] - 0.03; pier = (mx[0] - mn[0]) < 1.0 and (mx[1] - mn[1]) < 1.0
        courses = lay_courses(z0, z1, 0.15 if pier else 0.18, 0.24 if pier else 0.30)
        for axis, (lo, hi) in ((0, (mn[0], mx[0])), (1, (mn[1], mx[1]))):
            other = 1 - axis
            for sign in (-1, 1):
                face_coord = mn[other] if sign < 0 else mx[other]
                for (za, zb) in courses:
                    h = zb - za
                    for (sa, sb) in lay_stones(lo + 0.01, hi - 0.01, h):
                        L = sb - sa
                        if L < 0.12: continue
                        proud = PROUD + RNG.uniform(-0.008, 0.008)
                        c = [0.0, 0.0, (za + zb) / 2 + RNG.uniform(-0.003, 0.003)]; c[axis] = (sa + sb) / 2; c[other] = face_coord + sign * proud
                        cls = min(CLASSES - 1, max(0, min(range(CLASSES), key=lambda k: abs(LENGTHS[k] - L))))   # the nearest length class: least stretch
                        scl = [1.0, 1.0, 1.0]; scl[0] = L / LENGTHS[cls]; scl[2] = h / HEIGHT
                        # the candidate's face is +Y and its length runs along +X: turn it to the wall. A Y-facing wall: 0 or pi;
                        # an X-facing wall: +-pi/2. The bed rotation (+-0.6 deg) is about the world normal.
                        rot = [0.0, 0.0, 0.0]
                        if other == 1: rot[2] = 0.0 if sign > 0 else math.pi; rot[1] += math.radians(RNG.uniform(-0.6, 0.6))
                        else: rot[2] = math.pi / 2 if sign < 0 else -math.pi / 2; rot[0] += math.radians(RNG.uniform(-0.6, 0.6))
                        pts.append((c, scl, rot, RNG.randrange(SHAPES) * CLASSES + cls, RNG.random()))
    me = bpy.data.meshes.new('stone_field'); me.from_pydata([p[0] for p in pts], [], [])
    for name, idx, typ in (('scale', 1, 'FLOAT_VECTOR'), ('rot', 2, 'FLOAT_VECTOR'), ('cand', 3, 'INT'), ('rand', 4, 'FLOAT')):
        a = me.attributes.new(name, typ, 'POINT')
        for i, p in enumerate(pts): setattr(a.data[i], 'vector' if typ == 'FLOAT_VECTOR' else 'value', p[idx])
    field = bpy.data.objects.new('stone_field', me); scn.collection.objects.link(field)
    mod = field.modifiers.new('BL_StoneSet', 'NODES'); mod.node_group = stone_set_group(ccol)
    print('stones in the field:', len(pts), 'candidates:', len(cands), 'cores:', len(cores))
    # the daub: the v43 claim (wash gain 2.0, soft 0.12) plus the 25 cm trowel undulation as a Bump (4 mm): shading, not the
    # SUBSURF 3 that cost 29 M faces. The gables take the material directly (they carry no WallPanel Set Material node).
    from blagent.smith import matclaim
    dc = matclaim.load(str(LAB / 'claims' / 'daub_wall_v43.json')); dc['name'] = 'daub_wall_v44'
    assert not matclaim.validate(dc) and matclaim.audit(dc)['ok']
    matclaim.save(dc, str(LAB / 'claims' / 'daub_wall_v44.json'))
    md = matclaim.compile_material(dc); nt = md.node_tree; n, L = nt.nodes, nt.links
    bsdf = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    last = bsdf.inputs['Normal'].links[0].from_node if bsdf.inputs['Normal'].links else None
    tc = n.new('ShaderNodeTexCoord'); nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 4.0; nz.inputs['Detail'].default_value = 2.0
    bp = n.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = 0.004; bp.inputs['Strength'].default_value = 0.6
    L.new(tc.outputs['Object'], nz.inputs['Vector']); L.new(nz.outputs['Fac'], bp.inputs['Height'])
    if last: L.new(last.outputs['Normal'], bp.inputs['Normal'])
    L.new(bp.outputs['Normal'], bsdf.inputs['Normal'])
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'): wp.nodes[nm].inputs['Material'].default_value = md
    old = {bpy.data.materials.get(k) for k in ('daub_wall_v39c', 'own_daub')} - {None}; fixed = []
    for o in scn.objects:
        if o.type != 'MESH' or 'Walls' in [getattr(m, 'node_group', None) and m.node_group.name for m in o.modifiers]: continue
        for s in o.material_slots:
            if s.material in old: s.material = md; fixed.append(o.name)
    print('daub v44 on the gables and openings:', sorted(set(fixed)))
    safe_save.save(LAB / 'materials_v44.blend')
    print('saved materials_v44.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
