"""Compare a render with the reference photo: numbers only, no model. Ported from v0.4's core/image_validation.py
(compare_render_to_reference: edge F1 with a pixel tolerance, luminance SSIM, per channel histogram residual); nothing
of theirs ran, so the three metrics are redone here on numpy / cv2 (the synthetic case is tested first). Pixel colour
differences include illumination, camera, tone mapping and post effects: they are NOT an albedo error (de-lighting is).
"""
import numpy as np
import cv2
from PIL import Image

EDGE_THRESHOLD = 0.18       # Sobel magnitude (a 0..1 step reads 1.0) above which a pixel is an edge


def load(path, size=None, mode='RGB'):
    """an image as float32 in 0..1, in `mode` ('L' luminance or 'RGB'), resized to `size` (w, h) when it differs"""
    im = Image.open(path).convert(mode)
    if size and im.size != size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def edges(gray, thresh=EDGE_THRESHOLD):
    """3x3 Sobel magnitude normalised so a unit step reads 1.0, thresholded: a boolean edge mask"""
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    return np.hypot(gx, gy) / 4.0 >= thresh


def edge_f1(ref, cand, thresh=EDGE_THRESHOLD, tolerance_px=2):
    """F1 of two edge masks where an edge counts as matched within +-tolerance_px of the other image's edges
    (each mask dilated by a square of that radius, v0.4's MaxFilter): precision over the candidate's edges,
    recall over the reference's. 1.0 when neither has an edge, 0.0 when only one has."""
    a, b = edges(ref, thresh), edges(cand, thresh)
    if not a.any() and not b.any():
        return 1.0
    if not a.any() or not b.any():
        return 0.0
    k = np.ones((2 * tolerance_px + 1, 2 * tolerance_px + 1), np.uint8)
    a_d = cv2.dilate(a.astype(np.uint8), k) > 0
    b_d = cv2.dilate(b.astype(np.uint8), k) > 0
    precision = float((b & a_d).sum() / b.sum())
    recall = float((a & b_d).sum() / a.sum())
    return 2 * precision * recall / max(1e-9, precision + recall)


def luminance_ssim(ref, ren, c1=0.01 ** 2, c2=0.03 ** 2):
    """whole-image luminance SSIM (v0.4's form: one window over the picture, so mostly its mean and contrast):
    (2 mu_x mu_y + c1)(2 cov + c2) / ((mu_x² + mu_y² + c1)(var_x + var_y + c2))"""
    x, y = ref.ravel(), ren.ravel()
    mx, my = float(x.mean()), float(y.mean())
    cov = float(((x - mx) * (y - my)).mean())
    return ((2 * mx * my + c1) * (2 * cov + c2)) / ((mx * mx + my * my + c1) * (float(x.var()) + float(y.var()) + c2))


def luminance_ssim_local(ref, ren, win=7):
    """mean SSIM over all 7x7 uniform windows (skimage's default shape): the structural term, sensitive to where
    edges and texture sit. Computed with box filters; the windows that fall off the image are left out."""
    n = win * win
    box = lambda a: cv2.boxFilter(a, cv2.CV_32F, (win, win), normalize=False, borderType=cv2.BORDER_CONSTANT)
    mx, my = box(ref) / n, box(ren) / n                                   # window means
    vx = box(ref * ref) / n - mx * mx
    vy = box(ren * ren) / n - my * my
    cov = box(ref * ren) / n - mx * my
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    s = ((2 * mx * my + c1) * (2 * cov + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
    m = win // 2
    return float(s[m:-m, m:-m].mean())


def histogram_residual(ref_rgb, ren_rgb, bins=32):
    """per channel: the total variation distance between the two 32-bin histograms over 0..1 (0 = same distribution,
    1 = disjoint); a coarse colour check that claims nothing about albedo"""
    out = []
    for ch in range(3):
        h1, _ = np.histogram(ref_rgb[..., ch], bins=bins, range=(0.0, 1.0))
        h2, _ = np.histogram(ren_rgb[..., ch], bins=bins, range=(0.0, 1.0))
        h1 = h1 / max(1, int(h1.sum()))
        h2 = h2 / max(1, int(h2.sum()))
        out.append(float(np.abs(h1 - h2).sum() / 2))
    return out


def compare_image(reference_path, render_path, out_path, tolerance_px=2, thresh=EDGE_THRESHOLD):
    """the compare image, for the eye: photo | render | edges, the render read at the photo's size. White = an edge
    both images have within +-tolerance_px, red = the photo's alone, cyan = the render's alone. Returns out_path."""
    ref = load(reference_path, mode='L')
    size = (int(ref.shape[1]), int(ref.shape[0]))
    ren = load(render_path, size, 'L')
    a, b = edges(ref, thresh), edges(ren, thresh)
    k = np.ones((2 * tolerance_px + 1, 2 * tolerance_px + 1), np.uint8)
    a_d, b_d = cv2.dilate(a.astype(np.uint8), k) > 0, cv2.dilate(b.astype(np.uint8), k) > 0
    ov = np.zeros(a.shape + (3,), np.uint8)
    ov[a & b_d] = (255, 255, 255)
    ov[a & ~b_d] = (255, 60, 60)
    ov[b & ~a_d] = (60, 220, 255)
    rgb = lambda x: np.repeat((x * 255).astype(np.uint8)[..., None], 3, -1)
    gap = np.full((a.shape[0], 6, 3), 255, np.uint8)
    Image.fromarray(np.concatenate([rgb(ref), gap, rgb(ren), gap, ov], axis=1)).save(out_path)
    return out_path


def compare_render_to_reference(reference_path, render_path, tolerance_px=2, thresh=EDGE_THRESHOLD):
    """the photo against a render made through the same camera: the render is read at the reference's size.
    edge_f1: edges of the render within +-tolerance_px of the photo's edges and vice versa (the number the loop raises);
    luminance_ssim / luminance_ssim_local: whole-image and windowed luminance SSIM in -1..1;
    mean_absolute_luminance_error: in 0..1; rgb_histogram_distance: per channel histogram residual in 0..1."""
    ref = load(reference_path, mode='L')
    size = (int(ref.shape[1]), int(ref.shape[0]))
    ren = load(render_path, size, 'L')
    ref_rgb, ren_rgb = load(reference_path, size), load(render_path, size)
    hist = histogram_residual(ref_rgb, ren_rgb)
    return dict(reference_dimensions_px=list(size),
                render_dimensions_px=[int(ren.shape[1]), int(ren.shape[0])],
                edge_f1=round(edge_f1(ref, ren, thresh, tolerance_px), 5),
                luminance_ssim=round(luminance_ssim(ref, ren), 5),
                luminance_ssim_local=round(luminance_ssim_local(ref, ren), 5),
                mean_absolute_luminance_error=round(float(np.abs(ref - ren).mean()), 5),
                rgb_histogram_distance=[round(v, 5) for v in hist],
                interpretation='Photo-vs-render metrics. Pixel colour differences include illumination, camera, tone '
                               'mapping and post effects; they are not direct albedo error.')
