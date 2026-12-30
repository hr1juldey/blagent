"""Build out/film/hitch_film.blend v2 in ONE bpy process: MASTER (assets) + Munshi_Ghat + Millennium_Park blockouts, then the cameras.
Scene frame: bank along X, river toward -Y, palaces toward +Y. Landing top z = 0, water z = -2.4. Matcap and random colours; no EEVEE, no Cycles.
Layout from frame r-005 (KF-03): a landing with a flight down to the water and flights rising to the palaces; an open pavilion (chhatri)
on the landing near the river edge with arches on its river face AND on its side faces (two perpendicular faces, the trap the owner named);
a tall palace left with a corner tower, a long palace right with a tower, a nagara temple further along, boats at the foot of the flight.
Asset separation: docs/design/FILM_ASSETS_MUNSHI_GHAT.md."""
import bpy, math, os
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.read_homefile(use_empty=True)
WATER_Z = -2.4

def coll(name, parent):
    c = bpy.data.collections.new(name); parent.children.link(c); return c

def _finish(o, name, c, col):
    o.name = name
    for x in list(o.users_collection): x.objects.unlink(o)
    c.objects.link(o); o.color = col; return o

def box(name, c, size, loc, rot=(0, 0, 0), col=(0.75, 0.65, 0.5, 1)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, c, col)

def cyl(name, c, r, h, loc, rot=(0, 0, 0), n=24, r2=None, col=(0.75, 0.65, 0.5, 1)):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r2, depth=h, location=loc, rotation=rot)
    return _finish(bpy.context.object, name, c, col)

def matcap(scene):
    sh = scene.display.shading; sh.light = 'MATCAP'; sh.color_type = 'RANDOM'; sh.show_cavity = True

