"""video_parts.py: pointing by code for a build-process video (owner, 27 Dec 2026: the engine does not point; what
appeared between a before and an after frame IS the part's box).

    uv run python scripts/video_parts.py --after DIR --before DIR --region u0 v0 u1 v1 --out parts.json [--crops DIR]

For every stage frame (after) with its before frame (5 s earlier): the changed pixels inside the viewport region
(gray difference above --diff), their fraction of the region; above --moved the camera moved and the stage is a
view change (no boxes); otherwise the changed mask is cleaned (a 4x downsample, a 3x3 closing and opening) and
its connected regions (4-neighbour flood, deterministic scan order) become boxes in full-frame pixels, the
--keep largest kept, each with its crop (after frame, a margin around the box). Nothing is named here: the engine
names the crops (a card without pointing), the harness checks the schema.
"""
import argparse, json, os
import numpy as np
from PIL import Image


def regions(mask):
    """4-connected regions of a boolean mask by a scan-order flood: [(size, (r0, c0, r1, c1))]."""
    h, w = mask.shape; seen = np.zeros_like(mask); out = []
    for r0 in range(h):
        for c0 in range(w):
            if not mask[r0, c0] or seen[r0, c0]: continue
            stack = [(r0, c0)]; seen[r0, c0] = True; n = 0; rmin = rmax = r0; cmin = cmax = c0
            while stack:
                r, c = stack.pop(); n += 1
                rmin, rmax, cmin, cmax = min(rmin, r), max(rmax, r), min(cmin, c), max(cmax, c)
                for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                    if 0 <= rr < h and 0 <= cc < w and mask[rr, cc] and not seen[rr, cc]:
                        seen[rr, cc] = True; stack.append((rr, cc))
            out.append((n, (rmin, cmin, rmax + 1, cmax + 1)))
    return out


def clean(mask, it=1):
    m = mask.copy()
    for _ in range(it):                                           # closing then opening, 3x3, numpy rolls
        g = m.copy()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1): g |= np.roll(np.roll(m, dr, 0), dc, 1)
        m = g
    for _ in range(it):
        g = m.copy()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1): g &= np.roll(np.roll(m, dr, 0), dc, 1)
        m = g
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--after', required=True); ap.add_argument('--before', required=True)
    ap.add_argument('--region', nargs=4, type=int, required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--crops', default=''); ap.add_argument('--diff', type=int, default=28); ap.add_argument('--moved', type=float, default=0.35)
    ap.add_argument('--keep', type=int, default=3); ap.add_argument('--min-box', type=int, default=12)
    a = ap.parse_args(); x0, y0, x1, y1 = a.region
    if a.crops: os.makedirs(a.crops, exist_ok=True)
    stages = []
    for f in sorted(os.listdir(a.after)):
        if not f.startswith('s_') or not f.endswith('.jpg'): continue
        t = int(f[2:6]); bf = os.path.join(a.before, 'b_%04d.jpg' % t)
        rec = dict(t=t, after=os.path.join(a.after, f), before=bf)
        if not os.path.exists(bf): rec['error'] = 'no before frame'; stages.append(rec); continue
        A = np.asarray(Image.open(rec['after']).convert('L').crop((x0, y0, x1, y1)), np.float32)
        B = np.asarray(Image.open(bf).convert('L').crop((x0, y0, x1, y1)), np.float32)
        ch = np.abs(A - B) > a.diff; frac = float(ch.mean()); rec['changed_fraction'] = round(frac, 3)
        if frac > a.moved:
            rec['camera_moved'] = True; stages.append(rec); continue
        small = clean(ch[::4, ::4], 1); regs = sorted(regions(small), reverse=True)[:a.keep]
        boxes = []
        for n, (r0, c0, r1, c1) in regs:
            if n < a.min_box: continue
            box = [int(c0 * 4 + x0), int(r0 * 4 + y0), int(c1 * 4 + x0), int(r1 * 4 + y0)]
            entry = dict(box=box, px=n * 16); rec.setdefault('boxes', []).append(entry); boxes.append(entry)
        if a.crops and rec.get('boxes'):
            im = Image.open(rec['after'])
            for i, e in enumerate(rec['boxes']):
                u0, v0, u1, v1 = e['box']; m = 20
                im.crop((max(0, u0 - m), max(0, v0 - m), min(im.width, u1 + m), min(im.height, v1 + m))).save(os.path.join(a.crops, 'crop_%04d_%d.jpg' % (t, i)))
        stages.append(rec)
    json.dump(dict(region=a.region, diff=a.diff, moved=a.moved, stages=stages), open(a.out, 'w'), indent=1)
    moved = sum(1 for s in stages if s.get('camera_moved')); nb = sum(len(s.get('boxes', [])) for s in stages)
    print('stages %d, camera moved %d, boxes %d -> %s' % (len(stages), moved, nb, a.out))


if __name__ == '__main__':
    main()
