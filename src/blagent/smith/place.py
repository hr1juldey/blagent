"""R2 (docs/design/RECOVERY_DESIGN_2026-12-26.md, Q1 Placement): the placement solver, a port of the design's prototype
(docs/design/proto/place.py + exam_place.py) onto the real Camera, parts.stairs_layout, the room dict R and the gate's
own solids (gates.solids), so the solver and the gate read ONE world. Pure maths on the spec: nothing in Blender is
evaluated (gates.solids lazily imports build for two room constants, so bpy loads and stays idle). full_build runs
solve() BEFORE the first build: every item it can place gets it['place'] = dict(d, z, t, x?, tag, cost) and the builders
obey it (parts.frame, parts.thick); an item without 'place' is built exactly as before (F8: test_snap_policy pins
that build). One ANALYTIC BOX PER PRIMITIVE (F4): Obj.box/cone/tube/blob/add and the recording Rec below share these
functions, so the solver's candidate boxes, the builders' recorded boxes and the gate's 'prim' source are the same.

The maths (the prototype's, kept):
  supports(v1)   the horizontal planes a bottom row can rest on: the floor and one plane per tread; a plane must be
                 able to show at that row, err = |row(z, nearest depth on the plane) - v1| <= TAU_PX, a tread needs x
                 overlap with the flight, the floor INSIDE the flight is not a support; the +-8 px band is the depth
                 range on that plane.
  relation       how a child declared on=<item> touches it: inside (a rod or bristles in a bucket/barrel, or a child sunk
                 > 8 px into the container's top), atop (bottom within max(8 px, 15 % of the parent) of its top), else
                 in_front.
  variants       each with a cost: floor/tread 25 depths in the band x thickness {1, .75, .5, .35}, cost (err/8)^2 +
                 .5(1-t); atop 21 depths across the parent, bottom = parent top; side wall protrusion p in a prior list,
                 cost |p - .2|; cloth on a side wall 1..3 cm inside the wall's plane (R5; the port's 0.72 x wall put the
                 exam's dark_cloth behind the back wall once the wall had moved); back wall thinned, pushed
                 back to the wall - SKIN, then 4 cm steps towards the camera; a shim when the
                 floor band fails: bottom at z in (1, 10] cm against the back wall, cost 1 + z + .5(1-t); a HANG when the top pierces the ceiling:
                 the depth (back wall) or plane x (side wall) where the top row meets the ceiling. Candidates are built
                 through the real builder on a Rec (so a compound part's boxes are its own), seated so the bottom sits
                 on the support and a back face touches what it should, and dropped when their 8-corner projection
                 loses the pointed box (IoU < min(.55, pointed IoU - .02)).
  choose         the cheapest variant that enters no wall half-space (metres beyond the plane, F5), no tread prism and
                 no placed item by more than SKIN; none -> NO_FIT with the least penetration any variant reached.
  order          floor (large first), wall, children, hanging; a child of an unplaced parent is BLOCKED_BY, not judged.
  shared_cause   >= 3 floor items needing one side wall moved the same way (spread <= 0.2 m) -> ONE room failure.

Findings (gates.Failure rows, cls 'placement', source 'prim'; the recovery loop, R5, routes them through HINTS):
  NO_FIT      no candidate clears the solids: value = the least worst penetration (m), evidence blockers {name: m}
  NO_SUPPORT  no floor or tread within 8 px of the bottom row: value = the vertical miss at the nearest plane (m)
  BLOCKED_BY  the parent is unplaced: the parent's value and code
  SHIMMED     placed on a shim: value = the shim height (m), conf 0.4 (asks: is it standing on something?)
  AMBIGUOUS   two supports within TIE_PX: placed on the cheaper one, conf 0.4; value = their height difference (m)
  WALL_MUST_MOVE (cls 'room', item = the surface): shared_cause's move (m).
Items left unplaced keep the pointed geometry; the gate then reports their penetrations itself.
"""
import math
from blagent.smith import gates

SKIN = gates.SKIN            # m: penetration allowed = the gate's bar
TAU_PX = 8                   # px: how far a support may move the item's bottom row from the pointed row
PUSH_MAX = 0.12              # m: the farthest a candidate may be shoved to a collision-free pose (a bigger move is a
                             # NO_FIT, not a nudge) (26 Dec: the cheap collision prevention)
PUSH_COST = 0.35             # the solver's cost penalty for a pushed pose
CORD_MAX = 0.25              # m: an item whose top stops this close under the ceiling hangs from it on a cord
PULL = (1.0, 1.15, 1.3, 1.5)  # a side-wall cloth spanning past the back wall is pulled along its wall by need x these
PULL_MAX = 0.6               # m: a longer pull is a pointing that cannot be true (the far corner near the vanishing
                             # column): NO_FIT, so the anchor card asks (R5), never a cloth silently metres from its place
                             # (26 Dec audit: dark_cloth pulled 2.14 m, drawn over the wall and took its colour)
SLIDE_X = (0.02, -0.02, 0.03, -0.03, 0.05, -0.05, 0.08, -0.08, 0.12, -0.12, 0.18, -0.18, 0.25, -0.25)   # m: a wall cloth or rod slides along its wall, the least that clears
WALL_OFF2 = (0.05, 0.07, 0.09)   # m: a second line off a side wall, for a cloth that cannot hang flush beside another
TIE_PX = 4                   # px: two supports closer than this are ambiguous
CONTAINERS = ('bucket', 'barrel')
UNTHINNABLE = ('bucket', 'barrel', 'bulb', 'cloth', 'sheet', 'bristles')   # a cone, a panel, a bunch: the builder
#                                                              cannot thin it, so the solver tries t = 1 only
WALL_P = (.3, .25, .35, .2, .4, .15, .45, .12, .08)          # side-wall protrusion priors, cheapest .2
WALL_P0 = 0.2
WALL_OFF = (0.01, 0.02, 0.03)                              # m: a cloth on a side wall hangs this far INSIDE the wall's
#                                                              # plane (R5, the owner's rule: ON the wall, never a fraction
#                                                              # of its x; the port's 0.72 x wall put the exam's dark_cloth
#                                                              # 1.5 m behind the back wall once the wall had moved)
DEPTHS, ATOP = 25, 21
BACK_STEPS, BACK_STEP = 6, 0.04
SHIM_MIN, SHIM_MAX = 0.01, 0.10
HANG_COST = 0.5
ALCOVE_STEP, ALCOVE_STEPS = 0.04, 15  # m: a back-wall item inside a shallow opening steps on into the recess (0.6 m)
INSIDE_SHARE = 0.5           # of an item's declared box inside an opening's box: it may stand in the recess (R4)
IOU_MIN, IOU_SLACK = 0.55, 0.02
CONTACT = gates.CONTACT   # m: a declared attachment (it['attached'], R5) may touch its solid this far
ATTACH_READ = ('stands_in', 'hangs_from', 'leans_on')   # kept for the tests: the relations R5 read like "on"
ATTACH_REL = ('stands_in', 'hangs_from', 'leans_on', 'rests_on', 'in_front_of')   # R6: every typed relation is read
REL_OF = dict(stands_in='inside', rests_on='atop', hangs_from='hang', in_front_of='in_front')   # -> the relation used
WALL_OFF_MAX = 0.10         # m: the gate's bar for a wall item standing off its wall (gates.WALL_OFF_MAX)
CODES = ('NO_FIT', 'NO_SUPPORT', 'BLOCKED_BY', 'SHIMMED', 'AMBIGUOUS', 'ANCHORED', 'ANCHOR_CYCLE', 'REANCHORED')
SHARED = 'WALL_MUST_MOVE'