def new_scene(name, lens):
    sc = bpy.data.scenes.new(name); sc.world = bpy.data.worlds.new(name + '_world')
    cd = bpy.data.cameras.new(name + '_cam'); cd.lens = lens; cd.sensor_width = 36; cd.sensor_fit = 'HORIZONTAL'
    co = bpy.data.objects.new(name + '_cam', cd); sc.collection.objects.link(co); sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 1344, 756
    sun = bpy.data.lights.new(name + '_sun', 'SUN'); sun.energy = 2.5
    so = bpy.data.objects.new(name + '_sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(55), 0, math.radians(-30))
    matcap(sc); return sc

def link(scene, name, src, loc=(0, 0, 0), rot=(0, 0, 0)):
    """A linked duplicate of a MASTER mesh: the scene owns the placement, MASTER owns the geometry."""
    o = bpy.data.objects.new(name, src.data); scene.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.color = src.color; return o

def array(o, count, offset):
    a = o.modifiers.new('array', 'ARRAY'); a.count = count; a.use_relative_offset = False; a.use_constant_offset = True; a.constant_offset_displace = offset; return a

# ---- MASTER: asset families (one object per component; the scenes link these meshes) --------------------
master = bpy.context.scene; master.name = 'MASTER'
A = coll('Assets', master.collection); G = coll('Ghat', A); P = coll('Park', A); W = coll('Water', A); S = coll('Sky', A)
sand, dark, iron, ochre = (0.78, 0.68, 0.52, 1), (0.5, 0.42, 0.33, 1), (0.12, 0.12, 0.12, 1), (0.72, 0.42, 0.22, 1)
M = {}
M['step_dn'] = box('step_flight_unit', G, (10, 0.5, 0.3), (0, 0, 0), col=sand)
M['step_up'] = box('step_rise_unit', G, (20, 0.5, 0.3), (0, 0, 0), col=sand)
M['landing'] = box('landing', G, (60, 14, 2.4), (0, 4, -1.2), col=sand)
M['plinth'] = box('pavilion_plinth', G, (9, 9, 1.0), (0, 0, 0), col=sand)
M['pillar'] = box('pavilion_pillar', G, (0.6, 0.6, 3.2), (0, 0, 0), col=sand)
M['front'] = box('pavilion_arch_front', G, (9, 0.4, 3.2), (0, 0, 0), col=sand)
M['side'] = box('pavilion_arch_side', G, (0.4, 9, 3.2), (0, 0, 0), col=sand)
M['cutf'] = cyl('arch_cut_front', G, 1.05, 1.0, (0, 0, 0), (math.pi / 2, 0, 0), n=24, col=dark)
M['cuts'] = cyl('arch_cut_side', G, 1.05, 1.0, (0, 0, 0), (0, math.pi / 2, 0), n=24, col=dark)
M['roof'] = box('pavilion_roof', G, (10, 10, 0.5), (0, 0, 0), col=sand)
M['drum'] = cyl('pavilion_drum', G, 1.8, 1.0, (0, 0, 0), n=16, col=sand)
M['spire'] = cyl('pavilion_spire', G, 1.5, 4.5, (0, 0, 0), n=16, r2=0.15, col=sand)
M['fin'] = cyl('finial', G, 0.18, 0.8, (0, 0, 0), n=8, r2=0.02, col=ochre)
M['pal_l'] = box('palace_left', G, (26, 12, 16), (0, 0, 0), col=sand)
M['pal_r'] = box('palace_right', G, (24, 12, 14), (0, 0, 0), col=sand)
M['tower'] = cyl('tower_oct', G, 2.5, 20, (0, 0, 0), n=8, col=sand)
M['dome'] = cyl('tower_dome', G, 2.5, 1.6, (0, 0, 0), n=16, r2=0.3, col=sand)
M['tspire'] = cyl('tower_spire', G, 0.5, 3.0, (0, 0, 0), n=12, r2=0.05, col=ochre)
M['shikhara'] = cyl('temple_shikhara', G, 2.4, 9.0, (0, 0, 0), n=8, r2=0.7, col=ochre)
M['amalaka'] = cyl('temple_amalaka', G, 1.1, 0.4, (0, 0, 0), n=16, col=ochre)
M['hull'] = box('boat_hull', G, (7, 1.6, 0.9), (0, 0, 0), col=dark)
M['bank'] = box('bank_far', S, (320, 4, 7), (0, 0, 0), col=(0.55, 0.58, 0.6, 1))
# park
M['rail'] = box('rail_unit', P, (1.5, 0.15, 1.05), (0, 0, 0), col=iron)
M['pier'] = box('rail_pier', P, (0.45, 0.45, 1.25), (0, 0, 0), col=sand)
M['paver'] = box('paver_unit', P, (1.5, 6.0, 0.15), (0, 0, 0), col=(0.42, 0.42, 0.43, 1))
M['post'] = cyl('lamp_post', P, 0.07, 4.5, (0, 0, 0), n=10, col=iron)
M['head'] = cyl('lamp_head', P, 0.28, 0.5, (0, 0, 0), n=8, r2=0.05, col=(0.95, 0.8, 0.45, 1))
M['column'] = cyl('colonnade_column', P, 0.4, 5.5, (0, 0, 0), n=16, col=(0.86, 0.86, 0.83, 1))
M['ceiling'] = box('colonnade_ceiling', P, (6.0, 5.0, 0.3), (0, 0, 0), col=(0.86, 0.86, 0.83, 1))
M['back'] = box('colonnade_backwall', P, (6.0, 0.4, 6.2), (0, 0, 0), col=(0.8, 0.8, 0.77, 1))
M['tree'] = cyl('tree_canopy', P, 2.6, 4.0, (0, 0, 0), n=10, r2=1.2, col=(0.22, 0.34, 0.2, 1))
M['trunk'] = cyl('tree_trunk', P, 0.18, 3.0, (0, 0, 0), n=8, col=(0.3, 0.22, 0.15, 1))
M['bay'] = box('window_bay', G, (1.4, 0.35, 2.0), (0, 0, 0), col=dark)
M['cornice'] = box('cornice_band', G, (1.0, 0.5, 0.3), (0, 0, 0), col=sand)
M['slab'] = box('balcony_slab', G, (1.0, 1.4, 0.25), (0, 0, 0), col=sand)
M['merlon'] = box('parapet_merlon', G, (0.5, 0.3, 0.5), (0, 0, 0), col=sand)
M['bar'] = box('balcony_bar', G, (0.06, 0.06, 0.9), (0, 0, 0), col=iron)
bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0)); M['water'] = _finish(bpy.context.object, 'water_plane', W, (0.35, 0.45, 0.5, 1))
for c in (G, P, W, S):
    for o in c.objects: o.name = 'A_' + o.name      # assets carry the A_ prefix, so the scene links keep clean names
