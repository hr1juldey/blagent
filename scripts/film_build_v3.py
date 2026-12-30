"""Build the film blockout to the master prompt's L1 standard (steps d, e, f of section L.0)
on top of the current blend (out/film/hitch_film.blend already built by film_build_v2 + film_gn + film_props):
  e) place ghat master built from the part library (film_parts.py): real lathe/tube/slab/arch/hull/figure parts,
     steps and balusters by KIT_array, foliage by KIT_scatter, true-dimension profiles for pavilion, towers, temple,
     boats; materials from film_parts.build_materials assigned to every mesh;
  f) a sun in the ghat and park scenes, point lamps at the lantern points, world colours;
  d) one scene per keyframe KF01..KF34, each with its camera named KFnn (caption lens) linked to the shared place collection.
Run after the v2 pipeline:  .venv/bin/python scripts/film_build_v3.py
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib
import film_parts as P
importlib.reload(P)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')
bpy.ops.wm.open_mainfile(filepath=BLEND)

mats = P.build_materials()

# --- extra lathe profiles measured from the reference frames (true metres) --------------------------------
P.PROFILES['tower_dome'] = [(2.5, 0.0), (2.62, 0.22), (2.45, 0.55), (2.0, 0.95), (1.35, 1.30), (0.6, 1.5), (0.12, 1.6)]
P.PROFILES['shikhara'] = [(2.4, 0.0), (2.46, 0.5), (2.34, 1.4), (2.05, 2.8), (1.65, 4.2), (1.25, 5.6), (0.85, 6.9), (0.55, 7.9), (0.32, 8.6), (0.16, 9.0)]
P.PROFILES['amalaka'] = [(1.1, 0.0), (1.25, 0.08), (1.25, 0.32), (1.1, 0.40)]
P.PROFILES['drum'] = [(1.8, 0.0), (1.86, 0.08), (1.86, 0.92), (1.8, 1.0)]

# water material: dark blue-green, glossy
water = P.stone_wet('water', base=(0.045, 0.085, 0.085), rough=0.16, wet=0.05, coat=0.3, scale=2.5, bump=0.12)
mats['water'] = water

def uvsphere(name, rx, ry, rz, segs=16, rings=10):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
    return P._mesh_from_bm(name, bm)

# --- replacement table: which part mesh / dimension per asset object name ----------------------------------
E = bpy.data.objects
def all_objects():
    seen = {}
    for sc in bpy.data.scenes:
        for o in sc.objects:
            seen[o.name] = o
    return seen

def replace_mesh(obj, new_me, align='center_z'):
    """Give obj the new mesh data; shift the new mesh so its bbox centre matches the old one's."""
    old = obj.data
    if old and old.vertices:
        ov = [v.co.copy() for v in old.vertices]
        oc = Vector(((min(v.x for v in ov) + max(v.x for v in ov)) / 2, (min(v.y for v in ov) + max(v.y for v in ov)) / 2, (min(v.z for v in ov) + max(v.z for v in ov)) / 2))
    else:
        oc = Vector()
    vs = [v.co for v in new_me.vertices]
    nc = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.y for v in vs) + max(v.y for v in vs)) / 2, (min(v.z for v in vs) + max(v.z for v in vs)) / 2))
    if align == 'center_z': new_me.transform(Matrix.Translation(Vector((oc.x - nc.x, oc.y - nc.y, oc.z - nc.z))))
    elif align == 'base': new_me.transform(Matrix.Translation(Vector((oc.x - nc.x, oc.y - nc.y, 0 - min(v.z for v in vs)))))
    obj.data = new_me
    return obj

# one mesh per replacement kind, shared by all objects that need it
REPL = {}
def part_mesh(kind, builder):
    if kind not in REPL: REPL[kind] = builder()
    return REPL[kind]