def scales(kind):
    return (1.0,) if kind in UNTHINNABLE else (1.0, .75, .5, .35)


# ---------------------------------------------------------------- one analytic box per primitive
def bb(c, h):
    return [c[0] - h[0], c[1] - h[1], c[2] - h[2], c[0] + h[0], c[1] + h[1], c[2] + h[2]]


def hull(ps, pad=0.0):
    return [min(p[i] for p in ps) - pad for i in range(3)] + [max(p[i] for p in ps) + pad for i in range(3)]


def rot_xyz(rot):
    """Blender's XYZ Euler as a 3 x 3 (X applied first, then Y, then Z); rows = world axes"""
    cx, sx = math.cos(rot[0]), math.sin(rot[0])
    cy, sy = math.cos(rot[1]), math.sin(rot[1])
    cz, sz = math.cos(rot[2]), math.sin(rot[2])
    return [[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx]]


def corners(loc, half, rot=(0, 0, 0)):
    R = rot_xyz(rot)
    out = []
    for a in (-1, 1):
        for b in (-1, 1):
            for c in (-1, 1):
                v = (a * half[0], b * half[1], c * half[2])
                out.append(tuple(loc[i] + sum(R[i][j] * v[j] for j in range(3)) for i in range(3)))
    return out


def box_box(loc, size, rot=(0, 0, 0)):
    """a (rounded) box primitive: its Size, turned by Euler XYZ; the rounding stays inside"""
    return hull(corners(loc, [s / 2 for s in size], rot))


def cone_box(loc, rb, rt, h):
    r = max(rb, rt)
    return bb(loc, (r, r, h / 2))


def tube_box(a, b, r, mid=None):
    return hull([a, b] + ([mid] if mid else []), r)


def ring_box(loc, r, th):
    return bb(loc, (r + th, r + th, th))


def blob_box(loc, scale, rot=(0, 0, 0), lumps=0.0):
    """the world AABB of the ellipsoid with radii `scale` turned by Euler XYZ. The lumps are NOT in it (the design's
    maths): the mesh may stand up to Lumps / 2 of each radius beyond this box (plastic_bag on its shelf: +4.7 cm into
    the left wall with the factor, so the gate would read 2 pairs the prototype does not)."""
    R = rot_xyz(rot)
    h = [math.sqrt(sum((R[i][j] * scale[j]) ** 2 for j in range(3))) for i in range(3)]
    return bb(loc, h)


def add_boxes(group, kw):
    """the boxes of an Obj.add() group. text is a decal wrapped on its own solid (none); the cloth's creases, the
    sheet's waves and the straws' spread are inside these hulls to a few mm"""
    if group == 'cloth':
        a, b, L, dp = kw['Top_Left'], kw['Top_Right'], kw['Length'], kw['Depth']
        return [hull([a, b, (a[0], a[1], a[2] - L), (b[0], b[1], b[2] - L)], dp / 2)]
    if group == 'corr':
        x, y, z = kw['Location']
        return [box_box((x, y, z), (kw['Width'], kw['Length'], 2 * kw['Amplitude']), kw.get('Rotation', (0, 0, 0)))]
    if group == 'straws':
        rb, rt, a, b = kw['Base_Radius'], kw['Tip_Radius'], kw['Base'], kw['Tip']
        return [hull([(a[0] - rb, a[1] - rb, a[2]), (a[0] + rb, a[1] + rb, a[2]),
                      (b[0] - rt, b[1] - rt, b[2]), (b[0] + rt, b[1] + rt, b[2] + 0.015)])]   # the tip jitter's max
    if group == 'slab':
        h = hull([kw[k] for k in 'ABCD'])
        t, w = kw['Thickness'] / 2, kw.get('Wobble', 0.0) / 2
        return [[h[0] - w, h[1] - w, h[2] - t, h[3] + w, h[4] + w, h[5] + t]]
    return []


class Rec:
    """the builders' recording object: build.Obj minus Blender. Every primitive appends one analytic box; a TURNED box
    keeps its oriented form too (s.oboxes[index] = (loc, size, rot), R6: a lean is tested as the oriented box it is)."""
    def __init__(s):
        s.boxes, s.oboxes = [], {}

    def box(s, loc, size, *a, rot=(0, 0, 0), **k):
        s.boxes.append(box_box(loc, size, rot))
        if any(rot):
            s.oboxes[len(s.boxes) - 1] = (tuple(loc), tuple(size), tuple(rot))

    def cone(s, loc, rb, rt, h, *a, **k):
        s.boxes.append(cone_box(loc, rb, rt, h))

    def tube(s, a, b, r, *x, mid=None, **k):
        s.boxes.append(tube_box(a, b, r, mid))

    def ring(s, loc, r, th, *a):
        s.boxes.append(ring_box(loc, r, th))

    def blob(s, loc, scale, *a, lumps=0.0, rot=(0, 0, 0), **k):
        s.boxes.append(blob_box(loc, scale, rot, lumps))

    def add(s, group, m, c1, c2=None, **k):
        s.boxes.extend(add_boxes(group, k))

    def extra(s, ob):
        pass


# ---------------------------------------------------------------- the prototype's pure maths, kept
def depth(a, b):
    """penetration depth of two boxes (min axis overlap); <= 0 when apart"""
    return gates.overlap(a, b)


def pen(A, B, OA=None, OB=None):
    return gates.pen(A, B, OA, OB)[0] if len(A) and len(B) else -1.0


