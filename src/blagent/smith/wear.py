"""R7 wear on the walls (owner 26 Dec 2026, fault 7: "the grime and the damage on the left side wall and the right side
wall, both walls, are missing"). A side wall's recipe used to mix the wall's two median tones by a noise mask: both tones
are MEDIANS, so the stains, the peeled patches and the damp never entered the material and the wall rendered flat. The
share of wear is now READ OFF THE PHOTO ONCE PER BUILD and stored in report['wear'] (full_build), and the side walls'
recipe spends it (materials.wear) through per-object properties (props()). Pure numpy / cv2: no bpy here.

THE READING (read_wall) is taken off the same de-lighted pixels delight() takes the wall's colour from (albedo = 0.5 x
photo / clay render, linear):
  owned    the ID pass's pixels of the wall OUTSIDE every item's declared box dilated 6 px (R7 rule 1: a hanging
           cloth's print is never the wall's)
  median   the median linear albedo over the owned pixels, its luminance and its saturation (HSV)
  share    the share of owned pixels whose luminance is under WEAR_REL (0.75) x the median luminance: grime, stains,
           damp, the darker plaster where paint has come off
  low      the same share inside the lowest third of the wall (by height z on the wall's plane): damp and grime collect low
  run_v/h  the median connected component of the wear pixels, its extent along the columns (run_v) and along the rows
           (run_h), in metres on the wall's plane: a streak is long and narrow, a patch about as wide as tall
  dark     the median albedo of the wear pixels: what the grime and the damp look like
  pale     the median albedo of the pale anomalies (over PALE_REL = 2 x the median luminance: another material; the lit
           part of a wall is not one) and their size in metres: what shows where paint has flaked off a paint
THE BUDGET (budget) spends the share on three masks whose UNION covers the share of the wall:
  band     a solid damp band from the floor up to band_h = low x wall height / 3: as tall as the lowest third's wear is
           deep (no wear low, no band; all the wear low, one band)
  streaks  vertical cells as wide as run_h and as long as run_v over the whole wall; the streak share rises with the
           aspect run_v / run_h ((a - 1) / (a + 1)): equal runs mean flakes only, long narrow runs mean streaks
  flakes   cells of run_h (of the pale anomalies' size when the flakes show it) where no streak is; a flake shows
           `under` = pale when the wall's median colour is at least PAINT_SAT saturated (a paint: the plaster under it
           is paler), else dark (grey plaster under a whitewash, dirtier than the paint)
  the streak / flake union is (share - band) / (1 - band) of the wall, so that with the band under part of it the
  three together still cover exactly the share.
RENDER SIDE (wear_share, render_share): the same rules on a lit image (the render) over the wall's owned pixels.
Every constant below is a rule of the reading (a threshold) with its meaning stated; none is tuned to a render.
"""
import numpy as np

