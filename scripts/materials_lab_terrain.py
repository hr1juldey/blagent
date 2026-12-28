"""The materials lab, step 2 ('terrain'): the room file's copy (out/room/lab/materials_base.blend) with the terrain's material driven by the
C6 erosion masks (the claim's new layers read terrain_bedrock / terrain_sediment / terrain_wetness / terrain_joint / terrain_veg), rendered
with Cycles in a Lab scene. The claim is built from the fixture (tests/smith/fixtures/matclaim_terrain.json) with the mask layers appended;
validate + audit print cost and faults before compiling. Saves materials_v1.blend and renders/terrain_c6_*.png."""
import sys, json, time, pathlib, copy

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROOM = ROOT / 'out' / 'room'; LAB = ROOM / 'lab'; LAB.mkdir(parents=True, exist_ok=True); (LAB / 'renders').mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / 'src'))


def C(v, src, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': src}


def terrain_claim_c6():
    c = json.load(open(ROOT / 'tests/smith/fixtures/matclaim_terrain.json'))
    L = c['layers']
    L[1]['field'] = {'kind': 'attribute', 'name': 'terrain_bedrock', 'scale': C(1.0, 'the mask is 0..1 by construction', 'derived'), 'src': 'room C6 wear-minus-deposit mask (replaces the slope guess)'}
    L[1]['coverage'] = C(0.35, 'where the erosion stripped the soil; a tuning number')
    L[1]['soft'] = C(0.2, 'the soil edge')
    L[1]['name'] = 'bedrock'
    L.append({'name': 'sediment', 'field': {'kind': 'attribute', 'name': 'terrain_sediment', 'scale': C(1.0, 'the mask is 0..1 by construction', 'derived'), 'src': 'room C6 deposit mask'},
              'color': [C('#7a6a52', 'silt of the valley floors, from the erosion spray; no measured pair'), C('#92816a', 'silt of the valley floors')],
              'rough': C(0.9, 'loose silt'), 'metal': C(0.0, 'dielectric'), 'coverage': C(0.35, 'the thicker deposits; a tuning number'), 'soft': C(0.25, 'a soft edge between silt and soil'),
              'relief': C(1.2, 'silt ripples, mm', 'adopted'), 'thick': C(0.0, 'flush', 'adopted'), 'level': C(0.0, 'the layer above the soil', 'adopted'), 'coat': C(0.0, 'none', 'adopted'), 'bias': C(0.0, 'symmetric', 'adopted'), 'rvar': C(0.1, 'default', 'adopted')})
    L.append({'name': 'wet', 'field': {'kind': 'attribute', 'name': 'terrain_wetness', 'scale': C(1.3, 'the channel cores; a tuning number'), 'src': 'room C6 flow mask'},
              'color': [C('#2e2a24', 'wet ground darkens; no measured pair'), C('#3a352d', 'wet ground')],
              'rough': C(0.12, 'water-polished, slick'), 'metal': C(0.0, 'dielectric'), 'coverage': C(0.28, 'the channel cores only (v1 covered 45 percent: dark blobs); a tuning number'), 'soft': C(0.25, 'the wet edge'),
              'relief': C(-0.4, 'the water sits in the cut', 'adopted'), 'thick': C(0.0, 'flush', 'adopted'), 'level': C(0.0, 'above the soil', 'adopted'), 'coat': C(0.6, 'a film of water', 'adopted'), 'bias': C(0.0, 'symmetric', 'adopted'), 'rvar': C(0.1, 'default', 'adopted')})
    L.append({'name': 'cracks', 'field': {'kind': 'attribute', 'name': 'terrain_joint', 'scale': C(1.0, 'the mask is 0..1', 'derived'), 'src': 'room C6 joint mask'},
              'color': [C('#241f1a', 'the dark inside a joint'), C('#2e2822', 'the dark inside a joint')],
              'rough': C(0.95, 'rough inside the crack'), 'metal': C(0.0, 'dielectric'), 'coverage': C(0.4, 'the crack cores; a tuning number'), 'soft': C(0.12, 'a tight edge'),
              'relief': C(-3.0, 'the joint is recessed, mm', 'adopted'), 'thick': C(0.0, 'flush', 'adopted'), 'level': C(0.0, 'above the soil', 'adopted'), 'coat': C(0.0, 'none', 'adopted'), 'bias': C(0.0, 'symmetric', 'adopted'), 'rvar': C(0.1, 'default', 'adopted')})
    c['name'] = 'terrain_c6'
    return c


def compile_terrain(look=True):
    import bpy
    from blagent.smith import matclaim
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_base.blend'))
    claim = terrain_claim_c6()
    faults = matclaim.validate(claim)
    print('validate', json.dumps(faults)[:600] if faults else 'clean')
    if faults:
        return
    print('cost', matclaim.cost(claim), 'of 40')
    mat = matclaim.compile_material(claim)
    ob = bpy.data.objects['P_terrain_ground']; ob.data.materials.clear(); ob.data.materials.append(mat)
    print('material', mat.name, 'on', ob.name, 'frame', bpy.context.scene.frame_current)
    sc = bpy.data.scenes.get('Lab') or bpy.data.scenes.new('Lab'); bpy.context.window.scene = sc; sc.frame_start = 1; sc.frame_end = 60; sc.frame_set(int(bpy.data.scenes['Room'].frame_current))   # the stage frame: the bake is held for it
    for o in ('P_terrain_ground',): sc.collection.objects.link(bpy.data.objects[o])
    cam_d = bpy.data.cameras.new('lab_cam'); cam = bpy.data.objects.new('lab_cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
    sun_d = bpy.data.lights.new('lab_sun', 'SUN'); sun_d.energy = 4.5; sun = bpy.data.objects.new('lab_sun', sun_d); sc.collection.objects.link(sun); sun.rotation_euler = (0.9, 0.0, 0.6)
    w = bpy.data.worlds.new('lab_world'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.62, 0.72, 1.0); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8; sc.world = w
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.use_denoising = True; sc.render.resolution_x = 960; sc.render.resolution_y = 540
    sc.cycles.device = 'GPU' if __import__('importlib').util.find_spec('bpy') and False else 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    from mathutils import Vector
    out = []
    for name, centre, dist, az, el in (('flank', (-15.0, 35.0, 6.0), 50.0, 300, 30), ('valley', (5.0, 20.0, 5.0), 55.0, 25, 28)):
        import math
        a = math.radians(az); e = math.radians(el)
        cam.location = (centre[0] + dist * math.cos(e) * math.cos(a), centre[1] + dist * math.cos(e) * math.sin(a), centre[2] + dist * math.sin(e))
        d = Vector(centre) - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(LAB / 'renders' / f'terrain_c6_{name}.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True); out.append((name, round(time.time() - t0, 1)))
    print('renders', out)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v1.blend'), compress=True); print('saved', LAB / 'materials_v1.blend')


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'terrain'
    if what == 'terrain':
        compile_terrain()
