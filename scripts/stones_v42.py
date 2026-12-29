"""Pass v42 (29 Dec 2026): the v41 pass taken one step further, straight from the v41 verdict (plinth 0.92 "regular drawn brick pattern",
room 0.82 "patchiness too strong and regular"): variable joint widths (12-32 mm per gap, drawn per gap), per-stone outline wobble
(+/-4 mm vertex perturbation in the face plane so stones are not rectangles), mortar darker than the stones so the joint reads,
face relief coarser (0.02-0.035 m, 5 cm noise scale). The daub's wash field gain 3.5 -> 2.0 and soft 0.18 -> 0.12 to cut the
printed mottle at distance. Builds materials_v42.blend from v39c (A's daub)."""
import math, pathlib, random, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim
from mathutils import Vector

LAB = ROOT / 'out' / 'room' / 'lab'
JOINTS = (0.012, 0.032)       # joint width drawn per gap: 12-32 mm, not one regular gap (v41: "regular drawn brick pattern")
PROUD, DEPTH = 0.015, 0.120   # m: how far a stone stands proud of the mortar, stone depth into the core
RNG = random.Random(40)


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


def noise_mat(name, colors, rough, grain_scales):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links
    bsdf = n['Principled BSDF']; bsdf.inputs['Roughness'].default_value = rough
    oi = n.new('ShaderNodeObjectInfo')
    ramp = n.new('ShaderNodeValToRGB')
    while len(ramp.color_ramp.elements) < len(colors): ramp.color_ramp.elements.new(0.5)
    for i, (e, c) in enumerate(zip(ramp.color_ramp.elements, colors)): e.position = i / max(len(colors) - 1, 1); e.color = (*c, 1.0)   # spread: 4 elements at one position show 2 colours (v40 fault: "no per-stone value variation")
    L.new(oi.outputs['Random'], ramp.inputs['Fac'])
    grain = n.new('ShaderNodeTexNoise'); grain.inputs['Scale'].default_value = grain_scales[0][0]; grain.inputs['Detail'].default_value = 6.0
    gmix = n.new('ShaderNodeMix'); gmix.data_type = 'RGBA'; gmix.blend_type = 'MULTIPLY'; gmix.inputs['Factor'].default_value = grain_scales[0][1]
    L.new(ramp.outputs['Color'], gmix.inputs['A']); L.new(grain.outputs['Color'], gmix.inputs['B']); L.new(gmix.outputs['Result'], bsdf.inputs['Base Color'])
    rr = n.new('ShaderNodeMapRange'); rr.inputs['From Min'].default_value = 0.0; rr.inputs['To Min'].default_value = rough - 0.12; rr.inputs['To Max'].default_value = rough + 0.08
    L.new(grain.outputs['Fac'], rr.inputs['Value']); L.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    prev = None
    for scale, dist in grain_scales[1:]:
        nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 8.0; nz.inputs['Roughness'].default_value = 0.6
        bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.5; bp.inputs['Distance'].default_value = dist
        L.new(nz.outputs['Fac'], bp.inputs['Height'])
        if prev: L.new(prev.outputs['Normal'], bp.inputs['Normal'])
        prev = bp
    if prev: L.new(prev.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def lay_courses(lo, hi, hmin, hmax):
    """course boundaries between lo and hi with heights drawn in [hmin, hmax], scaled to fit exactly."""
    total = hi - lo; hs = []
    while sum(hs) < total: hs.append(RNG.uniform(hmin, hmax))
    k = total / sum(hs)
    hs = [h * k for h in hs]; cuts = [lo]
    for h in hs: cuts.append(cuts[-1] + h)
    cuts[-1] = hi
    return list(zip(cuts[:-1], cuts[1:]))


def lay_stones(lo, hi, h):
    """stone boundaries along a course: lengths 1.6..2.6 x course height, scaled to fit the span with per-gap joints drawn 12-32 mm."""
    total = hi - lo; ls = []; joints = []
    while sum(ls) + (joints[-1] if joints else 0.02) < total:
        ls.append(RNG.uniform(1.4, 2.4) * h); joints.append(RNG.uniform(*JOINTS))
    k = (total - sum(joints)) / sum(ls)
    ls = [x * k for x in ls]; cuts = [lo]
    for i, x in enumerate(ls):
        cuts.append(cuts[-1] + x + (joints[i] if i + 1 < len(ls) else 0.0))
    cuts[-1] = hi
    return [(cuts[i], cuts[i + 1]) for i in range(len(ls))]


def add_stone(col, parent, centre, size, normal_axis, sign, stone_mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    o = bpy.context.object; o.name = 'stone_%04d' % len(col.objects)
    # irregular outline: perturb the face-plane verts (+/-4 mm) so no stone is a clean rectangle (v41: "regular drawn brick pattern")
    mesh = o.data
    for v in mesh.vertices:
        v.co[normal_axis] += RNG.uniform(-0.004, 0.004); v.co[2] += RNG.uniform(-0.004, 0.004)
    mesh.update()
    o.scale = size
    # a rubble stone is a little rotated in its bed: +-0.6 deg about the face normal, +-0.3 deg tilt
    rot = [0.0, 0.0, 0.0]; rot[normal_axis] = RNG.uniform(-0.6, 0.6)
    rot[(normal_axis + 1) % 3] = RNG.uniform(-0.3, 0.3)
    o.rotation_euler = [math.radians(a) for a in rot]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o); o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    o.data.materials.append(stone_mat)
    b = o.modifiers.new('bev', 'BEVEL'); b.width = RNG.uniform(0.008, 0.026); b.segments = 3; b.limit_method = 'ANGLE'    # a rubble arris varies stone to stone
    s = o.modifiers.new('sub', 'SUBSURF'); s.subdivision_type = 'SIMPLE'; s.levels = 4; s.render_levels = 4                   # 3 cm cells: the 7 cm face noise needs them (level 2 read "flat, smooth")
    d = o.modifiers.new('face', 'DISPLACE'); d.texture = bpy.data.textures['stone_face_noise']; d.texture_coords = 'GLOBAL'; d.strength = RNG.uniform(0.020, 0.035); d.mid_level = 0.5   # coarse relief: v41 faces read "flat and featureless"
    return o


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v39c.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    tex = bpy.data.textures.new('stone_face_noise', 'CLOUDS'); tex.noise_scale = 0.05; tex.noise_depth = 2; tex.noise_basis = 'BLENDER_ORIGINAL'
    stone_mat = noise_mat('stone_rubble_v42', [(0.44, 0.40, 0.35), (0.36, 0.33, 0.30), (0.48, 0.44, 0.39), (0.39, 0.36, 0.32), (0.42, 0.38, 0.34)], 0.76,
                          [(9.0, 0.35), (260.0, 0.0012), (38.0, 0.004)])  # lighter stones: the joint reads by shade, not by brightness (v41: "mortar bright and flush")
    mortar_mat = noise_mat('mortar_lime_v42', [(0.46, 0.43, 0.38), (0.42, 0.39, 0.34)], 0.92, [(7.0, 0.25), (320.0, 0.0008), (45.0, 0.002)])



    col = bpy.data.collections.new('StoneSet_v40'); scn.collection.children.link(col)
    ng = inset_group()
    cores = [o for o in scn.objects if o.type == 'MESH' and 'BL_StoneRelief' in o.modifiers]
    tot = 0
    for core in cores:
        core.modifiers.remove(core.modifiers['BL_StoneRelief'])
        mi = core.modifiers.new('BL_Inset', 'NODES'); mi.node_group = ng           # the mortar core sits JOINT..PROUD behind the stones
        for s in core.material_slots: s.material = mortar_mat
        bb = [core.matrix_world @ Vector(c) for c in core.bound_box]
        mn = [min(v[i] for v in bb) for i in range(3)]; mx = [max(v[i] for v in bb) for i in range(3)]
        z0, z1 = mn[2] + 0.02, mx[2] - 0.03
        pier = (mx[0] - mn[0]) < 1.0 and (mx[1] - mn[1]) < 1.0
        courses = lay_courses(z0, z1, 0.15 if pier else 0.18, 0.24 if pier else 0.30)     # v40's 0.22-0.42 m courses read as "four large slabs" in the 2 m crop
        for axis, (lo, hi) in ((0, (mn[0], mx[0])), (1, (mn[1], mx[1]))):    # faces perpendicular to the other axis, both signs
            other = 1 - axis
            for sign in (-1, 1):
                face_coord = mn[other] if sign < 0 else mx[other]
                for (za, zb) in courses:
                    h = zb - za
                    for (sa, sb) in lay_stones(lo + 0.01, hi - 0.01, h):
                        L = sb - sa
                        if L < 0.12: continue
                        proud = PROUD + RNG.uniform(-0.004, 0.004)
                        centre = [0.0, 0.0, 0.0]; centre[2] = (za + zb) / 2 + RNG.uniform(-0.003, 0.003)
                        centre[axis] = (sa + sb) / 2; centre[other] = face_coord + sign * (DEPTH / 2 - proud)
                        size = [0.0, 0.0, 0.0]; size[2] = h; size[axis] = L; size[other] = DEPTH
                        add_stone(col, core, centre, size, other, sign, stone_mat); tot += 1
    print('stones laid:', tot, 'on', len(cores), 'cores; courses', [(round(b - a, 2)) for a, b in courses][:6])
    # v42 daub: same claim, wash field gain 3.5 -> 2.0 and soft 0.18 -> 0.12 to cut the printed mottle at distance (v41 room: "patchiness
    # far too strong and regular, reading as flat printed mottle").
    dc = matclaim.load(str(LAB / 'claims' / 'daub_wall_v39a.json')); dc['name'] = 'daub_wall_v42'
    for layer in dc['layers']:
        if layer.get('name', '').startswith('L1'):
            layer['field']['gain']['v'] = 2.0; layer['soft']['v'] = 0.12
    assert not matclaim.validate(dc) and matclaim.audit(dc)['ok']
    matclaim.save(dc, str(LAB / 'claims' / 'daub_wall_v42.json'))
    md = matclaim.compile_material(dc)
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old_daub = bpy.data.materials.get('daub_wall_v39c')
    for o in scn.objects:
        for slot in o.material_slots:
            if slot.material is old_daub:
                slot.material = md
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old_daub:
                    nd.inputs['Material'].default_value = md
    # the gables kept the placeholder slot material 'own_daub' (the compiled daub is set by WallPanel's Set Material nodes, which the
    # gables do not carry): the judge saw them as "a flat, featureless brown sheet" (v39d room view). They have BL_PanelLocal, so
    # wall_z exists and the compiled daub's height-driven overlays land correctly.
    daub = md; placeholder = bpy.data.materials.get('own_daub'); fixed = []
    for o in scn.objects:
        if o.type == 'MESH':
            for s in o.material_slots:
                if s.material is placeholder and daub is not None and 'Walls' not in [getattr(m, 'node_group', None) and m.node_group.name for m in o.modifiers]:
                    s.material = daub; fixed.append(o.name)
    print('gable daub assigned to:', fixed)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v42.blend'), compress=True)
    print('saved materials_v42.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
