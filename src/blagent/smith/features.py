"""R4 (docs/design/RECOVERY_DESIGN_2026-12-26.md, Q2 Geometry from pixels: Vocabulary, Validator, Recovery; Q6 task 4):
the room's FEATURES, a small vocabulary the room card can carry and the harness can derive without a model.

  opening   {type, wall: back_wall|left_wall|right_wall, box: [u0,v0,u1,v1] on the wall's plane, depth: shallow|to_stairs}
            a hole in a wall: a passage. build_room cuts it (the wall becomes up to four boxes around it: two jambs,
            a lintel, a sill) and builds the recess's back wall behind it (at back + depth, SHALLOW unless the depth
            is 'to_stairs': the flight's own recess, E2). gates.solids and place.solve read the cut wall: an item
            whose box lies inside the opening may stand in the recess; the stairs' flank passes through its own.
  half_wall {type, wall, box}   the wall exists only up to the box's top inside the box's columns (open above)
  landing   {type, row: v, at: stair_top}   the flight's top: its level must be n x rise within LANDING_TOL
  door      {type, wall, box, in: <opening index>}   a leaf inside an opening (never a decal on a solid wall)
  ledge     {type, wall, box, proud?}   a slab CAST INTO the wall (a shelf, a lintel's lip): built as part of the room
  post      {type, wall, box, proud?}   (R5, the missing entry of the alcove's frame: the exam's ledge and pillar were
            modelled as loose items and read 7 penetrating pairs). Its back sits inside the jambs and the wall
            (MASONRY_T behind the plane, the wall's own thickness) and it stands `proud` metres before the wall's
            inner face (PROUD unless the feature says); the gate reads it as a SOLID, never as a subject, and the
            validator accepts its back inside the wall and its ends running into a side wall (clipped to the wall's
            extent). A slab / block ITEM on that wall whose declared box lies mostly inside the feature's box IS the
            masonry (derive() links it as the feature's `item`): it is built by build_room under its own id and never
            as a loose item. The detector (masonry()) PROPOSES the pair from the spec: a back-wall item whose box lies
            inside an opening's FRAME (the jambs, the lintel, the sill) and is long and thin (a ledge: across the
            opening's top or bottom edge) or tall and thin (a post: in a jamb); the recovery loop (recover.py) turns
            a proposal into a fix card, never a silent edit.

Derived, no model (derive()): with a stairs item whose flight reaches past the back wall, the landing and the
opening that covers the flight's flank (the wall's gap E2 already leaves); a panel item on the back wall whose box
lies inside an opening is a door in it; a slab / block item inside a ledge or post feature is that masonry; and
the ALCOVE: the back wall's dark opening left of the stairs, read from
the photo along the back wall's plane: the connected pixels of the wall (not under an item's box) darker than DARK x
the wall's bright reference, joined across the boxes of the cloths hanging in front of them, are candidate regions
(the largest first); each edge of a candidate snaps to the strongest edge line within SNAP px (the sweep of
silhouette.py over the region's own extent), and the region is the alcove when at least DARK_SHARE of its visible
pixels are dark, the luminance step holds on MIN_EDGES of its four edges (its inside mean under STEP x the band
outside), it is at least MIN_SIZE, it is not itself an item's box and the darkness does not continue past the
wall's end (a beam in front of the wall does). Wall items built into its edge (a shelf at its top, a post at its
side) grow it. None found -> a question for the human (steps.ask), never a guess.

The validator (validate()) returns the rules a feature breaks, each with a fix message (the room card rejects with
the first; a build lists them as cls 'room' rows: OPENING_INVALID / LANDING_INVALID / FLANK_NEEDS_OPENING /
DOOR_NEEDS_OPENING / ITEM_OUTSIDE_ROOM). Pure maths on the room dict R (build.room_dims) and the camera; the detector
reads the photo's grey with numpy and cv2; no bpy.
"""
import numpy as np
import cv2

TYPES = ('opening', 'half_wall', 'landing', 'door', 'ledge', 'post', 'window')
MASONRY = ('ledge', 'post')  # R5: built-in masonry, a solid of the room (never a loose item, never a gate subject)
WINDOWS = ('window',)        # R5: a window of the shell (an opening with a shutter): a leaf (a thin frame) in the opening's
#                           # plane, or a closed shutter on the wall's face when no opening is given; a solid too
LEAF_T, FRAME_W, FRAME_T = 0.03, 0.04, 0.02   # m: the shutter leaf's thickness into the room, its frame's width and pride
WALLS = ('back_wall', 'left_wall', 'right_wall')
MIN_SIZE = 0.30             # m: an opening's least width and height
MIN_DEPTH, MAX_DEPTH = 0.10, 3.0    # m: a recess depth
SHALLOW = 0.6               # m: depth 'shallow' (the alcove)
LANDING_TOL = 0.10          # m: the landing's level against n x rise
WALL_TOL = 2                # px: an opening's box may stick this far out of its wall's projected extent
ALCOVE_T = 0.12             # m: the recess walls' thickness
MASONRY_T = 0.06            # m: a ledge / post is cast this deep behind the wall's plane (half the wall's thickness)
PROUD = 0.01                # m: ...and its face stands this far before the wall's inner face: FLUSH (a centimetre, so its
#                           # face is not the wall's own coplanar one); a feature's `proud` says otherwise. The exam's
#                           # expert read both its ledge and its pillar 12 cm proud as loose items (nudge -0.12), but
#                           # a post that far out meets the shimmed drum (which the photo shows touching it) and the
#                           # door leaf in the opening's plane, so cast-in means flush until a card says more (R5)
PROUD_MAX = 0.50            # m: a ledge standing further out than this is a loose item (a shelf on brackets)
MIN_MASONRY = 0.03          # m: a ledge is at least this thick, a post this wide
STRADDLE = 0.5              # of the opening's width a ledge covers, of a jamb a post's width lies in
STRADDLE_PX = 6             # px: a ledge's rows reach an opening's top or bottom edge within this
THIN = 3.0                  # a ledge is THIN times wider than tall, a post THIN times taller than wide (the detector)
# the alcove detector
MIN_PX = 300                # px: the least visible area of a candidate rectangle
REF = 75                    # percentile of the wall's visible pixels that is 'the wall' (teal is brighter than the
#                           # dark wallpaper above it; the opening's interior is darker than that again)
DARK, DARK_SHARE = 0.6, 0.4 # a pixel is dark under this share of the reference; this share of the rectangle must be
GRAD, TOL = 0.08, 2         # an edge sample: gradient >= GRAD within +-TOL px (silhouette's reading)
BAND = 4                    # px: the ring outside the box for the luminance step
MIN_BAND_PX = 20            # px: under this many visible pixels a band is hidden (items in front): no opinion
STEP, MIN_EDGES = 0.8, 2    # the inside mean under this share of the band's mean on at least this many READABLE edges
GROW = 4                    # px: a wall item this close to the region's edge, overlapping it, is built into the opening
BRIDGE = 25                 # px: masked columns (a cloth's box) between dark columns this close on both sides join the region
SNAP = 6                    # px: each edge of the region snaps to the strongest edge line within this distance
SOURCE = 'photo'
CODES = ('OPENING_INVALID', 'LANDING_INVALID', 'FLANK_NEEDS_OPENING', 'DOOR_NEEDS_OPENING', 'ITEM_OUTSIDE_ROOM',
         'ALCOVE_UNCLEAR')


