"""The lab, house pass (28 Dec 2026): the house's parts get the surface claims (matclaim fixtures) and the whole room is
rendered in the Lab scene under the reverse-key golden-hour rig. Opens materials_v2.blend (Lab scene: sun, sky, fill,
AgX; terrain_c6 on the terrain), compiles the claims (shingle, deck_plank, timber, plaster, stone_base, plank_pine),
assigns them by part family, links the Room's objects into Lab, renders two views, saves materials_v4.blend.
Run: PYTHONPATH=src .venv/bin/python scripts/lab_house.py"""
import sys, json, time, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
sys.path.insert(0, str(ROOT / 'src'))

FAMILIES = (
    # family prefix, claim fixture
    ('P_shingle_', 'shingle'),
    ('P_ridge_', 'timber'),
    ('P_plank_porch_deck', 'deck_plank'),
    ('P_plank_side_deck', 'deck_plank'),
    ('P_plank_floor', 'plank_pine'),
    ('P_door_', 'deck_plank'),
    ('P_window_', 'timber'),
    ('footing', 'stone_base'),
    ('long_base', 'stone_base'),
    ('post', 'timber'),
    ('steps', 'timber'),
    ('long_wall', 'plaster'),
    ('tall_wall', 'plaster'),
    ('long_roof', 'timber'),
    ('tall_roof', 'timber'),
    ('porch_deck', 'timber'),
    ('side_deck', 'timber'),
)


def assign(claim_of):
    import bpy
    room = bpy.data.scenes['Room']
    lab = bpy.data.scenes['Lab']
    done = []
    for o in room.objects:
        if o.type != 'MESH' or 'terrain' in o.name:
            continue
        fam = None
        for pref, fixture in FAMILIES:
            if o.name.startswith(pref) or o.name == pref:
                fam = fixture
                break
        if not fam:
            continue
        m = claim_of[fam]
        if o.data.materials:
            o.data.materials[0] = m
        else:
            o.data.materials.append(m)
        if o.name not in lab.collection.objects:
            lab.collection.objects.link(o)
        done.append((o.name, fam))
    return done


def main():
    import bpy
    from blagent.smith import matclaim
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v2.blend'))
    claim_of = {}
    for nm in ('shingle', 'deck_plank', 'timber', 'plaster', 'stone_base', 'plank_pine'):
        c = json.load(open(ROOT / f'tests/smith/fixtures/matclaim_{nm}.json'))
        faults = matclaim.validate(c)
        if faults:
            print('FAULT', nm, json.dumps(faults)[:300])
            continue
        claim_of[nm] = matclaim.compile_material(c)
        print('compiled', nm, 'cost', matclaim.cost(c))
    done = assign(claim_of)
    print('assigned', len(done), done[:6])
    sc = bpy.data.scenes['Lab']; bpy.context.window.scene = sc
    sc.view_settings.exposure = -1.2
    for o in sc.objects:
        if o.type == 'LIGHT' and o.name == 'lab_fill': o.data.energy = 60.0
    cam = sc.camera
    from mathutils import Vector
    import math
    views = (('front', (-1.0, -11.0, 2.2), (10.5, 12.5, 3.8), 26.0), ('porch', (17.5, -4.0, 1.0), (9.5, 14.5, 2.8), 26.0))
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x = 960; sc.render.resolution_y = 540; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    out = []
    for name, loc, tgt, lens in views:
        cam.location = loc; cam.data.lens = lens
        d = Vector(tgt) - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(LAB / 'renders' / f'house_v2_{name}.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Lab'); out.append((name, round(time.time() - t0, 1)))
    print('renders', out)
    sc.frame_set(60)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v4.blend'), compress=True)
    print('saved', LAB / 'materials_v4.blend')


if __name__ == '__main__':
    main()
