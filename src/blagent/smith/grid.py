"""The camera from a viewport floor grid (one metre a cell).

Blender's 3D viewport draws the ground plane z = 0 with a line every metre in X and in Y (the two axes through
the origin in red and green). The viewport's view is a pinhole camera with no roll (the orbit keeps Z up), so the
grid gives it whole: the two vanishing points of the line families, the horizon row they share, the pitch from the
horizon and the focal length from the vanishing points' separation, the yaw from their asymmetry about the
principal column, the camera's height from the foreshortening of one family along that column, and the camera's
ground position from which line crosses the column (the axes fix which line is the origin; without them the
position is known to the cell).

Pure numpy, deterministic. The overlay is the proof: the projected grid is drawn over the frame and the lines must
sit on Blender's (owner, 27 Dec 2026: "if raw mathematics can solve it, it's good").

Everything here is in full-frame pixel coordinates; (cx, cy) is the principal point, by default the centre of the
viewport region the frame shows.
"""
import numpy as np
from PIL import Image, ImageDraw


def _basis(cam):
    ps, th = cam['yaw'], cam['pitch']
    f0 = np.array([np.sin(ps), np.cos(ps), 0.0]); r0 = np.array([np.cos(ps), -np.sin(ps), 0.0]); up = np.array([0.0, 0.0, 1.0])
    return f0, r0, up, np.cos(th) * f0 - np.sin(th) * up, np.sin(th) * f0 + np.cos(th) * up


def project(cam, P):
    """World points (N, 3) to full-frame pixels (u, v); NaN behind the camera."""
    P = np.asarray(P, float).reshape(-1, 3)
    d = P - np.array([cam['x'], cam['y'], cam['H']])
    _, r0, _, fwd, cup = _basis(cam)
    xc, yc, zc = d @ r0, d @ cup, d @ fwd
    with np.errstate(divide='ignore', invalid='ignore'):
        u = cam['cx'] + cam['f'] * xc / zc; v = cam['cy'] - cam['f'] * yc / zc
    u[zc <= 1e-6] = np.nan; v[zc <= 1e-6] = np.nan
    return u, v


def _polyline(dr, pts, w, h, col, box=3000):
    seg = []
    for a, b in pts:
        if -box <= a <= w + box and -box <= b <= h + box:
            seg.append((a, b))
        else:
            if len(seg) > 1: dr.line(seg, fill=col, width=1)
            seg = []
    if len(seg) > 1: dr.line(seg, fill=col, width=1)


def _grid_lines(cam, w, h, k, R=120.0, n=2400):
    xs = np.linspace(-R, R, n)
    for fam in ('x', 'y'):                                   # 'x': the lines y = k (parallel to X); 'y': the lines x = k
        for kk in range(-k, k + 1):
            P = np.stack([xs, np.full(n, float(kk)), np.zeros(n)], 1) if fam == 'x' else np.stack([np.full(n, float(kk)), xs, np.zeros(n)], 1)
            u, v = project(cam, P); ok = np.isfinite(u) & np.isfinite(v)
            yield fam, kk, list(zip(u[ok].tolist(), v[ok].tolist()))


def render_grid(cam, w, h, k=12, axes=False):
    """A synthetic viewport floor grid for the tests: a gray image with the lines at 220, the axes in colour."""
    im = Image.new('RGB', (w, h), (0, 0, 0)); dr = ImageDraw.Draw(im)
    for fam, kk, pts in _grid_lines(cam, w, h, k):
        col = (220, 220, 220)
        if axes and kk == 0: col = (255, 40, 40) if fam == 'x' else (40, 255, 40)
        _polyline(dr, pts, w, h, col)
    return np.asarray(im.convert('L')), im


def overlay(img, cam, k=40, horizon=True):
    """The proof: the projected grid over the frame, the X family red, the Y family green, the horizon blue."""
    g = Image.fromarray(np.asarray(img).astype(np.uint8)).convert('RGB') if not isinstance(img, Image.Image) else img.convert('RGB')
    w, h = g.size; dr = ImageDraw.Draw(g)
    for fam, kk, pts in _grid_lines(cam, w, h, k):
        _polyline(dr, pts, w, h, (255, 70, 70) if fam == 'x' else (70, 255, 70))
    if horizon:
        vy = cam['cy'] - cam['f'] * np.tan(cam['pitch']); dr.line([(0, vy), (w, vy)], fill=(70, 130, 255), width=1)
    return np.asarray(g)