def depth_m(f):
    """a feature's recess depth in metres ('shallow' -> SHALLOW, 'to_stairs' -> None: the flight's own recess)"""
    d = f.get('depth', 'shallow')
    return None if d == 'to_stairs' else SHALLOW if d == 'shallow' else float(d)


def wall_plane(cam, R, wall):
    """the wall's plane: dict(axis, plane, lo, hi (its extent along the wall, metres), z0, z1, dist (the back wall's
    distance; None for a side wall), along(u) (metres along the wall at column u, None off the wall), col(a) (the
    column of a)). back_wall: the axis is x, the extent left_wall..right_wall, every column read at the plane's
    distance; a side wall: the axis is y (depth) from FRONT to the back wall's plane, each column at its own depth."""
    from blagent.smith.build import FRONT
    top = R.get('ceiling', 3.2)
    if wall == 'back_wall':
        d = R['back']
        return dict(axis='x', plane=d, lo=R['left_wall'], hi=R['right_wall'], z0=0.0, z1=top, dist=d,
                    along=lambda u: (u - cam.vx) * d / cam.f, col=lambda a: cam.vx + a * cam.f / d)
    x = R[wall]
    dist = lambda u: abs(x) * cam.f / abs(u - cam.vx) if (u - cam.vx) * x > 0 else None   # the depth seen at u
    return dict(axis='y', plane=x, lo=FRONT, hi=R['back'], z0=0.0, z1=top, dist=None, along=dist,
                col=lambda a: cam.vx + x * cam.f / max(a, 1e-3))


def box_m(cam, R, wall, box):
    """an opening's pixel box on the wall's plane -> [a0, z0, a1, z1] along the wall (x for the back wall, the depth
    for a side wall), z0 < z1"""
    P = wall_plane(cam, R, wall)
    if P['axis'] == 'x':
        d = P['dist']
        return [P['along'](box[0]), cam.z - (box[3] - cam.vy) * d / cam.f, P['along'](box[2]), cam.z - (box[1] - cam.vy) * d / cam.f]
    d0, d1 = P['along'](box[0]) or P['lo'], P['along'](box[2]) or P['lo']
    dn = min(d0, d1)                                # the nearer column reads the top and bottom rows
    return [dn, cam.z - (box[3] - cam.vy) * dn / cam.f, max(d0, d1), cam.z - (box[1] - cam.vy) * dn / cam.f]


def landing(cam, R, lay, stairs_id):
    """the derived landing: the row of the flight's top nosing and its level n x rise (parts.stairs_layout)"""
    y = lay['d'] + (lay['n'] - 1) * lay['tread']
    z = lay['n'] * lay['h']
    return dict(type='landing', row=round(cam.pixel((lay['x0'], y, z))[1], 1), at='stair_top', stairs=stairs_id,
                z=round(z, 4), derived='stairs')


def flank_opening(cam, R, lay):
    """the derived opening that covers the flight's flank where it crosses the back wall: the wall's gap from the
    open flank at the back face (E2's split) to the right wall, floor to ceiling; its recess is the flight's own
    (depth 'to_stairs', the recess_wall at the flight's reach + RECESS_GAP)"""
    from blagent.smith.build import RECESS_GAP
    split, xr, top, b = lay['split'], R['right_wall'], R.get('ceiling', 3.2), R['back']
    u0, u1 = cam.vx + split * cam.f / b, cam.vx + xr * cam.f / b
    v0, v1 = cam.vy - (top - cam.z) * cam.f / b, cam.vy + cam.z * cam.f / b
    return dict(type='opening', wall='back_wall', box=[round(u0, 1), round(v0, 1), round(u1, 1), round(v1, 1)],
                depth='to_stairs', derived='stairs', covers=dict(x0=round(split, 4), x1=round(lay['x1'], 4),
                                                                 z1=round(lay['h'] * lay['n'], 4), reach=round(lay['reach'], 4)),
                recess_back=round(lay['reach'] + RECESS_GAP, 4))


# ---------------------------------------------------------------- built-in masonry (R5)
def masonry_m(cam, R, f, lay=None):
    """a ledge / post feature's box in metres [x0, y0, z0, x1, y1, z1]: its declared box on the wall's plane, clipped
    to the wall's extent (a ledge runs into a side wall: what lies beyond it is not built), from `proud` metres before
    the wall's inner face to MASONRY_T behind the plane (its back inside the jambs and the wall)."""
    wall = f.get('wall', 'back_wall')
    P = wall_plane(cam, R, wall)
    m = box_m(cam, R, wall, f['box'])
    end = lay['split'] if (wall == 'back_wall' and lay and lay['reach'] > R['back']) else P['hi']
    a0, a1 = max(min(m[0], m[2]), P['lo']), min(max(m[0], m[2]), end)
    z0, z1 = max(min(m[1], m[3]), P['z0']), min(max(m[1], m[3]), P['z1'])
    proud = float(f.get('proud', PROUD))
    if P['axis'] == 'x':                               # the back wall: the room lies at y < plane
        return [a0, P['plane'] - proud, z0, a1, P['plane'] + MASONRY_T, z1]
    x, sg = P['plane'], 1 if wall == 'left_wall' else -1   # a side wall: the room lies at x > plane (left) / < (right)
    lo_, hi_ = sorted((x - sg * MASONRY_T, x + sg * proud))  # from MASONRY_T behind the face to proud before it
    return [lo_, a0, z0, hi_, a1, z1]


def window_m(cam, R, f, lay=None):
    """a window feature's leaf in metres [x0, y0, z0, x1, y1, z1]: its box on the wall's plane, clipped to the wall's
    extent, LEAF_T into the room (in an opening's plane when `in` names one, else on the solid wall's face: a closed
    shutter); build_room adds the frame (FRAME_W wide, FRAME_T further proud)"""
    wall = f.get('wall', 'back_wall')
    P = wall_plane(cam, R, wall)
    m = box_m(cam, R, wall, f['box'])
    end = lay['split'] if (wall == 'back_wall' and lay and lay['reach'] > R['back']) else P['hi']
    a0, a1 = max(min(m[0], m[2]), P['lo']), min(max(m[0], m[2]), end)
    z0, z1 = max(min(m[1], m[3]), P['z0']), min(max(m[1], m[3]), P['z1'])
    if P['axis'] == 'x':
        return [a0, P['plane'] - LEAF_T, z0, a1, P['plane'], z1]
    x, sg = P['plane'], 1 if wall == 'left_wall' else -1
    lo_, hi_ = sorted((x, x + sg * LEAF_T))            # from the plane to LEAF_T into the room
    return [lo_, a0, z0, hi_, a1, z1]