def relation(child_box, parent_box, parent_kind, child_kind=None, tau=TAU_PX):
    """how a child declared on=<item> touches it, from the two pixel boxes: atop | inside | in_front"""
    if parent_kind in CONTAINERS and child_kind in ('rod', 'bristles'):
        return 'inside'
    bottom, top = child_box[3], parent_box[1]
    height = parent_box[3] - parent_box[1]
    if parent_kind in CONTAINERS and child_box[1] < top - tau and top + tau < bottom <= top + 0.35 * height:
        return 'inside'
    if abs(bottom - top) <= max(tau, 0.15 * height):
        return 'atop'
    return 'in_front'


def supports(cam, v1, x_of, stairs, tau=TAU_PX, ledges=(), x_cols=None):
    """candidate horizontal supports for a bottom row v1. x_of(d) -> (x0, x1) of the item at depth d.
    stairs: parts.stairs_layout's dict (d, h, n, tread, landing, x0, xt, x1) or None. -> [(err_px, name, z, d_lo, d_hi)]
    by err. tau huge -> every plane that can show at the row, nearest first (NO_SUPPORT's number).
    ledges: [(name, [x0, y0, z0, x1, y1, z1])] the room's masonry ledges in metres (features.masonry_m): a ledge is a
    plane too, for an item whose footprint lies over it (R6's list: supports without ledges; 26 Dec); x_cols(d) gives
    that footprint from the item's own pixel columns at the depth (a box built on the floor far away is no footprint)."""
    out = []
    planes = [('floor', 0.0, 0.3, 1e9, None)]
    if stairs:
        for k in range(1, stairs['n'] + 1):
            y0 = stairs['d'] + (k - 1) * stairs['tread']
            y1 = y0 + stairs['tread'] + (stairs['landing'] if k == stairs['n'] else 0)
            planes.append((f'tread {k}', k * stairs['h'], y0, y1, None))
    for name, b in ledges:
        planes.append((f'ledge:{name}', b[5], b[1], b[4], (b[0], b[3])))
    for name, z, y0, y1, xr in planes:
        drop = cam.z - z
        if abs(v1 - cam.vy) <= 2 or drop * (v1 - cam.vy) <= 0:
            continue                                  # this plane cannot show at this row
        d = drop * cam.f / (v1 - cam.vy)
        near = min(max(d, y0), y1)                    # nearest depth that is really on the plane
        err = abs(cam.vy + drop * cam.f / near - v1)
        if err > tau:
            continue
        x0, x1 = x_of(near)
        if xr:
            cx0, cx1 = (x_cols or x_of)(near)
            if min(cx1, xr[1]) - max(cx0, xr[0]) <= SKIN:
                continue                                  # its footprint is not over this ledge
        if stairs and (name == 'floor' or name.startswith('tread')):
            over = x1 > stairs['x0'] + SKIN and x0 < stairs['x1']
            top = stairs['d'] + stairs['n'] * stairs['tread'] + stairs['landing']
            if name != 'floor' and not over:
                continue
            if name == 'floor' and over and stairs['d'] < near < top:
                continue                              # that floor is inside the flight: not a support
        ends = sorted((drop * cam.f / (v1 - cam.vy + tau), drop * cam.f / max(v1 - cam.vy - tau, 1e-3)))
        lo, hi = max(ends[0], y0), min(ends[1], y1)
        if lo <= hi:
            out.append((err, name, z, lo, hi))
    return sorted(out)


class Boxes(list):
    """a candidate's analytic boxes with the ORIENTED boxes behind them (R6: a leaning primitive's (loc, size, rot) by
    index), so a 4-tuple variant still carries them"""
    obb = None


def choose(variants, S, placed, skip=(), attached=None, shift=True, soft=None):
    """variants: [(cost, tag, place, boxes)] by cost. S: gates.solids; placed: {item: boxes}; skip: solids the item
    may enter (an 'inside' child its parent); attached: the one placed item the candidate may TOUCH within CONTACT
    (R5's declared attachment: a cloth against what it hangs on; R6: a set of typed targets); soft: {placed item:
    depth} it may enter up to that depth (cloths on one wall, hits); obb: {index: (loc, size,
    rot)} of the leaning primitives. -> (cost, tag, place, boxes) of the cheapest that enters nothing by more than its
    bar, else the cheapest PUSHED clear within PUSH_MAX (26 Dec: place['push'] = the translation the builders apply;
    shift=False for the pixel-geometry parts whose pose cannot be translated), else (None, None, None,
    {solid: least penetration any variant reached})."""
    best, least, pushed = None, {}, None
    for cost, tag, pl, boxes in sorted(variants, key=lambda v: v[0]):
        h = hits(boxes, S, placed, skip, attached, soft)
        if not h:
            return cost, tag, pl, boxes
        if pushed is None and shift:
            delta, clear = push_clear(boxes, S, placed, skip, attached, soft=soft)
            if delta is not None:
                pl2 = dict(pl)
                pl2['push'] = [round(v, 4) for v in delta]
                pushed = (cost + PUSH_COST, tag, pl2, Boxes([list(b) for b in clear]))
        worst = max(h.values())
        if best is None or worst < best:
            best, least = worst, h
    return pushed if pushed else (None, None, None, least)


def hits(boxes, S, placed, skip=(), attached=None, soft=None):
    """what a candidate enters by more than its bar: {name: metres}. Walls are the gate's half-spaces (metres beyond the
    plane, so a box wholly behind one collides too, F5); prisms and items read the min-axis overlap (an ORIENTED box, R6,
    as the oriented box it is); the attached items' bar is CONTACT (R5: a set of names or one); `soft` names placed
    items this candidate may enter up to a given depth (two cloths hanging against the same wall interpenetrate by
    a cloth's own depth: that is how layered fabric hangs, not a defect)."""
    out, obb = {}, getattr(boxes, 'obb', None)
    soft = soft or {}
    att = set(attached) if isinstance(attached, (list, tuple, set)) else {attached} - {None}
    for name, s in S.items():
        if name in skip:
            continue
        if s['kind'] == 'half':
            v = gates.beyond(gates.union(boxes), s)
            if v > SKIN:
                out[name] = v
        else:
            d = gates.pen(boxes, s['boxes'], obb)[0]
            if d > SKIN:
                out[name] = d
    for name, other in placed.items():
        if name in skip or not other:
            continue
        d = gates.pen(boxes, other, obb)[0]
        if d > max(CONTACT if name in att else SKIN, soft.get(name, 0.0)):
            out[name] = d
    return out


