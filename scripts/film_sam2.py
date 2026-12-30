"""SAM2 masks for one reference frame of the film blockout.
Reads the prompt table out/film/masks/<KF>_prompt.json:
  {"classes": {"water": [[x,y,1], [x,y,0], ...], "sky": [...]}}   (label 1 = inside, 0 = negative point)
Writes:
  out/film/masks/<KF>_masks.json  (per class: area, bbox, centroid, top/bottom profile per column, score)
  out/film/masks/<KF>_masks.png   (frame with coloured mask outlines + class names)
Run with the sam2 venv:  ~/Documents/code/sketch-assets/.venv/bin/python scripts/film_sam2.py KF-07 [--device cpu]
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
IMGDIR = '/home/riju279/.hermes/cache/scratch/concept/img'
CKPT = '/home/riju279/Documents/code/sketch-assets/ckpt/sam2.1_hiera_small.pt'
CFG = 'configs/sam2.1/sam2.1_hiera_s.yaml'
OUT = os.path.join(ROOT, 'out', 'film', 'masks')
FRAME = {'KF-01': 'r-000', 'KF-02': 'r-004', 'KF-03': 'r-005', 'KF-04': 'r-006', 'KF-05': 'r-001', 'KF-06': 'r-007', 'KF-07': 'r-008',
         'KF-08': 'r-011', 'KF-09': 'r-012', 'KF-10': 'r-013', 'KF-11': 'r-014', 'KF-12': 'r-015', 'KF-13': 'r-016', 'KF-14': 'r-017',
         'KF-15': 'r-018', 'KF-16': 'r-019', 'KF-17': 'r-020', 'KF-18': 'r-021', 'KF-19': 'r-022', 'KF-20': 'r-002', 'KF-21': 'r-024',
         'KF-22': 'r-025', 'KF-23': 'r-026', 'KF-24': 'r-027', 'KF-25': 'r-003', 'KF-26': 'r-029', 'KF-27': 'r-030', 'KF-28': 'r-031',
         'KF-29': 'r-032', 'KF-30': 'r-033', 'KF-31': 'r-034', 'KF-32': 'r-035', 'KF-33': 'r-036', 'KF-34': 'r-037'}

def descriptors(mask):
    H, W = mask.shape
    ys, xs = np.nonzero(mask)
    if len(xs) == 0: return None
    top = [int(ys[xs == x].min()) if (xs == x).any() else None for x in range(W)]
    bot = [int(ys[xs == x].max()) if (xs == x).any() else None for x in range(W)]
    return {'area_px': int(mask.sum()), 'area_frac': float(mask.sum()) / (H * W),
            'bbox': [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            'centroid': [float(xs.mean()), float(ys.mean())], 'row_top': int(ys.min()), 'row_bottom': int(ys.max()),
            'col_min': int(xs.min()), 'col_max': int(xs.max()), 'top_profile': top, 'bottom_profile': bot}

def main():
    kf = sys.argv[1]
    dev = 'cuda' if ('--device' in sys.argv and sys.argv[sys.argv.index('--device') + 1] == 'cuda') else 'cpu'
    os.makedirs(OUT, exist_ok=True)
    prompt = json.load(open(os.path.join(OUT, kf + '_prompt.json')))
    frame = FRAME[kf]
    img = np.array(Image.open(os.path.join(IMGDIR, frame + '.png')).convert('RGB'))
    H, W = img.shape[:2]
    import torch
    from sam2.build_sam import build_sam2
    from sam2.sam2_image_predictor import SAM2ImagePredictor
    model = build_sam2(CFG, CKPT, device=dev)
    pred = SAM2ImagePredictor(model)
    pred.set_image(img)
    out = {'kf': kf, 'frame': frame, 'image_size': [W, H], 'classes': {}}
    overlay = Image.fromarray(img.copy()); dr = ImageDraw.Draw(overlay)
    colours = [(255, 60, 60), (60, 255, 60), (60, 120, 255), (255, 255, 60), (255, 60, 255), (60, 255, 255), (255, 140, 40), (160, 90, 255)]
    for i, (cls, pts) in enumerate(prompt['classes'].items()):
        arr = np.array(pts, dtype=np.float32)
        coords = arr[:, :2]; labels = arr[:, 2].astype(np.int32)
        with torch.no_grad():
            masks, scores, _ = pred.predict(point_coords=coords, point_labels=labels, multimask_output=False)
        m = (masks[0] > 0) if masks.ndim == 3 else (masks > 0)
        d = descriptors(m)
        if d is None:
            out['classes'][cls] = {'score': float(scores[0]), 'empty': True}; continue
        d['score'] = float(scores[0]); d['prompt'] = pts
        out['classes'][cls] = d
        col = colours[i % len(colours)]
        edge = m ^ np.roll(m, 1, axis=0) | m ^ np.roll(m, 1, axis=1)
        ey, ex = np.nonzero(edge)
        for y, x in zip(ey[::3], ex[::3]):
            overlay.putpixel((int(x), int(y)), col)
        dr.rectangle(d['bbox'], outline=col)
        dr.text((d['bbox'][0] + 3, d['bbox'][1] + 3), cls, fill=col)
    json.dump(out, open(os.path.join(OUT, kf + '_masks.json'), 'w'))
    overlay.save(os.path.join(OUT, kf + '_masks.png'))
    print('SAM2', kf, 'classes', {c: (v.get('area_frac'), v.get('score')) for c, v in out['classes'].items()})

if __name__ == '__main__':
    main()
