"""Aim the camera by vector math: target point (world) minus camera position = the view vector;
quaternion from to_track_quat('-Z','Y'); distance from the target's size and the lens' FOV.
Run: PYTHONPATH=src .venv/bin/python scripts/aim_view.py <blend> name:x,y,z:dx,dy,dz:dist:lens ..."""
import sys, math, pathlib, time
import bpy
from mathutils import Vector
LAB = pathlib.Path(__file__).resolve().parent.parent / 'out' / 'room' / 'lab'
def main():
    args = sys.argv[1:]
    bpy.ops.wm.open_mainfile(filepath=args[0])
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons['cycles'].preferences; prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
    for d in prefs.devices: d.use = (d.type == 'OPTIX')
    sc.cycles.device = 'GPU'
    sc.render.resolution_x = 960; sc.render.resolution_y = 540
    cam = sc.camera
    for spec in args[1:]:
        name, tgt, dvec, dist, lens = spec.split(':')
        t = Vector([float(v) for v in tgt.split(',')]); d = Vector([float(v) for v in dvec.split(',')]).normalized()
        bench = pathlib.Path(LAB / 'preview'); bench.mkdir(exist_ok=True)
        cam.location = t + d * float(dist); cam.data.lens = float(lens)
        cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(bench / ('aim_' + name + '.png'))
        t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); print('aim', name, round(time.time() - t0, 1), 's')
if __name__ == '__main__':
    main()
