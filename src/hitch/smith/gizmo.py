"""The navigation gizmo gives the view rotation (owner, 27 Dec 2026: read the viewport's own instrument).

Blender's navigation gizmo (the axis ball at the viewport's top right) is an orthographic drawing of the world axes
in the view: the filled red, green and blue dots are the +X, +Y and +Z axes seen from the camera, the dim disc
below the centre is -Z. With no roll (the orbit keeps Z up) the dots fix the yaw and the pitch outright:

    X dot = c + s ( cos psi, -sin th sin psi )      Y dot = c + s ( -sin psi, -sin th cos psi )
    Z dot = c + s ( 0, -cos th )  (above c, often over the header)   -Z disc = c + s (0, cos th)

Five unknowns (c, s, psi, th), six to eight observations: a Gauss-Newton fit from the dots' centroids, found by
colour in the gizmo's corner. Nothing here sees a line of the grid, which is what defeated the automatic camera
on the faint rendered-mode frames; the focal length is not the gizmo's to give (the viewport lens; 633 px on this
video's 1920 px frames, from the hero calibration).
"""
import numpy as np
from PIL import Image


def _blobs(mask, min_px=6):
    """Centroids of the 4-connected blobs of a boolean mask, largest first: [(n, (x, y))]."""
    h, w = mask.shape; seen = np.zeros_like(mask); out = []
    for r, c in zip(*np.nonzero(mask)):
        if seen[r, c]: continue
        stack = [(r, c)]; seen[r, c] = True; n = 0; sx = sy = 0
        while stack:
            rr, cc = stack.pop(); n += 1; sx += cc; sy += rr
            for a, b in ((rr - 1, cc), (rr + 1, cc), (rr, cc - 1), (rr, cc + 1)):
                if 0 <= a < h and 0 <= b < w and mask[a, b] and not seen[a, b]:
                    seen[a, b] = True; stack.append((a, b))
        if n >= min_px: out.append((n, (sx / n, sy / n)))
    return sorted(out, reverse=True)


def _model(p):
    cx, cy, s, ps, th = p
    X = (cx + s * np.cos(ps), cy - s * np.sin(th) * np.sin(ps))
    Y = (cx - s * np.sin(ps), cy - s * np.sin(th) * np.cos(ps))
    Z = (cx, cy - s * np.cos(th)); Zm = (cx, cy + s * np.cos(th))
    return np.array([X, Y, Z, Zm])


def locate(g):
    """The gizmo's box in a frame: the red and green dots within 60 px of each other in the top right (x past 45
    percent of the width, y within 45 percent of the height), with the box around them. Raises when no pair."""
    h, w = g.shape[:2]; x0 = int(0.45 * w); sub = g[:int(0.45 * h), x0:]; R, G, B = sub[..., 0], sub[..., 1], sub[..., 2]
    red = (R > 110) & (R - np.maximum(G, B) > 45); green = (G > 100) & (G - np.maximum(R, B) > 35)
    rb, gb = _blobs(red, min_px=5), _blobs(green, min_px=5)
    best = None
    for _, r in rb:
        for _, gr in gb:
            d = np.hypot(r[0] - gr[0], r[1] - gr[1])
            if 10 < d < 80 and (best is None or d < best[0]): best = (d, r, gr)   # the pair's separation scales with the frame
    if best is None: raise ValueError('no red and green dots 10 to 80 px apart in the top right: no gizmo')
    _, r, gr = best; cx = (r[0] + gr[0]) / 2 + x0; cy = (r[1] + gr[1]) / 2
    return (int(max(0, cx - 70)), int(max(0, cy - 70)), int(min(w, cx + 70)), int(min(h, cy + 70)))


