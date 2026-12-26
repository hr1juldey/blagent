"""E3: compare_render_to_reference, ported from v0.4's core/image_validation.py (edge F1 with a pixel tolerance,
luminance SSIM, per channel histogram residual). A synthetic reference and its copy shifted by the tolerance keep
edge_f1 above 0.5 while a copy shifted far beyond it loses the edges; against the photo, the E2 render
out/smith/stairwell/render.png (when it exists) is measured and printed, and its edge_f1 is gated at REAL_GATE."""
from pathlib import Path
import cv2, numpy as np
from blagent.smith import compare

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
RENDER = Path(__file__).resolve().parents[2] / 'out/smith/stairwell/render.png'
REAL_GATE = 0.15


def test_shifted_copy_keeps_edges_and_the_photo_render_is_measured(tmp_path):
    ref = np.full((120, 160), 40, np.uint8)
    ref[30:80, 50:110] = 200                      # a block
    ref[10:20, 20:140] = 120                      # a bar
    ref[:, 150:] = 90                             # a band at the right edge
    a, b = str(tmp_path / 'ref.png'), str(tmp_path / 'cand.png')
    cv2.imwrite(a, ref)
    cv2.imwrite(b, np.roll(ref, 2, axis=1))       # the same picture 2 px to the right: within the tolerance
    r = compare.compare_render_to_reference(a, b, tolerance_px=2)
    print('synthetic, shifted 2 px:', {k: v for k, v in r.items() if k != 'interpretation'})
    assert r['edge_f1'] > 0.5, r
    assert 0.0 <= r['luminance_ssim'] <= 1.0 and 0.0 <= r['luminance_ssim_local'] <= 1.0, r
    assert len(r['rgb_histogram_distance']) == 3 and max(r['rgb_histogram_distance']) < 0.05, r   # a shift keeps the colours
    assert r['reference_dimensions_px'] == [160, 120] and r['render_dimensions_px'] == [160, 120]
    far = np.roll(np.roll(ref, 15, axis=1), 15, axis=0)         # beyond the tolerance: the vertical AND horizontal edges miss
    cv2.imwrite(b, far)
    r2 = compare.compare_render_to_reference(a, b, tolerance_px=2)
    print('synthetic, shifted 15 px:', {k: v for k, v in r2.items() if k != 'interpretation'})
    assert r2['edge_f1'] < 0.5 and r2['luminance_ssim'] < r['luminance_ssim'], r2
    if RENDER.exists():                                         # the real number: reported, gated only above REAL_GATE
        real = compare.compare_render_to_reference(PHOTO, str(RENDER))
        print('photo vs', RENDER.name, {k: v for k, v in real.items() if k != 'interpretation'})
        assert real['edge_f1'] > REAL_GATE, real
