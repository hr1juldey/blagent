"""Close look, three lights: the same corner shot under a raking sun, a high sun, and sky only;
prints the contrast numbers (std, gradient) each light gives; by aim_view's vector math."""
import sys, math, pathlib, time
import bpy
from mathutils import Vector
LAB = pathlib.Path(__file__).resolve().parent.parent / 'out' / 'room' / 'lab'
bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v22.blend'))
sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.use_denoising = True
prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
for d in prefs.devices: d.use = (d.type == 'OPTIX')
sc.cycles.device = 'GPU'; sc.render.resolution_x = 960; sc.render.resolution_y = 540
cam = sc.camera; t = Vector((3.3, 12.4, 2.5)); d = Vector((-0.72, -0.62, 0.3)).normalized()
cam.location = t + d * 2.4; cam.data.lens = 50
cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
nt = sc.world.node_tree
sky = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeTexSky')
orig = (sky.sun_elevation, sky.sun_rotation)
cases = {'rake': (max(3.0, orig[0] - 16.0), orig[1] - 0.6), 'high': (orig[0] + 25.0, orig[1]), 'orig': (orig[0], orig[1])}
import numpy as np
for name, (elev, rotz) in cases.items():
    sky.sun_elevation = elev; sky.sun_rotation = rotz
    sc.render.filepath = str(LAB / 'preview' / ('look_' + name + '.png'))
    t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room')
    img = bpy.data.images.load(sc.render.filepath); px = np.array(img.pixels[:], dtype=np.float32).reshape(540, 960, 4)[..., :3]
    l = px.mean(2); print('LOOK', name, '%.1fs' % (time.time() - t0), 'mean %.3f std %.3f grad %.4f' % (l.mean(), l.std(), np.abs(np.diff(l, axis=1)).mean()))
    bpy.data.images.remove(img)
sky.sun_elevation = orig[0]
