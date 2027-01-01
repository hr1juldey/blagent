"""Render the Room view (house_cam) of a materials blend for the phone: 960x540, 32 spp, AgX, denoise."""
import sys, time, pathlib
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ROOT = pathlib.Path(_ROOT)
import bpy
blend = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / 'out/room/lab/materials_v32.blend')
outp = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / 'out/room/v32_room.png')
bpy.ops.wm.open_mainfile(filepath=blend)
bpy.context.window.scene = bpy.data.scenes['Room']
sc = bpy.context.scene; sc.frame_set(60)
sc.camera = bpy.data.objects['house_cam']
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 32
sc.cycles.use_adaptive_sampling = True; sc.cycles.use_denoising = True
sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
sc.render.resolution_x = 960; sc.render.resolution_y = 540; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
sc.render.filepath = outp
t0 = time.time(); bpy.ops.render.render(write_still=True); print('ROOM %.1fs %s' % (time.time() - t0, outp))
