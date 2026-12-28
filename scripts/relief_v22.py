"""v22: give every layer its relief (the BL_Layer Height channel in mm: (unit-0.5)*relief) and raise
the claim-level micro/macro fine-detail terms. v20/v21 had relief at its default 0, so the whole
compiled wall and stone carried ZERO bump: flat under raking light."""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim
LAB = ROOT / 'out' / 'room' / 'lab'
C = lambda v: {'v': v, 'tag': 'assumed', 'src': 'relief v22 (mm per layer; trowel 2, chip 6, drip -1, splash 1.2, sand 1.5; stone face 2, wet -0.8, mud 1.5, lichen 1.0, corner 5)'}
RELIEF = {'limewash sun-bleached': 2.0, 'chipped edges and corners - daub core': 6.0, 'rain drips from the eave': -1.0,
          'splash-back and rising damp': 1.2, 'windward sand scouring and hairline cracks': 1.5,
          'stone face': 2.0, 'wet line and rising damp': -0.8, 'splash mud from the yard': 1.5,
          'lichen on the shade face': 1.0, 'chipped edges and corners': 5.0}
t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v21.blend'))
sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
new = {}
for old in ('daub_wall_v20', 'stone_plinth_v21'):
    m = bpy.data.materials[old]; c = matclaim.read_claim(m)
    for l in c['layers']:
        l["relief"] = C(max(-5.0, min(5.0, RELIEF.get(l["name"], 1.5))))
    c['micro'] = C(0.5); c['macro'] = C(0.25)
    errs = matclaim.validate(c); print(old, 'validate', errs[:3] or 'OK')
    c['name'] = old.split('_')[0] + '_v22'
    m2 = matclaim.compile_material(c); new[old] = m2
    print(' ->', m2.name, 'nodes', len(m2.node_tree.nodes), 'relief', [round(l['relief']['v'], 1) for l in c['layers']])
    matclaim.save(c, str(LAB / 'claims' / (m2.name + '.json')))
wp = bpy.data.node_groups['WallPanel']
for n in wp.nodes:
    if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value and n.inputs['Material'].default_value.name == 'daub_wall_v20':
        n.inputs['Material'].default_value = new['daub_wall_v20']; print('WallPanel ->', new['daub_wall_v20'].name)
for o in sc.objects:
    if o.type == 'MESH':
        for sl in o.material_slots:
            if sl.material and sl.material.name in new: sl.material = new[sl.material.name]
bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v22.blend'), compress=True)
print('saved materials_v22.blend %.1fs' % (time.time() - t0))
