"""Gates for one shot (master prompt 8.7 / 2.3): G1 class IoU, G3 horizon row, G5 raycast agreement.
Usage: .venv/bin/python scripts/film_gates.py KF-01 [KF-07 ...]
Reads out/film/masks/<KF>_masks.json + out/film/overlays/<key>_render.png, the blend, writes out/film/fits/<KF>_gates.json.
Reference class masks are rebuilt from the SAM2 descriptor profiles (top_profile..bottom_profile filled per column).
"""
import bpy, os, sys, json, math
import numpy as np
from PIL import Image
from mathutils import Vector
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')
OUT = os.path.join(ROOT, 'out', 'film', 'overlays')
FITS = os.path.join(ROOT, 'out', 'film', 'fits'); os.makedirs(FITS, exist_ok=True)
MASK = os.path.join(ROOT, 'out', 'film', 'masks')
CAM = {'KF-01': 'Munshi_Ghat_cam', 'KF-25': 'Millennium_Park_cam'}   # the solved wide cams; per-KF cams are KF-xx_cam
W, H = 1344, 756
RW, RH = 480, 270
# five flat colours of film_overlay.py -> groups used by both sides
def _srgb(c):
    return tuple((1.055 * (v ** (1 / 2.4)) - 0.055) if v > 0.0031308 else v * 12.92 for v in c)   # emission colours are linear; the PNG is sRGB
PAL = {k: _srgb(v) for k, v in {'sky': (0.72, 0.78, 0.86), 'water': (0.10, 0.30, 0.65), 'foliage': (0.12, 0.25, 0.12), 'boat': (0.22, 0.14, 0.08),
       'stone': (0.42, 0.34, 0.26), 'steps': (0.50, 0.50, 0.50), 'figures': (0.45, 0.08, 0.45), 'other': (0.40, 0.40, 0.40)}.items()}
GROUPS = {'sky': ['sky'], 'water': ['water'], 'steps': ['steps_landing'],
          'stone': ['facade_left', 'facade_right', 'towers', 'pavilion', 'temple_spire', 'retaining_wall', 'lamps'],
          'boat': ['boats'], 'foliage': ['foliage', 'far_bank'], 'figures': ['figures']}
def obj_group(nm):
    n = nm.lower()
    if 'figure' in n: return 'figures'
    if 'water' in n: return 'water'
    if n.startswith('bank_far') or 'tree' in n or 'palm' in n: return 'foliage'
    if n.startswith(('boat', 'skiff', 'piers', 'canopy')) or 'canopy' in n: return 'boat'
    if any(k in n for k in ('flight', 'landing', 'step', 'pavers', 'park', 'bench', 'balustrade', 'rail')): return 'steps'
    if any(k in n for k in ('pavilion', 'palace', 'facade', 'tower', 'temple', 'retaining', 'wall', 'ghat', 'parapet', 'merlon', 'plinth', 'roof', 'spire', 'finial', 'drum', 'pylon', 'bridge', 'column', 'lantern', 'lamp')): return 'stone'
    if n.startswith('a_'): return 'stone'
    return 'other'
def ref_class_mask(descr):
    tp, bp = descr.get('top_profile'), descr.get('bottom_profile')
    m = np.zeros((H, W), bool)
    if not tp or not bp: return m
    for c in range(W):
        t, b = tp[c], bp[c]
        if t is None or b is None: continue
        m[int(t):int(b) + 1, c] = True
    return m
def downsample(m):
    im = Image.fromarray((m * 255).astype(np.uint8)).resize((RW, RH), Image.NEAREST)
    return np.array(im) > 127
def render_classes(path):
    a = np.asarray(Image.open(path).convert('RGB'), float) / 255.0
    names = list(PAL); cols = np.array([PAL[k] for k in names])
    d = ((a[:, :, None, :] - cols[None, None, :, :]) ** 2).sum(-1)
    idx = d.argmin(-1)
    return {n: (idx == i) for i, n in enumerate(names)}
def iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else None

def gate(kf):
    camname = CAM.get(kf, kf.replace('KF-', 'KF-') + '_cam')
    key = camname.replace('_cam', '')
    mj = json.load(open(os.path.join(MASK, kf + '_masks.json')))
    ref = {}
    for cls, g in GROUPS.items():
        m = np.zeros((H, W), bool)
        for c in g:
            if c in mj['classes']: m |= ref_class_mask(mj['classes'][c])
        ref[cls] = downsample(m) if m.any() else None
    ren = render_classes(os.path.join(OUT, key + '_render.png'))
    g1 = {}
    for cls in ref:
        if ref[cls] is None: g1[cls] = None; continue
        g1[cls] = round(iou(ref[cls], ren[cls]) or 0.0, 3)
    # G3 horizon: render water top row vs reference water top row (fractions of frame height)
    ref_water = mj['classes'].get('water')
    ref_top = (ref_water['row_top'] / H) if ref_water else None
    ren_water = ren['water']
    rows = np.where(ren_water.sum(1) > 2)[0]
    ren_top = (rows.min() / RH) if len(rows) else None
    g3 = None if (ref_top is None or ren_top is None) else round(abs(ren_top - ref_top), 4)
    # G5 raycast 4x3 grid: first hit object group vs reference class at that pixel
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = next(s for s in bpy.data.scenes if camname in s.objects)
    co = sc.objects[camname]; sc.camera = co
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get()   # must be THIS scene's depsgraph: the context one was MASTER (assets at A_ positions; L02)
    from mathutils import Matrix
    M = Matrix.Translation(co.location) @ co.rotation_euler.to_matrix().to_4x4()   # matrix_world is stale in background (FR-008)
    lens = co.data.lens; fpx = lens / 36.0 * W
    hits = []; agree = 0; total = 0
    for j in range(3):
        for i in range(4):
            px = (i + 0.5) / 4 * W; py = (j + 0.5) / 3 * H
            d_cam = Vector(((px - W / 2) / fpx, -(py - H / 2) / fpx, -1.0))
            d = (M.to_3x3() @ d_cam).normalized(); o = M.translation
            ok, loc, nrm, idx, ob, mat = sc.ray_cast(dg, o, d)
            g = obj_group(ob.name) if ok else None
            # expected group from reference masks at this pixel
            exp = None
            for cls in ref:
                if ref[cls] is not None and ref[cls][min(RH - 1, int(py / H * RH)), min(RW - 1, int(px / W * RW))]: exp = cls; break
            if exp is None: continue
            total += 1
            if g == exp: agree += 1
            hits.append((round(px), round(py), exp, g, ob.name if ok else None))
    res = {'kf': kf, 'cam': camname, 'G1_iou': g1, 'G3_ref_water_top_frac': None if ref_top is None else round(ref_top, 4),
           'G3_ren_water_top_frac': None if ren_top is None else round(ren_top, 4), 'G3_abs_diff': g3,
           'G5_agree': '%d/%d' % (agree, total), 'G5_grid': hits}
    json.dump(res, open(os.path.join(FITS, kf + '_gates.json'), 'w'), indent=1)
    print('GATES', kf, camname, 'G1', g1, 'G3', g3, 'G5 %d/%d' % (agree, total))
    for h in hits: print('   grid', h)
if __name__ == '__main__':
    for kf in sys.argv[1:]: gate(kf)
