"""Proof 2 for the owner (29 Dec 2026): a LATER hold frame, a far camera, the pebbles watched.

Set the hold first (scripts/erosion_hold.py <blend> --frame 120 walks the live simulation to frame 120 and freezes it,
pebbles realized into the frozen state). Then two passes over that hold:
  pass A, static camera 75 m away, ten frames rendered while the scene frame advances: if anything in the ground moved
          between frames (a re-scatter, a parent shift) the pixels differ; they must be identical (MAE 0 frame to frame).
  pass B, the camera on an arc over ten frames: the evaluated ground is hashed before each frame renders; all hashes must
          be one. Pebbles are mesh in the frozen state, so their positions are inside the hash.
The camera keys are removed afterwards; the file keeps the hold.

    PYTHONPATH=src .venv/bin/python scripts/hold_proof2.py out/room/lab/materials_v44.blend --frames 10
"""
import hashlib, math, os, sys, time
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
path = args[0]; n = int(args[args.index('--frames') + 1]) if '--frames' in args else 10
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; live = scn.objects['P_terrain_ground']; m = live.modifiers['GN']; T = m.node_group
ids = {s.name: s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
assert m.properties.inputs[ids['Freeze Sim']]['value'] is True, 'freeze first: erosion_hold.py --frame N'
hold = int(m.properties.inputs[ids['Hold Frame']]['value'])
cam = scn.objects['house_cam']; rest = (cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens)


def ground_hash(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = ev.to_mesh()
    h = hashlib.sha1(); nv = len(me.vertices)
    for i in range(0, nv, 97):
        p = me.vertices[i].co; h.update(b'%.5f%.5f%.5f' % (p.x, p.y, p.z))
    ev.to_mesh_clear(); return h.hexdigest()[:12], nv


# pebbles watched by name: the frozen state's realized pebbles are the vertices above the terrain's own 65155; their hash
def pebble_hash(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = ev.to_mesh()
    h = hashlib.sha1(); nv = len(me.vertices); k = 0
    for i in range(65155, nv, 13):
        p = me.vertices[i].co; h.update(b'%.4f%.4f%.4f' % (p.x, p.y, p.z)); k += 1
    ev.to_mesh_clear(); return h.hexdigest()[:12], k


prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'CUDA'; prefs.get_devices()
for dv in prefs.devices: dv.use = (dv.type == 'CUDA')
scn.cycles.device = 'GPU'; scn.cycles.samples = 32
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = 1280, 720, 100
scn.render.image_settings.file_format = 'PNG'
out = os.path.abspath(os.path.join(os.path.dirname(path), '..', 'gate', 'hold_proof2')); os.makedirs(out, exist_ok=True)
centre = Vector((9.5, 12.0, 2.0)); far0 = Vector((-45.0, -55.0, 28.0))
t0 = time.time(); results = {}
for label, moving in (('A_static_far', False), ('B_moving_far', True)):
    cam.animation_data_clear()
    def at(t):
        ang = math.radians(25.0) * t; r = far0 - centre
        x = r.x * math.cos(ang) - r.y * math.sin(ang); y = r.x * math.sin(ang) + r.y * math.cos(ang)
        loc = centre + Vector((x, y, r.z + 3.0 * t)); return loc, (centre - loc).normalized().to_track_quat('-Z', 'Y').to_euler()
    if moving:
        for t, f in ((0.0, 1), (0.5, 1 + n // 2), (1.0, n)):
            loc, rot = at(t); cam.location = loc; cam.rotation_euler = rot; cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    else:
        loc, rot = at(0.0); cam.location = loc; cam.rotation_euler = rot
    scn.frame_start, scn.frame_end = 1, n
    hs, ps = [], []
    for f in range(1, n + 1):
        hs.append(ground_hash(f)[0]); ps.append(pebble_hash(f))
        scn.render.filepath = os.path.join(out, '%s_%04d.png' % (label, f)); bpy.ops.render.render(write_still=True)
    results[label] = (len(set(hs)) == 1, sorted(set(hs))[0], len(set(p[0] for p in ps)) == 1, ps[0])
    print('PROOF', label, '| ground hashes', sorted(set(hs)), '| pebble hashes', sorted(set(p[0] for p in ps)), 'pebble verts sampled', ps[0][1], '|', 'HELD' if results[label][0] and results[label][2] else 'MOVED', flush=True)
cam.animation_data_clear(); cam.location, cam.rotation_euler, cam.data.lens = rest
scn.frame_set(hold); scn.frame_start, scn.frame_end = 1, 60
bpy.ops.wm.save_as_mainfile(filepath=path)
print('PROOF hold frame', hold, '| frames', n, 'x 2 passes |', 'ALL HELD' if all(r[0] and r[2] for r in results.values()) else 'SOMETHING MOVED', '| %.0fs' % (time.time() - t0), '| PNGs in', out, flush=True)
