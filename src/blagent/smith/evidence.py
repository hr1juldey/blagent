"""R6 (the council's verdict and Claude's outside review, 26 Dec 2026: wirings 2 to 4): EVIDENCE on the shell, OUTLINES on
the cards, the ID PASS at photo size and the PER ITEM SCORE. Pure numpy / cv2 / maths, no bpy (the ID pass itself is
build.id_pass: ray casts through every pixel). Everything here is REPORT ONLY: nothing routes a rung or edits a spec.

The shell with evidence (shell()): one record per wall and per feature -> dict(id, type, value, state, visible, camera,
epoch, stale, lock, source). `state` is assumed | measured | human: the room card carries it (back_floor_row_state,
corner [column, state], f_state; a feature's `state`), a detector's reading is 'measured' (the alcove, the junction
lines), a card's declaration is 'assumed' until a human confirms it. `visible` is the share of the evidence that could be
seen (a junction line's samples outside every item box and off dark pixels, an opening's pixels not under an item; None
when nothing measured it). `camera` is the camera the value was read under (f, vx, vy, h) and `epoch` its hash: a value
read under another camera, or before a wall depth changed, is `stale` (stale()), and the build says so instead of using it.

The outline (propose_outline / check_outline / outline_mask): 4 to 12 pixel points around an item's visible edge. The
harness PROPOSES one from the pointed box by colour region growing (the connected pixels within OUTLINE_TOL Lab units of
the box's inner median colour, inside the box grown by OUTLINE_MARGIN of its size; approxPolyDP to 4..12 points); the model
accepts it (no outline in the reply: outline_state 'proposed') or corrects it (its own points: 'model'). The mask is the
item's photo extent M for the score.

The per item score (item_scores()): Claude's wiring 2. M is the photo mask (the outline), V the item's pixels in the ID
pass at photo size. Align first (the shift t* within SCORE_SHIFT_PX that maximises IoU(M, shift(V))), then IoU on the
aligned masks, the interior edge F from the ID and depth passes against the photo's edges inside Omega = dilate(M | V, 3),
and the colour dE over the Lab quartiles on W = erode(M & V, 2) AFTER de-light (both images divided by the clay render,
so the lighting cancels). The pose term is the shift itself and the support row (the item's visible bottom row in the ID
pass against its declared one). The shifts of all items form a camera diagnostic: when most items need the SAME shift the
camera is the suspect, not 31 items. Every threshold below is a starting value that awaits the 30 hand-judged items.
"""
import hashlib, json
import numpy as np
import cv2
from blagent.smith import gates

STATES = ('assumed', 'measured', 'human')
WALLS = ('floor', 'ceiling', 'left_wall', 'right_wall', 'back_wall')
# the per item score's thresholds: starting values (Claude's wiring 2), to be calibrated on 30 hand-judged items
SCORE_SHIFT_PX = 12          # px: the alignment search |dx|, |dy| <= this; a shift over SCORE_POSE_PX is a pose finding
SCORE_POSE_PX = 3            # px: ... beyond this the pose is fixed before any rung is judged
SCORE_MIN_VISIBLE_PX = 400   # px: under this many visible pixels (or under SCORE_MIN_SHARE of M) an item is unscored
SCORE_MIN_SHARE = 0.30
SCORE_IOU_CARD = 0.40        # IoU under this: back to the card (wrong kind or anchor)
SCORE_IOU_ACCEPT, SCORE_F_ACCEPT = 0.80, 0.45     # gates pass, IoU and F at or over these: the library part is accepted
SCORE_DE_MAX = 10.0          # Lab dE over this: a material fit, never a geometry rung
SCORE_EDGE_TOL = 2           # px: an edge matches within this distance of the other image's edges
SCORE_OMEGA, SCORE_ERODE = 3, 2                   # px: the Omega dilation, the W erosion
SHIFT_SHARE, SHIFT_POS = 0.7, 3.0                 # the camera diagnostic: this share of items within SHIFT_POS px of the median
OUTLINE_MIN, OUTLINE_MAX = 4, 12
OUTLINE_TOL = 18.0           # Lab units: a pixel joins the region within this of the box's inner median colour
OUTLINE_MARGIN = 0.30        # of the box's size: the region may grow this far beyond the pointed box
LEAN_ANGLES = (3.0, 6.0, 10.0, 15.0, 20.0, 30.0)  # degrees: the solver's lean variants about the item's foot


