"""Comparison sheets of the material passes (29 Dec 2026): one panel a version, labelled, newest last.
Writes out/room/gate/compare_<view>.png next to the renders."""
import pathlib, sys
from PIL import Image, ImageDraw, ImageFont
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
G = pathlib.Path(__file__).resolve().parent.parent / 'out' / 'room' / 'gate'
SHEETS = {   # view -> versions worth showing (each step changed something the judge named)
    'plinth_close': ['v39c', 'v41', 'v43', 'v44'],
    'room': ['v39c', 'v41', 'v43', 'v44'],
    'daub_close': ['v39c', 'v44'],
}
NOTES = {  # one line a version: what it changed, from the judge's verdict
    'v37': 'procedural stone material, no geometry', 'v38': 'GN relief, joints as displacement',
    'v39a': 'daub: micro 1 deg (judge passed the daub close 0.75)', 'v39b': 'joints and faces as geometry',
    'v39c': 'A daub + B plinth together', 'v39d': 'mosaic cells per stone', 'v40': 'first real stones (big slabs)',
    'v41': 'smaller courses, 899 stones (regular brick read)', 'v42': 'per-gap joints, wobble too small',
    'v43': 'real outline wobble, deep joints, trowel relief (51.9 M faces)',
    'v44': 'instanced stones, relief as bump / set position (1.38 M faces)',
}
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 26)
small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 20)
def latest(v, view):
    fs = sorted(G.glob(f'_batch_*/materials_{v}/{view}.png'), key=lambda p: p.stat().st_mtime, reverse=True)
    return fs[0] if fs else None
for view, vers in SHEETS.items():
    panels = []
    for v in vers:
        fp = latest(v, view)
        if not fp: continue
        im = Image.open(fp).convert('RGB')
        if view != 'room':   # the close views: show the zoom crop the judge saw
            z = fp.with_name(f'{view}_zoom.png')
            if z.exists(): im = Image.open(z).convert('RGB')
        w = 720; im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
        panels.append((v, im))
    if not panels: continue
    cols = 2 if view == 'room' else 4; rows = (len(panels) + cols - 1) // cols
    ph = max(p[1].height for p in panels) + 70; pw = 720 + 20
    sheet = Image.new('RGB', (cols * pw + 20, rows * ph + 70), (24, 24, 26)); d = ImageDraw.Draw(sheet)
    d.text((20, 16), f'{view}: the passes side by side, oldest to newest (29 Dec 2026)', fill=(240, 240, 240), font=font)
    for i, (v, im) in enumerate(panels):
        x = 20 + (i % cols) * pw; y = 70 + (i // cols) * ph
        sheet.paste(im, (x, y)); d.text((x, y + im.height + 6), f'{v}: {NOTES.get(v, "")}', fill=(230, 220, 180), font=small)
    out = G / f'compare_{view}.png'; sheet.save(out); print(out, sheet.size)