def push_clear(boxes, S, placed, skip=(), attached=None, max_push=PUSH_MAX, soft=None):
    """the cheap collision prevention (26 Dec): translate a candidate along its contact normals until it enters
    nothing by more than its bar (walls push along their axis, item pairs along the min-overlap axis away from the
    other solid; a re-seat on the floor is a push like any other). -> (delta, boxes) of the nearest collision-free
    pose, or (None, None) when none lies within max_push (then the variant is a NO_FIT, not a nudge). Runs in
    milliseconds on the analytic solids the gate reads, before anything is rendered."""
    if getattr(boxes, 'obb', None):
        return None, None                    # a leaning primitive's oriented boxes: not translated here
    cur = [list(b) for b in boxes]
    total = [0.0, 0.0, 0.0]
    for _ in range(8):
        h = hits(cur, S, placed, skip, attached, soft)
        if not h:
            return (total, cur) if any(total) else (None, None)
        name = max(h, key=lambda k: h[k])
        s = S.get(name)
        if s is not None and s.get('kind') == 'half':
            v = [0.0, 0.0, 0.0]
            v[s['axis']] = 1.0 if s['sign'] > 0 else -1.0
        else:
            other = s['boxes'] if s is not None else (placed.get(name) or [])
            d, i, j = gates.pen(cur, other)
            if d <= 0:
                return None, None
            a = min(range(3), key=lambda k: min(cur[i][3 + k], other[j][3 + k]) - max(cur[i][k], other[j][k]))
            v = [0.0, 0.0, 0.0]
            v[a] = 1.0 if (cur[i][a] + cur[i][3 + a]) >= (other[j][a] + other[j][3 + a]) else -1.0
        step = h[name] - SKIN + 0.002
        new = [total[k] + step * v[k] for k in range(3)]
        if sum(t * t for t in new) ** 0.5 > max_push:
            return None, None
        total = new
        cur = [[q + step * v[i % 3] for i, q in enumerate(b)] for b in cur]
    return None, None


def shared_cause(needs, min_items=3, spread=0.20):
    """needs: {item: (surface, metres the surface must move outward)}. When >= min_items ask the same surface to move
    the same way within `spread` m, it is ONE failure of the surface, not N failures of items.
    Returns [(surface, move, items)]."""
    out, by = [], {}
    for item, (surface, move) in needs.items():
        if move > SKIN:
            by.setdefault(surface, []).append((move, item))
    for surface, rows in by.items():
        rows.sort()
        if len(rows) >= min_items and rows[-1][0] - rows[0][0] <= spread:
            out.append((surface, rows[-1][0], [i for _, i in rows]))
    return out


# ---------------------------------------------------------------- pixels, as the critic sees them
def decl(it):
    """the declared pixel box (build.declared_box's maths)"""
    if 'box' in it:
        return it['box']
    if 'first_step_box' in it:
        return None
    pts = it.get('points') or [it['top_left'], it['top_right'], [it['top_left'][0], it['bottom']]]
    pad = it.get('thick', 0) / 2
    return [min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad,
            max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad]


def project(cam, boxes):
    """the 8-corner projection of analytic boxes: [u0, v0, u1, v1]"""
    pts = [cam.pixel((x, y, z)) for b in boxes for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter, 1e-9)


THIN_PX = 3 * TAU_PX          # a box under this many pixels tall in projection is THIN (a tray seen edge-on, a rod)


def ends_kept(cam, it, tau=None):
    """whether a ROD's two ends still project where they were pointed (within tau) at its placed depth, push and lift
    included. A rope sags between its ends (parts.ROPE_SAG), so its belly is not what was pointed: the critic judges
    it by its ends (26 Dec 2026: clothesline_high MISMATCH the moment the lines sagged)."""
    tau = tau or TAU_PX
    pl = it.get('place') or {}
    if 'd' not in pl or len(it.get('points', ())) != 2:
        return False
    px, py, pz = pl.get('push') or (0.0, 0.0, 0.0)
    dz = pl.get('dz', 0.0)
    for p in it['points']:
        x, y, z = cam.world(p[0], p[1], pl['d'])
        u, v = cam.pixel((x + px, y + py, z + pz + dz))[:2]
        if math.hypot(u - p[0], v - p[1]) > tau:
            return False
    return True


def recognisable(want, got, keep=IOU_MIN):
    """whether a drawn box still reads as the item that was pointed at: IoU at least `keep`, or, for a THIN item
    (under 3 x TAU_PX tall in either box), a lateral overlap of 75 percent and a bottom row within TAU_PX, the
    pointing's own precision. ONE rule for the solver's filter and for the critic (26 Dec 2026: the solver seated the
    tray on the table by this reading and the critic then refused it at IoU 0.39 for 4 px of row)."""
    s = iou(want, got)
    if s >= keep:
        return True
    if (want[3] - want[1]) < THIN_PX or (got[3] - got[1]) < THIN_PX:
        xw = max(want[2] - want[0], got[2] - got[0], 1.0)
        iw = max(0.0, min(want[2], got[2]) - max(want[0], got[0]))
        return iw / xw >= 0.75 and abs(got[3] - want[3]) <= TAU_PX
    return False


def inside(p, b, tau=2):
    """a pixel point strictly inside a pixel box"""
    return b[0] + tau < p[0] < b[2] - tau and b[1] + tau < p[1] < b[3] - tau


def extend_behind(points, box, pad=2):
    """a rod's end that lies INSIDE a box is hidden by that thing (the PVC pipe behind the first bucket: owner 26 Dec
    2026, fault 1): the hidden end runs on along the rod's direction to the far side of the box. The visible end stays."""
    pts = [list(p) for p in points]
    for i, j in ((0, 1), (-1, -2)):
        p, q = pts[i], pts[j]
        if not inside(p, box):
            continue
        dx, dy = p[0] - q[0], p[1] - q[1]
        ts = [(box[2] + pad - p[0]) / dx if dx > 0 else (box[0] - pad - p[0]) / dx if dx < 0 else None,
              (box[3] + pad - p[1]) / dy if dy > 0 else (box[1] - pad - p[1]) / dy if dy < 0 else None]
        ts = [t for t in ts if t is not None and t > 0]
        if ts:
            t = min(ts)
            pts[i] = [p[0] + t * dx, p[1] + t * dy]
    return pts


def anchors_of(it):
    """everything an item hangs on: its "on" and its typed attach targets (R6)"""
    return {it.get('on', 'floor')} | {a.get('target') for a in it.get('attach', []) if isinstance(a, dict) and a.get('target')}


