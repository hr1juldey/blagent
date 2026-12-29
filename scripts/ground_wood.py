"""Apply the real-world grounding to the house's wood (the stair proof) on top of a built variant, and save it in place.

    PYTHONPATH=src .venv/bin/python scripts/ground_wood.py out/room/lab/materials_v44.blend
"""
import os, sys, time
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from blagent.scene import grounding as G

path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1]
t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=path)
scene = bpy.data.scenes['Room']
bpy.context.window.scene = scene
for o in ('nails_steps', 'nails_steps_stain', 'screws_P_plank_porch_deck_f5', 'screws_P_plank_side_deck_f5', 'bolt_post1', 'bolt_post2', 'bolt_post3', 'bolt_stain_post1', 'bolt_stain_post2', 'bolt_stain_post3'):
    ob = scene.objects.get(o)
    if ob: bpy.data.objects.remove(ob, do_unlink=True)
G.ground_stair(scene)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('GROUNDING saved', path, '%.1fs' % (time.time() - t0), flush=True)
