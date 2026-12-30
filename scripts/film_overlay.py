"""Low-res blockout render side by side with its reference frame, for camera fitting.
CPU Cycles, 8 threads, 480x270, 12 samples. Usage: .venv/bin/python scripts/film_overlay.py KF-07_cam [more...]"""
import bpy, os, sys
from PIL import Image
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')
REF = '/home/riju279/.hermes/cache/scratch/concept/img'
OUT = os.path.join(ROOT, 'out', 'film', 'overlays'); os.makedirs(OUT, exist_ok=True)
FRAME = {'KF-02': 'r-004', 'KF-04': 'r-006', 'KF-06': 'r-007', 'KF-07': 'r-008', 'KF-08': 'r-011', 'KF-09': 'r-012', 'KF-10': 'r-013',
         'KF-11': 'r-014', 'KF-12': 'r-015', 'KF-13': 'r-016', 'KF-14': 'r-017', 'KF-15': 'r-018', 'KF-16': 'r-019', 'KF-17': 'r-020',
         'KF-18': 'r-021', 'KF-19': 'r-022', 'KF-20': 'r-002', 'KF-21': 'r-024', 'KF-22': 'r-025', 'KF-23': 'r-026', 'KF-24': 'r-027',
         'KF-26': 'r-029', 'KF-27': 'r-030', 'KF-28': 'r-031', 'KF-29': 'r-032', 'KF-30': 'r-033', 'KF-31': 'r-034', 'KF-32': 'r-035',
         'KF-33': 'r-036', 'KF-34': 'r-037'}
bpy.ops.wm.open_mainfile(filepath=BLEND)
for camname in sys.argv[1:]:
    key = camname.replace('_cam', '')
    co = bpy.data.objects.get(camname)
    if co is None: print('OVERLAY missing', camname); continue
    sc = next(s for s in bpy.data.scenes if camname in s.objects)
    sc.camera = co
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('OVERLAY_SPP', '48')); sc.cycles.use_denoising = False
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    sc.render.resolution_x = 480; sc.render.resolution_y = 270; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    rpath = os.path.join(OUT, key + '_render.png')
    sc.render.filepath = rpath
    with bpy.context.temp_override(scene=sc):
        bpy.ops.render.render(write_still=True)
    ref = Image.open(os.path.join(REF, FRAME.get(key, 'r-000') + '.png')).convert('RGB').resize((480, 270))
    ren = Image.open(rpath).convert('RGB')
    sheet = Image.new('RGB', (960, 270)); sheet.paste(ref, (0, 0)); sheet.paste(ren, (480, 0))
    op = os.path.join(OUT, key + '_overlay.jpg'); sheet.save(op, quality=88)
    print('OVERLAY', key, op)