# ---------------------------------------------------------------- the camera an evidence was read under
def camera_of(cam):
    return dict(f=round(float(cam.f), 3), vx=round(float(cam.vx), 3), vy=round(float(cam.vy), 3), h=round(float(cam.z), 4))


def epoch_of(cam, R=None):
    """the hash of the camera (and the wall depths, when a room dict is given) an evidence was read under: 10 hex"""
    d = camera_of(cam)
    if R is not None:
        d.update({k: round(float(R[k]), 4) for k in ('left_wall', 'right_wall', 'back') if k in R})
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:10]


# ---------------------------------------------------------------- the shell with evidence
def wall_state(room, name, cam):
    """a wall's state and lock from the room card: the back wall's back_floor_row_state; a corner [column, state] locks the
    side wall its column is on (left of the vanishing point: the left wall); else <name>_state; else assumed"""
    room = room or {}
    c = room.get('corner')
    if name == 'back_wall' and room.get('back_floor_row_state') in STATES:
        return room['back_floor_row_state'], None
    if name in ('left_wall', 'right_wall') and isinstance(c, (list, tuple)) and len(c) == 2:
        side = 'left_wall' if c[0] < cam.vx else 'right_wall'
        if side == name:
            return (c[1] if c[1] in STATES else 'human'), dict(col=int(c[0]), state=c[1] if c[1] in STATES else 'human')
    return (room.get(name + '_state') if room.get(name + '_state') in STATES else 'assumed'), None


def feature_state(f):
    return f.get('state') if f.get('state') in STATES else ('measured' if f.get('derived') == 'photo' else 'assumed')


def visible_share(cam, box, items):
    """the share of a pixel box's pixels NOT under an item's declared box (what could be seen of it); None without a box"""
    if not box:
        return None
    from blagent.smith.place import decl
    u0, v0, u1, v1 = [int(round(x)) for x in box]
    u0, v0 = max(0, u0), max(0, v0)
    u1, v1 = min(cam.w, u1), min(cam.h, v1)
    if u1 <= u0 or v1 <= v0:
        return None
    m = np.ones((v1 - v0, u1 - u0), bool)
    for it in items or ():
        b = decl(it)
        if b:
            a0, b0, a1, b1 = max(u0, int(b[0])), max(v0, int(b[1])), min(u1, int(b[2]) + 1), min(v1, int(b[3]) + 1)
            if a1 > a0 and b1 > b0:
                m[b0 - v0:b1 - v0, a0 - u0:a1 - u0] = False
    return round(float(m.mean()), 3)


def shell(cam, spec_room, R, feats=(), items=(), V=None, lay=None):
    """the room's walls and features with their evidence -> [record]. spec_room: the room card (pixels, states); R: the room
    in metres the build uses; feats: features.derive's list; V: silhouette.walls' verdicts (the junction lines' visible
    shares) or None; items: the spec's (their declared boxes hide what stands before a wall). `stale`: a record read under
    another camera or before a wall depth changed (the feature's own `epoch`, stamped by features.derive)."""
    from blagent.smith import features as F
    now, room = epoch_of(cam, R), spec_room or {}
    out = []
    for name in WALLS:
        state, lock = wall_state(room, name, cam)
        val = (R['back'] if name == 'back_wall' else R.get(name))
        if name == 'back_wall':
            val, src = room.get('back_floor_row'), room.get('back_floor_row_state') and 'card' or 'assumed'
        elif name in ('left_wall', 'right_wall') and room.get(name):
            val, src = room[name], 'card'
        else:
            src = 'assumed'
        vis = None
        if V and name in V:
            ls = [l for l in V[name]['lines']]
            vis = round(float(np.mean([l['visible'] for l in ls])), 3) if ls else None
        out.append(dict(id=name, type='wall', value=val, metres=None if val is None else round(float(R.get(name, R.get('back'))), 4),
                        state=state, visible=vis, camera=camera_of(cam), epoch=now, stale=False, lock=lock, source=src,
                        **({'f_state': room.get('f_state', 'assumed')} if name == 'back_wall' else {})))
    if 'ceiling' in R:
        out[1]['metres'] = round(float(R['ceiling']), 4)
    for k, f in enumerate(feats or ()):
        if not isinstance(f, dict):
            continue
        t = f.get('type')
        if t in F.MASONRY + F.WINDOWS:
            m = (F.masonry_m if t in F.MASONRY else F.window_m)(cam, R, f, lay)
        elif t in ('opening', 'half_wall', 'door'):
            m = F.box_m(cam, R, f.get('wall', 'back_wall'), f['box'])
        elif t == 'landing':
            m = dict(row=f.get('row'), z=f.get('z'))
        else:
            m = None
        ep = f.get('epoch')
        out.append(dict(id=f.get('item') or f"{t}:{k}", type=t, wall=f.get('wall'), box=f.get('box'), value=m,
                        state=feature_state(f), visible=f.get('visible', visible_share(cam, f.get('box'), items)),
                        camera=f.get('camera', camera_of(cam)), epoch=ep or now, stale=bool(ep and ep != now),
                        lock=None, source='photo' if f.get('derived') == 'photo' else 'card', derived=f.get('derived'),
                        conf=f.get('conf')))
    return out


