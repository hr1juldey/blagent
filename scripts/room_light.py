"""Room light: multiple-scattering sky, sun intensity down, exposure back to -0.2 (28 Dec 2026).

The owner's correction: the too-bright look was not the camera/exposure, it was the sun's intensity
(with a single-scattering sky) and materials at full brightness. Measured on the close view
(AgX Medium High Contrast, 32 spp, OptiX, exposure -0.2, MULTIPLE_SCATTERING sky, 13 deg, rot 210):
  bg 0.32, sun_intensity 1.00 -> mean 0.723 median 0.830 p95 0.923
  bg 0.10, sun_intensity 0.30 -> mean 0.370 median 0.401 (shadows crushed: no sky fill)
  bg 0.20, sun_intensity 0.30 -> mean 0.503 median 0.576 p95 0.779   <- kept
  bg 0.22, sun_intensity 0.40 -> mean 0.554 median 0.643 (too bright again)
The exposure stays -0.2 (the cef6960 -1.4 experiment is reverted: it was the wrong lever).

Run: PYTHONPATH=src .venv/bin/python scripts/room_light.py out/room/lab/materials_v25.blend
"""
import sys, pathlib, bpy
blend = pathlib.Path(sys.argv[1])
bpy.ops.wm.open_mainfile(filepath=str(blend))
sc = bpy.data.scenes['Room']
nt = sc.world.node_tree
sky = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeTexSky')
bg = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeBackground')
sky.sky_type = 'MULTIPLE_SCATTERING'
sky.sun_intensity = 0.30
bg.inputs['Strength'].default_value = 0.20
sc.view_settings.exposure = -0.2
print('light: sky %s sun_intensity %.2f bg %.2f exposure %.2f (sun elev %.0f rot %.0f)' % (
    sky.sky_type, sky.sun_intensity, bg.inputs['Strength'].default_value, sc.view_settings.exposure,
    sky.sun_elevation * 57.2958, sky.sun_rotation * 57.2958))
bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
