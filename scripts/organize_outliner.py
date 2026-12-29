"""Organize the outliner (only what was loose) and hide the instance sources from sight. Then lock the ground's erosion to
the last baked frame (Pin to Last) and verify it holds at any frame.

  loose in the master: the P_* members and footings that were linked to BOTH their collection and the master (shown twice);
  the fixings (nails, screws, bolts, stains) with no home; the three bolt stains sat at a wrong place (a rotation about the
  world origin): rebuilt at their bolts. The 20 stone candidates are instance sources: hidden in viewport and render; their
  instances are rendered through the stone network regardless (verified by a render diff).

    PYTHONPATH=src .venv/bin/python scripts/organize_outliner.py out/room/lab/materials_v44.blend
"""
import os, sys, math
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from blagent.scene import grounding as G

path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1]
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; master = scn.collection
log = []

# 1. once in the outliner: anything with a home of its own leaves the master
moved = 0
for o in list(master.objects):
    homes = [c for c in o.users_collection if c != master]
    if homes:
        master.objects.unlink(o); moved += 1
log.append('unlinked from the master %d objects that already had a collection' % moved)

# 2. a home for the fixings and the rig
def ensure(name, parent):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [x.name for x in parent.children]: parent.children.link(c)
    return c
porch = bpy.data.collections.get('Porch') or ensure('Porch', master)
fixc = ensure('Fixings', porch)
rig = ensure('Rig', master)
for o in list(master.objects):
    if any(k in o.name for k in ('nails_', 'screws_', 'bolt_')):
        fixc.objects.link(o); master.objects.unlink(o)
    elif o.type in ('CAMERA', 'LIGHT'):
        rig.objects.link(o); master.objects.unlink(o)
for o in list(bpy.data.collections['Collection'].objects) if 'Collection' in bpy.data.collections else []:
    if o.type in ('CAMERA', 'LIGHT'):
        rig.objects.link(o); bpy.data.collections['Collection'].objects.unlink(o)
if 'Collection' in bpy.data.collections and not bpy.data.collections['Collection'].objects and not bpy.data.collections['Collection'].children:
    bpy.data.collections.remove(bpy.data.collections['Collection'])
log.append('fixings -> Porch/Fixings; cameras and lights -> Rig; still loose in the master: ' + str([o.name for o in master.objects]))

# 3. the bolt stains, rebuilt at their bolts (they were rotated about the world origin)
for o in [o for o in fixc.objects if o.name.startswith('bolt_stain_')]:
    bpy.data.objects.remove(o, do_unlink=True)
for post in ('post1', 'post2', 'post3'):
    b = scn.objects.get('bolt_' + post)
    if b is None: continue
    c = sum((b.matrix_world @ v.co for v in b.data.vertices), Vector((0.0, 0.0, 0.0))) / max(1, len(b.data.vertices))
    verts, faces, uv = [], [], []
    G._disc(verts, faces, (0.0, 0.0, 0.0), 0.09, 24, z=0.0, uvs=uv)
    nrm = Vector((0, -1, 0)); q = Vector((0, 0, 1)).rotation_difference(nrm)
    verts = [tuple(q @ Vector(v) + c + nrm * 0.0015) for v in verts]
    me = bpy.data.meshes.new('bolt_stain_' + post); me.from_pydata(verts, [], faces); me.update()
    uvl = me.uv_layers.new(name='UVMap')
    for li, l in enumerate(me.loops): uvl.data[li].uv = uv[l.vertex_index]
    ob = bpy.data.objects.new('bolt_stain_' + post, me); fixc.objects.link(ob); ob.data.materials.append(G._mat_rust())
log.append('bolt stains rebuilt at their bolts')

# 4. instance sources hidden from sight: the stone candidates (rendered only as instances through the stone network)
hidden = 0
for o in bpy.data.collections['StoneCandidates'].objects:
    o.hide_set(True); o.hide_render = True; o.hide_viewport = False; hidden += 1
log.append('stone candidates hidden (viewport eye + render): %d' % hidden)

# 5. lock the erosion to the last baked frame
g = scn.objects['P_terrain_ground']; m = [x for x in g.modifiers if x.type == 'NODES'][0]
m.use_pin_to_last = True
def zr(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = g.evaluated_get(dg); me = ev.to_mesh()
    zs = [me.vertices[i].co.z for i in range(0, len(me.vertices), 7)]; r = (round(min(zs), 2), round(max(zs), 2)); ev.to_mesh_clear(); return r
pins = {f: zr(f) for f in (1, 30, 90)}
log.append('pin to last: ' + str(m.use_pin_to_last) + ' | ground z at frames ' + str(pins) + (' | LOCKED' if len(set(pins.values())) == 1 else ' | NOT LOCKED'))
scn.frame_set(60)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('ORGANIZE ' + ' || '.join(log), flush=True)