def masonry_boxes(cam, R, feats, lay=None):
    """{name: box} of the built-in features (masonry, a window's leaf), named by the item they are (the feature's
    `item`) else '<type>:<k>'"""
    out = {}
    for k, f in enumerate(feats or []):
        if isinstance(f, dict) and f.get('type') in MASONRY:
            out[f.get('item') or f"{f['type']}:{k}"] = masonry_m(cam, R, f, lay)
        elif isinstance(f, dict) and f.get('type') in WINDOWS:
            out[f.get('item') or f"{f['type']}:{k}"] = window_m(cam, R, f, lay)
    return out


def masonry_items(feats):
    """the ids of the items that are built-in (a ledge / post / window feature's `item`): built by build_room, never loose"""
    return {f.get('item') for f in feats or [] if isinstance(f, dict) and f.get('type') in MASONRY + WINDOWS and f.get('item')}


# ---------------------------------------------------------------- boxes in pixels
def inside(b, box):
    """the share of pixel box b's area that lies inside pixel box box"""
    ix = max(0.0, min(b[2], box[2]) - max(b[0], box[0]))
    iy = max(0.0, min(b[3], box[3]) - max(b[1], box[1]))
    return ix * iy / max((b[2] - b[0]) * (b[3] - b[1]), 1e-9)


def _mean(a):
    return float(a.mean()) if a.size else float('nan')


def _integral(a):
    return np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1)


def _rect_sum(I, x0, y0, x1, y1):
    """the sum over the half-open rectangle [x0,x1) x [y0,y1) of an integral image (clipped to the photo)"""
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, I.shape[1] - 1), min(y1, I.shape[0] - 1)
    return float(I[y1, x1] - I[y0, x1] - I[y1, x0] + I[y0, x0]) if x1 > x0 and y1 > y0 else 0.0


# ---------------------------------------------------------------- the alcove detector
def _edges(g):
    """(|gy|, |gx|) each >= GRAD within +-TOL px: a horizontal and a vertical edge line map (Sobel / 4, the edge may
    sit this far from the line)"""
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 4
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 4
    k = np.ones((1, 2 * TOL + 1), np.uint8)
    return (cv2.dilate((np.abs(gy) >= GRAD).astype(np.uint8), k.T) > 0), (cv2.dilate((np.abs(gx) >= GRAD).astype(np.uint8), k) > 0)