objs = all_objects()
changed = []
# steps: the GN_Flight instance sources
for nm, w in (('A_step_flight_unit', 10.0), ('A_step_rise_unit', 20.0)):
    o = E.get(nm)
    if o and o.type == 'MESH':
        me = part_mesh('step_%s' % nm, lambda w=w: P.slab('slab_step_w%.0f' % w, w, 0.45, 0.30, bevel=0.02))
        replace_mesh(o, me); changed.append(nm)
for nm in ('A_landing', 'landing'):
    o = E.get(nm)
    if o and o.type == 'MESH':
        replace_mesh(o, part_mesh('landing', lambda: P.slab('landing_slab_60x14x2.4', 60.0, 14.0, 2.4, bevel=0.02))); changed.append(nm)
for nm, key, builder in (
    ('A_pavilion_pillar', 'pillar', lambda: P.make_lathe_profile('lathe_pillar', 'pillar', 20)),
    ('A_pavilion_spire', 'spire', lambda: P.make_lathe_profile('lathe_spire', 'spire', 20)),
    ('A_pavilion_finial', 'finial', lambda: P.make_lathe_profile('lathe_finial', 'finial', 16)),
    ('A_pavilion_drum', 'drum', lambda: P.lathe('lathe_drum', P.PROFILES['drum'], 20)),
    ('A_pavilion_plinth', 'plinth', lambda: P.slab('slab_plinth_9x9x1', 9.0, 9.0, 1.0, bevel=0.02)),
    ('A_pavilion_roof', 'roof', lambda: P.slab('slab_roof_10x10x0.5', 10.0, 10.0, 0.5, bevel=0.02)),
    ('A_tower_dome', 'tower_dome', lambda: P.lathe('lathe_tower_dome', P.PROFILES['tower_dome'], 20)),
    ('A_tower_spire', 'tower_spire', lambda: P.lathe('lathe_tower_spire', [(0.5, 0.0), (0.36, 0.3), (0.22, 0.9), (0.12, 1.8), (0.04, 2.8), (0.01, 3.0)], 12)),
    ('A_temple_shikhara', 'shikhara', lambda: P.lathe('lathe_shikhara', P.PROFILES['shikhara'], 20)),
    ('A_temple_amalaka', 'amalaka', lambda: P.lathe('lathe_amalaka', P.PROFILES['amalaka'], 20)),
    ('A_finial', 'finial2', lambda: P.make_lathe_profile('lathe_finial_temple', 'finial', 16)),
    ('A_boat_hull', 'hull_boat', lambda: P.hull('hull_boat7', 7.0, 1.8, 0.95, n=12, rise=0.45)),
    ('A_skiff_hull', 'hull_skiff', lambda: P.hull('hull_skiff45', 4.5, 1.3, 0.6, n=10, rise=0.3)),
    ('A_lamp_post', 'lamp_post', lambda: P.make_lathe_profile('lathe_lamp_post', 'lamp_post', 14)),
    ('A_lamp_head', 'lamp_head', lambda: P.make_lathe_profile('lathe_lamp_head', 'lamp_head', 16)),
    ('A_lantern', 'lamp_globe', lambda: P.make_lathe_profile('lathe_lamp_globe', 'lamp_globe', 14)),
    ('A_lantern_post', 'lantern_post', lambda: P.make_lathe_profile('lathe_lantern_post', 'lamp_post', 12)),
    ('A_bowl_prop', 'bowl', lambda: P.make_lathe_profile('lathe_bowl', 'bowl', 18)),
    ('A_tree_canopy', 'canopy', lambda: uvsphere('ellipsoid_tree_canopy', 2.5, 2.5, 2.0)),
    ('A_palm_crown', 'palm_crown', lambda: P.palm_fronds('palm_fronds', 1.9, 9)),
    ('A_column', 'column', lambda: P.lathe('lathe_column', [(0.42, 0.0), (0.42, 0.10), (0.36, 0.14), (0.33, 0.24), (0.30, 0.30), (0.30, 5.0), (0.34, 5.04), (0.40, 5.12), (0.46, 5.18), (0.46, 5.28), (0.30, 5.30)], 20)),
    ('A_rail_unit', 'rail_unit', lambda: P.tube('tube_rail_1.5', [Vector((-0.75, 0, 0)), Vector((0, 0.01, 0.0)), Vector((0.75, 0, 0))], 0.035, segments=8)),
    ('A_balcony_bar', 'balcony_bar', lambda: P.tube('tube_rail_0.9', [Vector((0, 0, 0)), Vector((0, 0, 0.9))], 0.03, segments=8)),
):
    o = E.get(nm)
    if o and o.type == 'MESH':
        replace_mesh(o, part_mesh(key, builder)); changed.append(nm)