def line_mask(gray, t=6.0, win=9):
    """Thin bright lines: the gray image minus its box mean over a 9 x 9 window, above t."""
    g = np.asarray(gray, np.float32); h, w = g.shape; r = win // 2
    pad = np.pad(g, r + 1, mode='edge'); ii = pad.cumsum(0).cumsum(1)
    S = ii[2 * r + 1:, 2 * r + 1:] - ii[:-2 * r - 1, 2 * r + 1:] - ii[2 * r + 1:, :-2 * r - 1] + ii[:-2 * r - 1, :-2 * r - 1]
    return (g - S[:h, :w] / (win * win)) > t


def hough(mask, min_len=30, max_lines=140):
    """Straight segments in the mask (Hough over 0.5 degree steps, at half resolution above 700 px wide), as
    dicts with the unit normal n, the direction d, a point p, the length and the midpoint, full-frame pixels."""
    h, w = mask.shape; s = 2 if max(h, w) > 700 else 1
    ys, xs = np.nonzero(mask[::s, ::s])
    if len(xs) < 60: return []
    thetas = np.deg2rad(np.arange(0.0, 180.0, 0.5)); ct, st = np.cos(thetas), np.sin(thetas)
    rho = np.rint(np.outer(xs, ct) + np.outer(ys, st)).astype(int); off = int(np.abs(rho).max()) + 2
    X, Y = xs.astype(float) * s, ys.astype(float) * s
    lines = []; minv = max(12.0, min_len / s)
    for j, th in enumerate(thetas):
        a = np.bincount(rho[:, j] + off, minlength=2 * off).astype(float)
        c, s_ = ct[j], st[j]
        pk = np.nonzero((a[2:-2] >= a[:-4]) & (a[2:-2] >= a[4:]) & (a[2:-2] > a[1:-3]) & (a[2:-2] > a[3:-1]) & (a[2:-2] >= minv))[0] + 2
        for ridx in pk[np.argsort(-a[pk])][:6]:                       # the six strongest peaks per angle
            p = np.array([c, s_]) * (ridx - off) * s
            dist = np.abs((X - p[0]) * c + (Y - p[1]) * s_)           # |n . (q - p)|
            sel = dist < 1.6 * s
            if sel.sum() * s < min_len: continue
            d = np.array([-s_, c]); t = (X[sel] - p[0]) * d[0] + (Y[sel] - p[1]) * d[1]
            if sel.sum() < 8: continue
            c0 = np.stack([X[sel], Y[sel]], 1).mean(0)              # refit the line through its own pixels: the
            d = np.linalg.svd(np.stack([X[sel], Y[sel]], 1) - c0, full_matrices=False)[2][0]   # angle grid is half a degree
            n = np.array([-d[1], d[0]]); dist = np.abs((X - c0[0]) * n[0] + (Y - c0[1]) * n[1]); sel = dist < 1.6 * s
            if sel.sum() * s < min_len: continue
            t = (X[sel] - c0[0]) * d[0] + (Y[sel] - c0[1]) * d[1]
            t0, t1 = np.percentile(t, 2), np.percentile(t, 98); L = t1 - t0; p = c0
            if L < min_len or sel.sum() * s < 0.5 * L: continue      # a chord through the crossings is covered only where it crosses
            mid = p + d * (t0 + t1) / 2
            if any(abs(l['n'] @ n) > np.cos(np.deg2rad(1.5)) and abs(l['n'] @ (mid - l['p'])) < 4 * s for l in lines):
                continue                                               # the same physical line again
            lines.append(dict(n=n, d=d, p=p, len=float(L), mid=mid, votes=int(a[ridx])))
    lines.sort(key=lambda l: -l['len'])
    return lines[:max_lines]


def _inliers(lines, v, tol_deg):
    out = []
    for l in lines:
        dist = abs(l['n'] @ (v - l['p'])); ang = np.degrees(np.arctan2(dist, np.hypot(*(l['mid'] - v)) + 1e-9))
        if ang < tol_deg: out.append(l)
    return out