def alcove(cam, g, R, items, lay=None, wall='back_wall', trace=None):
    """the dark opening region on the back wall left of the stairs, from the photo's grey g (silhouette.gray) ->
    dict(box, region (before the growth), grown (item ids), dark (the region's mean), ref, dark_share, edges=
    {top,bottom,left,right: [inside mean, outside mean, px]}, snaps (the sweep's edge per side), conf) or None.
    The region: the connected dark pixels of the wall's visible pixels (darker than DARK x the reference), joined
    across the boxes of the items hanging in front of it (a cloth splits the window it hangs in: the masked columns
    between dark columns on both sides within BRIDGE count as the region); the largest such region is the candidate;
    each of its four edges then snaps to the strongest edge line within SNAP px (the sweep over the region's own
    extent), and the luminance step is read on the snapped box. Items: the spec's; the declared boxes of the ones NOT
    on the floor are masked (what hangs in front of the wall is not the wall), and a wall item built into the
    region's edge grows it. `trace`: a list every candidate region is recorded in with why it was rejected."""
    from blagent.smith.place import decl
    P = wall_plane(cam, R, wall)
    top = R.get('ceiling', 3.2)
    end = lay['split'] if wall == 'back_wall' and lay and lay['reach'] > R['back'] else P['hi']
    dist = P['dist'] if P['dist'] else abs(P['plane'])
    ua, va = int(max(np.floor(P['col'](P['lo'])), 0)), int(max(np.floor(cam.vy - (top - cam.z) * cam.f / dist), 0))
    ub, vb = int(min(np.ceil(P['col'](end)), cam.w)), int(min(np.ceil(cam.vy + cam.z * cam.f / dist), cam.h))
    if ub - ua < 20 or vb - va < 20:
        return None
    mask = np.zeros(g.shape, np.uint8)               # everything not ON this wall stands or hangs in front of it
    hang = np.zeros(g.shape, np.uint8)               # ...of which the hanging / wall ones (a cloth splits the opening
    boxes = []                                       # it hangs in: the dark region is joined across their boxes)
    from blagent.smith.parts import PARTS
    for it in items:
        b = decl(it)
        if not b:
            continue
        on = it.get('on', 'floor')
        hanging = on != 'floor' and PARTS.get(it['kind'], {}).get('place') in ('hang', 'line')   # a cloth, a rod
        if on != wall or hanging:                    # in front of the wall: it hides the wall (and may split an opening)
            boxes.append((it['id'], [float(v) for v in b], on))
            mask[int(b[1]):int(b[3]) + 1, int(b[0]):int(b[2]) + 1] = 1
            if on != 'floor':
                hang[int(b[1]):int(b[3]) + 1, int(b[0]):int(b[2]) + 1] = 1
        else:                                        # the wall's own items (a shelf, a post) are the wall's appearance
            boxes.append((it['id'], [float(v) for v in b], wall))
    reg = np.zeros(g.shape, bool)
    reg[va:vb, ua:ub] = True
    vis = reg & (mask == 0)
    if vis.sum() < MIN_PX:
        return None
    ref = float(np.percentile(g[vis], REF))
    dark = (g < DARK * ref) & vis
    joined = (cv2.morphologyEx(dark.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((1, 2 * BRIDGE + 1), np.uint8)) > 0)
    region = (dark | (joined & (hang == 1))) & reg        # the cloths' boxes between dark columns join the region
    n, lab, st, _ = cv2.connectedComponentsWithStats(region.astype(np.uint8), 8)
    Ig, Iv, Id = _integral(np.where(vis, g, 0.0)), _integral(vis.astype(np.float32)), _integral((vis & (g < DARK * ref)).astype(np.float32))
    eh, ev = _edges(g)                              # a horizontal / vertical edge line within +-TOL px
    px = dist / cam.f                                 # metres per pixel on the plane
    best = None
    for k_ in np.argsort(-st[1:, 4]) + 1:             # the largest region first
        x, y, w, h, a = [int(v) for v in st[k_]]
        if a < MIN_PX or w < MIN_SIZE / px or h < MIN_SIZE / px:
            break
        box, snaps = [x, y, x + w - 1, y + h - 1], {}
        for _ in range(2):                            # each edge snaps to the strongest edge line within SNAP px
            x0, y0, x1, y1 = box
            for name, lo_, hi_, line_ in (('top', y0 - SNAP, y0 + SNAP + 1, 'h'), ('bottom', y1 - SNAP, y1 + SNAP + 1, 'h'),
                                          ('left', x0 - SNAP, x0 + SNAP + 1, 'v'), ('right', x1 - SNAP, x1 + SNAP + 1, 'v')):
                cand = []
                for c in range(max(lo_, va if line_ == 'h' else ua), max(min(hi_, vb if line_ == 'h' else ub), max(lo_, 0) + 1)):
                    if line_ == 'h':
                        sel = vis[c, box[0]:box[2] + 1]
                        s = (eh[c, box[0]:box[2] + 1] & sel).sum() / max(sel.sum(), 1) if sel.sum() else 0.0
                    else:
                        sel = vis[box[1]:box[3] + 1, c]
                        s = (ev[box[1]:box[3] + 1, c] & sel).sum() / max(sel.sum(), 1) if sel.sum() else 0.0
                    cand.append((s, -abs(c - (lo_ + SNAP)), c))
                if cand:
                    s, _, c = max(cand)
                    snaps[name] = [int(c), round(float(s), 3)]
                    if name == 'top':
                        box[1] = min(c, box[3] - int(MIN_SIZE / px)) if c <= box[3] else box[1]
                    elif name == 'bottom':
                        box[3] = max(c, box[1] + int(MIN_SIZE / px)) if c >= box[1] else box[3]
                    elif name == 'left':
                        box[0] = min(c, box[2] - int(MIN_SIZE / px)) if c <= box[2] else box[0]
                    else:
                        box[2] = max(c, box[0] + int(MIN_SIZE / px)) if c >= box[0] else box[2]
        u0, v0, u1, v1 = box
        nv = _rect_sum(Iv, u0, v0, u1 + 1, v1 + 1)
        rec = dict(region=[x, y, x + w - 1, y + h - 1], box=list(box), area=int(a), snaps=snaps)
        if trace is not None:
            trace.append(rec)
        if box[1] <= va + SNAP:
            rec['rejected'] = 'touches the ceiling line (a beam or the ceiling\'s shadow)'
            continue
        if nv < MIN_PX:
            rec['rejected'] = 'under MIN_PX visible pixels'
            continue
        share = _rect_sum(Id, u0, v0, u1 + 1, v1 + 1) / nv
        rec['dark_share'] = round(share, 3)
        if share < DARK_SHARE:
            rec['rejected'] = f'dark share {share:.2f} under {DARK_SHARE}'
            continue
        inn = _rect_sum(Ig, u0, v0, u1 + 1, v1 + 1) / nv
        edges, ok, read = {}, 0, 0
        for name, (ex0, ey0, ex1, ey1) in (('top', (u0, v0 - BAND, u1 + 1, v0)), ('bottom', (u0, v1 + 1, u1 + 1, v1 + 1 + BAND)),
                                           ('left', (u0 - BAND, v0, u0, v1 + 1)), ('right', (u1 + 1, v0, u1 + 1 + BAND, v1 + 1))):
            m = _rect_sum(Iv, ex0, ey0, ex1, ey1)
            out_ = _rect_sum(Ig, ex0, ey0, ex1, ey1) / m if m > MIN_BAND_PX else None
            edges[name] = [round(inn, 4), round(out_, 4) if out_ is not None else None, int(m)]
            if out_ is not None:                    # a hidden edge (items in front of it) says nothing: no opinion
                read += 1
                if inn <= STEP * out_:
                    ok += 1
        rec['edges'], rec['ok'] = edges, ok
        if ok < MIN_EDGES or read < MIN_EDGES:
            rec['rejected'] = f'luminance step on {ok} of {read} readable edges'
            continue
        best = dict(box=box, ok=ok, share=round(share, 3), edges=edges, n=int(nv), dark=round(inn, 4), snaps=snaps,
                    comps=int(n - 1))
        break
    if best is None:
        return None
    box = list(best['box'])
    if any(inside(box, b) >= 0.5 and inside(b, box) >= 0.5 for _, b, _ in boxes):
        if trace is not None:
            trace[-1]['rejected'] = 'an item box'
        return None                               # it is an item (a dark drum), not an opening
    band = g[box[1]:box[3] + 1, min(ub + 2, cam.w - 1):min(ub + 12, cam.w)]
    if band.size and _mean(band) < DARK * ref:
        if trace is not None:
            trace[-1]['rejected'] = 'continues past the wall end'
        return None                               # a beam in front of the wall continues past the wall's end
    out = dict(box=box, region=list(box), grown=[], dark=best['dark'], ref=round(ref, 4), dark_share=best['share'],
               edges=best['edges'], area=best['n'], snaps=best['snaps'], ok=best['ok'], comps=best['comps'], open_edges=[])
    inn = best['dark']
    for name in ('left', 'right', 'bottom', 'top'):      # darkness continues past the edge (a readable band, no step):
        e = best['edges'][name]                          # the recess may run on there behind what hides it: recorded
        if e[1] is not None and inn > STEP * e[1]:       # as evidence, the box stays what the photo shows (never the
            out['open_edges'].append(name)               # top: a lintel carries the wall)
    for _ in range(2):                            # a wall item built into an edge grows the opening ACROSS that edge
        for n_, b, on in boxes:                   # only (a shelf at its top moves the top edge over the shelf): the
            if n_ in out['grown'] or on != wall:  # opening's width along the edge is what the photo shows, no more
                continue
            k_ = PARTS.get(next((i['kind'] for i in items if i['id'] == n_), ''), {})
            if k_.get('place') in ('hang', 'line'):   # a cloth hanging in front of the edge is not the wall's structure
                continue
            over_h = min(b[2], box[2]) - max(b[0], box[0]) >= 0.5 * (b[2] - b[0])
            over_v = min(b[3], box[3]) - max(b[1], box[1]) >= 0.5 * (b[3] - b[1])
            if over_h and abs(b[3] - box[1]) <= GROW and b[1] < box[1]:
                box[1] = int(b[1])
                out['grown'].append(n_)
            elif over_h and abs(b[1] - box[3]) <= GROW and b[3] > box[3]:
                box[3] = int(b[3])
                out['grown'].append(n_)
            elif over_v and abs(b[2] - box[0]) <= GROW and b[0] < box[0]:
                box[0] = int(b[0])
                out['grown'].append(n_)
            elif over_v and abs(b[0] - box[2]) <= GROW and b[2] > box[2]:
                box[2] = int(b[2])
                out['grown'].append(n_)
    out['box'] = [int(max(box[0], ua)), int(max(box[1], va)), int(min(box[2], ub - 1)), int(min(box[3], vb - 1))]
    out['conf'] = round(min(1.0, 0.2 * best['ok'] + best['share']), 3)
    return out


