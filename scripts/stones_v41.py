"""Pass v41 (29 Dec 2026): the plinth as a real coursed rubble stone set, sized from the judge: v40 (0.22-0.42 m courses) read as
"four large perfectly rectangular slabs" with "no per-stone value variation" and "flat faces". Now 0.18-0.30 m courses (piers 0.15-0.24),
stones 1.4-2.4 x their course height, 20 mm joints, per-stone bevel 8-26 mm, subdivision 4 (3 cm cells) so the 7 cm face noise
shows, 5 stone colours spread over the ramp, lime mortar lighter than the stones. Each stone is a box proud of the mortar core
by 12-18 mm; the core is the old plinth object inset 14 mm along its normals. Also gives the gables the compiled daub (v39d: "flat,
featureless brown sheet"). Builds materials_v41.blend from v39c (A's daub)."""
import math, pathlib, random, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from mathutils import Vector

LAB = ROOT / 'out' / 'room' / 'lab'
JOINT, PROUD, DEPTH = 0.020, 0.015, 0.120       # m: joint width, how far a stone stands proud of the mortar, stone depth into the core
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
    """stone boundaries along a course: lengths 1.6..2.6 x course height, scaled to fit the span with joints."""
    total = hi - lo - JOINT; ls = []
    while sum(ls) + JOINT * len(ls) < total: ls.append(RNG.uniform(1.4, 2.4) * h)
    k = (total - JOINT * (len(ls) - 1)) / sum(ls)
    ls = [x * k for x in ls]; cuts = [lo]; 
    for x in ls: cuts.append(cuts[-1] + x + JOINT)
    cuts[-1] = hi
    return [(cuts[i] + (JOINT / 2 if i else 0), cuts[i + 1] - (JOINT / 2 if i + 1 < len(ls) else 0)) for i in range(len(ls))]


def add_stone(col, parent, centre, size, normal_axis, sign, stone_mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    o = bpy.context.object; o.name = 'stone_%04d' % len(col.objects)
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
    d = o.modifiers.new('face', 'DISPLACE'); d.texture = bpy.data.textures['stone_face_noise']; d.texture_coords = 'GLOBAL'; d.strength = RNG.uniform(0.010, 0.024); d.mid_level = 0.5
    return o


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v39c.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    tex = bpy.data.textures.new('stone_face_noise', 'CLOUDS'); tex.noise_scale = 0.07; tex.noise_depth = 2; tex.noise_basis = 'BLENDER_ORIGINAL'
    stone_mat = noise_mat('stone_rubble_v40', [(0.33, 0.29, 0.25), (0.27, 0.25, 0.23), (0.42, 0.38, 0.32), (0.30, 0.28, 0.25), (0.38, 0.34, 0.29)], 0.76,
                          [(9.0, 0.35), (260.0, 0.0012), (38.0, 0.004)])
    mortar_mat = noise_mat('mortar_lime_v40', [(0.68, 0.64, 0.57), (0.60, 0.57, 0.51)], 0.92, [(7.0, 0.25), (320.0, 0.0008), (45.0, 0.002)])   # lime mortar is lighter than the stones: the joint reads by value as well as by shade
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
                        size = [0.0, 0.0, 0.0]; size[2] = h - JOINT; size[axis] = L; size[other] = DEPTH
                        add_stone(col, core, centre, size, other, sign, stone_mat); tot += 1
    print('stones laid:', tot, 'on', len(cores), 'cores; courses', [(round(b - a, 2)) for a, b in courses][:6])
    # the gables kept the placeholder slot material 'own_daub' (the compiled daub is set by WallPanel's Set Material nodes, which the
    # gables do not carry): the judge saw them as "a flat, featureless brown sheet" (v39d room view). They have BL_PanelLocal, so
    # wall_z exists and the compiled daub's height-driven overlays land correctly.
    daub = bpy.data.materials.get('daub_wall_v39c'); placeholder = bpy.data.materials.get('own_daub'); fixed = []
    for o in scn.objects:
        if o.type == 'MESH':
            for s in o.material_slots:
                if s.material is placeholder and daub is not None and 'Walls' not in [getattr(m, 'node_group', None) and m.node_group.name for m in o.modifiers]:
                    s.material = daub; fixed.append(o.name)
    print('gable daub assigned to:', fixed)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v41.blend'), compress=True)
    print('saved materials_v41.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