def ordered(items):
    """anchored-on items after their anchor (build.order's maths) -> (the order, the ids left out: a CYCLE in on / attach,
    R6: plan() reports each as ANCHOR_CYCLE instead of dropping it silently)"""
    done, out, left = set(), [], list(items)
    ids = {i['id'] for i in items}
    anc = {i['id']: anchors_of(i) for i in items}
    while left:
        ready = [i for i in left if all(a not in ids or a in done for a in anc[i['id']])]
        if not ready:
            break
        for i in ready:
            out.append(i)
            done.add(i['id'])
            left.remove(i)
    return out, [i['id'] for i in left]


def attach_relations(it):
    """the typed relations an item declares, in order: [(rel, target)] over ATTACH_REL (R6: the solver reads them all;
    R5 read only the first of three)"""
    return [(a['rel'], a['target']) for a in it.get('attach', []) if isinstance(a, dict) and a.get('rel') in ATTACH_REL and a.get('target')]


def lean_axis(centre, target_box=None, wall=None, R=None):
    """the rotation of a lean: (axis, sign) so the item's top turns from `centre` towards its target (a wall's plane, or
    the centre of a box) along the dominant horizontal axis; None when the target is not to the side"""
    if wall in ('left_wall', 'right_wall'):
        return 'y', (1 if wall == 'right_wall' else -1)
    if wall == 'back_wall':
        return 'x', 1
    if target_box is None:
        return None
    dx, dy = (target_box[0] + target_box[3]) / 2 - centre[0], (target_box[1] + target_box[4]) / 2 - centre[1]
    if max(abs(dx), abs(dy)) < 1e-6:
        return None
    return ('y', 1 if dx > 0 else -1) if abs(dx) >= abs(dy) else ('x', 1 if dy > 0 else -1)


# ---------------------------------------------------------------- the solver on a spec
def build_boxes(fn, cam, it, ctx):
    """one builder call on a recording Obj -> its analytic boxes (the item's place, if any, is obeyed) as a Boxes list
    carrying the oriented ones (R6)"""
    o = Rec()
    fn(o, cam, it, ctx, 'm', (0,) * 4, (0,) * 4)
    return Boxes(o.boxes) if not o.oboxes else Boxes(o.boxes)


def with_obb(boxes, obb):
    b = Boxes(boxes)
    b.obb = obb or None
    return b


