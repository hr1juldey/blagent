"""The house file v6 (28 Dec 2026): the claims corrected against OUR reference measurements, applied on the Room scene.
Measured palettes (scripts/ref_measure.py on the reference crops):
  timber: dark #403631, mid #9d8977, pale #cab399; grain anisotropic 4.5:1 along the member (the structure tensor);
  daub:   #3c3533 shade, #756b65, #b4a495 lit;  (the plaster fixture's paint #cfc9bd was too white: the reference's
          lit daub is #b4a495)
  shingle: weathered grey-brown shakes (#746a5c .. #9b8f7c) with darker under (#221e19), courses 0.127 m vertical on
          the block roof, seam 20 mm so a row line survives the 21 mm/px of the reference camera.
The timber claim loses its earlywood attribute field on the box parts (the attribute only exists on the Wood-stage
planks): replaced by a stretched noise (4.47:1 along z) for the posts and blocks; the plank objects keep the attribute claim.
Room scene gets the rig copy (already from v5), exposure -1.2; saves materials_v6.blend and renders house_v4_room.png.
Run: PYTHONPATH=src .venv/bin/python scripts/lab_house3.py"""
import sys, json, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
sys.path.insert(0, str(ROOT / 'src'))


def C(v, tag='adopted', src='28 Dec measurement, ref_measure.py'):
    return {'v': v, 'tag': tag, 'src': src}


def layer(name, c1, c2, field, cov, soft, rough, relief=0.5, coat=0.0, rvar=0.1, bias=0.0, level=0.0, thick=0.0):
    return dict(name=name, color=[C(c1), C(c2)], rough=C(rough), metal=C(0.0), coverage=C(cov), field=field, soft=C(soft),
                relief=C(relief), thick=C(thick), level=C(level), coat=C(coat), bias=C(bias), rvar=C(rvar))


def main():
    import bpy
    from mathutils import Vector
    from blagent.smith import matclaim
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v5.blend'))
    room = bpy.data.scenes['Room']
    claims = {}
    # timber: measured grain palette, stretched noise (4.5:1), greying patch
    claims['timber_meas'] = dict(name='timber_meas', layers=[
        layer('grain', '#403631', '#9d8977', dict(kind='noise', size=C(0.045), detail=C(2), stretch=[C(1.0), C(1.0), C(4.47, 'derived', 'structure tensor 4.47:1, vertical')]), 1.0, 0.3, 0.8, relief=0.8),
        layer('sunlit', '#9d8977', '#cab399', dict(kind='noise', size=C(0.25), detail=C(1)), 0.4, 0.5, 0.75, relief=0.2),
    ])
    claims['daub_meas'] = dict(name='daub_meas', layers=[
        layer('daub', '#756b65', '#b4a495', dict(kind='noise', size=C(0.5), detail=C(2)), 1.0, 0.5, 0.9, relief=1.2),
        layer('grime', '#3c3533', '#57514a', dict(kind='noise', size=C(0.12), detail=C(2)), 0.3, 0.5, 0.95, relief=0.3),
    ])
    claims['shingle_meas'] = dict(name='shingle_meas', layers=[
        layer('under', '#221e19', '#2e2822', dict(kind='noise', size=C(0.2), detail=C(1)), 1.0, 0.4, 0.9, relief=0.2),
        layer('shakes', '#746a5c', '#9b8f7c', dict(kind='planks', width=C(0.33), exposure=C(0.127, 'derived', '0.142 along slope x cos 27 deg'), run='z', axis='x', joint=C(0.02), seam=C(0.02), stagger=C(0.165)), 1.0, 0.4, 0.85, relief=1.5),
    ])
    mat = {}
    for k, c in claims.items():
        f = matclaim.validate(c)
        print(k, 'validate', f or 'clean', 'cost', matclaim.cost(c))
        mat[k] = matclaim.compile_material(c)
    # keep the compiled claim materials already in the file for planks / stone / terrain / pine
    keep = {}
    for m in bpy.data.materials:
        nm = m.name
        if 'deck' in nm.lower() or 'plank' in nm.lower() or 'stone' in nm.lower() or 'terrain' in nm.lower() or nm in ('roof_shingle',):
            keep[nm] = m
    print('kept', list(keep))
    stone = next((m for k, m in keep.items() if 'stone' in k.lower()), None)
    deck = next((m for k, m in keep.items() if 'deck' in k.lower()), None)
    pine = next((m for k, m in keep.items() if 'pine' in k.lower()), None)

    def put(o, m):
        if o and m:
            if o.data.materials:
                o.data.materials[0] = m
            else:
                o.data.materials.append(m)

    for o in room.objects:
        if o.type != 'MESH':
            continue
        n = o.name
        if 'terrain' in n:
            continue
        if n.startswith('P_shingle') or n in ('long_roof', 'tall_roof'):
            put(o, mat['shingle_meas'])
        elif n.startswith('P_ridge'):
            put(o, mat['timber_meas'])
        elif n.startswith('P_plank_porch_deck') or n.startswith('P_plank_side_deck') or n.startswith('P_door'):
            put(o, deck or mat['timber_meas'])
        elif n.startswith('P_plank_floor'):
            put(o, pine or deck)
        elif n.startswith('P_window'):
            put(o, mat['timber_meas'])
        elif n.startswith('footing') or n == 'long_base':
            put(o, stone)
        elif 'wall' in n or 'gable' in n or n == 'ground':
            put(o, mat['daub_meas'])
        elif n.startswith('post') or n in ('steps', 'porch_deck', 'side_deck', 'stair') or 'stair' in n or 'rail' in n or 'landing' in n:
            put(o, mat['timber_meas'])
    sc = room
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -1.2
    for o in sc.objects:
        if o.type == 'LIGHT' and o.name == 'lab_fill':
            o.data.energy = 45.0
        if o.type == 'LIGHT' and o.name == 'lab_sun':
            o.data.energy = 3.2
    cam = sc.camera
    sc.frame_set(60)
    sc.render.filepath = str(LAB / 'renders' / 'house_v4_room.png')
    t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); print('render', round(time.time() - t0, 1), 's')
    try:
        bpy.context.window.scene = room
    except Exception as e:
        print('window scene not set', e)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v6.blend'), compress=True)
    print('saved', LAB / 'materials_v6.blend')


if __name__ == '__main__':
    main()
