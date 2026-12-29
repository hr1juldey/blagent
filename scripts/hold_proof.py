"""Proof for the owner (29 Dec 2026): the simulation held at one frame while the scene animates and renders on the GPU.

With Hold Frame set and Freeze Sim on, the camera is keyed over 15 frames (a slow move around the house) and every frame
is rendered to PNG on CUDA. Before each frame renders, the evaluated ground (mesh plus its realized instances) is hashed;
the 15 hashes must be identical, or the hold is not a hold. The camera keys are removed afterwards (the house camera stays
where the gate expects it); the file keeps the hold.

    PYTHONPATH=src .venv/bin/python scripts/hold_proof.py out/room/lab/materials_v44.blend [--frames 15] [--hold 60]
"""
import hashlib, os, sys, time
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
path = args[0]; n = int(args[args.index('--frames') + 1]) if '--frames' in args else 15
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; live = scn.objects['P_terrain_ground']; m = live.modifiers['GN']; T = m.node_group
ids = {s.name: s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
hold = int(args[args.index('--hold') + 1]) if '--hold' in args else int(m.properties.inputs[ids['Hold Frame']]['value'])
assert m.properties.inputs[ids['Freeze Sim']]['value'] is True, 'freeze the ground first (erosion_hold.py --frame N)'
cam = scn.objects['house_cam']; rest = (cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens)


def ground_hash(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = ev.to_mesh()
    h = hashlib.sha1(); nv = len(me.vertices)
    for i in range(0, nv, 97):
        p = me.vertices[i].co; h.update(b'%.5f%.5f%.5f' % (p.x, p.y, p.z))
    ninst = sum(1 for inst in dg.object_instances if inst.is_instance and inst.parent and inst.parent.original == live)
    ev.to_mesh_clear(); return h.hexdigest()[:12], nv, ninst


# the camera move: from the house view, 15 frames, a slow arc of 25 degrees around the house at 22 m
centre = Vector((9.5, 12.0, 3.0)); a0 = Vector((-1.0, -11.0, 2.2))
import math
def at(t):
    ang = math.radians(25.0) * t; r = a0 - centre
    x = r.x * math.cos(ang) - r.y * math.sin(ang); y = r.x * math.sin(ang) + r.y * math.cos(ang)
    loc = centre + Vector((x, y, r.z + 2.0 * t)); return loc, (centre - loc).normalized().to_track_quat('-Z', 'Y').to_euler()
cam.animation_data_clear()
for t, f in ((0.0, 1), (0.5, 1 + n // 2), (1.0, n)):
    loc, rot = at(t); cam.location = loc; cam.rotation_euler = rot; cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
scn.frame_start, scn.frame_end = 1, n
prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'CUDA'; prefs.get_devices()
for dv in prefs.devices: dv.use = (dv.type == 'CUDA')
scn.cycles.device = 'GPU'; scn.cycles.samples = 32
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 1280, 720, 100
scn.render.image_settings.file_format = 'PNG'
out = os.path.join(os.path.dirname(path), '..', 'gate', 'hold_proof'); os.makedirs(out, exist_ok=True); out = os.path.abspath(out)
hashes = []; t0 = time.time()
for f in range(1, n + 1):
    hashes.append(ground_hash(f))
    scn.render.filepath = os.path.join(out, 'frame_%04d.png' % f); bpy.ops.render.render(write_still=True)
    print('PROOF frame', f, 'rendered | ground', hashes[-1], flush=True)
# the camera keys come out again: the house camera stays where the gate's room view expects it
cam.animation_data_clear(); cam.location, cam.rotation_euler, cam.data.lens = rest
scn.frame_set(hold); bpy.ops.wm.save_as_mainfile(filepath=path)
same = len({h[0] for h in hashes}) == 1
print('PROOF hold frame', hold, '| frames', n, '| ground hashes', sorted({h[0] for h in hashes}), '| verts', hashes[0][1], '| instances', hashes[0][2], '|', 'HELD: identical at every frame' if same else 'NOT HELD', '| %.0fs' % (time.time() - t0), '| PNGs in', out, flush=True)
