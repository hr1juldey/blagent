"""Reclaim the eroded ground for renders without his GUI: the packed simulation bake is opaque to Python (no frame data in
data_blocks; it rides with the modifier record and the bake_id), so the one way to carry it from materials_base.blend is
to APPEND the base's ground object, with its modifier and its bake, into the lab file, and swap it in for the lab's ground:
same name, same collections, the lab's materials on it, and every Object-pointer input that named the old ground re-pointed
to the new one. The lab's own work (stones, daub, wood, nails) is untouched by this: they live in other objects and groups.

    PYTHONPATH=src .venv/bin/python scripts/reclaim_ground.py out/room/lab/materials_v44.blend out/room/lab/materials_base.blend
"""
import hashlib, os, sys
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

lab = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1]
base = sys.argv[sys.argv.index('--') + 2] if '--' in sys.argv else sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=lab)
scn = bpy.data.scenes['Room']
old = scn.objects['P_terrain_ground']
# snapshot what refers to the old ground: object-pointer modifier inputs, materials, collections
refs = []
for o in scn.objects:
    for m in o.modifiers:
        if m.type == 'NODES' and getattr(m, 'node_group', None):
            for k in list(m.properties.inputs.keys()):
                try:
                    v = m.properties.inputs[k].get('value')
                except Exception:
                    continue
                if isinstance(v, str) and v == old.name:
                    refs.append((o.name, m.name, k))
mats = [s.material for s in old.material_slots]
cols = [c.name for c in old.users_collection]
with bpy.data.libraries.load(base, link=False) as (src, dst):
    dst.objects = ['P_terrain_ground']
new = dst.objects[0]
assert new is not None, 'append failed'
new.name = 'P_terrain_ground_reclaim'
old_name = old.name
bpy.data.objects.remove(old, do_unlink=True)
new.name = old_name
new.data.name = old_name
for c in cols:
    if c in [x.name for x in new.users_collection]: continue
    (scn.collection if c == 'Scene Collection' else bpy.data.collections[c]).objects.link(new)
new.data.materials.clear()
for m in mats: new.data.materials.append(m)
for oname, mname, k in refs:
    o = scn.objects[oname]; m = o.modifiers[mname]; m.properties.inputs[k]['value'] = new.name
print('RECLAIM swapped in the appended ground; bakes', len(new.modifiers['GN'].bakes) if 'GN' in new.modifiers else [x.name for x in new.modifiers], '| re-pointed refs', refs, '| materials', [m.name if m else None for m in mats], flush=True)


def zrange(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = new.evaluated_get(dg); me = ev.to_mesh()
    zs = [me.vertices[i].co.z for i in range(0, len(me.vertices), 7)]; r = (round(min(zs), 2), round(max(zs), 2), len(me.vertices)); ev.to_mesh_clear(); return r


for f in (1, 60): print('RECLAIM frame', f, zrange(f), flush=True)
scn.frame_set(60)
bpy.ops.wm.save_as_mainfile(filepath=lab)
print('RECLAIM saved', lab, flush=True)