def _refine(ins):
    """The point minimising the summed squared normal distances to the lines."""
    N = np.stack([l['n'] for l in ins]); b = np.array([l['n'] @ l['p'] for l in ins])
    return np.linalg.solve(N.T @ N, N.T @ b)


def _best_vp(lines, tol_deg, iters, rng, row=None):
    """The point most line length points at (RANSAC over pairs), with its lines. With `row` given, the point is
    taken ON that row (the view has no roll, so both families' points share a row): the candidates are where the
    lines themselves cross the row. A weaker family of short lines found free lands tens of rows off (real frame,
    27 Dec); constrained, it cannot."""
    if row is not None:
        xs = [l['p'][0] + (row - l['p'][1]) * l['d'][0] / l['d'][1] for l in lines if abs(l['d'][1]) > 1e-3]
        xs = [x for x in xs if abs(x) < 60000]
        if not xs: return (0.0, None, [])
        best = (0.0, None, []); L = np.array([l['len'] for l in lines])
        for x in xs + [float(np.median(xs))]:
            v = np.array([x, row])
            res = np.array([np.degrees(np.arctan2(abs(l['n'] @ (v - l['p'])), np.hypot(*(l['mid'] - v)) + 1e-9)) for l in lines])
            near = res < 3.0                                   # scored by inverse residual, length weighted: a true point
            if near.sum() < 4: continue                        # leaves tenths of a degree, a false one degrees (a row
            s = float((L[near] / (res[near] + 0.05)).sum())    # running through the lines collects mere neighbours)
            if s > best[0]: best = (s, v, [l for l, n in zip(lines, near) if n])
        return best
    mid = np.mean([l['mid'] for l in lines], 0); best = (0.0, None, [])
    for _ in range(iters):
        a, b = lines[rng.integers(len(lines))], lines[rng.integers(len(lines))]
        A = np.stack([a['n'], b['n']])
        if abs(np.linalg.det(A)) < 2e-3: continue
        v = np.linalg.solve(A, [a['n'] @ a['p'], b['n'] @ b['p']])
        if np.hypot(*(v - mid)) > 40000: continue
        ins = _inliers(lines, v, tol_deg)
        if len(ins) >= 4:
            s = sum(l['len'] for l in ins)
            if s > best[0]: best = (s, v, ins)
    return best


def _x_on_row(ins, row):
    """The vanishing point's column on a fixed row: the least-squares intersection of the lines with that row."""
    nx = np.array([l['n'][0] for l in ins]); b = np.array([l['n'] @ l['p'] - l['n'][1] * row for l in ins])
    w = np.array([l['len'] for l in ins])
    if (w * nx * nx).sum() < 1e-9: return None
    return float((w * nx * b).sum() / (w * nx * nx).sum())


def vanishing_points(lines, tol_deg=0.6, iters=800, row_tol=15.0, seed=0):
    """Two vanishing points on a common row (no roll): the grid's two line families, each with its lines. The
    second family is searched among the lines the first did not take. The row: the length-weighted mean of the two
    free rows when they agree within row_tol, else the row of the better-conditioned family (its point lies nearer
    its lines; a far point over near-parallel lines wanders tens of rows between runs, real frame 27 Dec). Each
    point is then refined on that row by least squares."""
    good = [l for l in lines if l['len'] >= 40]
    if len(good) < 8: return (None, []), (None, [])
    rng = np.random.default_rng(seed)
    _, v0, i0 = _best_vp(good, tol_deg, iters, rng)
    rest = [l for l in good if not any(l is m for m in i0)]
    if v0 is None or len(rest) < 4: return (None, []), (None, [])
    _, v1, i1 = _best_vp(rest, tol_deg, iters, rng)
    if v1 is None: return (None, []), (None, [])
    spread = lambda ins: float(np.ptp([np.degrees(np.arctan2(l['d'][1], l['d'][0])) % 180 for l in ins]))
    # the row first, jointly: both families scored on the same row, over every row the picture allows (a family of
    # near-horizontal lines meets its point far out on the horizon, so a free intersection wanders; the stairwell's
    # tiled floor, real photograph, 27 Dec). Then each point is refined on that row by least squares.
    top = int(min(min(l['mid'][1] for l in i0), min(l['mid'][1] for l in i1))) - 2
    rows = list(range(top, -3000, -4)) + list(range(top + 1, min(top + 4, int(max(l['mid'][1] for l in good))), 1))
    best = (-1.0, None)
    for row in rows:
        s = _best_vp(i0, tol_deg, 0, rng, row=row)[0] + _best_vp(i1, tol_deg, 0, rng, row=row)[0]
        if s > best[0]: best = (s, row)
    if best[1] is None: return (None, []), (None, [])
    r0 = best[1]; fine = [r0 + d for d in range(-5, 6)]
    for row in fine:
        s = _best_vp(i0, tol_deg, 0, rng, row=row)[0] + _best_vp(i1, tol_deg, 0, rng, row=row)[0]
        if s > best[0]: best = (s, row)
    row = float(best[1])
    x0, x1 = _x_on_row(i0, row), _x_on_row(i1, row)
    if x0 is None or x1 is None: return (None, []), (None, [])
    return (np.array([x0, row]), i0), (np.array([x1, row]), i1)


