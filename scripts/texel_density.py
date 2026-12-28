"""Texel density of the reference (28 Dec 2026): what resolution the reference video actually carries at the house and
the landscape, and what texel density our materials must hold to match the same camera solve.

The camera k_1380 (cameras.json) sits at (0, 0, 5.33) with f = 748.7 px over the 1920x1080 frame (gridcam.py's
convention). A surface at depth Z is seen at 1000 * Z / f millimetres per pixel: that is the reference's ground sample
distance there; the texel density a material needs to look sharp at 1:1 is the reciprocal (pixels per metre), times 2
for a Nyquist-safe draw. Deeper (the far terrain) the pixels cover more ground: the landscape needs an LOD of densities.
"""
import json
import sys
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
from blagent.smith.gridcam import GridCam                                   # noqa: E402

FRAME = (1920, 1080)


def main():
    c = json.load(open(ROOT / 'out' / 'room' / 'cameras.json'))['k_1380']
    cam = GridCam(c['f'], c['pp'], c['axes'], c['height'])
    fwd = cam.R[:, 2]
    parts = json.load(open(ROOT / 'out' / 'room' / 'model_parts.json'))['parts']
    rows = []
    for p in parts:
        at = p.get('at'); pr = p.get('params') or {}
        if not at:
            continue
        P = np.array(at, float)
        q = cam.R.T @ (P - cam.C)
        z = q[2]
        if z <= 0.1:
            continue
        mmpx = 1000.0 * z / cam.f
        px = cam.project(P)
        rows.append(dict(id=p['id'], asset=p.get('asset'), z=round(float(z), 2), mm_per_px=round(mmpx, 1), px_per_m=round(1000.0 / mmpx, 1),
                         px=[round(float(v), 1) for v in px], in_frame=bool(0 <= px[0] < FRAME[0] and 0 <= px[1] < FRAME[1])))
    rows.sort(key=lambda r: r['z'])
    by = {}
    for r in rows:
        k = r['id'].split('_')[0]
        by.setdefault(k, r)
    # the landscape: the terrain (x -25..60, y -20..55 in the room) at the distances the frame sees
    terr = [dict(range_m=round(d, 0), mm_per_px=round(1000.0 * d / cam.f, 1), texels_per_m_2x=round(2000.0 / (1000.0 * d / cam.f), 1)) for d in (8, 12, 20, 40, 80, 160, 320)]
    out = dict(frame=FRAME, f=round(cam.f, 1), camera=[0, 0, round(cam.height, 2)],
               formula='mm_per_px = 1000 * depth / f; texels per metre (1:1) = 1000 / mm_per_px; x2 for Nyquist-safe',
               parts=sorted(rows, key=lambda r: r['z']), landscape=terr,
               crops=dict(beam=dict(grid_pitch_px=150, mm_per_crop_px_assumed_13_8=13.8, corr_px=[4.3, 19.1], corr_mm=[59, 263]),
                          wall=dict(grid_pitch_px=125, mm_per_crop_px_assumed_16_6=16.6, corr_px=[2.3, 2.2], corr_mm=[38, 37])))
    (ROOT / 'out' / 'room' / 'lab' / 'texel_density.json').write_text(json.dumps(out, indent=1))
    print('nearest parts (ref k_1380, 1920x1080):')
    for r in rows[:14]:
        print(' %-22s z %5.1f m  %5.1f mm/px  %5.1f px/m  %s  px %s' % (r['id'], r['z'], r['mm_per_px'], r['px_per_m'], 'IN ' if r['in_frame'] else 'out', r['px']))
    print('by family (nearest):')
    for k, r in sorted(by.items(), key=lambda kv: kv[1]['z']):
        print(' %-10s z %5.1f  %5.1f mm/px  %5.1f px/m' % (k, r['z'], r['mm_per_px'], r['px_per_m']))
    print('landscape by distance:')
    for t in terr:
        print(' %4d m  %6.1f mm/px  needs %5.1f texels/m at 2x' % (t['range_m'], t['mm_per_px'], t['texels_per_m_2x']))


if __name__ == '__main__':
    main()