# ---------------------------------------------------------------- masonry proposals (R5)
def wall_cols(cam, R, wall, lay=None):
    """the wall's projected columns at its plane: (ua, ub) = its extent lo..hi along the wall (the back wall ends at
    the stair split when a flight passes through it)"""
    P = wall_plane(cam, R, wall)
    end = lay['split'] if (wall == 'back_wall' and lay and lay['reach'] > R['back']) else P['hi']
    return P['col'](P['lo']), P['col'](end)


def masonry(cam, R, feats, items, lay=None):
    """R5, the detector's PROPOSALS: the back-wall items that are built-in masonry -> [dict(type, wall, box, item,
    proud, conf, why, opening)]. A slab or a block on the back wall (never a panel: that is a door's; never an item a
    feature already holds) whose declared box lies inside an opening's FRAME (the jambs, the lintel, the sill):
      a LEDGE  runs across the opening's top or bottom edge (that edge row lies within the box's rows, +-STRADDLE_PX)
               over at least STRADDLE of the opening's width, and is THIN times wider than tall (it may run on into
               a jamb or a side wall: its ends are clipped to the wall when built);
      a POST   stands in a jamb (at least STRADDLE of its width between the opening's side and the wall's end) over
               at least STRADDLE of the opening's height, and is THIN times taller than wide.
    proud = PROUD (cast in: flush; the card may be answered with more); conf = how much of the frame the item fills.
    The recovery loop (recover.py) turns each proposal into a fix card: a proposal never edits the spec by itself."""
    from blagent.smith.place import decl
    ua, ub = wall_cols(cam, R, 'back_wall', lay)
    have = masonry_items(feats)
    opens = [(k, [float(v) for v in f['box']]) for k, f in enumerate(feats)
             if isinstance(f, dict) and f.get('type') == 'opening' and f.get('wall', 'back_wall') == 'back_wall']
    out = []
    for it in items:
        b = decl(it)
        if (not b or it.get('on') != 'back_wall' or it['kind'] not in ('slab', 'block') or it['id'] in have
                or any(f.get('type') == 'door' and f.get('item') == it['id'] for f in feats)):
            continue
        b = [float(v) for v in b]
        w, h = b[2] - b[0], b[3] - b[1]
        hits = []
        for k, o in opens:
            ow, oh = o[2] - o[0], o[3] - o[1]
            cover = max(0.0, min(b[2], o[2]) - max(b[0], o[0])) / max(ow, 1e-9)      # of the opening's width
            rows = max(0.0, min(b[3], o[3]) - max(b[1], o[1])) / max(oh, 1e-9)        # of the opening's height
            jl0 = max([x[2] for _, x in opens if x[2] <= o[0]] + [ua])                  # the jambs: the wall between
            jr1 = min([x[0] for _, x in opens if x[0] >= o[2]] + [ub])                 # this opening and its neighbours
            jl = max(0.0, min(b[2], o[0]) - max(b[0], jl0)) / max(w, 1e-9)             # of the item's width, in a jamb
            jr = max(0.0, min(b[2], jr1) - max(b[0], o[2])) / max(w, 1e-9)
            edge = next((e for e in (o[1], o[3]) if b[1] - STRADDLE_PX <= e <= b[3] + STRADDLE_PX), None)
            if cover >= STRADDLE and edge is not None and w >= THIN * h:
                hits.append((0.0, dict(type='ledge', wall='back_wall', box=[int(round(v)) for v in b], item=it['id'],
                                       proud=PROUD, conf=round(min(0.9, 0.4 + cover / 2), 2),
                                       opening=k, why=f'its box runs across the {"top" if edge == o[1] else "bottom"} edge of '
                                       f'opening {k} (row {edge:.0f}) over {cover:.0%} of its width and is {w / max(h, 1e-9):.0f} x '
                                       'wider than tall')))
            elif max(jl, jr) >= STRADDLE and rows >= STRADDLE and h >= THIN * w:
                side, jw = ('left', o[0] - jl0) if jl >= jr else ('right', jr1 - o[2])
                hits.append((jw, dict(type='post', wall='back_wall', box=[int(round(v)) for v in b], item=it['id'],
                                      proud=PROUD, conf=round(min(0.9, 0.4 + max(jl, jr) / 2), 2),
                                      opening=k, why=f'its box stands in the {side} jamb of opening {k} ({max(jl, jr):.0%} of its '
                                      f'width, the jamb is {jw:.0f} px wide) over {rows:.0%} of the opening\'s height and is '
                                      f'{h / max(w, 1e-9):.0f} x taller than wide')))
        if hits:                                       # the narrowest jamb / the first opening names it
            out.append(min(hits, key=lambda x: x[0])[1])
    return out