# figure stand-in for the shots that need a person (KF-01 hooded figure at the landing, measured mask centroid ~ (780,590))
fig = part_mesh('figure', lambda: P.figure('figure_1.65', 1.65))
fig.name = 'figure_1.65'

# --- materials by name rule --------------------------------------------------------------------------------
def mat_for(name):
    n = name.lower()
    if 'water' in n: return 'water'
    if 'flame' in n or 'lantern' in n or 'globe' in n or 'lamp_head' in n: return 'lamp_glow' if ('globe' in n or 'lantern' in n or 'flame' in n) else 'metal_dark'
    if any(k in n for k in ('bowl', 'diya')): return 'brass'
    if any(k in n for k in ('finial', 'amalaka')): return 'brass'
    if any(k in n for k in ('boat', 'skiff', 'oar', 'canopy', 'hull')): return 'wood'
    if any(k in n for k in ('tree', 'palm', 'leaf', 'foliage')): return 'leaf'
    if any(k in n for k in ('rail', 'fence', 'bar_', 'pole', 'wire', 'ladder', 'bin', 'shed_post', 'lamp_post', 'lamp_head', 'lantern_post', 'jetty')): return 'metal_dark'
    if any(k in n for k in ('cloth', 'tarp', 'flag', 'marigold', 'poster', 'sign', 'notice')): return 'cloth'
    if any(k in n for k in ('brick', 'paver', 'planter', 'red_brick')): return 'brick'
    if any(k in n for k in ('column', 'colonnade', 'ceiling', 'backwall')): return 'plaster_pale'
    if any(k in n for k in ('step', 'flight', 'landing')): return 'step_top' if 'step' in n else 'stone_wet'
    if any(k in n for k in ('palace', 'tower', 'temple', 'retaining', 'wall', 'bank', 'chhatri', 'jharokha', 'pavilion')): return 'stone_dry'
    return 'stone_wet'

assigned = 0
for o in all_objects().values():
    if o.type != 'MESH': continue
    key = mat_for(o.name)
    m = mats[key]
    o.data.materials.clear(); o.data.materials.append(m)
    for poly in o.data.polygons: poly.material_index = 0
    assigned += 1

