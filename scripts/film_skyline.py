"""Numeric skyline check for a shot camera: render (flat colours) vs reference frame.
Sky masks: reference = bright low-saturation or blue-hue pixels; render = light-blue emission colour pixels.
Prints: sky IoU, mean |skyline row difference| over columns that are sky in either image, left/right bias,
and writes out/film/overlays/<KF>_masks.jpg (ref mask red / render mask cyan overlay on the reference).
Usage: .venv/bin/python scripts/film_skyline.py KF-26_cam [KF-07_cam ...]"""
import bpy, os, sys, colorsys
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
W, H = 480, 270

def color_for(nm):
    n = nm.lower()
    if 'water' in n: return (0.10, 0.30, 0.65)
    if n.startswith('bank_far') or 'tree' in n or 'palm' in n: return (0.12, 0.25, 0.12)
    if 'canopy' in n or n.startswith(('boat', 'skiff')): return (0.22, 0.14, 0.08)
    if any(k in n for k in ('pavilion', 'palace', 'facade', 'tower', 'temple', 'retaining', 'wall', 'ghat', 'parapet', 'merlon', 'plinth', 'roof', 'spire', 'finial', 'drum', 'pylon', 'bridge', 'column', 'lantern', 'lamp')): return (0.42, 0.34, 0.26)
    if any(k in n for k in ('flight', 'landing', 'step', 'pavers', 'park', 'bench', 'balustrade', 'rail')): return (0.50, 0.50, 0.50)
    return (0.40, 0.40, 0.40)

def flat_setup():
    FLAT = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH': continue
        col = color_for(ob.name); m = FLAT.get(col)
        if m is None:
            m = bpy.data.materials.new('F%02d%02d%02d' % tuple(int(c * 100) for c in col)); m.use_nodes = True
            nt = m.node_tree; nt.nodes.clear(); e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1.0)
            o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs['Emission'], o.inputs['Surface']); FLAT[col] = m
        ob.data.materials.clear(); ob.data.materials.append(m)
    for w in bpy.data.worlds:
        w.use_nodes = True; bg = w.node_tree.nodes.get('Background')
        if bg: bg.inputs['Color'].default_value = (0.72, 0.78, 0.86, 1.0); bg.inputs['Strength'].default_value = 1.0

def is_render_sky(r, g, b):
    return b > r + 0.03 and max(r, g, b) > 0.6

def is_ref_sky(r, g, b, night=False):
    h, s, v = colorsys.rgb_to_hsv(r, g, b); hd = h * 360
    if night: return (190 <= hd <= 265) and v < 0.45 and s >= 0.15 and b > r   # navy night sky; lamps/haze are warm or bright, excluded
    if v > 0.55 and s < 0.30: return True                       # overcast bright sky, haze
    if v > 0.25 and (190 <= hd <= 260) and s >= 0.15: return True  # blue sky
    return False

def skyline(mask):
    cols = []
    for x in range(W):
        col = [y for y in range(H) if mask[y][x]]
        cols.append(min(col) if col else H)
    return cols

bpy.ops.wm.open_mainfile(filepath=BLEND); flat_setup()
for camname in sys.argv[1:]:
    key = camname.replace('_cam', '')
    co = bpy.data.objects.get(camname)
    if co is None: print('SKY missing', camname); continue
    sc = next(s for s in bpy.data.scenes if camname in s.objects)
    sc.camera = co; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 8; sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.resolution_percentage = 100
    rp = os.path.join(OUT, key + '_skyrender.png'); sc.render.filepath = rp
    with bpy.context.temp_override(scene=sc): bpy.ops.render.render(write_still=True)
    ren = Image.open(rp).convert('RGB'); ref = Image.open(os.path.join(REF, FRAME.get(key, 'r-000') + '.png')).convert('RGB').resize((W, H))
    R = ren.load(); F = ref.load()
    m_r = [[is_render_sky(*[c / 255 for c in R[x, y]]) for x in range(W)] for y in range(H)]
    meanv = sum(max(F[x, y]) for y in range(0, H, 4) for x in range(0, W, 4)) / (255.0 * (H // 4) * (W // 4))
    night = meanv < 0.30
    m_f = [[is_ref_sky(*[c / 255 for c in F[x, y]], night=night) for x in range(W)] for y in range(H)]
    inter = sum(m_r[y][x] and m_f[y][x] for y in range(H) for x in range(W))
    union = sum(m_r[y][x] or m_f[y][x] for y in range(H) for x in range(W))
    sr = skyline(m_r); sf = skyline(m_f)
    cols = [x for x in range(W) if sr[x] < H or sf[x] < H]
    diffs = [sf[x] - sr[x] for x in cols]
    left = sum(d for x, d in zip(cols, diffs) if x < W // 2) / max(1, sum(1 for x in cols if x < W // 2))
    right = sum(d for x, d in zip(cols, diffs) if x >= W // 2) / max(1, sum(1 for x in cols if x >= W // 2))
    print('SKY %s iou %.2f refsky %.2f rensky %.2f meanabs %.0fpx left %.0fpx right %.0fpx (ren sky lower than ref if +)' % (
        key, inter / max(1, union), sum(map(sum, m_f)) / (W * H), sum(map(sum, m_r)) / (W * H), sum(abs(d) for d in diffs) / max(1, len(diffs)), left, right))
    bf = [sum(m_f[y][x] for y in range(H) for x in range(b * W // 8, (b + 1) * W // 8)) / ((H * (W // 8))) for b in range(8)]
    br = [sum(m_r[y][x] for y in range(H) for x in range(b * W // 8, (b + 1) * W // 8)) / ((H * (W // 8))) for b in range(8)]
    print('SKYB %s night %d ref %s' % (key, night, ' '.join('%.2f' % v for v in bf)))
    print('SKYB %s          ren %s' % (key, ' '.join('%.2f' % v for v in br)))
    ov = ref.copy(); P = ov.load()
    for y in range(H):
        for x in range(W):
            a, b_ = m_f[y][x], m_r[y][x]
            if a and not b_: P[x, y] = (255, 60, 60)
            elif b_ and not a: P[x, y] = (60, 255, 255)
            elif a and b_: P[x, y] = (255, 255, 0)
    ov.save(os.path.join(OUT, key + '_masks.jpg'), quality=88)
