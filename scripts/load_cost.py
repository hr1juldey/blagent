"""What a file costs to LOAD and to evaluate in Blender, measured on this machine (the owner's question, 29 Dec 2026: how
much did we save): open time, the depsgraph evaluation of every mesh (what the viewport does before it draws a frame),
the peak resident memory of the process (VmHWM, from /proc), the evaluated faces, and the geometry's VRAM estimate at
250 B a face (the scene cost law's number; the real figure is read from the card only by a render, which is not started
here: v43 took the GPU off the bus when it met a loaded model). One file a process, so the peak is the file's.
`scripts/load_cost.py out/room/lab/materials_v44.blend`"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.scene import cost
def peak_mb():
    for line in open('/proc/self/status'):
        if line.startswith('VmHWM'): return int(line.split()[1]) / 1024
t0 = time.time(); bpy.ops.wm.open_mainfile(filepath=sys.argv[-1]); t_open = time.time() - t0
scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
t1 = time.time(); dg = bpy.context.evaluated_depsgraph_get(); n = 0
for o in scn.objects:
    if o.type == 'MESH':
        oe = o.evaluated_get(dg); m = oe.to_mesh(); n += len(m.polygons); oe.to_mesh_clear()
t_eval = time.time() - t1
print(f'LOAD COST {pathlib.Path(bpy.data.filepath).name}: open {t_open:.1f} s | evaluate every mesh {t_eval:.1f} s | '
      f'{n:,} evaluated faces | peak resident memory {peak_mb():,.0f} MB | geometry VRAM about {n * cost.BYTES_PER_FACE / 1e9:.1f} GB at {cost.BYTES_PER_FACE} B a face')
