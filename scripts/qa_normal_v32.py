"""qa_normal_v32: render the QA close view (32 spp) with the Cycles Normal pass written by the compositor File Output
(image_ + normal_ subimages) and measure the normal-tilt distribution inside the ROI, degrees from the plane.
Physics target (PHYSICS_DERIVATION 2026-12-28): std(tilt) 4.2..7.2 deg at the sampled band.
usage: python scripts/qa_normal_v32.py blend outdir [spp]
"""
import pathlib, sys, math, time, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy, numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
blend = args[0]; outdir = pathlib.Path(args[1]); spp = int(args[2]) if len(args) > 2 else 32
outdir.mkdir(parents=True, exist_ok=True)
ROI = (0.20, 0.812, 0.515, 0.995)

bpy.ops.wm.open_mainfile(filepath=blend)
bpy.context.window.scene = bpy.data.scenes['Room']
scn = bpy.context.scene; scn.frame_set(60)
camd = bpy.data.cameras.new('QA_Cam'); cam = bpy.data.objects.new('QA_Cam', camd)
scn.collection.objects.link(cam); cam.location = (7.1, 9.55, 2.75); cam.rotation_euler = (math.radians(88), 0, 0)
camd.lens = 35.0; camd.sensor_width = 36.0; scn.camera = cam
scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = spp
scn.cycles.use_adaptive_sampling = False; scn.cycles.use_denoising = False
scn.render.resolution_x = 1280; scn.render.resolution_y = 720; scn.render.resolution_percentage = 100
scn.render.threads_mode = 'FIXED'; scn.render.threads = 8
vl = scn.view_layers[0]; vl.use_pass_normal = True
ng = bpy.data.node_groups.new('QA_NormalComp', 'CompositorNodeTree'); scn.compositing_node_group = ng
rl = ng.nodes.new('CompositorNodeRLayers')
fo = ng.nodes.new('CompositorNodeOutputFile'); fo.directory = str(outdir); fo.file_name = 'pass'
fo.file_output_items.new('RGBA', 'image_'); fo.file_output_items.new('VECTOR', 'normal_')
ng.links.new(rl.outputs['Image'], fo.inputs['image_']); ng.links.new(rl.outputs['Normal'], fo.inputs['normal_'])
try:
    go = ng.nodes.new('NodeGroupOutput'); ng.links.new(rl.outputs['Image'], go.inputs[0])
except Exception as e:
    print('no group output:', e)
t0 = time.time(); bpy.ops.render.render(write_still=False); print('NORMALRENDER %.1fs' % (time.time() - t0), flush=True)

import OpenImageIO as oiio
fn = str(outdir / 'pass0001.exr')
if not pathlib.Path(fn).exists():
    cands = sorted(outdir.glob('pass*.exr')); fn = str(cands[-1])
inp = oiio.ImageInput.open(fn)
if inp is None:
    raise SystemExit('cannot open ' + fn)
nsub, found = 0, False
while inp.seek_subimage(nsub, 0):
    if inp.spec().channelnames[0].startswith('normal_'):
        found = True; break
    nsub += 1
if not found:
    raise SystemExit('no normal_ subimage in ' + fn)
sp = inp.spec(); print('normal subimage', nsub, sp.channelnames, flush=True)
arr = inp.read_image(oiio.FLOAT); inp.close()
H, W = arr.shape[:2]
n = arr[:, :, :3] * 2.0 - 1.0
n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
x0, x1, y0, y1 = ROI
roi = n[int(H * y0):int(H * y1), int(W * x0):int(W * x1)]
base = roi.reshape(-1, 3).mean(0); base /= np.linalg.norm(base)
tilt_deg = np.degrees(np.arccos(np.clip(roi @ base, -1, 1)))
inl = tilt_deg < 20                                   # outliers: pixels at a window/edge mixing another surface's normal
ti = tilt_deg[inl]; mad = 1.4826 * np.median(np.abs(ti - np.median(ti)))
res = dict(mean_normal=[round(float(v), 4) for v in base], tilt_std_deg=round(float(ti.std()), 3), tilt_mad_deg=round(float(mad), 3),
           tilt_p95_deg=round(float(np.percentile(ti, 95)), 3), tilt_mean_deg=round(float(ti.mean()), 2), inlier_frac=round(float(inl.mean()), 4),
           band='4.2..7.2 deg (PHYSICS_DERIVATION 2026-12-28)', roi=ROI, spp=spp, blend=pathlib.Path(blend).name)
(outdir / 'qa_normal_v32.json').write_text(json.dumps(res, indent=1))
print('NORMALQA', json.dumps(res), flush=True)
