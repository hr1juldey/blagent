"""QA v32: 2.5 m close view of the long daub wall (QA_Cam), CPU Cycles, albedo+normal denoise passes.
ROI: primary sunlit limewash patch of this fixed camera, fractions x .20-.812, y .515-.995 (top-origin).
Exposure is calibrated per view so the sunlit patch mean lands at 0.50 display (mid-grey): the band .05-.085
std is defined at that anchor. usage: python scripts/qa_v32.py [blend] [outpng] [spp] [exposure|auto]
"""
import pathlib, sys, math, time, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy, numpy as np

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
LAB = ROOT / 'out' / 'room' / 'lab'
blend = args[0] if args else str(LAB / 'materials_v32.blend')
outp = args[1] if len(args) > 1 else str(ROOT / 'out' / 'room' / 'qa_v32_close.png')
spp = int(args[2]) if len(args) > 2 else 128
exparg = args[3] if len(args) > 3 else 'auto'
vt = args[4] if len(args) > 4 else ''          # optional view transform (AgX default in the file; 'Standard' = the sRGB photos' transform)
ROI = (0.20, 0.812, 0.515, 0.995)

bpy.ops.wm.open_mainfile(filepath=blend)
bpy.context.window.scene = bpy.data.scenes['Room']
scn = bpy.context.scene; scn.frame_set(60)
if vt:
    scn.view_settings.view_transform = vt; scn.view_settings.look = 'None'
camd = bpy.data.cameras.new('QA_Cam'); cam = bpy.data.objects.new('QA_Cam', camd)
scn.collection.objects.link(cam); cam.location = (7.1, 9.55, 2.75)
cam.rotation_euler = (math.radians(88), 0, 0)
camd.lens = 35.0; camd.sensor_width = 36.0
scn.camera = cam
scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = spp
scn.cycles.use_adaptive_sampling = False; scn.cycles.use_denoising = True
scn.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
try: scn.cycles.denoising_prefilter = 'ACCURATE'
except Exception: pass
scn.render.resolution_x = 1280; scn.render.resolution_y = 720; scn.render.resolution_percentage = 100
scn.render.image_settings.file_format = 'PNG'
scn.render.threads_mode = 'FIXED'; scn.render.threads = 8

def s2l(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def l2s(c): return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)

def render_to(exposure, path, samples):
    scn.view_settings.exposure = exposure; scn.cycles.samples = samples
    scn.render.filepath = path; bpy.ops.render.render(write_still=True)
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.
    return im

def roi_lum(im):
    H, W = im.shape[:2]; x0, x1, y0, y1 = ROI
    lum = im @ np.array([.2126, .7152, .0722], dtype=np.float32)
    return lum[int(H * y0):int(H * y1), int(W * x0):int(W * x1)]

if exparg == 'auto':
    t0 = time.time()
    im = render_to(-0.55, str(ROOT / 'out' / 'room' / 'qa_v32_probe.png'), 8)
    r = roi_lum(im); m = float(r.mean()); ml = float(s2l(r).mean())
    ev = -0.55 + math.log2(0.2140 / max(ml, 1e-4))
    print('probe mean %.4f lin %.4f -> exposure %.2f (%.1fs)' % (m, ml, ev, time.time() - t0), flush=True)
    exposure = ev
else:
    exposure = float(exparg)
t0 = time.time(); im = render_to(exposure, outp, spp)
print('RENDER %.1fs exposure %.2f -> %s' % (time.time() - t0, exposure, outp), flush=True)
r = roi_lum(im)
def hp(a, k=9):
    box = np.cumsum(np.cumsum(np.pad(a, k, mode='edge'), 0), 1); box = np.pad(box, ((1, 0), (1, 0)))
    s = box[2*k+1:, 2*k+1:] - box[:-2*k-1, 2*k+1:] - box[2*k+1:, :-2*k-1] + box[:-2*k-1, :-2*k-1]
    return a - s / ((2*k+1) ** 2)
out = {'metrics': dict(mean=round(float(r.mean()), 4), std=round(float(r.std()), 4),
                       grad=round(float((np.abs(np.diff(r, axis=1)).mean() + np.abs(np.diff(r, axis=0)).mean()) / 2), 4),
                       hp=round(float(hp(r).std()), 4)),
       'roi': ROI, 'spp': spp, 'exposure': round(exposure, 2), 'view_transform': scn.view_settings.view_transform,
       'mean_linear': round(float(s2l(r).mean()), 4),
       'relative_std': round(float(r.std() / r.mean()), 4)}
print('QA', json.dumps(out), flush=True)
(ROOT / 'out' / 'room' / 'qa_v32_close.json').write_text(json.dumps(out, indent=1))