def stale(records):
    """the shell records whose evidence was read under another camera or before a wall depth changed"""
    return [r for r in records if r['stale']]


def state_of(records, name):
    """the state of a solid the gate names (a wall, a feature's item), else 'item' for an item, 'assumed' when unknown"""
    for r in records:
        if r['id'] == name:
            return r['state']
    return 'assumed' if name in gates.WALL_NAMES else 'item'


# ---------------------------------------------------------------- outlines
def check_outline(o, w, h):
    """an outline is OUTLINE_MIN..OUTLINE_MAX points [u,v] inside the photo -> the normalised list; ValueError otherwise"""
    if not (isinstance(o, list) and OUTLINE_MIN <= len(o) <= OUTLINE_MAX):
        raise ValueError(f'outline must be a list of {OUTLINE_MIN}..{OUTLINE_MAX} points [[u,v],...]')
    pts = []
    for q in o:
        if not (isinstance(q, (list, tuple)) and len(q) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in q)):
            raise ValueError('outline points are [u,v] pairs')
        if not (0 <= q[0] < w and 0 <= q[1] < h):
            raise ValueError(f'outline point {list(q)} is outside the {w}x{h} photo')
        pts.append([int(round(float(q[0]))), int(round(float(q[1])))])
    return pts


def outline_mask(outline, shape):
    """the outline rasterised: a bool mask of `shape` (h, w)"""
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.array([[int(p[0]), int(p[1])] for p in outline], np.int32)], 1)
    return m > 0


def box_outline(box):
    """the declared box's four corners as an outline"""
    return [[int(round(box[0])), int(round(box[1]))], [int(round(box[2])), int(round(box[1]))],
            [int(round(box[2])), int(round(box[3]))], [int(round(box[0])), int(round(box[3]))]]


