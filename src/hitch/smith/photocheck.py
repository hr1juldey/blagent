"""R3: the photo check for declared boxes, the outside reference the critic lacked (its IoU compared the build
with the model's own pointing). snap() moves each side of a box onto the photo's own edges: the mean Sobel
magnitude along the side plus the Lab colour difference across it (BAND px bands on each side), every STEP px
within +-search, and a move is kept only when the side's score improves by 15 percent or more. R3b: the snap is a
CHECK for untrusted boxes only; build.critic applies it to the IoU of an item with conf below build.SNAP_UNTRUSTED_CONF
when no side hit the search rail and the score clears build.SNAP_MIN_SCORE, and keeps the record on every item.
Numbers only."""
import numpy as np
import cv2
from PIL import Image

ACCEPT = 1.15          # a side moves only when its best position scores ACCEPT x its current score
BAND = 3               # px: the colour difference is read between bands of this width on each side of a side
STEP = 2               # candidate positions every 2 px
REF_W = 675            # the photo's width: search = 14 is 14 px THERE and scales with the image's width
SIDES = ((0, True), (1, True), (2, False), (3, False))   # left, top: the object's band lies towards +index
OPPOSITE = (2, 3, 0, 1)                                          # left <-> right, top <-> bottom


def search_px(w, search=14):
    """the search radius for an image `w` px wide: max(8, round(14 * w / 675))"""
    return max(8, round(search * w / REF_W))


def _sobel(gray):
    """3x3 Sobel magnitude normalised so a unit step reads 1.0 (compare.edges' scale)"""
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    return np.hypot(gx, gy) / 4.0


def _score(edge, lab, p, lo, hi, inside_after):
    """one side read as column `p` over rows lo..hi of (edge, lab): mean Sobel magnitude along it plus the mean
    Lab delta between BAND px bands on each side of it, the object's band towards +index when inside_after"""
    a = lab[lo:hi + 1, p:p + BAND] if inside_after else lab[lo:hi + 1, p - BAND + 1:p + 1]
    b = lab[lo:hi + 1, p - BAND:p] if inside_after else lab[lo:hi + 1, p + 1:p + 1 + BAND]
    delta = np.linalg.norm(a.mean(1) - b.mean(1), axis=1).mean()
    return float(edge[lo:hi + 1, p].mean()) + float(delta)


def snap(photo_path, box_px, search=14):
    """dict(new_box, score, delta, rail, search), the full record of one snap. box_px = [left, top, right, bottom]
    in photo pixels; each side moves within +-search px (every STEP px) to the position with the best edge
    support plus colour difference, kept only when the score improves by 15 percent or more (a side already on an
    edge stays; one at the photo's border is not scored and stays; none moves past the opposite side). search is
    the radius at the 675 px photo and scales with the image's width (search_px). delta = new_box - box_px as
    [dx_left, dy_top, dx_right, dy_bottom]; rail is True when a side landed at the search limit (the largest
    multiple of STEP within +-search): its edge, if any, lies beyond the search, a hit rather than a correction.
    score is the mean side score of the box returned (edge support + Lab delta, 0..2 or so)."""
    img = np.asarray(Image.open(photo_path).convert('RGB'))
    h, w = img.shape[:2]
    r = search_px(w, search)
    orig = [int(round(float(x))) for x in box_px]
    l, t, rr, b = orig
    if rr < l or b < t or rr < 0 or b < 0 or l >= w or t >= h:
        return dict(new_box=list(orig), score=0.0, delta=[0, 0, 0, 0], rail=False, search=r)
    l, t, rr, b = max(l, 0), max(t, 0), min(rr, w - 1), min(b, h - 1)
    m = r + BAND + 2                                   # crop margin: the farthest band plus Sobel's pixel
    x0, y0 = max(0, l - m), max(0, t - m)
    crop = img[y0:min(h, b + m + 1), x0:min(w, rr + m + 1)]
    edge = _sobel(cv2.cvtColor(crop.astype(np.float32) / 255.0, cv2.COLOR_RGB2GRAY))
    lab = cv2.cvtColor(crop, cv2.COLOR_RGB2LAB).astype(np.float32) / 255.0
    box = [l - x0, t - y0, rr - x0, b - y0]            # crop coordinates
    edgeT, labT = edge.T, lab.transpose(1, 0, 2)      # a horizontal side is read as a column of these
    scores = []
    for side, inside_after in SIDES:
        E, Lb = (edge, lab) if side in (0, 2) else (edgeT, labT)
        p = box[side]
        lo, hi = (box[1], box[3]) if side in (0, 2) else (box[0], box[2])
        if not BAND <= p <= E.shape[1] - 1 - BAND:      # a side at the photo's border cannot be scored: it stays
            scores.append(0.0)
            continue
        s0 = _score(E, Lb, p, lo, hi, inside_after)
        best_p, best_s = p, s0
        opp, sign = box[OPPOSITE[side]], 1 if inside_after else -1
        for d in range(STEP, r + 1, STEP):
            for q in (p - d, p + d):
                if BAND <= q <= E.shape[1] - 1 - BAND and (q - opp) * sign < 0:   # never past the opposite side
                    s = _score(E, Lb, q, lo, hi, inside_after)
                    if s > best_s:
                        best_p, best_s = q, s
        if best_p != p and best_s >= ACCEPT * s0:      # a tie keeps the side where it is
            box[side] = best_p
            scores.append(best_s)
        else:
            scores.append(s0)
    new = [box[0] + x0, box[1] + y0, box[2] + x0, box[3] + y0]
    delta = [n - o for n, o in zip(new, orig)]
    reach = r - r % STEP                              # the farthest a side can move: the search limit
    return dict(new_box=new, score=float(np.mean(scores)), delta=delta,
                rail=any(abs(d) >= reach for d in delta), search=r)


def snap_box(photo_path, box_px, search=14):
    """(new_box, score): the plan's R3 signature, snap() without its record"""
    d = snap(photo_path, box_px, search)
    return d['new_box'], d['score']
