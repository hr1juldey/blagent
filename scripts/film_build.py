"""Build out/film/hitch_film.blend: MASTER scene with the assets, Munshi_Ghat and Millennium_Park scenes linking them.
Blockout only: primitives, flat shading, matcap and random colours for the viewport (no EEVEE, no Cycles)."""
import bpy, math, os, sys

OUT = os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend')
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.wm.read_homefile(use_empty=True)

def coll(name, parent):
    c = bpy.data.collections.new(name); parent.children.link(c); return c

def box(name, c, size, loc=(0, 0, 0), rot=(0, 0, 0), col=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    for x in list(o.users_collection): x.objects.unlink(o)
    c.objects.link(o)
    o.color = col or (0.8, 0.8, 0.8, 1)
    return o

def cyl(name, c, r, h, loc, rot=(0, 0, 0), n=24, col=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    for x in list(o.users_collection): x.objects.unlink(o)
    c.objects.link(o); o.color = col or (0.8, 0.8, 0.8, 1)
    return o

def matcap(scene):
    sh = scene.display.shading
    sh.light = 'MATCAP'; sh.color_type = 'RANDOM'; sh.show_cavity = True

# ---- MASTER: the assets -----------------------------------------------------------------------------
master = bpy.context.scene; master.name = 'MASTER'
root = master.collection
A = coll('Assets', root)
G = coll('Ghat', A); P = coll('Park', A); W = coll('Water', A); S = coll('Sky', A)
# ghat: one step unit (arrayed in the scene), one arch bay (a wall with an arched opening), one balcony, one boat hull
box('step_unit', G, (6.0, 0.45, 0.22), (0, 0, 0.11), col=(0.75, 0.6, 0.4, 1))
bay = box('arch_bay', G, (5.0, 0.6, 7.0), (0, 0, 3.5), col=(0.7, 0.55, 0.4, 1))
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1.3, depth=1.0, location=(0, 0, 1.3 + 0.6), rotation=(math.pi / 2, 0, 0))
cut = bpy.context.object; cut.name = 'arch_cut'
for x in list(cut.users_collection): x.objects.unlink(cut)
G.objects.link(cut); cut.hide_render = True; cut.hide_viewport = True
b = bay.modifiers.new('arch', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = cut
box('balcony', G, (5.0, 1.4, 0.2), (0, -1.0, 4.4), col=(0.6, 0.5, 0.4, 1))
box('boat_hull', G, (7.0, 1.6, 0.9), (0, 0, 0.45), col=(0.45, 0.32, 0.2, 1))
# park: balustrade unit (instanced 15 m), paver unit, one colonnade bay (four columns and a beam), one lamp
box('balustrade_unit', P, (1.5, 0.3, 1.0), (0, 0, 0.5), col=(0.8, 0.8, 0.78, 1))
box('paver_unit', P, (1.5, 3.0, 0.12), (0, 0, -0.06), col=(0.55, 0.55, 0.55, 1))
for i, x in enumerate((-2.0, 2.0)):
    for j, y in enumerate((-1.5, 1.5)):
        cyl(f'column_{i}{j}', P, 0.35, 5.0, (x, y, 2.5), col=(0.85, 0.85, 0.82, 1))
box('colonnade_beam', P, (5.2, 4.2, 0.6), (0, 0, 5.3), col=(0.85, 0.85, 0.82, 1))
cyl('lamp_post', P, 0.06, 3.2, (0, 0, 1.6), n=12, col=(0.2, 0.2, 0.2, 1))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(0, 0, 3.3))
lamp = bpy.context.object; lamp.name = 'lamp_head'
for x in list(lamp.users_collection): x.objects.unlink(lamp)
P.objects.link(lamp); lamp.color = (0.95, 0.75, 0.3, 1)
# water and sky
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
water = bpy.context.object; water.name = 'water_plane'
for x in list(water.users_collection): x.objects.unlink(water)
W.objects.link(water); water.color = (0.3, 0.45, 0.5, 1)
matcap(master)

def place(scene, name, asset_coll, loc):
    e = bpy.data.objects.new(name, None); e.instance_type = 'COLLECTION'; e.instance_collection = asset_coll
    e.location = loc; scene.collection.objects.link(e); return e

def new_scene(name, cam_loc, cam_rot, lens):
    sc = bpy.data.scenes.new(name); sc.world = bpy.data.worlds.new(name + '_world')
    cd = bpy.data.cameras.new(name + '_cam'); cd.lens = lens; cd.sensor_width = 36
    co = bpy.data.objects.new(name + '_cam', cd); co.location = cam_loc; co.rotation_euler = [math.radians(a) for a in cam_rot]
    sc.collection.objects.link(co); sc.camera = co
    matcap(sc); return sc

# ---- Munshi_Ghat: stairs arrayed toward the river, the facade with two bays behind, water in front -------
mg = new_scene('Munshi_Ghat', (0, -18, 3.5), (78, 0, 0), 35)
src = bpy.data.objects['step_unit']
step_link = bpy.data.objects.new('stairs_flight', src.data); mg.collection.objects.link(step_link)
arr = step_link.modifiers.new('flight', 'ARRAY'); arr.count = 28; arr.use_relative_offset = True; arr.relative_offset_displace = (0, 0, 1.0)
arr.use_relative_offset = False; arr.use_constant_offset = True; arr.constant_offset_displace = (0, 0.45, 0.22)
step_link.location = (0, 0, 0)
# the facade: two arch bays side by side, balcony on top, set back behind the stairs
fac = bpy.data.objects.new('facade', bpy.data.objects['arch_bay'].data.copy())
mg.collection.objects.link(fac); fac.location = (0, 14.5, 6.2)
farr = fac.modifiers.new('bays', 'ARRAY'); farr.count = 2; farr.use_relative_offset = False; farr.use_constant_offset = True; farr.constant_offset_displace = (5.0, 0, 0)
# the cutters for the two bays
for k in range(2):
    c = bpy.data.objects.new(f'arch_cut_{k}', bpy.data.objects['arch_cut'].data); mg.collection.objects.link(c)
    c.location = (5.0 * k, 14.5 - 0.6, 6.2 + 1.3 + 0.6); c.rotation_euler = (math.pi / 2, 0, 0); c.hide_render = True; c.display_type = 'WIRE'
# the boolean on the facade uses both cutters: one modifier each (array applies before; so build the booleans first, then array)
for m in list(fac.modifiers): fac.modifiers.remove(m)
for k in range(2):
    c = bpy.data.objects[f'arch_cut_{k}']
    bm = fac.modifiers.new(f'arch{k}', 'BOOLEAN'); bm.operation = 'DIFFERENCE'; bm.object = c; bm.solver = 'EXACT'
farr = fac.modifiers.new('bays', 'ARRAY'); farr.count = 1
bal = bpy.data.objects.new('balcony', bpy.data.objects['balcony'].data); mg.collection.objects.link(bal); bal.location = (0, 13.4, 10.6)
boat = bpy.data.objects.new('boat', bpy.data.objects['boat_hull'].data); mg.collection.objects.link(boat); boat.location = (-6, -14, 0.2); boat.rotation_euler = (0, 0, math.radians(25))
wp = bpy.data.objects.new('water', bpy.data.objects['water_plane'].data); mg.collection.objects.link(wp); wp.location = (0, -40, 0)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3; so = bpy.data.objects.new('sun', sun); mg.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(-35))