def _crossings(ins, cx):
    """Where each line meets the column cx, as rows (largest first = nearest)."""
    out = []
    for l in ins:
        if abs(l['d'][0]) < 1e-6: continue
        out.append(l['p'][1] + (cx - l['p'][0]) * l['d'][1] / l['d'][0])
    return np.array(sorted(out, reverse=True))


def _height(rows, f, cy, th, spacing):
    """The camera's height from consecutive crossings of the column: s_j = H q_j with s_j spaced `spacing` metres,
    so q_j is linear in j with the slope spacing / H (the median step: a missed line shows as a double step)."""
    if len(rows) < 3: return None, None
    m = (cy - rows) / f; q = -(m * np.sin(th) + np.cos(th)) / (m * np.cos(th) - np.sin(th))
    dq = np.diff(q); dq = dq[(dq > 0) & np.isfinite(dq)]
    if len(dq) < 2: return None, None
    H = spacing / float(np.median(dq))
    return H, q * H


def _cell(vals):
    """Positions known to the cell: the circular mean of the values modulo one, in [0, 1), and their spread."""
    if vals is None or len(vals) < 2: return None, None
    ang = vals * 2 * np.pi; mean = np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) / (2 * np.pi) % 1.0
    dev = np.abs(((vals - mean + 0.5) % 1.0) - 0.5)
    return float(mean), float(dev.max())


def coverage(img, cam, region=None, exclude=(), t=6.0, tol=2.0):
    """The proof as a number: of the projected grid's pixels that fall inside the floor region (outside the excluded
    boxes), the fraction within tol px of a detected line pixel. One script measures every candidate the same way."""
    g = np.asarray(Image.fromarray(np.asarray(img).astype(np.uint8)).convert('L')) if not isinstance(img, Image.Image) else np.asarray(img.convert('L'))
    h, w = g.shape; mask = line_mask(g, t=t)
    for u0, v0, u1, v1 in exclude: mask[max(0, v0):max(0, v1), max(0, u0):max(0, u1)] = False
    if region: x0, y0, x1, y1 = region; keep = np.zeros_like(mask); keep[y0:y1, x0:x1] = True; mask &= keep
    near = mask.copy()
    r = int(round(tol))
    for dy in range(-r, r + 1):                                   # dilate the line mask by tol
        for dx in range(-r, r + 1):
            near |= np.roll(np.roll(mask, dy, 0), dx, 1)
    im = Image.new('L', (w, h), 0); dr = ImageDraw.Draw(im)
    for fam, kk, pts in _grid_lines(cam, w, h, k=40):
        _polyline(dr, pts, w, h, 255)
    proj = np.asarray(im) > 0
    for u0, v0, u1, v1 in exclude: proj[max(0, v0):max(0, v1), max(0, u0):max(0, u1)] = False
    if region: x0, y0, x1, y1 = region; keep = np.zeros_like(proj); keep[y0:y1, x0:x1] = True; proj &= keep
    n = int(proj.sum())
    return (float((proj & near).sum()) / n if n else 0.0), n


