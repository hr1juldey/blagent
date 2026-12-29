"""The look did not move: the mean absolute luminance difference between two variants' renders, view by view, on the judge's
ROI (the 2x zoom crops). `scripts/render_diff.py materials_v43 materials_v44 plinth_close,daub_close,room` prints a number a
view in display units (0..1): under 0.08 is the same look within the light's wobble; above it, look at the pair first."""
import pathlib, sys
import numpy as np
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent; G = ROOT / 'out' / 'room' / 'gate'
a, b = sys.argv[1], sys.argv[2]; views = (sys.argv[3].split(',') if len(sys.argv) > 3 else ['plinth_close', 'daub_close', 'room'])
def latest(var, view):
    fs = sorted(G.glob(f'_batch_*/{var}/{view}_zoom.png'), key=lambda p: p.stat().st_mtime, reverse=True)
    return fs[0] if fs else None
for v in views:
    fa, fb = latest(a, v), latest(b, v)
    if not (fa and fb): print(f'{v}: missing render for {a if not fa else b}'); continue
    ia = np.asarray(Image.open(fa).convert('RGB')).astype(np.float32) / 255; ib = np.asarray(Image.open(fb).convert('RGB')).astype(np.float32) / 255
    h, w = min(ia.shape[0], ib.shape[0]), min(ia.shape[1], ib.shape[1]); ia, ib = ia[:h, :w], ib[:h, :w]
    la = ia @ np.array([.2126, .7152, .0722], dtype=np.float32); lb = ib @ np.array([.2126, .7152, .0722], dtype=np.float32)
    mad = float(np.abs(la - lb).mean()); hp = float(np.abs((la - lb) - (la - lb).mean()).std())
    print(f'{v}: mean |dL| {mad:.3f} (spread {hp:.3f}) {"OK" if mad < 0.08 else "LOOK AT THE PAIR"}  {fa.parent.name} vs {fb.parent.name}')
