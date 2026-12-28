"""Rebuild materials_v22 from materials_v10 (the chain rerun) with the two harness claims and relief set.

1. water: one closed box, top at z=-0.02, own_water from water15.build_water15()
2. walls: daub_wall_v20 claim + relief per layer (limewash 2, chips 5, drips -1, splash 1.2, sand 1.5),
   micro 0.5, macro 0.25 -> compile -> Set Material node inserted in WallPanel (after Mesh Boolean)
3. stone: stone_plinth_v21 claim + relief (face 2, wet -0.8, mud 1.5, lichen 1.0, corner 5) -> compile
   -> replace own_stone slots (and any GN SetMaterial pointing at own_stone)
Saves out/room/lab/materials_v22.blend.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
import bpy
from blagent.smith import matclaim
import bmesh
from water15 import build_water15

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
C = lambda v, tag='assumed', src='relief v22 (mm per layer)': {'v': v, 'tag': tag, 'src': src}
RELIEF = {'limewash sun-bleached': 2.0, 'chipped edges and corners - daub core': 5.0, 'rain drips from the eave': -1.0,
          'splash-back and rising damp': 1.2, 'windward sand scouring and hairline cracks': 1.5,
          'stone face': 2.0, 'wet line and rising damp': -0.8, 'splash mud from the yard': 1.5,
          'lichen on the shade face': 1.0, 'chipped edges and corners': 5.0}
t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v10.blend'))
sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)

# 1. water
me = bpy.data.meshes.new('water'); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new('water', me); sc.collection.objects.link(ob)
ob.scale = (24, 15, 2.0); ob.location = (12.0, 5.5, -0.02 - 1.0)
ob.data.materials.append(build_water15())
print('water box added')

def claim_v22(fn, newname):
    c = matclaim.load(str(CLAIMS / fn))
    for l in c['layers']:
        l['relief'] = C(max(-5.0, min(5.0, RELIEF.get(l['name'], 1.5))))
    c['micro'] = C(0.5); c['macro'] = C(0.25); c['name'] = newname
    errs = matclaim.validate(c); print(newname, 'validate', errs[:3] or 'OK', 'cost', matclaim.cost(c))
    m = matclaim.compile_material(c)
    matclaim.save(c, str(CLAIMS / (newname + '.json')))
    return m

# 2. walls
mw = claim_v22('daub_wall_v20.json', 'daub_wall_v22')
wp = bpy.data.node_groups['WallPanel']
done = False
for n in wp.nodes:
    if n.bl_idname == 'GeometryNodeSetMaterial':
        n.inputs['Material'].default_value = mw; done = True
if not done:
    out = next(n for n in wp.nodes if n.bl_idname == 'NodeGroupOutput')
    mb = next(n for n in wp.nodes if n.bl_idname == 'GeometryNodeMeshBoolean')
    sm = wp.nodes.new('GeometryNodeSetMaterial'); sm.name = 'Set Material WallMat'
    sm.inputs['Material'].default_value = mw
    wp.links.new(mb.outputs['Mesh'], sm.inputs['Geometry']); wp.links.new(sm.outputs['Geometry'], out.inputs['Geometry'])
print('WallPanel ->', mw.name)

# 3. stone
ms = claim_v22('stone_plinth_v21.json', 'stone_plinth_v22')
hit = 0
for o in sc.objects:
    if o.type == 'MESH':
        for sl in o.material_slots:
            if sl.material and sl.material.name == 'own_stone': sl.material = ms; hit += 1
for g in bpy.data.node_groups:
    for n in g.nodes:
        if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value and n.inputs['Material'].default_value.name == 'own_stone':
            n.inputs['Material'].default_value = ms
print('stone slots replaced', hit)
bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v22.blend'), compress=True)
print('saved materials_v22.blend %.1fs' % (time.time() - t0))
