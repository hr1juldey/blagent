"""Contact sheet of a streetview_turn sweep: rows = tilts, cols = headings, cropped to the Firefox pane.
Usage: .venv/bin/python scripts/streetview_sheet.py out/film/streetview/kol kp1 [--crop 0.305,0.03,1.0,1.0]"""
import argparse, glob, os, re
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('dir'); ap.add_argument('prefix')
ap.add_argument('--crop', default='0.305,0.04,1.0,1.0')
ap.add_argument('--out', default='')
ap.add_argument('--tile', type=int, default=420)
a = ap.parse_args()
cx0, cy0, cx1, cy1 = [float(x) for x in a.crop.split(',')]
files = sorted(glob.glob(os.path.join(a.dir, a.prefix + '_h*_t*.jpg')))
cells = {}
for f in files:
    m = re.search(r'_h(\d+)_t(\d+)\.jpg$', f)
    if m: cells[(int(m.group(1)), int(m.group(2)))] = f
hs = sorted({k[0] for k in cells}); ts = sorted({k[1] for k in cells})
probe = Image.open(files[0]).size
th = int(a.tile * (cy1 - cy0) * probe[1] / ((cx1 - cx0) * probe[0]))
sheet = Image.new('RGB', (a.tile * len(hs), th * len(ts)), (20, 20, 20))
d = ImageDraw.Draw(sheet)
for r, t in enumerate(ts):
    for c, h in enumerate(hs):
        f = cells.get((h, t))
        if not f: continue
        im = Image.open(f).convert('RGB')
        W, H = im.size
        im = im.crop((int(cx0 * W), int(cy0 * H), int(cx1 * W), int(cy1 * H))).resize((a.tile, th))
        sheet.paste(im, (c * a.tile, r * th))
        d.text((c * a.tile + 6, r * th + 4), f'h{h} t{t}', fill=(255, 255, 0))
out = a.out or os.path.join(a.dir, a.prefix + '_sheet.jpg')
sheet.save(out, quality=88)
print('SHEET', out, sheet.size, len(cells), 'cells')
