"""The house file (28 Dec 2026): the room with its materials, in one scene for the owner. Opens materials_v4.blend (the
house pass: six claims on 40 parts, the terrain reading the C6 masks, the golden-hour rig in Lab), then:
- the roof blocks (the TileSlope instances came out empty in the headless rebuild) get the shingle claim directly, its
  tab lattice advancing along z (courses level, on the slopes);
- the gable blocks get the plaster claim like the walls;
- the Room scene gets its own copy of the rig: sun, cool fill, sky world, AgX and a camera (front 3/4, into the light),
  so the file opens on the house and F12 renders it;
- the window screens go to MATERIAL, camera view; saves materials_v5.blend.
Run: PYTHONPATH=src .venv/bin/python scripts/lab_house2.py"""
import sys, json, time, pathlib, copy
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
sys.path.insert(0, str(ROOT / 'src'))


def main():
    import bpy, math
    from mathutils import Vector
    from blagent.smith import matclaim
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v4.blend'))
    print('materials', [m.name for m in bpy.data.materials if m.name in ('roof_shingle', 'deck_plank', 'timber', 'plaster', 'stone_base', 'plank_pine', 'terrain_c6', 'shingle_lab', 'deck', 'door', 'window')])
    room = bpy.data.scenes['Room']; lab = bpy.data.scenes['Lab']
    # the roof blocks: a shingle claim whose tab lattice runs on the slope (courses level: run z)
    c = json.load(open(ROOT / 'tests/smith/fixtures/matclaim_shingle.json'))
    c['name'] = 'shingle_roof' if 'name' in c else c.get('name')
    for l in c['layers']:
        if l['field']['kind'] == 'planks':
            l['field']['run'] = 'z'
    faults = matclaim.validate(c); print('shingle_roof validate', faults or 'clean', 'cost', matclaim.cost(c))
    shingle = matclaim.compile_material(c) if not faults else bpy.data.materials.get('roof_shingle')
    plaster = None
    for o in room.objects:
        if o.type == 'MESH' and o.data.materials and o.data.materials[0]:
            if 'plaster' in o.data.materials[0].name.lower():
                plaster = o.data.materials[0]; break
    for nm in ('long_roof', 'tall_roof'):
        o = bpy.data.objects.get(nm)
        if o:
            o.data.materials.clear(); o.data.materials.append(shingle)
            print(nm, 'shingle_roof', o.dimensions[:])
    for nm in ('long_roof_gable', 'tall_roof_gable', 'tall_roof_gable_back'):
        o = bpy.data.objects.get(nm)
        if o and plaster:
            o.data.materials.clear(); o.data.materials.append(plaster)
    # the rig in the Room scene
    sc = room; sc.frame_start = 1; sc.frame_end = 60; sc.frame_set(60)
    w = bpy.data.worlds.get('lab_world') or bpy.data.worlds.new('lab_world')
    sc.world = w
    if 'lab_sun' not in bpy.data.objects:
        sun_d = bpy.data.lights.new('lab_sun', 'SUN'); sun_d.energy = 3.2; sun_d.color = (1.0, 0.80, 0.58); sun_d.angle = math.radians(1.2)
        sun = bpy.data.objects.new('lab_sun', sun_d); sc.collection.objects.link(sun)
        E = math.radians(13.0); PHI = math.radians(300.0)
        sun.rotation_euler = (math.radians(90.0) - E, 0.0, PHI - math.radians(90.0))
        fd = bpy.data.lights.new('lab_fill', 'AREA'); fd.energy = 40.0; fd.size = 12.0; fd.color = (0.62, 0.74, 0.95)
        f = bpy.data.objects.new('lab_fill', fd); sc.collection.objects.link(f); f.location = (-45.0, -25.0, 18.0); f.rotation_euler = (0.9, 0.0, -0.9)
    cam_d = bpy.data.cameras.new('house_cam'); cam = bpy.data.objects.new('house_cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (-1.0, -11.0, 2.2); cam_d.lens = 26.0
    d = Vector((10.5, 12.5, 3.8)) - Vector(cam.location); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -1.4
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x = 960; sc.render.resolution_y = 540; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    sc.render.filepath = str(LAB / 'renders' / 'house_v3_room.png')
    t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); print('render', round(time.time() - t0, 1), 's')
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v5.blend'), compress=True)
    print('saved', LAB / 'materials_v5.blend')


if __name__ == '__main__':
    main()