WEAR_REL = 0.75       # a wall-owned pixel is wear when its luminance is under this share of the wall's median luminance
PALE_REL = 2.0        # ... and a pale anomaly over this share: the lit part of a wall is not one
LOW_THIRD = 3.0       # 'the lowest third of the wall': z under the wall height / this
MIN_OWNED = 200       # fewer owned pixels than this: no reading (a sliver of wall says nothing)
MIN_ANOMALY = 0.01    # a tone needs at least this share of the owned pixels to be the wall's dark / pale colour
MIN_COMPONENT = 4     # px: a wear component smaller than this is grain, not wear
PAINT_SAT = 0.40      # a median colour at least this saturated (HSV) is a paint: its flakes show pale plaster
MIN_PATCH = 0.05      # m: a flake or a streak narrower or shorter than this is not one
RENDER_REL = 0.12     # render_share: a pixel differs from the wall's median colour by more than this (its norm)
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def load_step(path, w, h, step):
    """a photo-size image as linear RGB sampled on the ID pass's grid: the pixel at the centre of each step x step cell
    (what build.delight reads)"""
    from PIL import Image
    im = Image.open(path).convert('RGB').resize((w * step, h * step))
    return lin(np.asarray(im, np.float32) / 255.0)[step // 2::step, step // 2::step]


def albedo(photo, clay):
    """the de-lighted wall: 0.5 x photo / clay (build.delight's arithmetic)"""
    return np.clip(0.5 * photo / np.maximum(clay, 0.03), 0.01, 0.9)


def owned(grid, names, name, exclude=None):
    """the wall's own pixels on the ID pass's grid: labelled with it, and outside the item mask (R7 rule 1)"""
    sel = grid == names.index(name)
    return sel & ~exclude if exclude is not None else sel


def saturation(rgb):
    """HSV saturation of one linear colour"""
    rgb = np.asarray(rgb[:3], np.float64)
    return float(1.0 - rgb.min() / max(rgb.max(), 1e-6))


def _runs(mask, m_px):
    """the median connected component (4-connectivity, area >= MIN_COMPONENT) of a boolean mask, in metres on the
    wall's plane: its extent along the rows (run_h: each row's pixels summed in metres) and along the columns (run_v),
    every component weighted by its pixels -> (run_v, run_h), or (None, None) when there is no component"""
    import cv2
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=4)
    keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= MIN_COMPONENT]
    if not keep:
        return None, None
    hv, wh, wt = [], [], []
    for i in keep:
        comp = lab == i
        m = np.where(comp, m_px, 0.0)
        rows, cols = m.sum(1), m.sum(0)                 # metres along each row / column that has the component
        hv.append(float(np.median(cols[comp.any(0)]))); wh.append(float(np.median(rows[comp.any(1)])))
        wt.append(int(comp.sum()))
    med = lambda vals: float(np.median(np.repeat(vals, wt)))
    return med(hv), med(wh)


def read_wall(alb, sel, cam, plane, top, base=None):
    """the wear reading of one wall: alb the de-lighted photo (h, w, 3 linear) at the ID pass's grid, sel its owned
    pixels, plane ('x', x) or ('y', y) the wall's inner face, top the wall height (m); `base` (the wall's colour as
    delight reads it) is kept for the record. None when the wall shows fewer than MIN_OWNED pixels."""
    n = int(sel.sum())
    if n < MIN_OWNED:
        return None
    v = np.arange(alb.shape[0], dtype=np.float64)[:, None] + 0.5
    u = np.arange(alb.shape[1], dtype=np.float64)[None, :] + 0.5
    with np.errstate(divide='ignore', invalid='ignore'):
        d = plane[1] * cam.f / (u - cam.vx) if plane[0] == 'x' else np.full(u.shape, float(plane[1]))
        d = np.where(d > 0, d, np.nan)               # a column on the far side of the vanishing point never meets the plane
        z = cam.z - (v - cam.vy) * d / cam.f
        m_px = d / cam.f
    lum = alb @ LUM
    med_col = np.median(alb[sel], 0)
    med = float(np.median(lum[sel]))
    wear = sel & (lum < WEAR_REL * med)
    low = sel & (z < top / LOW_THIRD)
    pale = sel & (lum > PALE_REL * med)
    r = dict(n=n, median=[round(float(c), 4) for c in med_col], median_lum=round(med, 4),
             median_sat=round(saturation(med_col), 4),
             share=round(float(wear.sum()) / n, 4),
             low=round(float(wear[low].sum()) / int(low.sum()), 4) if int(low.sum()) >= MIN_OWNED else None,
             low_n=int(low.sum()), low_third_m=round(top / LOW_THIRD, 3))
    if int(wear.sum()) >= MIN_OWNED:
        r['dark'] = [round(float(c), 4) for c in np.median(alb[wear], 0)]
        rv, rh = _runs(wear, m_px)
        r.update(run_v=None if rv is None else round(rv, 3), run_h=None if rh is None else round(rh, 3))
    if int(pale.sum()) >= max(MIN_OWNED, MIN_ANOMALY * n):
        r['pale'] = [round(float(c), 4) for c in np.median(alb[pale], 0)]
        r['pale_share'] = round(float(pale.sum()) / n, 4)
        ps_v, ps_h = _runs(pale, m_px)
        r['pale_size'] = None if ps_v is None else round(max(ps_v, ps_h), 3)
    if base is not None:
        r['base'] = [[round(float(c), 4) for c in base[0][:3]], [round(float(c), 4) for c in base[-1][:3]]]
    return r