M['deck'] = box('bridge_deck', P, (14, 260, 2), (0, 0, 0), col=(0.6, 0.62, 0.66, 1))
M['pylon'] = cyl('bridge_pylon', P, 3.0, 60, (0, 0, 0), n=6, col=(0.6, 0.62, 0.66, 1))
matcap(master)

# ---- Munshi_Ghat: placement of the linked assets --------------------------------------------------------
mg = new_scene('Munshi_Ghat', 24)
link(mg, 'landing', M['landing'], (0, 4, -1.2))
array(link(mg, 'flight_down', M['step_dn'], (0, -3.25, -0.15)), 8, (0, -0.5, -0.3))
for i, x in enumerate((-24, 24)):
    array(link(mg, f'flight_up_{i}', M['step_up'], (x, 11.25, 0.15)), 6, (0, 0.5, 0.3))
PX, PY = -2.0, 1.0                      # the pavilion: arches on the river face and on both side faces (perpendicular)
link(mg, 'pavilion_plinth', M['plinth'], (PX, PY, 0.5))
for i, (dx, dy) in enumerate(((-3.8, -3.8), (3.8, -3.8), (-3.8, 3.8), (3.8, 3.8))):
    link(mg, f'pavilion_pillar_{i}', M['pillar'], (PX + dx, PY + dy, 2.6))
