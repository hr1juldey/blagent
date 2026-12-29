"""Lock the eroded ground to ANY frame, for cinematography (the owner's order, 29 Dec 2026).

Blender's own "Pin to Last" only pins to the last baked frame and did not hold in background evaluation (measured: frames
1, 30 and 90 each gave their own state). This gives the control that does hold: the live simulation is evaluated at the
frame you choose and that ONE frame is frozen into a lock object ('P_terrain_ground_lock'), which then renders at every
frame; the live ground is hidden, not deleted, so a re-bake or a new lock frame is always possible.

    PYTHONPATH=src .venv/bin/python scripts/erosion_lock.py out/room/lab/materials_v44.blend --frame 37   # lock to frame 37
    PYTHONPATH=src .venv/bin/python scripts/erosion_lock.py out/room/lab/materials_v44.blend --unlock     # back to the live sim

In the GUI the same thing by hand: scrub to the frame, bake up to it, Pin to Last.
"""
import os, sys
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
path = args[0]
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; live = scn.objects['P_terrain_ground']
live.modifiers['GN'].use_pin_to_last = False                         # the native pin: last frame only, and it did not hold headless
lock = scn.objects.get('P_terrain_ground_lock')


def zr(o, frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh()
    zs = [me.vertices[i].co.z for i in range(0, len(me.vertices), 7)]; r = (round(min(zs), 2), round(max(zs), 2), len(me.vertices)); ev.to_mesh_clear(); return r


if '--unlock' in args:
    if lock is not None:
        bpy.data.objects.remove(lock, do_unlink=True)
    live.hide_render = False; live.hide_set(False)
    scn['erosion_lock_frame'] = 0
    print('LOCK unlocked: the live ground renders again; frames 1/60 ->', zr(live, 1), zr(live, 60), flush=True)
else:
    frame = int(args[args.index('--frame') + 1]) if '--frame' in args else 60
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    me.name = 'P_terrain_ground_lock'
    if lock is not None: bpy.data.objects.remove(lock, do_unlink=True)
    lock = bpy.data.objects.new('P_terrain_ground_lock', me); lock.matrix_world = live.matrix_world.copy()
    for c in live.users_collection: c.objects.link(lock)
    lock.data.materials.clear()
    for s in live.material_slots: lock.data.materials.append(s.material)
    live.hide_render = True; live.hide_set(True); lock.hide_render = False; lock.hide_set(False)
    scn['erosion_lock_frame'] = frame
    scn.frame_set(60)
    checks = {f: zr(lock, f) for f in (1, 30, 90)}
    print('LOCK frame', frame, 'frozen; the lock object at frames', checks, '|', 'HOLDS AT EVERY FRAME' if len(set(checks.values())) == 1 else 'STILL FRAME-DEPENDENT', '| materials', [s.material.name if s.material else None for s in lock.material_slots], flush=True)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('LOCK saved', path, flush=True)