def budget(r, height):
    """how the recipe spends a reading on one wall `height` metres tall -> the mask shares (of the wall's area), the
    band's height, the cells' sizes in metres and the two colours shown; all zero when the wall has no wear"""
    z = dict(share=0.0, low=0.0, band=0.0, streak=0.0, patch=0.0, band_h=0.0, width=MIN_PATCH, length=MIN_PATCH,
             size=MIN_PATCH, dark=None, under=None)
    if not r or not r.get('share'):
        return z
    W = float(r['share'])
    L = min(float(r['low']) if r.get('low') is not None else W, 3.0 * W)   # the lowest third's share (never over 3 W)
    band = L / LOW_THIRD                                 # a solid band as tall as the low third's wear is deep: L x H / 3
    u = (W - band) / (1.0 - band) if band < 1.0 else 0.0   # the streak / flake union over the whole wall (the band may
    rv, rh = r.get('run_v') or MIN_PATCH, max(r.get('run_h') or MIN_PATCH, MIN_PATCH)   # lie under a streak: the union
    a = rv / rh                                          # still covers exactly W)
    s = min(max((a - 1.0) / (a + 1.0), 0.0), 1.0)        # the streaks' part of u: equal runs -> flakes only
    streak = s * u
    patch = (1.0 - s) * u / (1.0 - streak) if streak < 1.0 else 0.0   # flakes only where no streak is
    dark = r.get('dark') or r['median']
    paint = (r.get('median_sat') or 0.0) >= PAINT_SAT and r.get('pale') is not None   # a paint: pale plaster under
    under = r['pale'] if paint else dark
    size = max(rh, r.get('pale_size') or 0.0) if paint else max(rv, rh)
    return dict(share=round(W, 4), low=round(L, 4), band=round(band, 4), streak=round(streak, 4), patch=round(patch, 4),
                band_h=round(band * height, 4), width=round(min(rh, rv), 4), length=round(max(rv, rh), 4),
                size=round(max(size, MIN_PATCH), 4), dark=[round(c, 4) for c in dark],
                under=[round(c, 4) for c in under])


PROPS = ('sx_wear', 'sx_wear_low', 'sx_wear_band', 'sx_wear_streak', 'sx_wear_patch', 'sx_wear_band_h', 'sx_wear_w',
         'sx_wear_len', 'sx_wear_size', 'sx_wear_dark', 'sx_wear_under')


def props(b):
    """the budget as the object properties the wall recipe reads (ShaderNodeAttribute, type OBJECT); a budget of zeros
    gives None: the object carries nothing and the recipe is the plain one"""
    if not b or not b['share']:
        return None
    return {'sx_wear': b['share'], 'sx_wear_low': b['low'], 'sx_wear_band': b['band'], 'sx_wear_streak': b['streak'],
            'sx_wear_patch': b['patch'], 'sx_wear_band_h': b['band_h'], 'sx_wear_w': b['width'],
            'sx_wear_len': b['length'], 'sx_wear_size': b['size'], 'sx_wear_dark': b['dark'],
            'sx_wear_under': b['under']}


def wear_share(img, sel, linear=True):
    """the same rule on a lit image (a render): the share of the wall's owned pixels under WEAR_REL x their median
    luminance; None under MIN_OWNED pixels"""
    if int(sel.sum()) < MIN_OWNED:
        return None
    a = lin(img) if linear else img
    lum = (a[sel] @ LUM)
    return round(float((lum < WEAR_REL * np.median(lum)).mean()), 4)


def render_share(img, sel):
    """the share of the wall's owned pixels whose colour differs from the wall's median colour by more than RENDER_REL
    of the median's norm"""
    if int(sel.sum()) < MIN_OWNED:
        return None
    px = img[sel]
    med = np.median(px, 0)
    dev = np.linalg.norm(px - med, axis=1) / max(float(np.linalg.norm(med)), 1e-6)
    return round(float((dev > RENDER_REL).mean()), 4)