# --- sun + world colours ------------------------------------------------------------------------------------
for sname, sun_energy, sun_rot, world_col in (('Munshi_Ghat', 1.6, (math.radians(52), 0, math.radians(-25)), (0.52, 0.58, 0.66)),
                                             ('Millennium_Park', 2.0, (math.radians(58), 0, math.radians(35)), (0.55, 0.6, 0.66))):
    sc = bpy.data.scenes[sname]
    sun = next((o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN'), None)
    if sun is None:
        ld = bpy.data.lights.new(sname + '_sun', 'SUN'); sun = bpy.data.objects.new(sname + '_sun', ld); sc.collection.objects.link(sun)
    sun.data.energy = sun_energy; sun.rotation_euler = sun_rot
    if sc.world is None: sc.world = bpy.data.worlds.new(sname + '_world')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    if bg: bg.inputs['Color'].default_value = (*world_col, 1); bg.inputs['Strength'].default_value = 1.0

# point lamps at the park lantern points (section 7.3.2): 4 lanterns at x -9,-3,3,9 y -0.3
mp = bpy.data.scenes['Millennium_Park']
lamps_added = 0
for o in list(mp.objects):
    if o.name.startswith('lantern_') and 'post' not in o.name:
        ld = bpy.data.lights.new('lamp_' + o.name, 'POINT'); ld.energy = 120.0; ld.color = (1.0, 0.72, 0.42); ld.shadow_soft_size = 0.15
        lo = bpy.data.objects.new('lamp_' + o.name, ld); mp.collection.objects.link(lo); lo.location = o.location + Vector((0, 0, 0.05)); lamps_added += 1

# --- KIT_scatter foliage on the park tree canopies (section 7.4.2) ------------------------------------------
import film_kits as K
arr_g, scat_g, merg_g = K.build_kits()
# build_kits() creates groups in bpy.data.node_groups; re-link them to the current open file's namespaces
def make_scatter(surface_obj, density, seed, name):
    carrier_me = bpy.data.meshes.new(name + '_me')
    car = bpy.data.objects.new(name, carrier_me); surface_obj.users_collection[0].objects.link(car)
    car.location = surface_obj.location.copy()
    md = car.modifiers.new('KIT_scatter', 'NODES'); md.node_group = bpy.data.node_groups['KIT_scatter']
    ids = {s.name: s.identifier for s in md.node_group.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    md.properties.inputs[ids['Surface']]['value'] = surface_obj
    md.properties.inputs[ids['Object']]['value'] = leaves_obj
    md.properties.inputs[ids['Density']]['value'] = density
    md.properties.inputs[ids['Seed']]['value'] = seed
    surface_obj.hide_render = True; surface_obj.hide_viewport = True
    return car

leaves_me = P.leaf_card('leaves_clump', n=10); leaves_me.materials.append(mats['leaf'])
leaves_obj = bpy.data.objects.new('A_leaves_clump_obj', leaves_me); mp.collection.objects.link(leaves_obj); leaves_obj.location = (0, 0, -30)
controls = 0
for o in list(mp.objects):
    if o.name.startswith('tree_canopy_') and o.type == 'MESH':
        make_scatter(o, 2.5, controls * 7 + 3, 'foliage_scatter_%d' % controls); controls += 1

# --- KIT_array: balusters along the park fence (picket fence replaced by balusters) -------------------------
# keep picket_fence as the rail top and add a KIT_array of balusters along it
bal_me = P.make_lathe_profile('lathe_baluster', 'baluster', 14); bal_me.materials.append(mats['stone_wet'])
bal_obj = bpy.data.objects.new('A_baluster_obj', bal_me); mp.collection.objects.link(bal_obj); bal_obj.location = (0, 0, -30)
fence = mp.objects.get('picket_fence')
if fence:
    car_me = bpy.data.meshes.new('baluster_array_me'); car = bpy.data.objects.new('baluster_array', car_me); mp.collection.objects.link(car)
    md = car.modifiers.new('KIT_array', 'NODES'); md.node_group = bpy.data.node_groups['KIT_array']
    ids = {s.name: s.identifier for s in md.node_group.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    for k, v in (('Object', bal_obj), ('Count', 64), ('A', (-9.6, -4.4, 0.0)), ('B', (9.6, -4.4, 0.0)), ('Scale', (1.6, 1.6, 0.95))):
        md.properties.inputs[ids[k]]['value'] = v

# --- one scene per keyframe (section 7.5.1), camera named KFnn (section 7.5.3) ---------------------------
CAM_OBJ = {
    1: 'Munshi_Ghat_cam', 2: 'KF-02_cam', 3: 'KF-03_cam', 4: 'KF-04_cam', 5: 'KF-05_cam', 6: 'KF-06_cam', 7: 'KF-07_cam', 8: 'KF-08_cam',
    9: 'KF-09_cam', 10: 'KF-10_cam', 11: 'KF-11_cam', 12: 'KF-12_cam', 13: 'KF-13_cam', 14: 'KF-14_cam', 15: 'KF-15_cam', 16: 'KF-16_cam',
    17: 'KF-17_cam', 18: 'KF-18_cam', 19: 'KF-19_cam', 20: 'KF-20_cam', 21: 'KF-21_cam', 22: 'KF-22_cam', 23: 'KF-23_cam', 24: 'KF-24_cam',
    25: 'Millennium_Park_cam', 26: 'KF-26_cam', 27: 'KF-27_cam', 28: 'KF-28_cam', 29: 'KF-29_cam', 30: 'KF-30_cam', 31: 'KF-31_cam', 32: 'KF-32_cam',
    33: 'KF-33_cam', 34: 'KF-34_cam'}
PARK_KFS = {5, 6, 8, 11, 12, 14, 16, 18, 22, 24, 25, 28, 30, 33, 34}
# shared collections
def shared_collection(scene_name, coll_name):
    sc = bpy.data.scenes[scene_name]
    col = bpy.data.collections.get(coll_name)
    if col is None:
        col = bpy.data.collections.new(coll_name); sc.collection.children.link(col)
        for o in list(sc.objects):
            if o.name in (o.name for o in sc.objects):   # move scene-level objects into the shared collection
                try: sc.collection.objects.unlink(o)
                except Exception: pass
                col.objects.link(o)
    return sc, col

ghat_sc, ghat_col = shared_collection('Munshi_Ghat', 'Ghat_shared')
park_sc, park_col = shared_collection('Millennium_Park', 'Park_shared')
new_scenes = []
for k in range(1, 35):
    name = 'KF%02d' % k
    sc = bpy.data.scenes.get(name)
    if sc: bpy.data.scenes.remove(sc)
    sc = bpy.data.scenes.new(name)
    src_scene = park_sc if k in PARK_KFS else ghat_sc
    sc.collection.children.link(park_col if k in PARK_KFS else ghat_col)
    sc.world = src_scene.world
    src_cam = bpy.data.objects[CAM_OBJ[k]]
    co = bpy.data.objects.new(name, src_cam.data.copy()); co.name = name
    co.location = src_cam.location; co.rotation_euler = src_cam.rotation_euler; co.rotation_mode = src_cam.rotation_mode
    sc.collection.objects.link(co); sc.camera = co
    sun_src = next((o for o in src_scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN'), None)
    if sun_src:
        lo = bpy.data.objects.new(name + '_sun', sun_src.data); sc.collection.objects.link(lo); lo.rotation_euler = sun_src.rotation_euler
    sc.render.resolution_x, sc.render.resolution_y = 1344, 756
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 16
    new_scenes.append(name)

bpy.ops.wm.save_as_mainfile(filepath=BLEND)
# --- inventory ---------------------------------------------------------------------------------------------
dg = bpy.context.evaluated_depsgraph_get()
gh = bpy.data.scenes['Munshi_Ghat']; pk = bpy.data.scenes['Millennium_Park']
def census(scene):
    dg = bpy.context.evaluated_depsgraph_get()
    with bpy.context.temp_override(scene=scene):
        dg = bpy.context.evaluated_depsgraph_get()
        faces = 0; verts = 0; inst = 0
        for o in scene.objects:
            if o.type != 'MESH': continue
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            faces += len(me.polygons); verts += len(me.vertices); ev.to_mesh_clear()
        inst = sum(1 for oi in dg.object_instances if oi.is_instance)
    return len([o for o in scene.objects if o.type == 'MESH']), verts, faces, inst
g = census(gh); p = census(pk)
print('V3 ghat meshes %d verts %d faces %d instances %d' % g)
print('V3 park meshes %d verts %d faces %d instances %d' % p)
print('V3 materials in file %d: %s' % (len(bpy.data.materials), ', '.join(sorted(m.name for m in bpy.data.materials))))
print('V3 scenes %d: %s' % (len(bpy.data.scenes), ' '.join(s.name for s in bpy.data.scenes)))
print('V3 lamps added %d, foliage scatter carriers %d, replaced assets %d, materials assigned to %d objects' % (lamps_added, controls, len(changed), assigned))
print('V3 sun energies', {s.name: [o.data.energy for o in s.objects if o.type == 'LIGHT' and o.data.type == 'SUN'] for s in (gh, pk)})
