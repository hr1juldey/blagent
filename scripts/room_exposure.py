"""Room exposure: first calibration of the too-bright sun (28 Dec 2026).

Measured: v22..v25 all shared exposure -0.2 with the single-scattering sky at 13 deg, bg 0.32;
preview medians 0.78..0.80 (sunlit limewash near white, timber washed pink). Sweep on the close view
(AgX Medium High Contrast, 32 spp, OptiX):
  -0.8 median 0.741 mean 0.665 | -1.2 median 0.689 mean 0.618 | -1.6 median 0.631 mean 0.566, no clip.
Picked -1.4; the full four-light shoot and an 18% card check belong to the lighting pass.

Run: PYTHONPATH=src .venv/bin/python scripts/room_exposure.py out/room/lab/materials_v25.blend -1.4
"""
import sys, pathlib, bpy
blend = pathlib.Path(sys.argv[1]); ev = float(sys.argv[2])
bpy.ops.wm.open_mainfile(filepath=str(blend))
sc = bpy.data.scenes['Room']
print('exposure %.2f -> %.2f (view %s, look %s)' % (sc.view_settings.exposure, ev,
      sc.view_settings.view_transform, sc.view_settings.look))
sc.view_settings.exposure = ev
bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
