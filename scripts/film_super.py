"""Superimpose the blockout's geometry on the reference photograph (owner order, 30 Dec 2026).
Usage: .venv/bin/python scripts/film_super.py KF-01 [KF-07 ...]
Writes out/film/overlays/<KF>_super.jpg  : 3 panels (reference+render contours | TP/FP/FN map | render)
and     out/film/overlays/<KF>_super.html : one self-contained page (images inlined as data URIs).
Panels use the 480x270 render class mask (film_gates.render_classes) and the SAM2 reference masks.
"""
import sys, os, json, base64, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import film_gates as FG

OUT = os.path.join(ROOT, 'out', 'film', 'overlays')
MASK = os.path.join(ROOT, 'out', 'film', 'masks')
IMGDIR = '/home/riju279/.hermes/cache/scratch/concept/img'
FRAME = {'KF-01': 'r-000', 'KF-25': 'r-003'}
CAMK = {'KF-01': 'Munshi_Ghat', 'KF-25': 'Millennium_Park'}
COL = {'sky': (255, 255, 255), 'water': (0, 160, 255), 'steps': (255, 220, 0), 'stone': (255, 0, 200), 'boat': (255, 120, 0), 'foliage': (0, 220, 80)}


def up(m, W=1344, H=756):
    return np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 127


def edge(m):
    e = np.zeros_like(m)
    e[1:, :] |= m[1:, :] & ~m[:-1, :]
    e[:-1, :] |= m[:-1, :] & ~m[1:, :]
    e[:, 1:] |= m[:, 1:] & ~m[:, :-1]
    e[:, :-1] |= m[:, :-1] & ~m[:, 1:]
    return e


def dil(m, r=1):
    for _ in range(r):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


def run(kf):
    mj = json.load(open(os.path.join(MASK, kf + '_masks.json')))
    key = CAMK[kf]
    ren = FG.render_classes(os.path.join(OUT, key + '_render.png'))
    ref = {}
    for cls, g in FG.GROUPS.items():
        m = np.zeros((FG.H, FG.W), bool)
        for c in g:
            if c in mj['classes']:
                m |= FG.ref_class_mask(mj['classes'][c])
        ref[cls] = FG.downsample(m)
    photo = Image.open(os.path.join(IMGDIR, FRAME[kf] + '.png')).convert('RGB')
    W, H = photo.size
    # panel 1: photo + render class contours
    a = np.asarray(photo).astype(np.float32)
    for cls in ('sky', 'water', 'steps', 'stone', 'boat', 'foliage'):
        e = dil(up(edge(ren[cls])), 1)
        a[e] = 0.35 * a[e] + 0.65 * np.array(COL[cls], np.float32)
    p1 = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    # panel 2: TP (green) / FP (red: render has class, ref does not) / FN (blue: ref has class, render does not)
    b = np.full((H, W, 3), 24, np.float32)
    for cls in ('sky', 'water', 'steps', 'stone', 'boat', 'foliage'):
        rd = up(ref[cls]); rn = up(ren[cls])
        tp = dil(edge(rd & rn), 0); fp = dil(edge(rn & ~rd), 1); fn = dil(edge(rd & ~rn), 1)
        b[tp] = (60, 220, 90)
        b[fp] = (255, 60, 60)
        b[fn] = (70, 130, 255)
    p2 = Image.fromarray(b.astype(np.uint8))
    dr = ImageDraw.Draw(p2)
    dr.text((14, 12), 'contours: green = both, RED = geometry where reference mask has no class, BLUE = reference mask where geometry is absent', fill=(235, 235, 235))
    # panel 3: the flat render upscaled
    diagp = os.path.join(ROOT, 'out', 'film', 'diag', key + '_diag.png')
    p3src = diagp if os.path.exists(diagp) else os.path.join(OUT, key + '_render.png')
    p3 = Image.open(p3src).convert('RGB').resize((W, H), Image.LANCZOS)
    sheet = Image.new('RGB', (W, H * 3 + 8), (12, 12, 12))
    sheet.paste(p1, (0, 0)); sheet.paste(p2, (0, H + 4)); sheet.paste(p3, (0, 2 * H + 8))
    d2 = ImageDraw.Draw(sheet)
    for i, t in enumerate(('1. reference photo + blockout class contours (contour colour = class)',
                           '2. match map (see legend)', '3. blockout diagnostic render: normal colour + bevel edge lines + ambient occlusion (diag_normal_edge)')):
        d2.text((14, i * (H + 4) + 2), t, fill=(255, 255, 120))
    jpg = os.path.join(OUT, kf + '_super.jpg')
    sheet.save(jpg, quality=88)
    # gates line
    g = None
    gp = os.path.join(ROOT, 'out', 'film', 'fits', kf + '_gates.json')
    if os.path.exists(gp):
        g = json.load(open(gp))
    return jpg, g


def html(kf, jpg, g):
    buf = io.BytesIO(); Image.open(jpg).convert('RGB').resize((1344, 2280)).save(buf, 'JPEG', quality=80)
    b64 = base64.b64encode(buf.getvalue()).decode()
    gi = ''
    if g:
        gi = ' | '.join('%s %.3f' % (k, v) for k, v in g.get('G1_iou', {}).items() if v is not None)
        gi = 'G1 IoU: %s | G3 %.4f | G5 %s' % (gi, g.get('G3_abs_diff', -1), g.get('G5_agree'))
    h = """<!doctype html><meta charset="utf-8"><title>%s superimpose</title>
<body style="background:#101114;color:#e8e8e8;font:15px/1.45 system-ui,sans-serif;margin:0;padding:18px 22px">
<h2 style="margin:0 0 4px">%s: blockout geometry superimposed on the reference photograph</h2>
<p style="margin:0 0 10px;color:#ffd24a">%s</p>
<img style="width:100%%;max-width:1344px;display:block" src="data:image/jpeg;base64,%s">
</body>""" % (kf, kf, gi, b64)
    p = os.path.join(OUT, kf + '_super.html')
    open(p, 'w').write(h)
    return p


if __name__ == '__main__':
    for kf in sys.argv[1:]:
        jpg, g = run(kf)
        p = html(kf, jpg, g)
        print('SUPER', kf, jpg, p, 'gates', g.get('G1_iou') if g else None)