def derive(cam, R, spec, lay, g=None):
    """the harness-derived features of a spec (no model): the spec's own features, then [landing, flank opening]
    when a flight reaches past the back wall, the alcove opening when the photo (grey g) shows one (else a question
    for the human: the second return value), and a door per panel item on the back wall inside an opening."""
    from blagent.smith.place import decl
    items = spec['items']
    st = next((it for it in items if it['kind'] == 'stairs'), None)
    feats, q = [dict(f) for f in spec['room'].get('features') or []], None
    declared = list(feats)                             # the card's own features (before any derived ones)
    if lay and st and lay['reach'] > R['back'] and not any(f.get('type') == 'landing' for f in feats):
        feats.append(landing(cam, R, lay, st['id']))
    if lay and lay['reach'] > R['back'] and not any(f.get('type') == 'opening' and f.get('derived') == 'stairs' for f in feats):
        feats.append(flank_opening(cam, R, lay))
    has_back_open = any(f.get('type') == 'opening' and f.get('wall', 'back_wall') == 'back_wall' for f in declared)
    if g is not None:
        # only a declared back-wall opening answers the alcove question; ledge/post masonry on back_wall never blocks
        # the photo detector (c1073ec skipped it on any back_wall feature and lost the exam alcove)
        a = alcove(cam, g, R, items, lay) if not has_back_open else None
        covering = []
        if a is None and not has_back_open:
            # 26 Dec 2026 (owner, shown the question again: "it should not ask again"): cloths declared on the back
            # wall may hang OVER the opening (the exam's two torn saree pieces). The detector masks whatever hangs on
            # the wall, so once it is asked of the wall without the declared cloths; what it finds is kept with a
            # record of what covered it, and no question is raised.
            covering = [it for it in items if it.get('on') == 'back_wall' and it.get('kind') == 'cloth']
            if covering:
                a = alcove(cam, g, R, [it for it in items if it not in covering], lay)
        if a:
            feats.append(dict(type='opening', wall='back_wall', box=list(a['box']), depth='shallow', derived='photo',
                              region=a['region'], grown=a['grown'], dark=a['dark'], ref=a['ref'], dark_share=a['dark_share'],
                              edges=a['edges'], conf=a['conf'], open_edges=a['open_edges'], snaps=a['snaps'],
                              **(dict(covered_by=[it['id'] for it in covering]) if covering else {})))
        elif not has_back_open and not any(f.get('wall') in ('left_wall', 'right_wall') for f in declared):
            # a room whose card already declares a side-wall window / opening has answered this question already:
            # side-wall features are read on their own wall's plane and never produce ALCOVE_UNCLEAR (26 Dec)
            q = dict(step='room', feature='alcove', q='Is there an opening or a recess in the back wall left of the '
                  'stairs (a window, an alcove, a doorway)? If so, point at its four edges as a box [u0,v0,u1,v1] and '
                  'add it to "features"; if not, reply "none".')
    for it in items:                                   # a panel on the back wall inside an opening is a door in it
        if it['kind'] != 'panel' or it.get('on') != 'back_wall' or 'box' not in it:
            continue
        if any(f.get('type') == 'door' and f.get('item') == it['id'] for f in feats):
            continue
        for i, f in enumerate(feats):
            if f.get('type') == 'opening' and f.get('wall', 'back_wall') == 'back_wall' and inside(it['box'], f['box']) >= 0.5:
                feats.append(dict(type='door', wall='back_wall', box=list(it['box']), in_=i, item=it['id'], derived='item'))
                break
    for f in feats:                                    # R5: a slab / block item inside a ledge or post IS that masonry
        if not (isinstance(f, dict) and f.get('type') in MASONRY + WINDOWS and not f.get('item')):   # (a rod / panel: a window's)
            continue
        wall = f.get('wall', 'back_wall')
        kinds = ('rod', 'panel', 'slab') if f['type'] in WINDOWS else ('slab', 'block')
        for it in items:
            d = decl(it) if it['kind'] in kinds and it.get('on', 'floor') == wall else None
            if (d and inside([float(v) for v in d], [float(v) for v in f['box']]) >= 0.5
                    and it['id'] not in masonry_items(feats)):
                f['item'], f['derived'] = it['id'], f.get('derived') or 'item'
                break
    return feats, q


# ---------------------------------------------------------------- the validator
def inside_wall(cam, R, wall, box):
    """the opening's pixel box inside the wall's projected extent (WALL_TOL px of slack): the back wall's columns are
    its corners'; a side wall's columns lie on its side of the vanishing point, no further than the back corner"""
    P = wall_plane(cam, R, wall)
    if P['axis'] == 'x':
        lo, hi = P['col'](P['lo']), P['col'](P['hi'])
        return box[0] >= lo - WALL_TOL and box[2] <= hi + WALL_TOL
    x = P['plane']
    far = cam.vx + x * cam.f / P['hi']
    return ((box[0] - cam.vx) * x > 0 and (box[2] - cam.vx) * x > 0
            and (box[0] >= far - WALL_TOL if x > 0 else box[2] <= far + WALL_TOL))