def plan(cam, R, spec, feats=None, stairs_slop=True):
    """the solver's full account -> dict(before, placed, place, rel, findings, needs, S, lay): today's boxes, the
    chosen boxes, it['place'] per placed item, {id: (parent, relation or tag)}, the findings as dicts, the wall needs.
    `feats`: the room's features (features.py, R4; None -> derived from the layout: the landing and the flank
    opening, no photo): the walls are read cut around the openings, and a back-wall item whose declared box lies
    inside a shallow opening may stand on into its recess (the 'alcove' variants)."""
    from blagent.smith import parts, features
    mas = features.masonry_items(feats)                 # R5: a ledge / post feature's item is built by the room
    items = [it for it in spec['items'] if it['kind'] in parts.PARTS and it['id'] not in mas]
    by = {it['id']: it for it in items}
    st = next((it for it in items if it['kind'] == 'stairs'), None)
    sid = st['id'] if st else None
    lay = parts.stairs_layout(cam, st, R) if st else None
    stairs = dict(lay) if lay else None
    if feats is None:
        feats, _ = features.derive(cam, R, dict(items=items, room=spec.get('room') or {}), lay)
    S = gates.solids(R, lay, sid, feats, cam, masonry=True)    # solver and gate share the same shell solids
    opens = [(f['box'], features.depth_m(f)) for f in feats
             if isinstance(f, dict) and f.get('type') == 'opening' and f.get('wall', 'back_wall') == 'back_wall'
             and features.depth_m(f)]
    doors = {f.get('item') for f in feats if isinstance(f, dict) and f.get('type') == 'door'}
    ledges = []                                           # the room's masonry ledges as support planes (26 Dec)
    for k, f in enumerate(feats):
        if isinstance(f, dict) and f.get('type') == 'ledge':
            try:
                b = features.masonry_m(cam, R, f, lay)
            except Exception:
                continue
            ledges.append((f.get('item') or f'ledge{k}', [b[0], b[1], b[2], b[3], min(b[4], R['back'] - SKIN), b[5]]))
    top = R.get('ceiling')
    ctx = {'room': R, 'depth': {}, 'steps': {}}
    before, fails = {}, {}
    order, cycles = ordered(items)
    for it in order:                              # R6: a cycle in on / attach is REPORTED (ANCHOR_CYCLE), never dropped
        if it['id'] == sid:
            ctx['depth'][sid] = lay['d']
            ctx['steps'][sid] = (lay['d'], lay['h'], lay['n'])
            continue
        try:
            before[it['id']] = build_boxes(parts.PARTS[it['kind']]['fn'], cam, it, ctx)
        except Exception as e:                    # R6: the builder's message is kept (plan() swallowed it as NO_FIT)
            before[it['id']] = None
            fails[it['id']] = f'{type(e).__name__}: {e}'
    findings0 = {n: dict(code='ANCHOR_CYCLE', value=0.0, bar=0.0, conf=1.0,
                         evidence=dict(against=sorted(anchors_of(by[n]) & set(by)), source='spec', item=n,
                                       note='it anchors on itself, directly or through other items'))
                 for n in cycles}

    def rank(it):
        on = it.get('on', 'floor')
        if it['kind'] in ('cloth', 'rod') and on not in by:
            return 3                               # hanging
        if on in by:
            return 2                               # children
        if on in ('left_wall', 'right_wall', 'back_wall'):
            return 1                               # wall
        return 0                                   # floor

    def area(it):
        d = decl(it)
        return (d[2] - d[0]) * (d[3] - d[1]) if d else 0.0

    todo = [i for i in items if i['kind'] != 'stairs' and before.get(i['id'])]
    todo.sort(key=lambda i: (rank(i), -area(i)))
    placed, place, rel, findings, needs = {}, {}, {}, dict(findings0), {}
    failed = dict(fails)

    def ready(i, placed, by):
        return all(a not in by or a == sid or a in placed for a in anchors_of(i))

    while todo:
        nxt = next((i for i in todo if ready(i, placed, by)), None)
        if nxt is None:                            # R6: a cycle through attach targets (a leans on b, b on a)
            for i in todo:
                findings[i['id']] = dict(code='ANCHOR_CYCLE', value=0.0, bar=0.0, conf=1.0,
                                         evidence=dict(against=sorted(anchors_of(i) & set(by)), source='spec', item=i['id'],
                                                       note='it anchors on itself, directly or through other items'))
            break
        it = nxt
        todo.remove(it)
        n, on, kind = it['id'], it.get('on', 'floor'), it['kind']
        on = next((a['target'] for a in it.get('attach', []) if a.get('rel') in ATTACH_READ), on)   # R5: typed relations
        fn = parts.PARTS[kind]['fn']
        base = before[n]
        u = gates.union(base)
        dd = ctx['depth'].get(n, u[1])
        sc = scales(kind)
        V, skip, sup = [], set(), []

        def run(pl):
            try:
                return build_boxes(fn, cam, dict(it, place=pl), dict(ctx, depth=dict(ctx['depth'])))
            except Exception:
                return None

        def add(cost, tag, pl, z=None, cap_top=False):
            """one candidate: the builder's boxes for `pl`, seated so the lowest box bottom is `z` when given;
            cap_top keeps its highest box top under the ceiling (z1 re-fit) so pushing back never pierces ceiling"""
            bs = run(pl)
            if not bs:
                return
            if z is not None and abs(gates.union(bs)[2] - z) > 1e-9:
                pl = dict(pl, z=pl['z'] - (gates.union(bs)[2] - z))
                bs = run(pl)
                if not bs:
                    return
            if cap_top and top is not None:
                for _ in range(3):
                    zt = gates.union(bs)[5]
                    if zt <= top - SKIN + 1e-6:
                        break
                    z1_est = pl.get('z1', zt)
                    pl = dict(pl, z1=z1_est - (zt - (top - SKIN)))
                    bs = run(pl)
                    if not bs:
                        return
            V.append((cost, tag, pl, bs))

        def hang(plane):                      # its top meets the ceiling: it hangs from it (piercing it, or on a short cord)
            """plane 'x': a side wall, the plane x where the TOP row meets the ceiling (z = cam.z - (v - vy) x / (u - vx));
            'd': a back-wall item, the depth where it does (z = cam.z - (v - vy) d / f). A rod's tube radius comes
            off the target so its SURFACE, not its axis, sits at the ceiling's underside. An item whose top stops
            within CORD_MAX under the ceiling where it was pointed (a bulb on a cord) rises onto the ceiling at that
            depth (26 Dec: every wall flush variant was refused, then it floated a metre off the wall)."""
            if kind == 'rod':
                us, v = min(it['points'], key=lambda p: p[1])
                r_of = lambda d_: cam.size(it['thick'], d_) / 2
            elif 'top_left' in it:
                us, v = min([it['top_left'], it['top_right']], key=lambda p: p[1])
                r_of = lambda d_: 0.0
            elif 'box' in it:
                us, v = (it['box'][0] + it['box'][2]) / 2, it['box'][1]
                r_of = lambda d_: 0.0
            else:
                return
            if top is None or v >= cam.vy:
                return
            if u[5] <= top:                                          # under the ceiling: on a cord, where it was pointed
                rise = top - SKIN - r_of(dd) - u[5]
                if plane == 'd' and 0.0 < rise <= CORD_MAX:
                    add(HANG_COST, 'hang', dict(d=dd, z=u[2], t=1.0))
                return
            if plane == 'x':
                xh = (cam.z - top + SKIN) * (us - cam.vx) / (v - cam.vy)
                if xh * wx > 0:
                    add(HANG_COST, 'hang', dict(d=dd, z=u[2], t=1.0, x=xh))
            else:
                d = (cam.z - top + SKIN) * cam.f / (v - cam.vy)
                for _ in range(2):                                  # the tube's radius grows with the depth
                    d = (cam.z - top + SKIN + r_of(d)) * cam.f / (v - cam.vy)
                pl = dict(d=d, z=u[2], t=1.0)
                bs = run(pl)
                if bs and 'box' in it:                              # a built box: seat its TOP on the ceiling's underside
                    pl = dict(pl, z=pl['z'] - (gates.union(bs)[5] - (top - SKIN)))
                add(HANG_COST, 'hang', pl)

        if on in by and on != sid:                                  # a child
            parent = by[on]
            r = relation(decl(it), decl(parent), parent['kind'], kind)
            if kind == 'rod' and parent['kind'] in CONTAINERS and any(inside(p, decl(parent)) for p in (it['points'][0], it['points'][-1])):
                r = 'behind'                                         # the rod passes BEHIND its container: an end hidden inside
                it['points_ext'] = extend_behind(it['points'], decl(parent))   # its box (owner 26 Dec 2026, fault 1)
            rel[n] = (on, r)
            P = gates.union(placed[on])
            if r == 'behind':                                        # its near face just past the container's far face
                d_ = P[4] + cam.size(it['thick'], dd) / 2 + SKIN
                for _ in range(2):                                   # the tube's radius grows with the depth
                    d_ = P[4] + cam.size(it['thick'], d_) / 2 + SKIN
                add(.3, r, dict(d=d_, z=u[2], t=1.0))
            elif r == 'inside':
                # re-seat the child's real built bottom to min(parent support top, pointed bottom): bristles builder
                # lifts its straw base by z+0.02, which left brooms floating above their support without re-seat
                z_seat = min(float(P[5]), float(u[2]))
                add(0.0, r, dict(d=dd + (P[1] + P[4]) / 2 - (u[1] + u[4]) / 2, z=z_seat, t=1.0), z=z_seat)
                skip = {on}
            elif r == 'atop':
                v1 = it['box'][3]
                for k in range(ATOP):
                    y = P[1] + (P[4] - P[1]) * k / (ATOP - 1)
                    err = abs(cam.pixel((0, y, P[5]))[1] - v1) / TAU_PX
                    for s in sc:
                        add(err ** 2 + .5 * (1 - s), r, dict(d=y, z=P[5], t=s), z=P[5])
            else:                                                   # in_front: its back face 5 mm before the parent
                for s in sc:
                    bs = run(dict(d=dd, z=u[2], t=s))
                    if bs:
                        add(.5 * (1 - s), r, dict(d=dd + P[1] - SKIN - gates.union(bs)[4], z=u[2], t=s))
        elif on in ('left_wall', 'right_wall') and kind not in ('cloth', 'rod'):
            wx = R[on]
            sg = 1 if on == 'left_wall' else -1
            u0, v0, u1, v1 = it['box']
            for p in WALL_P:
                inner = wx + sg * p
                near = wx * cam.f / ((u0 if sg > 0 else u1) - cam.vx)
                far = inner * cam.f / ((u1 if sg > 0 else u0) - cam.vx)
                if not (0 < near < far):
                    continue                                        # the protrusion has no solution at these columns
                z1 = cam.z - (v0 - cam.vy) * (near if v0 < cam.vy else far) / cam.f
                z0 = cam.z - (v1 - cam.vy) * (near if v1 > cam.vy else far) / cam.f
                if z1 > z0:
                    z1 = min(z1, top) if top is not None else z1
                    add(abs(p - WALL_P0), f'wall p={p}', dict(d=near, z=z0, t=1.0, x=wx, p=p, far=far, z1=z1))
        elif on in ('left_wall', 'right_wall'):                     # a cloth or a rod on a side wall
            wx = R[on]
            sg = 1 if on == 'left_wall' else -1
            if kind == 'rod':
                rad = cam.size(it['thick'], cam.side_depth(it['points'][0][0], wx)) / 2
                add(0.0, 'wall', dict(d=dd, z=u[2], t=1.0, x=wx + sg * (rad + SKIN)))
            else:                                                   # cloths on the wall: 1..3 cm inside its plane (R5)
                for off in WALL_OFF + WALL_OFF2:                    # ...or on a second line 5..9 cm out (two cloths
                    cost = off if off in WALL_OFF else off + 0.1     # on one wall cannot both hang flush)
                    add(cost, f'line off={off}', dict(d=dd, z=u[2], t=1.0, x=wx + sg * off))
                    bs0 = run(dict(d=dd, z=u[2], t=1.0, x=wx + sg * off))
                    if bs0:                                        # its span on the wall's plane may run past the back wall
                        need = gates.union(bs0)[4] - (R['back'] - SKIN)   # (a far corner near the vanishing column):
                        for f in PULL:                             # pulled along the wall until its back face is inside
                            if SKIN < need * f <= PULL_MAX:
                                add(cost + 0.2 * need * f, f'pull {need * f:.2f}',
                                    dict(d=dd, z=u[2], t=1.0, x=wx + sg * off, push=(0.0, -need * f, 0.0)))
            hang('x')
        elif on == 'back_wall' or kind == 'cloth':
            # a rod or cloth may DECLARE how far off its wall it hangs (nudge, metres, ADDED to depth as the builders
            # do: negative is in front of the wall, a clothesline). The builder takes the solver's plane and drops the
            # nudge, so it is honoured here (26 Dec 2026: the owner's layers: alcove, lintel, the two sari pieces flush
            # on the wall, then the rope with the clothes).
            back = R['back'] - SKIN + ((it.get('nudge') or 0.0) if kind in ('cloth', 'rod') else 0.0)
            depth = None
            if on == 'back_wall' and opens and decl(it):     # R4: inside a shallow opening it may stand on into the recess
                depth = next((dp for b, dp in opens if features.inside(decl(it), b) >= INSIDE_SHARE), None)
            for s in (sc if depth else ()):                  # the pointed depth first: its back lies in the recess
                bs = run(dict(d=dd, z=u[2], t=s))
                if not bs:
                    continue
                span = gates.union(bs)[4] - gates.union(bs)[1]
                for k in range(ALCOVE_STEPS + 1):
                    d = max(dd, R['back'] - SKIN) + ALCOVE_STEP * k     # from the wall plane INTO the recess, never
                    if d + span > R['back'] + depth - SKIN:           # in front of the wall (a cloth left 28 cm off it)
                        break
                    add(.5 * (1 - s) + .02 * k, 'alcove', dict(d=d, z=u[2], t=s), cap_top=True)
            for s in sc:
                bs = run(dict(d=dd, z=u[2], t=s))
                if not bs:
                    continue
                dy = back - gates.union(bs)[4]               # R5: pushed BACK to the wall - SKIN (the design's text; the
                for k in range(BACK_STEPS):                   # port only pulled forward, so a cloth hung 0.3 m before the
                    add(.5 * (1 - s) + .1 * k, 'back', dict(d=dd + dy - BACK_STEP * k, z=u[2], t=s), cap_top=True)
                if on == 'back_wall' and kind in ('cloth', 'rod'):   # flush on the wall it may slide ALONG it to clear
                    for dx in SLIDE_X:                                # what stands there (a basin, a shelf): a push in x
                        add(.1 + abs(dx), 'back', dict(d=dd + dy, z=u[2], t=s, push=(dx, 0.0, 0.0)))
            if on == 'back_wall':                             # anything whose top meets the ceiling may hang from it
                hang('d')
        else:                                                       # the floor or the stairs
            v1 = it['box'][3] if 'box' in it else max(p[1] for p in it['points'])
            dbox = decl(it)                              # a ledge judges the footprint from the item's own columns at
            x_cols = (lambda q: (cam.world(dbox[0], v1, q)[0], cam.world(dbox[2], v1, q)[0])) if dbox else None   # that depth
            sup = supports(cam, v1, lambda q: (u[0], u[3]), stairs,
                           tau=12 if stairs_slop and on == sid and kind == 'bucket' else TAU_PX, ledges=ledges, x_cols=x_cols)
            if on == sid:
                sup = [s for s in sup if s[1] != 'floor']
            if kind == 'shoes':                                     # a group: its depth span thins about its front row (parts.shoes)
                if sup:
                    e, name, z, lo, hi = sup[0]
                    for s in sc:
                        add((e / TAU_PX) ** 2 + .5 * (1 - s), name, dict(d=dd, z=z, t=s))
            else:
                for e, name, z, lo, hi in sup:
                    for k in range(DEPTHS):
                        y = lo + (hi - lo) * k / (DEPTHS - 1)
                        rowerr = abs(cam.vy + (cam.z - z) * cam.f / y - v1) / TAU_PX
                        for s in sc:
                            pl = dict(d=y, z=z, t=s)
                            if kind == 'rod':                      # a rod is lifted onto the support (parts.rod reads dz)
                                pl['dz'] = z - cam.world(*max(it['points'], key=lambda p: p[1]), y)[2]
                                add(rowerr ** 2 + .5 * (1 - s), name, pl)
                            else:
                                add(rowerr ** 2 + .5 * (1 - s), name, pl, z=z)
                if 'box' in it and on == 'floor':                   # raised on something the inventory does not name
                    for s in sc:
                        by_ = R['back'] - SKIN - (u[4] - u[1]) * s
                        zz = cam.z - (v1 - cam.vy) * by_ / cam.f
                        if SHIM_MIN < zz <= SHIM_MAX:
                            add(1 + zz + .5 * (1 - s), f'shim {zz * 100:.0f}cm', dict(d=by_, z=zz, t=s), z=zz)
                if not sup and not V:
                    near = supports(cam, v1, lambda q: (u[0], u[3]), stairs, tau=1e9, ledges=ledges, x_cols=x_cols)
                    if near:
                        e, name, z, lo, hi = near[0]
                        miss = e * lo / cam.f
                        drop = cam.z - z
                        near_d = min(max(drop * cam.f / (v1 - cam.vy), lo), hi)   # the depth the miss was read at
                        ev = dict(against=None, source='prim', row=v1, err_px=round(e, 1), limit_px=TAU_PX,
                                  nearest=name, depth=round(lo, 4), depth_support=round(near_d, 4),
                                  row_support=round(cam.vy + drop * cam.f / near_d, 1),    # R5: the fix card's rows
                                  row_front=round(cam.vy + drop * cam.f / lo, 1))
                    else:
                        miss, ev = 1.0, dict(against=None, source='prim', row=v1,
                                             note='no horizontal plane shows at this row')
                    findings[n] = dict(code='NO_SUPPORT', value=miss, bar=(TAU_PX * lo / cam.f if near else SKIN),
                                       conf=1.0, evidence=ev)
        if 'box' in it and kind != 'shoes' and decl(it):           # the pointed box must still be recognised
            keep = min(IOU_MIN, iou(decl(it), project(cam, base)) - IOU_SLACK)

            def _keeps_decl(bs):
                return recognisable(decl(it), project(cam, bs), keep)   # the solver's and the critic's one rule

            V = [v for v in V if _keeps_decl(v[3])]
        if on in findings and on not in place:                      # never judge a child of an UNPLACED parent
            placed[n] = base
            p = findings[on]
            findings[n] = dict(code='BLOCKED_BY', value=p['value'], bar=p['bar'], conf=p.get('conf', 1.0),
                               evidence=dict(against=on, source='prim', parent_code=p['code']))
            continue
        soft = ({m: gates.CLOTH_DEPTH for m, o in by.items()          # cloths hanging against the same wall layer
                 if m != n and o['kind'] == 'cloth' and o.get('on', 'floor') == on} if kind == 'cloth' else None)
        cost, tag, pl, boxes = choose(V, S, placed, skip, attached=it.get('attached'),
                                      shift=kind not in ('cloth', 'shoes'), soft=soft) if V else (None, None, None, {})
        if tag is None:
            placed[n] = base
            worst = max(boxes.items(), key=lambda kv: kv[1]) if boxes else None
            findings.setdefault(n, dict(code='NO_FIT', value=round(worst[1], 4) if worst else 0.0, bar=SKIN, conf=1.0,
                                       evidence=dict(against=worst[0] if worst else None, source='prim', variants=len(V),
                                                     blockers={k: round(v, 4) for k, v in sorted(boxes.items())})))
        else:
            placed[n] = boxes
            if n in doors:
                tag = 'door'                         # R4: a leaf inside its opening (the panel item), where it stands
            pl = dict(pl, tag=tag, cost=round(cost, 4))
            place[n] = pl
            rel.setdefault(n, (None, tag))
            if tag.startswith('shim'):
                findings[n] = dict(code='SHIMMED', value=round(pl['z'], 4), bar=SKIN, conf=0.4,
                                   evidence=dict(against='floor', source='prim', tag=tag, depth=round(pl['d'], 4), t=pl['t']))
            elif sup and any(s[1] == tag for s in sup) and len(sup) > 1 and sup[1][0] - sup[0][0] <= TIE_PX:
                findings[n] = dict(code='AMBIGUOUS', value=round(abs(sup[1][2] - sup[0][2]), 4), bar=0.0, conf=0.4,
                                   evidence=dict(against=sup[1][1], source='prim', supports=[s[1] for s in sup[:2]],
                                                 err_px=[round(s[0], 1) for s in sup[:2]]))
            if it.get('anchor'):                      # R5: re-anchored by the recovery; a DEFAULT anchor is reported
                pl['anchor'] = it['anchor']['tag']
                if it['anchor'].get('conf', 1.0) < 1.0:
                    findings.setdefault(n, dict(code='ANCHORED', value=0.0, bar=0.0, conf=it['anchor']['conf'],
                                               evidence=dict(against=it['anchor'].get('on'), source='rule',
                                                             tag=it['anchor']['tag'], item=n, box=decl(it),
                                                             candidates=it['anchor'].get('candidates'))))
        if on == 'floor' and 'box' in it:                           # how far a side wall would have to move, as pointed
            need_l, need_r = R['left_wall'] - u[0], u[3] - R['right_wall']
            if need_l > 0:
                needs[n] = ('left_wall', need_l)
            elif need_r > 0:
                needs[n] = ('right_wall', need_r)
    return dict(before=before, placed=placed, place=place, rel=rel, findings=findings, needs=needs, S=S, lay=lay,
                failed=failed)