def read(img, search=None, ox=0, oy=0):
    """dict(pitch_deg, yaw_deg, radius, dots, centre, level) from one frame; `search` is the gizmo's corner box in
    full-frame pixels (u0, v0, u1, v1). Closed form from the dots: the blue line's lowest point is the centre c; the
    radius and the yaw from the X and Y dots' columns (a = s cos psi, b = s sin psi, so s and psi exactly); the
    pitch from the -Z disc (c + s cos th below c) and the X, Y rows. Without the blue line, a level view (the X and Y
    dots on one row) is solved from the disc alone; anything else raises: never a guess."""
    g = np.asarray(Image.fromarray(np.asarray(img).astype(np.uint8)).convert('RGB') if not isinstance(img, Image.Image) else img.convert('RGB')).astype(int)
    if search is None:
        search = locate(g)                                       # the ball moves with the viewport's corner (layouts change)
    u0, v0, u1, v1 = search; sub = g[v0:v1, u0:u1]; R, G, B = sub[..., 0], sub[..., 1], sub[..., 2]
    red = (R > 110) & (R - np.maximum(G, B) > 45); green = (G > 100) & (G - np.maximum(R, B) > 35)
    blue = (B > 85) & (B - np.maximum(R, G) > 20)            # the -Z disc is dim (blue 128 against red 75 at 1080p)
    rb, gb, bb = _blobs(red), _blobs(green), _blobs(blue, min_px=6)
    if not rb or not gb or not bb:
        raise ValueError('the gizmo is not in the corner: dots red %d green %d blue %d' % (len(rb), len(gb), len(bb)))
    X = np.array(rb[0][1]); Y = np.array(gb[0][1]); row = (X[1] + Y[1]) / 2
    # the blue marks by shape: the -Z disc is compact (at least 5 px both ways); the line from the centre up to +Z is
    # at least 2.5 times taller than wide. Blobs with their boxes, from the blue mask.
    h, w = blue.shape; seen = np.zeros_like(blue); blobs = []
    gx0, gx1 = int(min(X[0], Y[0]) - 8), int(max(X[0], Y[0]) + 9); gy0, gy1 = int(row - 60), int(row + 60)   # the gizmo's own box
    for r0, c0 in zip(*np.nonzero(blue)):
        if not (gx0 <= c0 < gx1 and max(0, gy0) <= r0 < gy1): continue             # header icons are blue too
        if seen[r0, c0]: continue
        stack = [(r0, c0)]; seen[r0, c0] = True; px = []
        while stack:
            r, c_ = stack.pop(); px.append((r, c_))
            for a_, b_ in ((r - 1, c_), (r + 1, c_), (r, c_ - 1), (r, c_ + 1)):
                if 0 <= a_ < h and 0 <= b_ < w and blue[a_, b_] and not seen[a_, b_]:
                    seen[a_, b_] = True; stack.append((a_, b_))
        px = np.array(px); blobs.append(dict(n=len(px), x0=px[:, 1].min(), x1=px[:, 1].max(), y0=px[:, 0].min(), y1=px[:, 0].max(), px=px))
    discs = [b for b in blobs if b['px'][:, 0].mean() > row + 3 and b['x1'] - b['x0'] >= 3]    # below the dots' row: -Z
    lines = [b for b in blobs if b['px'][:, 0].mean() < row - 2 and b['y1'] - b['y0'] >= 6]   # above it: the +Z stub
    if not discs:
        raise ValueError('the gizmo has no -Z disc below the dots: blue blobs %d' % len(blobs))
    d = max(discs, key=lambda b: b['n']); Zm = np.array([float(d['px'][:, 1].mean()), float(d['px'][:, 0].mean())])
    c = np.array([float(Zm[0]), float(row)])                                                # the disc lies on the gizmo's axis: its column is
    if abs(X[1] - Y[1]) > 2.5 and lines:                                                   # the centre's; a level view's row is the dots' row
        L = max(lines, key=lambda b: b['n']); c = np.array([float(Zm[0]), float(L['y1'])])  # not level: the stub's foot
        if not (row - 60 <= c[1] < row - 2):                      # pitched down, the dots lie BELOW the centre: the foot
            raise ValueError('the view is tilted and the stub does not fix the centre: pitch unknown (never a guess)')   # must be above them
    if c[1] < Zm[1] - 4:
        s_disc = float(Zm[1] - c[1])
    else:
        s_disc = None
    a, b = float(X[0] - c[0]), float(c[0] - Y[0])           # signed: the X dot may sit left of the centre (the view
    if abs(a) < 4 or abs(b) < 4: raise ValueError('the X and Y dots are not on both sides of the centre: not a gizmo')   # toward -X -Y)
    s = float(np.hypot(a, b)); ps = float(np.arctan2(b, a))
    if abs(X[1] - Y[1]) <= 2.5:
        th = 0.0                                                                  # the dots on one row: level (the disc's distance
    else:                                                                                                    # the disc confirms it (cos th ~ 1)
        th = float(np.arcsin(np.clip((c[1] - (X[1] + Y[1]) / 2) / max(s, 1e-6) * ((a + b) / 2) / max((a + b) / 2, 1e-6), -1.0, 1.0)))
        th = float(np.arctan2(c[1] - (X[1] + Y[1]) / 2, abs((a + b) / 2)))   # the dots' mean row above c over their mean reach (a
                                                                   # and b carry the yaw's quadrant: the magnitude)
    return dict(pitch_deg=float(np.degrees(th)), yaw_deg=float(np.degrees(ps) % 360.0), radius=s, dots=3, level=bool(abs(X[1] - Y[1]) <= 2.5),
                centre=(float(c[0] + u0 + ox), float(c[1] + v0 + oy)), rows=float(X[1] - Y[1]))


if __name__ == '__main__':
    import sys, json
    print(json.dumps(read(Image.open(sys.argv[1]), tuple(int(v) for v in sys.argv[2:6]))))