# ---- Millennium_Park: the balustrade along the river, the paver strip, one colonnade bay, the lamp -----------
mp = new_scene('Millennium_Park', (0, -12, 1.7), (84, 0, 0), 40)
rail = bpy.data.objects.new('balustrade', bpy.data.objects['balustrade_unit'].data); mp.collection.objects.link(rail)
ra = rail.modifiers.new('run', 'ARRAY'); ra.count = 10; ra.use_relative_offset = False; ra.use_constant_offset = True; ra.constant_offset_displace = (1.5, 0, 0)
rail.location = (-7.5, 3.0, 0)
pav = bpy.data.objects.new('pavers', bpy.data.objects['paver_unit'].data); mp.collection.objects.link(pav)
pa = pav.modifiers.new('run', 'ARRAY'); pa.count = 10; pa.use_relative_offset = False; pa.use_constant_offset = True; pa.constant_offset_displace = (1.5, 0, 0)
pav.location = (-7.5, 1.5, 0)
# colonnade bay: link the four columns and the beam directly (linked duplicates of the master meshes)
for nm in ('column_00', 'column_01', 'column_10', 'column_11', 'colonnade_beam'):
    o = bpy.data.objects[nm]
    d = bpy.data.objects.new('park_' + nm, o.data); mp.collection.objects.link(d); d.location = (o.location.x, o.location.y - 4.0, o.location.z)
for nm in ('lamp_post', 'lamp_head'):
    o = bpy.data.objects[nm]
    d = bpy.data.objects.new('park_' + nm, o.data); mp.collection.objects.link(d); d.location = (o.location.x + 4.5, o.location.y + 1.0, o.location.z)
wp2 = bpy.data.objects.new('water', bpy.data.objects['water_plane'].data); mp.collection.objects.link(wp2); wp2.location = (0, 60, -0.3)
sun2 = bpy.data.lights.new('sun', 'SUN'); sun2.energy = 2; so2 = bpy.data.objects.new('sun', sun2); mp.collection.objects.link(so2); so2.rotation_euler = (math.radians(65), 0, math.radians(140))

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
print('FILM built', os.path.abspath(OUT), 'scenes', [s.name for s in bpy.data.scenes])