def solve(img, cx, cy, region=None, exclude=(), min_len=30, t=6.0):
    """The camera dict from a frame of the viewport: f, vy (the horizon row), pitch, yaw, H, the ground position
    to the cell (x, y in [0, 1)), how many lines and inliers it rested on. `region` is the viewport rectangle in the
    frame; `exclude` boxes (full-frame pixels) are dropped from the mask: the thing being built stands on the grid
    and its own edges would otherwise outnumber the grid's lines. Raises ValueError when the grid does not give two
    vanishing points on a common row; never guesses."""
    g = Image.fromarray(np.asarray(img).astype(np.uint8)) if not isinstance(img, Image.Image) else img
    g = np.asarray(g.convert('L'))
    ox = oy = 0
    if region:
        x0, y0, x1, y1 = region; g = g[y0:y1, x0:x1]; ox, oy = x0, y0
    mask = line_mask(g, t=t)
    for u0, v0, u1, v1 in exclude:                                   # the built thing's box, in full-frame pixels
        mask[max(0, v0 - oy):max(0, v1 - oy), max(0, u0 - ox):max(0, u1 - ox)] = False
    lines = hough(mask, min_len=min_len)
    for l in lines:
        l['p'] = l['p'] + [ox, oy]; l['mid'] = l['mid'] + [ox, oy]
    (vx, ix), (vy_, iy) = vanishing_points(lines)
    if vx is None or vy_ is None:
        raise ValueError('the grid gives no two vanishing points on a common row (%d lines)' % len(lines))
    if (vx[0] - cx) * (vy_[0] - cx) >= 0 or abs(vx[0] - cx) < abs(vy_[0] - cx):
        (vx, ix), (vy_, iy) = (vy_, iy), (vx, ix)                 # X = the family whose vanishing point is FARTHER from
    A = (vx[0] - cx) * (vy_[0] - cx); D = cy - (vx[1] + vy_[1]) / 2   # the column: without the axes' colours the two
    # families are interchangeable, and this convention makes the yaw the smaller of the two (at most 45 degrees)
    if -A - D * D <= 1e-6 or D <= 0:
        raise ValueError('the vanishing points do not fix the focal length (A %.3g, D %.3g)' % (A, D))
    t_ = np.sqrt(D * D / (-A - D * D)); th = np.arctan(t_); f = D / t_
    ps = np.arctan(np.sqrt(-(vy_[0] - cx) / (vx[0] - cx)))
    Hx, sx = _height(_crossings(ix, cx), f, cy, th, 1.0 / np.cos(ps))   # the lines y = k: s = (k - y_cam) / cos(psi)
    Hy, sy = _height(_crossings(iy, cx), f, cy, th, 1.0 / np.sin(ps))
    Hs = [h for h in (Hx, Hy) if h]; H = float(np.mean(Hs)) if Hs else None
    if H is None or not 0.2 < H < 200:
        raise ValueError('the crossings do not fix the height (Hx %s, Hy %s)' % (Hx, Hy))
    w_img = float((region[2] - region[0]) if region else g.shape[1])
    if not 0.3 * w_img <= f <= 5.0 * w_img:                       # a viewport lens shorter than 11 mm or longer than
        raise ValueError('f %.0f is outside any viewport lens range for a %.0f px region: the lines are not the grid' % (f, w_img))   # 180 mm equivalent: not the grid
    xc, _ = _cell(None if sy is None else -sy * np.sin(ps)); yc, yspread = _cell(None if sx is None else -sx * np.cos(ps))
    return dict(f=float(f), vy=float(cy - f * np.tan(th)), pitch=float(th), yaw=float(ps), H=H, H_x=Hx, H_y=Hy,
                x=xc, y=yc, cell_spread=yspread, cx=float(cx), cy=float(cy), lines=len(lines), row_gap=float(abs(vx[1] - vy_[1])),
                inliers=(len(ix), len(iy)), vps=(vx.tolist(), vy_.tolist()))


if __name__ == '__main__':                                         # python -m blagent.smith.grid FRAME cx cy [u0 v0 u1 v1] OUT.png
    import sys, json
    a = sys.argv[1:]; reg = tuple(int(v) for v in a[4:8]) if len(a) >= 8 else None
    cam = solve(Image.open(a[0]), float(a[1]), float(a[2]), region=reg)
    print(json.dumps({k: (v if not isinstance(v, tuple) else list(v)) for k, v in cam.items()}, default=float))
    Image.fromarray(overlay(Image.open(a[0]).convert('RGB'), cam)).save(a[3] if reg is None or len(a) > 8 else a[-1])
