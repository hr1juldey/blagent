"""Mirage as the segmenter of the observation step (the owner's word, 2 Jan 2027: the solution already sits in the
computer). Cactus Mirage (51M parameters, 22 MB, CPU, about 0.8 s a frame warm) names objects, boxes and masks per
frame with names from its own language model: no text prompts, no GPU, no 4 GB blocks. This module has the signature
of osa.segment.sam3 so it drops in at the same seam (pipeline.sam3_under_keeper wraps it; the keeper's lease is a
CPU one), writes OSA's instances.json and masks/ through osa.segment.write, and maps every object to the vocabulary
prompt whose text it matches by name (an object nobody named becomes its own prompt with family 'object').
Mirage has no tracking across frames; OSA's association links instances into 3D from per-frame masks and COLMAP
points, so none is needed. Measured on the church's first frame: 10 objects in 0.85 s (chandelier, six arched
windows, statue, two wooden benches), masks as COCO-style run lengths.
"""
import json
import re
from pathlib import Path
import numpy as np


def rle_decode(mask: dict, order: str = 'col') -> np.ndarray:
    """Mirage's bitmap mask: {'size': [h, w], 'counts': [run lengths of 0s, 1s, 0s, ...]}. COCO order is column-major."""
    h, w = mask['size']
    flat = np.zeros(h * w, np.uint8)
    pos, val = 0, 0
    for run in mask['counts']:
        if val:
            flat[pos:pos + run] = 1
        pos += run
        val ^= 1
    return flat.reshape((w, h)).T if order == 'col' else flat.reshape((h, w))


def _bbox_of(m: np.ndarray):
    ys, xs = np.nonzero(m)
    if not len(ys):
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]


def mask_order(mask: dict, bbox1000, size) -> str:
    """The run-length order that puts the ones where the reported box is (checked once per frame)."""
    h, w = size
    x0, y0, x1, y1 = [int(v * (w if i % 2 == 0 else h) / 1000) for i, v in enumerate(bbox1000)]
    best = None
    for order in ('col', 'row'):
        b = _bbox_of(rle_decode(mask, order))
        if b is None:
            continue
        ox = max(0, min(b[2], x1) - max(b[0], x0)) * max(0, min(b[3], y1) - max(b[1], y0))
        area = max(1, (b[2] - b[0]) * (b[3] - b[1]))
        score = ox / area
        if best is None or score > best[0]:
            best = (score, order)
    return best[1] if best else 'col'


def _norm(s: str):
    return set(re.findall(r'[a-z]+', (s or '').lower())) - {'a', 'an', 'the', 'of', 'with', 'and'}


def match_prompt(name: str, prompts) -> int:
    """The vocabulary prompt whose words cover the object's name best; -1 when none shares a word."""
    words = _norm(name)
    best, bi = 0, -1
    for i, p in enumerate(prompts):
        pw = _norm(p.get('text', '') if isinstance(p, dict) else str(p))
        s = len(words & pw)
        if s > best or (s == best and s and words <= pw):
            best, bi = s, i
    return bi


def mirage_segment(root, cams, prompts, min_share=0.0003, conf=0.3, max_objects=40, vision=None):
    """osa.segment.sam3's contract: write(root, prompts, tracks) with tracks[(prompt index, object id)][frame] = mask."""
    import cv2, sys
    sys.path.insert(0, '/home/riju279/Documents/code/OpenSceneAnything')   # osa.segment.write (Apache-2.0): OSA's own file format
    import osa.segment as seg
    root = Path(root)
    if vision is None:
        try:
            import cactus
        except ImportError:                                  # OSA's venv has no cactus: the step runs in Hitch's venv
            import subprocess, sys
            out = root / 'mirage_readings.json'
            if out.exists():
                out.unlink()
            subprocess.run(['uv', 'run', '--project', '/home/riju279/Documents/code/blagent', 'python', '-m',
                            'hitch.smith.segment_mirage', str(root)], check=True, cwd=str(root),
                           env={'PATH': '/home/riju279/.local/bin:/usr/local/bin:/usr/bin:/bin', 'HOME': str(Path.home())})
            return json.loads(out.read_text())
        vision = cactus.Mirage()
    names = [v['name'] for v in cams['views']]
    area = None
    tracks, order, extra = {}, None, []
    for name in names:
        img = cv2.imread(str(root / 'frames' / name))
        h, w = img.shape[:2]
        area = h * w
        r = vision.describe(str(root / 'frames' / name), sections=['objects'], fields=['bbox', 'score', 'mask'],
                            mask_format='bitmap', conf=conf, max_objects=max_objects)
        objs = r['objects'] if isinstance(r, dict) else r
        seen = {}
        for o in objs:
            m = o.get('mask')
            if not m or (o.get('score', 1) < conf):
                continue
            if order is None:
                order = mask_order(m, o['bbox'], (h, w))
            mask = rle_decode(m, order).astype(bool)
            if mask.sum() < min_share * area:
                continue
            pi = match_prompt(o.get('name', ''), prompts)
            if pi < 0:
                prompts = list(prompts) + [{'text': o['name'], 'family': 'object', 'part_of': 'scene', 'moving': False}]
                extra.append(o['name'])
                pi = len(prompts) - 1
            oid = seen.get((pi, o['name']), len(seen))
            seen[(pi, o['name'])] = oid
            tracks.setdefault((prompts[pi]["text"], oid), {})[name] = mask
    seg.write(root, prompts, tracks)
    return {'frames': len(names), 'instances': len(tracks), 'order': order, 'unprompted': extra,
            'prompts': len(prompts)}


if __name__ == '__main__':
    import sys, time
    root = Path(sys.argv[1])
    cams = json.loads((root / 'cameras.json').read_text())
    from hitch.smith.probe import vocabulary
    t0 = time.time()
    r = mirage_segment(root, cams, vocabulary(root))
    r['seconds'] = round(time.time() - t0, 1)
    (root / 'mirage_readings.json').write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))