fw = link(mg, 'pavilion_front', M['front'], (PX, PY - 4.3, 2.6))
for k, dx in enumerate((-2.9, 0, 2.9)):
    c = link(mg, f'cut_front_{k}', M['cutf'], (PX + dx, PY - 4.3, 2.6)); c.hide_render = True; c.display_type = 'WIRE'
    b = fw.modifiers.new(f'arch{k}', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
for i, sx in enumerate((-1, 1)):
    sw = link(mg, f'pavilion_side_{i}', M['side'], (PX + sx * 4.3, PY, 2.6))
    for k, dy in enumerate((-2.2, 2.2)):
        c = link(mg, f'cut_side_{i}{k}', M['cuts'], (PX + sx * 4.3, PY + dy, 2.6)); c.hide_render = True; c.display_type = 'WIRE'
        b = sw.modifiers.new(f'arch{k}', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
link(mg, 'pavilion_roof', M['roof'], (PX, PY, 4.45)); link(mg, 'pavilion_drum', M['drum'], (PX, PY, 5.2))
link(mg, 'pavilion_spire', M['spire'], (PX, PY, 7.95)); link(mg, 'pavilion_finial', M['fin'], (PX, PY, 10.6))
link(mg, 'palace_left', M['pal_l'], (-26, 20, 8))
link(mg, 'tower_left', M['tower'], (-14.5, 15.5, 10)); link(mg, 'dome_left', M['dome'], (-14.5, 15.5, 20.8)); link(mg, 'tspire_left', M['tspire'], (-14.5, 15.5, 23.1))
link(mg, 'palace_right', M['pal_r'], (16, 22, 7))
link(mg, 'tower_right', M['tower'], (27.5, 17, 11)); link(mg, 'dome_right', M['dome'], (27.5, 17, 22.8)); link(mg, 'tspire_right', M['tspire'], (27.5, 17, 25.1))
link(mg, 'temple_shikhara', M['shikhara'], (62, -0.5, 4.5)); link(mg, 'temple_amalaka', M['amalaka'], (62, -0.5, 9.2)); link(mg, 'temple_finial', M['fin'], (62, -0.5, 9.8))
def facade(name, x0, x1, yface, storeys_z, balconies=False):
    n = int((x1 - x0) / 2.0)
    for k, z in enumerate(storeys_z):
        w = link(mg, f'{name}_bays_{k}', M['bay'], (x0 + 1.0, yface - 0.18, z)); array(w, n, (2.0, 0, 0))
        c = link(mg, f'{name}_cornice_{k}', M['cornice'], (x0 + 0.5, yface - 0.25, z - 1.3)); array(c, int((x1 - x0) / 1.0), (1.0, 0, 0))
        if balconies:
            sl = link(mg, f'{name}_slab_{k}', M['slab'], (x0 + 0.5, yface - 0.7, z - 1.0)); array(sl, int((x1 - x0) / 1.0), (1.0, 0, 0))
            br = link(mg, f'{name}_bar_{k}', M['bar'], (x0 + 0.5, yface - 1.35, z - 0.4)); array(br, int((x1 - x0) / 0.25), (0.25, 0, 0))
    m = link(mg, f'{name}_merlons', M['merlon'], (x0 + 0.25, yface - 0.2, storeys_z[-1] + 1.9)); array(m, int((x1 - x0) / 1.0), (1.0, 0, 0))
facade('palace_left', -39.0, -13.0, 14.0, (3.0, 7.0, 11.0, 14.5))
facade('palace_right', 4.0, 28.0, 16.0, (2.6, 6.2, 9.8, 13.0), balconies=True)
link(mg, 'boat_0', M['hull'], (-2, -10.5, WATER_Z + 0.45), (0, 0, math.radians(12)))
link(mg, 'boat_1', M['hull'], (16, -9.5, WATER_Z + 0.45), (0, 0, math.radians(-8)))
link(mg, 'water', M['water'], (0, 0, WATER_Z)); link(mg, 'bank_far', M['bank'], (0, -130, WATER_Z + 2.5))

# ---- Millennium_Park: the Hooghly on +Y here (both park frames look along the bank with the bridge ahead, river left in KF-05) ----
mp = new_scene('Millennium_Park', 28)
array(link(mp, 'rail', M['rail'], (-9, 1.0, 0.52)), 12, (1.5, 0, 0))
array(link(mp, 'rail_pier', M['pier'], (-9.75, 1.0, 0.62)), 13, (1.5, 0, 0))
array(link(mp, 'pavers', M['paver'], (-9, -2.0, -0.075)), 12, (1.5, 0, 0))
array(link(mp, 'lamp_post', M['post'], (-8, -0.3, 2.25)), 4, (6, 0, 0))
array(link(mp, 'lamp_head', M['head'], (-8, -0.3, 4.75)), 4, (6, 0, 0))
for i, (x, y) in enumerate(((4.0, -5.5), (8.0, -5.5), (4.0, -9.5), (8.0, -9.5))):
    link(mp, f'column_{i}', M['column'], (x, y, 2.75))
link(mp, 'colonnade_ceiling', M['ceiling'], (6, -7.5, 5.65)); link(mp, 'colonnade_backwall', M['back'], (6, -10.2, 3.1))
for i, x in enumerate((-10, -2, 10)):
    link(mp, f'tree_trunk_{i}', M['trunk'], (x, -5.5, 1.5)); link(mp, f'tree_canopy_{i}', M['tree'], (x, -5.5, 5.5))
link(mp, 'water', M['water'], (0, 0, -1.4))
link(mp, 'bridge_deck', M['deck'], (150, 200, 25))                      # the crossing ahead (+X), spanning the river (+Y)
link(mp, 'pylon_60', M['pylon'], (150, 60, 30)); link(mp, 'pylon_300', M['pylon'], (150, 300, 30))

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('FILM v2 saved', OUT, 'objects per scene', {s.name: len(s.objects) for s in bpy.data.scenes})
# the cameras, in the same process
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'film_cameras_v2.py')).read())
