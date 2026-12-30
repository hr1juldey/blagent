"""Low-res blockout render side by side with its reference frame, for camera fitting.
CPU Cycles, 8 threads, 480x270, 12 samples. Usage: .venv/bin/python scripts/film_overlay.py KF-07_cam [more...]"""
import bpy, os, sys
from PIL import Image
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')
REF = '/home/riju279/.hermes/cache/scratch/concept/img'
OUT = os.path.join(ROOT, 'out', 'film', 'overlays'); os.makedirs(OUT, exist_ok=True)
FRAME = {'KF-01': 'r-000', 'KF-03': 'r-005', 'KF-05': 'r-001', 'KF-25': 'r-003', 'KF-02': 'r-004', 'KF-04': 'r-006', 'KF-06': 'r-007', 'KF-07': 'r-008', 'KF-08': 'r-011', 'KF-09': 'r-012', 'KF-10': 'r-013',
         'KF-11': 'r-014', 'KF-12': 'r-015', 'KF-13': 'r-016', 'KF-14': 'r-017', 'KF-15': 'r-018', 'KF-16': 'r-019', 'KF-17': 'r-020',
         'KF-18': 'r-021', 'KF-19': 'r-022', 'KF-20': 'r-002', 'KF-21': 'r-024', 'KF-22': 'r-025', 'KF-23': 'r-026', 'KF-24': 'r-027',
         'KF-26': 'r-029', 'KF-27': 'r-030', 'KF-28': 'r-031', 'KF-29': 'r-032', 'KF-30': 'r-033', 'KF-31': 'r-034', 'KF-32': 'r-035',
         'KF-33': 'r-036', 'KF-34': 'r-037'}
bpy.ops.wm.open_mainfile(filepath=BLEND)

def color_for(nm):
    n = nm.lower()
    if 'figure' in n: return (0.45, 0.08, 0.45)
    if 'water' in n: return (0.10, 0.30, 0.65)
    if n.startswith('bank_far') or 'tree' in n or 'palm' in n: return (0.12, 0.25, 0.12)
    if n.startswith(('boat', 'skiff', 'piers', 'canopy')) or 'canopy' in n: return (0.22, 0.14, 0.08)
    if any(k in n for k in ('flight', 'landing', 'step', 'pavers', 'park', 'bench', 'balustrade', 'rail')): return (0.50, 0.50, 0.50)
    if any(k in n for k in ('pavilion', 'palace', 'facade', 'tower', 'temple', 'retaining', 'wall', 'ghat', 'parapet', 'merlon', 'plinth', 'roof', 'spire', 'finial', 'drum', 'pylon', 'bridge', 'column', 'lantern', 'lamp')): return (0.42, 0.34, 0.26)
    if n.startswith('a_'): return (0.42, 0.34, 0.26)
    return (0.40, 0.40, 0.40)

def flat_material(col):
    m = bpy.data.materials.new('FLAT_%02d%02d%02d' % tuple(int(c * 100) for c in col)); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1.0); e.inputs['Strength'].default_value = 1.0
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs['Emission'], o.inputs['Surface'])
    return m
FLAT = {}
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    col = color_for(ob.name); m = FLAT.get(col)
    if m is None: m = FLAT[col] = flat_material(col)
    ob.data.materials.clear(); ob.data.materials.append(m)
for w in bpy.data.worlds:
    w.use_nodes = True; bg = w.node_tree.nodes.get('Background')
    if bg: bg.inputs['Color'].default_value = (0.72, 0.78, 0.86, 1.0); bg.inputs['Strength'].default_value = 1.0
for camname in sys.argv[1:]:
    key = camname.replace('_cam', '')
    co = bpy.data.objects.get(camname)
    if co is None: print('OVERLAY missing', camname); continue
    sc = next(s for s in bpy.data.scenes if camname in s.objects)
    sc.camera = co
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('OVERLAY_SPP', '16')); sc.cycles.use_denoising = False
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    sc.render.resolution_x = 480; sc.render.resolution_y = 270; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'   # flat colours must come out as the palette (AgX shifted them: water read as steps, L02)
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