def propose_outline(photo_path, box, w, h):
    """the harness's proposal: the colour region around the pointed box -> 4..12 points [[u,v],...] (the box's corners when
    the region is nothing like the box). cv2 reads the photo BGR; Lab distances are OpenCV's (0..255 scaled)."""
    im = cv2.imread(photo_path)
    if im is None:
        return box_outline(box)
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    u0, v0, u1, v1 = [int(round(x)) for x in box]
    uw, vh = max(u1 - u0, 1), max(v1 - v0, 1)
    a0, b0, a1, b1 = u0 + uw // 4, v0 + vh // 4, max(u0 + uw // 4 + 1, u1 - uw // 4), max(v0 + vh // 4 + 1, v1 - vh // 4)
    a0, b0, a1, b1 = max(0, a0), max(0, b0), min(w, a1), min(h, b1)
    ref = np.median(lab[b0:b1, a0:a1].reshape(-1, 3), 0)
    ru0, rv0, ru1, rv1 = (max(0, int(u0 - OUTLINE_MARGIN * uw)), max(0, int(v0 - OUTLINE_MARGIN * vh)),
                          min(w, int(u1 + OUTLINE_MARGIN * uw) + 1), min(h, int(v1 + OUTLINE_MARGIN * vh) + 1))
    near = (np.linalg.norm(lab[rv0:rv1, ru0:ru1] - ref, axis=2) < OUTLINE_TOL).astype(np.uint8)
    near = cv2.morphologyEx(near, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, labl, st, _ = cv2.connectedComponentsWithStats(near, 8)
    seed = labl[max(0, b0 - rv0):max(b0 - rv0 + 1, b1 - rv0), max(0, a0 - ru0):max(a0 - ru0 + 1, a1 - ru0)]
    ids = [i for i in np.unique(seed) if i > 0]
    if not ids:
        return box_outline(box)
    best = max(ids, key=lambda i: int(st[i, 4]))
    if int(st[best, 4]) < 0.2 * uw * vh:
        return box_outline(box)
    reg = (labl == best).astype(np.uint8)
    cs, _ = cv2.findContours(reg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea)
    for eps in np.linspace(0.5, 0.12 * max(uw, vh), 40):
        ap = cv2.approxPolyDP(c, float(eps), True).reshape(-1, 2)
        if OUTLINE_MIN <= len(ap) <= OUTLINE_MAX:
            return [[int(p[0] + ru0), int(p[1] + rv0)] for p in ap]
    hull = cv2.convexHull(c)
    for eps in np.linspace(1.0, 0.2 * max(uw, vh), 40):
        ap = cv2.approxPolyDP(hull, float(eps), True).reshape(-1, 2)
        if OUTLINE_MIN <= len(ap) <= OUTLINE_MAX:
            return [[int(p[0] + ru0), int(p[1] + rv0)] for p in ap]
    return box_outline(box)


# ---------------------------------------------------------------- oriented boxes (a lean)
def rot_xyz(rot):
    import math
    cx, sx, cy, sy, cz, sz = math.cos(rot[0]), math.sin(rot[0]), math.cos(rot[1]), math.sin(rot[1]), math.cos(rot[2]), math.sin(rot[2])
    return [[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx]]


def obb_corners(loc, size, rot=(0, 0, 0)):
    R = rot_xyz(rot)
    h = [s / 2 for s in size]
    return [tuple(loc[i] + sum(R[i][j] * (a * h[0] * (j == 0) + b * h[1] * (j == 1) + c * h[2] * (j == 2)) for j in range(3)) for i in range(3))
            for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]


def aabb_corners(b):
    return [(x, y, z) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]


def obb_overlap(a, b):
    """penetration depth of two oriented boxes (separating axis test over the 15 axes: the least overlap; <= 0 when apart).
    a and b are (loc, size, rot) or an AABB [x0,y0,z0,x1,y1,z1] (an oriented box with no rotation)."""
    def form(o):
        if len(o) == 3:
            loc, size, rot = o
            return obb_corners(loc, size, rot), rot_xyz(rot)
        c = [(o[i] + o[i + 3]) / 2 for i in range(3)]
        return aabb_corners(o), [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    (ca, Ra), (cb, Rb) = form(a), form(b)
    axes = [tuple(r) for r in Ra] + [tuple(r) for r in Rb] + [tuple(np.cross(ra, rb)) for ra in Ra for rb in Rb]
    best = float('inf')
    for ax in axes:
        n = np.linalg.norm(ax)
        if n < 1e-6:
            continue
        ax = np.array(ax) / n
        pa, pb = [np.array(c) @ ax for c in ca], [np.array(c) @ ax for c in cb]
        ov = min(pa.max(), pb.max()) - max(pa.min(), pb.min())
        best = min(best, float(ov))
        if best <= 0:
            return best
    return best


def about(point, foot, rot):
    """`point` turned by Euler XYZ `rot` about `foot` (a lean is a rotation about the item's foot)"""
    R = rot_xyz(rot)
    v = [point[i] - foot[i] for i in range(3)]
    return tuple(foot[i] + sum(R[i][j] * v[j] for j in range(3)) for i in range(3))


def lean_rot(axis, sign, deg):
    """the Euler rotation of `deg` degrees about one horizontal axis ('x' or 'y'), towards `sign`: a box leaning towards
    +x turns about the y axis (negative angle: its top goes to +x), towards -y (the back wall) about x (negative)"""
    import math
    a = math.radians(abs(float(deg))) * (1 if sign > 0 else -1)
    return (0.0, 0.0, 0.0) if axis not in ('x', 'y') else ((-a, 0.0, 0.0) if axis == 'x' else (0.0, a, 0.0))


# ---------------------------------------------------------------- the per item score
def _shift(mask, dx, dy):
    out = np.zeros_like(mask)
    h, w = mask.shape
    xs, ys = slice(max(0, dx), min(w, w + dx)), slice(max(0, dy), min(h, h + dy))
    out[max(0, -dy):max(0, -dy) + (ys.stop - ys.start), max(0, -dx):max(0, -dx) + (xs.stop - xs.start)] = mask[ys, xs]
    return out


def _iou(a, b):
    i = int((a & b).sum())
    return i / max(int((a | b).sum()), 1)


def _dilate(m, n):
    return cv2.dilate(m.astype(np.uint8), np.ones((2 * n + 1, 2 * n + 1), np.uint8)) > 0


def _erode(m, n):
    return cv2.erode(m.astype(np.uint8), np.ones((2 * n + 1, 2 * n + 1), np.uint8)) > 0 if n > 0 else m


def id_edges(grid, depth, depth_step=0.05):
    """the interior edges of the ID and depth passes: where the seen object changes or the depth jumps by more than
    `depth_step` of itself between neighbouring pixels"""
    e = np.zeros(grid.shape, bool)
    e[:, 1:] |= grid[:, 1:] != grid[:, :-1]
    e[1:, :] |= grid[1:, :] != grid[:-1, :]
    if depth is not None:
        dd = np.abs(depth[:, 1:] - depth[:, :-1]) / np.maximum(np.minimum(depth[:, 1:], depth[:, :-1]), 1e-3)
        e[:, 1:] |= dd > depth_step
        dd = np.abs(depth[1:, :] - depth[:-1, :]) / np.maximum(np.minimum(depth[1:, :], depth[:-1, :]), 1e-3)
        e[1:, :] |= dd > depth_step
    return e


def item_score(M, V, ep, er, photo_de, ren_de, declared_bottom=None, shift_px=SCORE_SHIFT_PX):
    """one item's score from its photo mask M (bool), its ID-pass pixels V (bool), the photo's edges ep and the ID / depth
    pass's edges er (bool), the DE-LIT photo and render (float32 RGB, both divided by the clay render) -> dict(iou, edge_f,
    precision, recall, de, shift, pose_px, support_row, visible_px, mask_px, route, reasons). Unscored when too little is
    visible: route 'unscored'."""
    mv, mm = int(V.sum()), int(M.sum())
    out = dict(visible_px=mv, mask_px=mm, route=None, reasons=[])
    if mm == 0 or mv == 0 or mv < SCORE_MIN_VISIBLE_PX or mv < SCORE_MIN_SHARE * mm:
        out.update(iou=None, edge_f=None, precision=None, recall=None, de=None, shift=[0, 0], pose_px=0.0, support_row=None,
                   route='unscored', reasons=['under %d visible pixels or %d%% of the outline' % (SCORE_MIN_VISIBLE_PX, 100 * SCORE_MIN_SHARE)])
        return out
    ys, xs = np.nonzero(M | V)
    u0, v0, u1, v1 = max(0, xs.min() - shift_px), max(0, ys.min() - shift_px), min(M.shape[1], xs.max() + shift_px + 1), min(M.shape[0], ys.max() + shift_px + 1)
    mc = M[v0:v1, u0:u1]
    best, t = -1.0, [0, 0]
    for dy in range(-shift_px, shift_px + 1):
        for dx in range(-shift_px, shift_px + 1):
            s = _iou(mc, _shift(V[v0:v1, u0:u1], dx, dy))
            if s > best + 1e-9:
                best, t = s, [dx, dy]
    Vs = _shift(V, t[0], t[1])
    iou = _iou(M, Vs)
    om = _dilate(M | Vs, SCORE_OMEGA)
    a, b = er & om, ep & om
    prec = float((a & _dilate(b, SCORE_EDGE_TOL)).sum() / a.sum()) if a.any() else 0.0
    rec = float((b & _dilate(a, SCORE_EDGE_TOL)).sum() / b.sum()) if b.any() else 0.0
    f1 = 2 * prec * rec / max(prec + rec, 1e-9) if (a.any() and b.any()) else 0.0
    W = _erode(M & Vs, SCORE_ERODE)
    de = None
    if W.sum() >= 30:
        def q(img):
            px = img[W]
            return [np.median(np.percentile(px, p, axis=0), axis=0) for p in (25, 50, 75)]
        de = float(np.mean([np.linalg.norm(x - y) for x, y in zip(q(photo_de), q(ren_de))]))
    ys = np.nonzero(Vs.any(1))[0]
    vb = int(ys.max()) if len(ys) else None
    out.update(iou=round(iou, 4), edge_f=round(f1, 4), precision=round(prec, 4), recall=round(rec, 4),
               de=None if de is None else round(de, 3), shift=[int(t[0]), int(t[1])], pose_px=round(float(np.hypot(*t)), 2),
               support_row=None if vb is None else dict(id_pass=vb, declared=declared_bottom,
                                                        dy=None if declared_bottom is None else vb - int(declared_bottom)))
    why = []
    if iou < SCORE_IOU_CARD:
        why.append('iou under %.2f: back to the card' % SCORE_IOU_CARD)
    elif f1 < SCORE_F_ACCEPT or iou < SCORE_IOU_ACCEPT:
        why.append('parameter fit (iou %.2f, edge f %.2f)' % (SCORE_IOU_ACCEPT, SCORE_F_ACCEPT))
    else:
        why.append('the library part is accepted')
    if out['pose_px'] > SCORE_POSE_PX:
        why.append(f'pose: shifted {out["pose_px"]} px, fix the pose and rescore first')
    if de is not None and de > SCORE_DE_MAX:
        why.append('dE %.1f over %.0f: a material fit, never a geometry rung' % (de, SCORE_DE_MAX))
    out.update(route='card' if iou < SCORE_IOU_CARD else 'fit' if (f1 < SCORE_F_ACCEPT or iou < SCORE_IOU_ACCEPT) else 'accept',
               reasons=why)
    return out


def shift_distribution(scores):
    """the alignment shifts of every scored item as a camera diagnostic: when most items need the SAME shift the camera
    (its principal point or height) is the suspect, not the items -> dict(n, dx_median, dy_median, mad, share, suspect)"""
    sh = np.array([s['shift'] for s in scores.values() if s.get('route') != 'unscored'], float)
    if not len(sh):
        return dict(n=0, dx_median=None, dy_median=None, mad=None, share=0.0, suspect=False)
    med = np.median(sh, 0)
    near = np.linalg.norm(sh - med, axis=1) <= SHIFT_POS
    mad = float(np.median(np.linalg.norm(sh - med, axis=1)))
    share = float(near.mean())
    return dict(n=int(len(sh)), dx_median=round(float(med[0]), 2), dy_median=round(float(med[1]), 2), mad=round(mad, 2),
                share=round(share, 3), suspect=bool(share >= SHIFT_SHARE and np.hypot(*med) > SHIFT_POS))


def item_scores(spec, photo_path, clay_path, render_path, names, grid, depth=None, outlines=None):
    """every item's score (item_score) from the photo, the clay render, the coloured render and the ID pass (build.id_pass:
    names, the label grid at photo size, the depth grid) -> ({id: score}, the shift distribution). M is the item's outline
    (it['outline'], else its declared box); V its pixels in the ID pass. Items not seen in the ID pass are 'hidden'."""
    from blagent.smith.compare import edges as _edges
    from blagent.smith.place import decl
    photo = cv2.cvtColor(cv2.imread(photo_path), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    clay = cv2.cvtColor(cv2.imread(clay_path), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    ren = cv2.cvtColor(cv2.imread(render_path), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    lin = lambda a: np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    clay_l = np.maximum(lin(clay), 0.03)
    photo_de, ren_de = np.clip(lin(photo) / clay_l, 0.01, 1.5), np.clip(lin(ren) / clay_l, 0.01, 1.5)
    to_lab = lambda a: cv2.cvtColor((np.clip(a / 1.5, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
    photo_lab, ren_lab = to_lab(photo_de), to_lab(ren_de)
    g = photo.mean(2)
    ep = _edges(g)
    er = id_edges(grid, depth)
    scores = {}
    indices = {name: i for i, name in enumerate(names)}
    for it in spec['items']:
        k = indices.get(it['id'])
        if k is None:
            scores[it['id']] = dict(route='hidden', reasons=['not seen in the ID pass'], visible_px=0, mask_px=0, shift=[0, 0])
            continue
        o = (outlines or {}).get(it['id']) or it.get('outline')
        b = decl(it)
        if o:
            M = outline_mask(o, grid.shape)
        elif b:
            M = outline_mask(box_outline(b), grid.shape)
        else:
            scores[it['id']] = dict(route='unscored', reasons=['no outline and no declared box'], visible_px=int((grid == k).sum()), mask_px=0, shift=[0, 0])
            continue
        V = grid == k
        scores[it['id']] = item_score(M, V, ep, er, photo_lab, ren_lab, None if not b else int(round(b[3])))
    return scores, shift_distribution(scores)


def line(scores, dist):
    """one line for do_build: how many items are scored, their routes, the camera diagnostic"""
    c = {}
    for s in scores.values():
        c[s['route']] = c.get(s['route'], 0) + 1
    sus = f"; camera suspect: {dist['share']:.0%} of items shift ({dist['dx_median']:+.1f},{dist['dy_median']:+.1f}) px" if dist.get('suspect') else ''
    return ('item scores: ' + ', '.join(f'{k} {v}' for k, v in sorted(c.items())) if c else 'item scores: none') + sus