def validate(cam, R, feats, items=(), lay=None, defer=False):
    """the rules each feature must hold -> [dict(code, feature, value, bar, msg)]. The room card raises with the
    first message (defer=True: the rules that need the items, checked again at the build, wait for them); a build
    lists them as cls 'room' rows (feature_rows)."""
    from blagent.smith.place import decl
    out, opens = [], []
    for i, f in enumerate(feats):
        if not isinstance(f, dict):
            out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0, msg=f'features[{i}] must be an object'))
            continue
        t = f.get('type')
        if t not in TYPES:
            out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                            msg=f'features[{i}]: type {t!r} is not one of {TYPES}'))
            continue
        if t in ('opening', 'half_wall', 'door', 'ledge', 'post', 'window') and f.get('wall', 'back_wall') not in WALLS:
            out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                            msg=f'features[{i}]: wall {f.get("wall")!r} is not one of {WALLS}'))
            continue
        if t in WINDOWS:                              # R5: a window (a shutter leaf) accepted like a door
            b = f.get('box')
            if not (isinstance(b, list) and len(b) == 4
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in b) and b[0] < b[2] and b[1] < b[3]):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: box must be [left,top,right,bottom] with left<right and top<bottom'))
                continue
            wall = f.get('wall', 'back_wall')
            m = box_m(cam, R, wall, b)
            w, h = m[2] - m[0], m[3] - m[1]
            if min(w, h) < MIN_SIZE:
                out.append(dict(code='OPENING_INVALID', feature=i, value=round(MIN_SIZE - min(w, h), 4), bar=MIN_SIZE,
                                msg=f'features[{i}]: the window is {w:.2f} x {h:.2f} m on the {wall}; it is at least '
                                    f'{MIN_SIZE} x {MIN_SIZE} m. Re-point its box, or drop the feature.'))
            if not inside_wall(cam, R, wall, b):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: the window leaves the {wall}: its box must lie on that wall'))
            k = f.get('in', f.get('in_'))
            if k is not None and not (isinstance(k, int) and 0 <= k < len(feats) and isinstance(feats[k], dict)
                                      and feats[k].get('type') == 'opening'):
                out.append(dict(code='DOOR_NEEDS_OPENING', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: "in" must be the index of the opening the shutter sits in, or absent '
                                    '(a closed shutter on the wall)'))
            continue
        if t in MASONRY:                               # R5: a ledge / post cast into the wall
            b = f.get('box')
            if not (isinstance(b, list) and len(b) == 4
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in b) and b[0] < b[2] and b[1] < b[3]):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: box must be [left,top,right,bottom] with left<right and top<bottom'))
                continue
            wall = f.get('wall', 'back_wall')
            m = box_m(cam, R, wall, b)
            w, h = m[2] - m[0], m[3] - m[1]
            proud = f.get('proud', PROUD)
            if not (isinstance(proud, (int, float)) and not isinstance(proud, bool) and 0 <= proud <= PROUD_MAX):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: proud {proud!r} must be 0..{PROUD_MAX} m (how far the {t} stands '
                                    'before the wall\'s face; its back is cast into the wall)'))
                continue
            if min(w, h) < MIN_MASONRY:
                out.append(dict(code='OPENING_INVALID', feature=i, value=round(MIN_MASONRY - min(w, h), 4), bar=MIN_MASONRY,
                                msg=f'features[{i}]: the {t} is {w:.2f} x {h:.2f} m on the {wall}; it is at least '
                                    f'{MIN_MASONRY} m thick. Re-point its box, or drop the feature.'))
            if (t == 'ledge' and w < h) or (t == 'post' and h < w):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: a ledge is wider than tall, a post taller than wide ({w:.2f} x '
                                    f'{h:.2f} m here). Swap the type or re-point the box.'))
            if wall == 'back_wall':                    # its ends may run into a side wall (clipped when built)
                ua, ub = wall_cols(cam, R, wall, lay)
                off = min(b[2], ub) - max(b[0], ua) <= -WALL_TOL
            else:
                off = not inside_wall(cam, R, wall, b)
            if off:
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: the {t} lies off the {wall}. Re-point its box on that wall.'))
            continue                                   # its back sits inside the wall and the jambs: accepted
        if t in ('opening', 'half_wall'):
            b = f.get('box')
            if not (isinstance(b, list) and len(b) == 4
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in b) and b[0] < b[2] and b[1] < b[3]):
                out.append(dict(code='OPENING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: box must be [left,top,right,bottom] with left<right and top<bottom'))
                continue
            wall = f.get('wall', 'back_wall')
            m = box_m(cam, R, wall, b)
            w, h = m[2] - m[0], m[3] - m[1]
            if not inside_wall(cam, R, wall, b):
                out.append(dict(code='OPENING_INVALID', feature=i, value=round(max(w, h), 4), bar=0.0,
                                msg=f'features[{i}]: the {t} leaves the {wall}: its box must lie on that wall (the back '
                                    f'wall spans columns {cam.vx + R["left_wall"] * cam.f / R["back"]:.0f}..'
                                    f'{cam.vx + R["right_wall"] * cam.f / R["back"]:.0f} at the horizon)'))
            if t == 'half_wall':
                continue
            d = depth_m(f)
            if d is not None and not MIN_DEPTH <= d <= MAX_DEPTH:
                out.append(dict(code='OPENING_INVALID', feature=i, value=round(abs(d - SHALLOW), 4), bar=0.0,
                                msg=f'features[{i}]: recess depth {d:.2f} m is outside {MIN_DEPTH}..{MAX_DEPTH} m'))
            if w < MIN_SIZE or h < MIN_SIZE:
                out.append(dict(code='OPENING_INVALID', feature=i, value=round(MIN_SIZE - min(w, h), 4), bar=MIN_SIZE,
                                msg=f'features[{i}]: the opening is {w:.2f} x {h:.2f} m on the {wall}; an opening is at '
                                    f'least {MIN_SIZE} x {MIN_SIZE} m. Re-point its box, or drop the feature.'))
            for j, (gi, gm) in enumerate(opens):
                if gm[4] == wall and min(m[2], gm[2]) - max(m[0], gm[0]) > 0 and min(m[3], gm[3]) - max(m[1], gm[1]) > 0:
                    ov = max(0.0, min(min(m[2], gm[2]) - max(m[0], gm[0]), min(m[3], gm[3]) - max(m[1], gm[1])))
                    out.append(dict(code='OPENING_INVALID', feature=i, value=round(ov, 4), bar=0.0,
                                    msg=f'features[{i}] overlaps features[{gi}]: two openings cannot share wall'))
            opens.append((i, [m[0], m[1], m[2], m[3], wall, d or 0.0]))
        elif t == 'landing':
            if lay is None:
                if not defer:
                    out.append(dict(code='LANDING_INVALID', feature=i, value=1.0, bar=0.0,
                                    msg=f'features[{i}]: a landing needs a stairs item'))
                continue
            v = f.get('row')
            if not isinstance(v, (int, float)):
                out.append(dict(code='LANDING_INVALID', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: landing needs its row (the flight\'s top edge)'))
                continue
            if f.get('at', 'stair_top') == 'stair_top':
                d = lay['d'] + (lay['n'] - 1) * lay['tread']
                z = cam.z - (v - cam.vy) * d / cam.f
                dz = abs(z - lay['n'] * lay['h'])
                if dz > LANDING_TOL:
                    out.append(dict(code='LANDING_INVALID', feature=i, value=round(dz, 4), bar=LANDING_TOL,
                                    msg=f'features[{i}]: the landing at row {v:.0f} is z {z:.2f} m, but {lay["n"]} steps of '
                                        f'{lay["h"]:.3f} m rise top at {lay["n"] * lay["h"]:.2f} m (off by {dz:.2f} m, allowed '
                                        f'{LANDING_TOL}). Re-point the landing row or the stairs box.'))
        elif t == 'door':
            k = f.get('in', f.get('in_'))
            if not (isinstance(k, int) and 0 <= k < len(feats) and isinstance(feats[k], dict) and feats[k].get('type') == 'opening'):
                out.append(dict(code='DOOR_NEEDS_OPENING', feature=i, value=1.0, bar=0.0,
                                msg=f'features[{i}]: a door needs an opening: set "in" to the index of its opening '
                                    '(add the opening first)'))
    if lay and lay['reach'] > R['back']:              # a flight reaching past the back wall needs an opening over its flank
        split, back = lay['split'], R['back']
        k = min(lay['n'], int((back + 0.06 - lay['d']) // lay['tread']) + 1)
        need = [split, 0.0, lay['x1'], lay['h'] * k]
        if not any(m[4] == 'back_wall' and m[0] <= need[0] + 0.01 and m[2] >= need[2] - 0.01 and m[1] <= 0.01
                   and m[3] >= need[3] - 0.01 for _, m in opens):
            out.append(dict(code='FLANK_NEEDS_OPENING', feature=None, value=round(lay['reach'] - back, 4), bar=0.0,
                            msg=f'the stairs reach {lay["reach"] - back:.2f} m past the back wall: the wall needs an opening '
                                f'over the flight (columns {cam.vx + split * cam.f / back:.0f}..{cam.vx + lay["x1"] * cam.f / back:.0f}, '
                                f'from the floor up to row {cam.vy - (need[3] - cam.z) * cam.f / back:.0f}). Add it to "features".'))
    for it in items:                                  # every floor item stays inside room + openings
        if it.get('on', 'floor') != 'floor' or 'box' not in it:
            continue
        b = decl(it)
        d = cam.floor_depth(b[3])
        x0, x1 = (b[0] - cam.vx) * d / cam.f, (b[2] - cam.vx) * d / cam.f
        miss = max(R['left_wall'] - x0, x1 - R['right_wall'], 0.0)
        in_open = [m for _, m in opens if m[1] <= 0.01 and (
            (m[4] == 'back_wall' and m[0] <= x0 + 0.01 and m[2] >= x1 - 0.01 and d <= R['back'] + m[5] + 0.01)
            or (m[4] != 'back_wall' and m[0] <= d and m[2] >= d))]
        if miss > 0.01 and not in_open:
            out.append(dict(code='ITEM_OUTSIDE_ROOM', feature=None, item=it['id'], value=round(miss, 4), bar=0.01,
                            msg=f'{it["id"]} stands {miss:.2f} m through a side wall as pointed (the walls are at x '
                                f'{R["left_wall"]:+.2f} and {R["right_wall"]:+.2f}): re-point its box, or give that wall an '
                                'opening it stands in.'))
    return out


# ---------------------------------------------------------------- the cut walls
def cut(cam, R, feats, lay=None):
    """the walls with their openings removed -> {wall: dict(plane, axis, lo, hi, z0, z1, pieces=[[a0,z0,a1,z1],...],
    openings=[[a0,z0,a1,z1,depth],...], gaps=[...] (a half wall's open top))}. a is x on the back wall and the depth
    on a side wall. A wall with no opening is one piece. The back wall's piece is the one build_room builds (left of
    the stair split, E2); depth None ('to_stairs') is the flight's own recess and gets no alcove walls."""
    from blagent.smith.build import FRONT
    out = {}
    for wall in WALLS:
        P = wall_plane(cam, R, wall)
        lo, hi = ((R['left_wall'], lay['split'] if lay and lay['reach'] > R['back'] else R['right_wall'])
                  if wall == 'back_wall' else (FRONT, R['back']))
        rects = []
        for f in feats:
            if not isinstance(f, dict) or f.get('wall', 'back_wall') != wall or f.get('type') not in ('opening', 'half_wall'):
                continue
            m = box_m(cam, R, wall, f['box'])
            m = [min(m[0], m[2]), min(m[1], m[3]), max(m[0], m[2]), max(m[1], m[3])]
            if f['type'] == 'opening':
                rects.append([max(m[0], lo), max(m[1], P['z0']), min(m[2], hi), min(m[3], P['z1']), depth_m(f)])
            else:
                rects.append([max(m[0], lo), max(m[1], P['z0']), min(m[2], hi), P['z1'], None])   # open above a half wall
        rects = [r for r in rects if r[2] - r[0] > 1e-6 and r[3] - r[1] > 1e-6]
        for r in rects:                                # an edge within a centimetre of the wall's end reaches it
            for i, end in ((0, lo), (2, hi)):
                if abs(r[i] - end) < 0.01:
                    r[i] = end
            for i, end in ((1, P['z0']), (3, P['z1'])):
                if abs(r[i] - end) < 0.01:
                    r[i] = end
        xs = sorted({lo, hi} | {r[0] for r in rects} | {r[2] for r in rects})
        pieces = []
        for a, b in zip(xs, xs[1:]):
            gaps = sorted([r[1], r[3]] for r in rects if r[0] <= a + 1e-9 and r[2] >= b - 1e-9)
            z = P['z0']
            for g0, g1 in gaps + [[P['z1'], P['z1']]]:
                if g0 - z > 1e-6:
                    pieces.append([a, z, b, g0])
                z = max(z, g1)
        out[wall] = dict(plane=P['plane'], axis=P['axis'], lo=lo, hi=hi, z0=P['z0'], z1=P['z1'], pieces=pieces,
                         openings=[r for r in rects if r[4] is not None], gaps=[r for r in rects if r[4] is None])
    return out


def alcove_walls(C):
    """the recess behind the back wall's shallow openings: [(name, box)] with box = [x0, y0, z0, x1, y1, z1]: its
    BACK wall (ALCOVE_T thick at back + depth, reaching T past each jamb); the jambs, lintel and sill of the cut wall
    are the recess's other sides already (half-spaces running back from the plane)"""
    T = ALCOVE_T
    out = []
    for k, (x0, z0, x1, z1, d) in enumerate(C['back_wall']['openings']):
        if not d:
            continue
        b = C['back_wall']['plane']
        out.append((f'alcove:{k}:back', [x0 - T, b + d, z0, x1 + T, b + d + T, z1]))
    return out


def alcove_boxes(C):
    """the same walls grouped per opening: [[box, box, box], ...] (the gate's 'alcove' prisms, build_room's objects)"""
    W, out, seen = alcove_walls(C), [], set()
    for name, b in W:
        k = name.split(':')[1]
        if k not in seen:
            seen.add(k)
            out.append([])
        out[-1].append(b)
    return out


def feature_rows(rows, q=None):
    """the validator's rules and the alcove question as gates.Failure rows (cls 'room', item = the feature, the item
    or the surface): the rules with value and bar (source 'spec'); a missing alcove is ALCOVE_UNCLEAR at conf 0.3
    (asked, never guessed; source 'photo')."""
    from blagent.smith import gates
    out = []
    for r in rows:
        item = r.get('item') or (f"features[{r['feature']}]" if r.get('feature') is not None else 'back_wall')
        out.append(gates.Failure('room', item, r['code'], r['value'], r['bar'], 1.0,
                                 dict(against=r.get('item') or 'room', source='spec', feature=r.get('feature'),
                                      note=r['msg'])).report())
    if q:
        out.append(gates.Failure('room', 'back_wall', 'ALCOVE_UNCLEAR', 0.0, 0.0, 0.3,
                                 dict(against='back_wall', source=SOURCE, method='luminance_step', note=q['q'])).report())
    return out


def line(feats, q=None):
    """one line for do_build and the exam: each feature, the derived ones marked"""
    if not feats and not q:
        return 'features: none'
    ps = []
    for f in feats:
        tag = {'opening': f"opening {f.get('wall', 'back_wall')} {f.get('box')} depth {f.get('depth', 'shallow')}",
               'half_wall': f"half_wall {f.get('wall', 'back_wall')} {f.get('box')}",
               'landing': f"landing row {f.get('row')} at {f.get('at', 'stair_top')}",
               'door': f"door {f.get('item', '')} in opening {f.get('in', f.get('in_'))}",
               'ledge': f"ledge {f.get('wall', 'back_wall')} {f.get('box')} proud {f.get('proud', PROUD)}",
               'post': f"post {f.get('wall', 'back_wall')} {f.get('box')} proud {f.get('proud', PROUD)}",
               'window': f"window {f.get('wall', 'back_wall')} {f.get('box')} in {f.get('in', f.get('in_'))}"}.get(f.get('type'), str(f)[:40])
        ps.append(tag + (f" ({f['derived']})" if isinstance(f, dict) and f.get('derived') else ''))
    if q:
        ps.append('alcove unclear: asked')
    return 'features: ' + '; '.join(ps)