def rows_of(P):
    """the solver's findings (place.plan's account) as gates.Failure rows: cls 'placement' for the findings, cls 'room'
    for a shared wall cause. full_build, recover.replay and solve build their rows here, so they read the same."""
    rows = []
    for n, f in P['findings'].items():
        rows.append(gates.Failure('placement', n, f['code'], f['value'], f['bar'], f.get('conf', 1.0), f['evidence']).report())
    for surface, move, ids in shared_cause(P['needs']):
        rows.append(gates.Failure('room', surface, SHARED, round(move, 4), SKIN, 1.0,
                                  dict(against=surface, source='prim', items=ids,
                                       moves={i: round(P['needs'][i][1], 4) for i in ids})).report())
    return rows


def solve(cam, R, spec, feats=None, boxes=None, stairs_slop=True):
    """full_build's entry: spec, rows = place.solve(cam, R, spec), run before the first build(). A stale 'place' is
    removed from every item first (a fix reply merges into the old item, steps.answer), so the pointed boxes the
    solver reads are the pointed ones (R5: the recovery's rounds re-solve a spec that was placed before); items the
    solver places get it['place'] = dict(d, z, t, x?, tag, cost); the rows are gates.Failure.report() rows: cls
    'placement' for the solver's findings, cls 'room' for a shared wall cause. The items are the spec's own dicts
    (mutated in place). `feats`: the room's features (features.py, R4; None -> derived from the layout, no photo).
    `boxes`: a dict to fill with {item id: [analytic box per primitive]} of what will be built (the chosen variant's,
    else the pointed ones: the same maths the builders record, R2), for a gate run without Blender (recover.replay)."""
    for it in spec['items']:
        it.pop('place', None)
    P = plan(cam, R, spec, feats, stairs_slop=stairs_slop)
    by = {it['id']: it for it in spec['items']}
    for n, pl in P['place'].items():
        by[n]['place'] = dict(pl)
    if boxes is not None:
        boxes.clear()
        boxes.update({k: [list(b) for b in v] for k, v in P['placed'].items()})
    return spec, rows_of(P)
