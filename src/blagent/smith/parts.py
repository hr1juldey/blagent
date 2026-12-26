"""Part library. A part = what the model must point at (pixels) + code that does all 3D maths.
Every builder gets (o: Obj, cam, it: item dict, ctx) where ctx holds the room and resolved parts.
To add a kind, write a function decorated with @part; `python -m scenesmith check` tests it."""
import math, random

PARTS = {}


def part(needs, mat, help, opts=None, place='box'):
    def deco(fn):
        PARTS[fn.__name__] = dict(fn=fn, needs=needs, mat=mat, help=help, opts=opts or {}, place=place)
        return fn
    return deco


def rng(it):
    return random.Random(it['id'])


def thick(it, dep):
    """a primitive's y extent (metres). it['place'] (place.solve, R2; absent -> as before) thins it (place['t'], about
    the front face) or sets it (a side-wall variant runs from its near face place['d'] to its far face place['far'])."""
    pl = it.get('place')
    if pl:
        if 'far' in pl:
            dep = pl['far'] - pl['d']
        dep *= pl.get('t', 1.0)
    return dep


def silhouette_fit(cam, box, y_near, z0, dep):
    """the fitted face depths of a box-like item whose pointed SILHOUETTE box is `box` [u0,v0,u1,v1] (the true 3D box
    projected), whose near face sits at depth y_near on the level z0, and whose depth extent is dep(width). The
    silhouette of an off-axis 3D box mixes corners at the near and far faces (its left extreme is usually the NEAR
    left corner and its right extreme the FAR right one), so unprojecting all four sides at the front-edge depth reads
    the item ~20% too big (26 Dec generalisation): solve the near/far split jointly until the projected silhouette
    matches the pointed box. A correction that would move a silhouette edge by 3 px or less is below the card's own
    pointing precision and is not made (the simple front-edge reading stands there). -> (x0, x1, z1, w, fitted)."""
    u0, v0, u1, v1 = box
    f, vx, vy, cz = cam.f, cam.vx, cam.vy, cam.z
    w = (u1 - u0) * y_near / f
    xa, xb = (u0 - vx) * y_near / f, (u1 - vx) * y_near / f
    z1 = cz - (v0 - vy) * y_near / f
    for _ in range(8):
        y_far = y_near + max(dep(w), 0.01)
        ya = y_near if xa <= 0 else y_far          # the silhouette's left extreme: the near face when left of the axis
        yb = y_far if xb <= 0 else y_near           # ...and the far face for the right extreme there (and mirrored)
        xa = (u0 - vx) * ya / f
        xb = (u1 - vx) * yb / f
        w = xb - xa
        z1 = cz - (v0 - vy) * (y_far if z1 <= cz else y_near) / f    # the topmost row: the far top edge below eye level
    if abs(xa - (u0 - vx) * y_near / f) * f / y_near <= 3.0 and abs(xb - (u1 - vx) * y_near / f) * f / y_near <= 3.0:
        return (u0 - vx) * y_near / f, (u1 - vx) * y_near / f, cz - (v0 - vy) * y_near / f, (u1 - u0) * y_near / f, False
    return xa, xb, z1, w, True


def frame(cam, it, ctx, depth_ratio=0.0, depth_k=None):
    """box [u0,v0,u1,v1] + anchor -> (cx, depth, z_bottom, width, height) in metres.
    it['place'] (place.solve, R2; absent -> exactly as before, F8): d = place['d'] (F3: the support and the depth are
    chosen, never slid along the ray), z0 = place['z'] with the pointed height kept (or place['z1'], a wall variant's
    top), and a side-wall variant hugs the wall plane place['x'], protruding place['p'] from place['d'] to place['far']."""
    u0, v0, u1, v1 = it['box']
    on = it.get('on', 'floor')
    if on == 'floor':
        d = cam.floor_depth(v1)                      # R5: no clamp against the back wall (the port's min(d, back -
        deep = cam.size(u1 - u0, d) * max(depth_ratio, 0.3)   # deep) hid depth contradictions; the gate reports them)
    elif on in ('left_wall', 'right_wall'):
        d = cam.side_depth((u0 + u1) / 2, ctx['room'][on])
    elif on == 'back_wall':
        d = ctx['room']['back'] - 0.06
    elif on in ctx.get('steps', {}):        # resting on stairs: find the step under its bottom row
        st = ctx['steps'][on]
        y0, rise, n = st[:3]
        run = st[3] if len(st) > 3 else 0.25       # (26 Dec) the flight's derived going, never a hard-coded 0.25
        tries = [(abs(cam.world(u0, v1, y0 + run * i + 0.1)[2] - rise * (i + 1)), y0 + run * i + 0.1)
                 for i in range(n)]
        d = min(tries)[1]
    else:                                   # another item: share its depth
        d = ctx['depth'][on]
    d += it.get('nudge', 0.0)
    pl = it.get('place')
    if pl:
        d = pl['d']
    ctx['depth'][it['id']] = d + ((pl or {}).get('push') or (0.0, 0.0, 0.0))[1]
    x0, _, z1 = cam.world(u0, v0, d)
    x1, _, z0 = cam.world(u1, v1, d)
    w = x1 - x0
    if pl and depth_k is not None and depth_ratio < 1 and 'x' not in pl and 'far' not in pl \
            and it.get('on', 'floor') not in ('left_wall', 'right_wall', 'back_wall', 'front_wall', 'ceiling'):
        # the silhouette fit (26 Dec): the pointed box mixes this item's near and far corners, so solve the lateral
        # size and the depth jointly with the builder's own depth convention; the as-pointed path (no place) is
        # byte-identical (F8) and the round parts fit through their own k correction below. When the correction is
        # under the pointing's precision the old reading stands untouched (fitted False)
        fx0, fx1, fz1, fw, fitted = silhouette_fit(cam, it['box'], d, pl['z'], lambda ww: depth_k(ww) * pl.get('t', 1.0))
        if fitted:
            x0, x1, z1, w = fx0, fx1, fz1, fw
            z0 = pl['z']
    if depth_ratio and v0 > cam.vy:          # seen from above: the box top is the BACK edge
        z1 = cam.world(u0, v0, d + w * depth_ratio)[2]
        z1 = max(z1, z0 + 0.02)
    if pl:
        z1, z0 = pl['z'] + (z1 - z0), pl['z']
        if 'z1' in pl:
            z1 = pl['z1']
        if 'x' in pl and depth_ratio < 1:    # a side-wall variant: from the wall plane (5 mm off it) to the protrusion
            from blagent.smith import place
            sg = 1 if on == 'left_wall' else -1
            x0, x1 = sorted((pl['x'] + sg * place.SKIN, pl['x'] + sg * pl['p']))
            w = x1 - x0
    if depth_ratio >= 1:                     # round: silhouette width is measured at the axis
        k = (d + w / 2) / d
        return _shifted(pl, ((x0 + x1) / 2 * k, d, z0, w * k, z1 - z0))
    return _shifted(pl, ((x0 + x1) / 2, d, z0, w, z1 - z0))


def _shifted(pl, out):
    """place.solve's collision push (26 Dec): the built item is TRANSLATED by place['push'] — exactly the pose the
    pre-check found clear — so the gate's solids and the built mesh move together"""
    dx, dy, dz = (pl or {}).get('push', (0.0, 0.0, 0.0))
    x, d, z0, w, h = out
    return x + dx, d + dy, z0 + dz, w, h


BOX = {'box': 'tight bounding box [left,top,right,bottom] in pixels'}
ROPE_THICK = 8           # px: a rod pointed thinner than this is a rope or a cord and SAGS (owner 26 Dec 2026, fault 5:
#                        #    the cord to the alcove was a straight line); a thick pipe or a beam stays straight
ROPE_SAG = 0.06          # the dip at its middle, as a fraction of the span (a pointed third point still wins)
RECESS_GAP = 0.10        # m: the stair recess: the recessed wall stands this far behind the flight's end (the evaluated
                         # photo mesh runs 3.7 cm past its analytic reach, so the gap covers it). The single source:
                         # build.RECESS_GAP is this value (26 Dec 2026)
@part(BOX, 'plastic', 'crate, tin, jerry can, any closed rectangular object')
def block(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx,
                         depth_k=(lambda ww: 0.8 * ww) if it.get('on', 'floor') == 'floor' else (lambda ww: min(ww, 0.2)))
    depth = thick(it, w * 0.8 if it.get('on', 'floor') == 'floor' else min(w, 0.2))
    o.box((x, d + depth / 2, z + h / 2), (w, depth, h), m, c1, c2, r=min(w, h) * 0.08, res=14)


CABINET_WALL = 0.05      # the least of the box's width / height (6 mm at least) that stays a wall around the
                         # opening on every side: the opening never eats a whole side of the box


def _walls_around(lo, hi, blo, bhi, m):
    """the opening [lo, hi] read inside the box's [blo, bhi]: clamped to leave at least m of wall on both sides"""
    lo, hi = max(lo, blo + m), min(hi, bhi - m)
    if hi - lo < m:
        raise ValueError('inset must lie inside the box: the opening leaves no wall around it')
    return lo, hi


@part(BOX, 'plastic', 'meter box, fuse box, cabinet: a box with an opening in its front; give the opening as inset',
      {'inset': '[u0,v0,u1,v1] of the opening in its front face (optional: without it a closed box)',
       'inset_depth': 'how deep the opening goes into the box: a fraction of its depth, 0..1 (0.6 if not given)'})
def cabinet(o, cam, it, ctx, m, c1, c2):
    """owner 26 Dec 2026, fault 2: "the power box or the place where the meter stays is just a box in your render; it
    has some inset inside which equipment or things can be kept": five walls around a cavity open on the face toward
    the camera (back, two sides, top, bottom), so a point in the cavity lies in none of the analytic boxes. The
    opening is where the card's inset falls inside the box's own pixel box, read on the built front (a solver-moved
    or wall-hugging box keeps it where it was pointed), leaving CABINET_WALL of the box on every side. The cavity
    takes inset_depth of the depth (0.6); the back is the rest. No inset: the closed block it was."""
    on_floor = it.get('on', 'floor') == 'floor'
    x, d, z, w, h = frame(cam, it, ctx, depth_k=(lambda ww: 0.8 * ww) if on_floor else (lambda ww: min(ww, 0.2)))
    dep = thick(it, w * 0.8 if on_floor else min(w, 0.2))
    try:
        k = float(it.get('inset_depth', 0.6))
    except (TypeError, ValueError):
        k = -1.0
    if not 0 < k < 1:
        raise ValueError('inset_depth must be a fraction of the box\'s depth between 0 and 1 (0.6 if not given), '
                         'never metres')
    ins = it.get('inset')
    if not ins:
        o.box((x, d + dep / 2, z + h / 2), (w, dep, h), m, c1, c2, r=min(w, h) * 0.08, res=14)
        return
    if not (isinstance(ins, (list, tuple)) and len(ins) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in ins)
            and ins[0] < ins[2] and ins[1] < ins[3]):
        raise ValueError('inset must be [left,top,right,bottom] of the opening in the box, left<right and top<bottom')
    u0, v0, u1, v1 = it['box']
    x0, x1, mw, mh = x - w / 2, x + w / 2, max(0.006, CABINET_WALL * w), max(0.006, CABINET_WALL * h)
    ox0, ox1 = _walls_around(x0 + (ins[0] - u0) / (u1 - u0) * w, x0 + (ins[2] - u0) / (u1 - u0) * w, x0, x1, mw)
    oz0, oz1 = _walls_around(z + (v1 - ins[3]) / (v1 - v0) * h, z + (v1 - ins[1]) / (v1 - v0) * h, z, z + h, mh)
    cd, r = k * dep, min(w, h, dep, 0.2) * 0.04          # the cavity's depth; a soft edge on every wall
    o.box((x, d + dep - (dep - cd) / 2, z + h / 2), (w, dep - cd, h), m, c1, c2, r=r, res=12)    # the back
    for a, b in ((x0, ox0), (ox1, x1)):                                                             # the two sides
        o.box(((a + b) / 2, d + cd / 2, z + h / 2), (b - a, cd, h), m, c1, c2, r=r, res=12)
    for a, b in ((z, oz0), (oz1, z + h)):                                                           # the bottom, the top
        o.box(((ox0 + ox1) / 2, d + cd / 2, (a + b) / 2), (ox1 - ox0, cd, b - a), m, c1, c2, r=r, res=12)


@part(BOX, 'plastic', 'bucket, pot, cup, basin: open round container, wider at the top')
def bucket(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx, 1.0)
    r = w / 2
    o.cone((x, d + r, z + h / 2), r * 0.82, r, h, m, c1, c2, capt=False)
    o.ring((x, d + r, z + h), r, max(r * 0.05, 0.004), m, c1)


@part(BOX, 'plastic', 'drum, barrel, gas cylinder, bottle: closed upright cylinder',
      {'label': 'printed words on the front, or empty string'})
def barrel(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx, 1.0)
    r = w / 2
    o.cone((x, d + r, z + h / 2), r, r, h, m, c1, c2, seg=64)
    for f in (0.06, 0.14, 0.86, 0.94):
        o.ring((x, d + r, z + h * f), r, r * 0.03, m, c1)
    if it.get('label'):
        o.add('text', 'plastic', (0.8, 0.6, 0.03, 1), Text=it['label'],
              Size=min(w * 1.3 / max(len(it['label']), 1), h * 0.12),
              Center=(x, d + r, 0.0), Radius=r + 0.006, Height=z + h * 0.52)


@part(BOX, 'fabric', 'sack, heap of cloth, rock, any lumpy thing')
def lump(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx, depth_k=lambda ww: 0.8 * ww)     # the blob spans d .. d + 2 x 0.4w
    dep = thick(it, w * 0.4)
    o.blob((x, d + dep, z + h / 2), (w / 2, dep, h / 2), m, c1, c2, lumps=0.35, ls=2.5)


BAG_CONTENTS_MAX = 16    # things a card may count through one packet: each is a cylinder of its own

@part(BOX, 'plastic_clear',
      'plastic bag, packet, pouch: a translucent packet with a gathered top; count what shows through it as contents',
      {'contents': 'count of things visible inside, 0 if none'})
def bag(o, cam, it, ctx, m, c1, c2):
    """owner 26 Dec 2026, fault 9: "the plastic packet that holds some junk on the top shelves on the left side is
    just a round blob; it is not a proper packet and it is not transparent or translucent to show what is inside,
    the jars and stuff is missing": a rounded body (0.92 of the pointed width, 86 percent of its height), a slight
    bulge (an ellipsoid out to the full width, faint lumps), a gathered neck up to the top of the box, and
    `contents` upright opaque cylinders (each about 0.4 of the width, a quarter of the height) standing in the
    lower half of the body, seen through the translucent family (materials_clear.plastic_clear)"""
    x, d, z, w, h = frame(cam, it, ctx, depth_k=lambda ww: 0.6 * ww)
    dep = thick(it, w * 0.3)                           # the body's half depth: the packet spans d .. d + 0.6 w
    yc, hb, bw = d + dep, 0.86 * h, 0.92 * w
    o.box((x, yc, z + hb / 2), (bw, 2 * dep, hb), m, c1, c2, r=min(bw, 2 * dep, hb) * 0.3, res=16)   # the body
    o.blob((x, yc, z + hb / 2), (w / 2, dep * 1.05, 0.40 * h), m, c1, c2, lumps=0.06, ls=1.2)         # the bulge
    o.cone((x, yc, z + hb + (h - hb) / 2), 0.13 * w, 0.09 * w, h - hb, m, c1, c2, seg=24)             # the gathered neck
    n = int(it.get('contents', 0) or 0)
    if n < 0:
        raise ValueError('contents must be a count: how many separate things show through the packet, 0 if none')
    n = min(n, BAG_CONTENTS_MAX)
    rc = min(0.2 * w, 0.44 * w / n) if n else 0.0
    for i in range(n):                                 # a thing inside: opaque, in the packet's darker tone
        o.cone((x - bw / 2 + (i + 0.5) * bw / n, yc, z + 0.125 * h), rc, rc, 0.25 * h, 'plastic', c2, c1, seg=24)


@part(BOX, 'plastic', 'one box around a GROUP of shoes/sandals on the floor',
      {'count': 'integer: how many shoes'})
def shoes(o, cam, it, ctx, m, c1, c2):
    u0, v0, u1, v1 = it['box']
    n = max(1, int(it.get('count', 2)))
    cols = max(1, min(n, round(math.sqrt(n * (u1 - u0) / (2 * max(v1 - v0, 1))))))
    rows = math.ceil(n / cols)
    t = it.get('place', {}).get('t', 1.0)       # the solver thins the GROUP's depth span about its front row (R2)
    front = cam.floor_depth(v1 - 4) if t != 1.0 else 0.0
    r = rng(it)
    for i in range(n):
        u = u0 + (u1 - u0) * (i % cols + 0.5) / cols
        v = v1 - 4 - max(v1 - v0 - 8, 0) * (i // cols) / max(rows - 1, 1)
        d = cam.floor_depth(v)
        if t != 1.0:
            d = front + (d - front) * t
        x, d, _ = cam.world(u, v, d)
        a = r.uniform(-0.6, 0.6)
        o.blob((x, d, 0.02), (0.042, 0.105, 0.016), m, c2, rot=(0, 0, a))
        o.blob((x, d + 0.02, 0.05), (0.038, 0.075, 0.028), m, c1, rot=(0, 0, a))
    ctx['depth'][it['id']] = cam.floor_depth(v1)


@part({'top_left': '[u,v] left end of the line it hangs from', 'top_right': '[u,v] right end',
       'bottom': 'pixel row of the lowest hem'}, 'fabric',
      'one hanging cloth, towel, scarf, shirt, sari (one per colour)',
      {'folds': 'number 1-5'}, place='hang')
def cloth(o, cam, it, ctx, m, c1, c2):
    on = it.get('on', 'back_wall')
    pl = it.get('place')                   # the solver's plane x (a side wall) or depth (R2); absent -> as before
    tl, tr = it['top_left'], it['top_right']
    if on in ('left_wall', 'right_wall'):         # line running along a side wall, away from us
        x = pl['x'] if pl and 'x' in pl else ctx['room'][on] * 0.72
        d0, d1 = cam.side_depth(tl[0], x), cam.side_depth(tr[0], x)
    elif pl:
        d0 = d1 = pl['d']
    else:
        d0 = d1 = (ctx['room']['back'] - 0.3 if on == 'back_wall' else ctx['depth'][on]) + it.get('nudge', 0)
    ctx['depth'][it['id']] = (d0 + d1) / 2 + ((pl or {}).get('push') or (0.0, 0.0, 0.0))[1]
    a, b = cam.world(*tl, d0), cam.world(*tr, d1)
    length = a[2] - cam.world(tl[0], it['bottom'], (d0 + d1) / 2)[2]
    if length <= 0:
        raise ValueError('bottom must be below top_left (larger row number)')
    push = (pl or {}).get('push')               # place.solve's move (26 Dec): a pull along the wall, a slide on it
    if push:
        a, b = tuple(q + push[i] for i, q in enumerate(a)), tuple(q + push[i] for i, q in enumerate(b))
    o.add('cloth', m, c1, c2, Top_Left=a, Top_Right=b, Length=length,
          Folds=float(it.get('folds', 2.5)), Depth=0.035, Res_X=28, Res_Y=36, Ragged=0.02)


@part({'points': '2 or 3 pixels [[u,v],...] along the thing', 'thick': 'its width in pixels'}, 'plastic',
      'pipe, rope, wire, stick, rod, rail', {'depth_on': 'item id or wall whose distance it shares'},
      place='line')
def rod(o, cam, it, ctx, m, c1, c2):
    pts, on = it.get('points_ext') or it['points'], it.get('on', 'floor')   # points_ext: a hidden end runs on behind its
    pl = it.get('place')                   # the solver's plane x, depth or lift dz (R2); absent -> as before
    if on == 'floor':                     # lowest point touches the floor
        d = cam.floor_depth(max(p[1] for p in pts))
        ds = [d] * len(pts)
    elif on in ('left_wall', 'right_wall'):
        x = pl['x'] if pl and 'x' in pl else ctx['room'][on] * 0.93
        ds = [cam.side_depth(p[0], x) for p in pts]
    else:
        d = ctx['room']['back'] - 0.1 if on == 'back_wall' else ctx['depth'][on]
        ds = [d] * len(pts)
    if pl and 'x' not in pl:
        ds = [pl['d']] * len(pts)
    ctx['depth'][it['id']] = sum(ds) / len(ds) + ((pl or {}).get('push') or (0.0, 0.0, 0.0))[1]
    dz = pl.get('dz', 0.0) if pl else 0.0
    w = [tuple(q + (dz if i == 2 else 0.0) for i, q in enumerate(cam.world(*p, d))) for p, d in zip(pts, ds)]
    if pl and 'push' in pl:                  # place.solve's collision push (26 Dec): the built rod moves with it
        px, py, pz = pl['push']
        w = [(q[0] + px, q[1] + py, q[2] + pz) for q in w]
    if len(w) == 2 and it['thick'] <= ROPE_THICK:      # a rope or a cord (thin: flexible) sags between its ends; a
        span = sum((w[1][i] - w[0][i]) ** 2 for i in range(3)) ** 0.5   # pipe or a beam (thick) stays straight
        w = [w[0], tuple((w[0][i] + w[1][i]) / 2 - (ROPE_SAG * span if i == 2 else 0.0) for i in range(3)), w[1]]
    if it.get('points_ext'):                            # a hidden end runs on behind its occluder and stops at the floor
        w = [(q[0], q[1], max(q[2], 0.0)) for q in w]
    mid = None
    if len(w) == 3:                       # bezier control point so the curve passes through point 2
        mid = tuple(2 * w[1][i] - (w[0][i] + w[2][i]) / 2 for i in range(3))
    o.tube(w[0], w[-1], cam.size(it['thick'], ds[0]) / 2, m, c1, c2, mid=mid, sides=16)


@part(BOX, 'wood', 'flat board: shelf, ledge, step stone, table top')
def slab(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx, depth_k=lambda ww: 0.3)
    dep = thick(it, 0.3)
    o.box((x, d + dep / 2, z + h / 2), (w, dep, h), m, c1, c2, r=0.006, res=12)


@part(BOX, 'wood', 'table, stool, bench, stand with four legs')
def table(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx, depth_k=lambda ww: 0.6 * ww)
    t, dep = max(w * 0.06, 0.02), thick(it, w * 0.6)
    o.box((x, d + dep / 2, z + h - t / 2), (w, dep, t), m, c1, c2)
    for sx in (-1, 1):
        for y in (d + t, d + dep - t):
            o.box((x + sx * (w / 2 - t), y, z + (h - t) / 2), (t, t, h - t), m, c1, c2)
    for y in (d + t, d + dep - t):
        o.box((x, y, z + h * 0.35), (w - 2 * t, t, t), m, c1, c2)


@part(BOX, 'wood', 'roof: two slopes meeting at a ridge along the width, its eave on the support (a wall top); '
      'the box is the roof seen from the camera, foot row at the eave', {'depth': 'metres, front eave to back eave (default 0.6 of the width)',
      'overhang': 'metres past the walls on every side (default 0.3)'})
def roof(o, cam, it, ctx, m, c1, c2):
    """The blockout's roof (27 Dec 2026, the medieval house): a prism, not a slab. The near slope rises from the
    eave (the foot row's depth, the support's top) to the ridge at mid-depth; the far slope mirrors it; a ridge beam
    caps the two. The depth is given or 0.6 of the width; the pointed height is the ridge above the eave."""
    x, d, z, w, h = frame(cam, it, ctx, depth_k=lambda ww: 0.6)
    dep = float(it.get('depth', 0.6 * w)); ov = float(it.get('overhang', 0.3))
    half = dep / 2; L = math.hypot(half, h); a = math.atan2(h, half); W = w + 2 * ov; t = 0.08
    lift = (t / 2) / math.cos(a) + (ov * 0.6) * math.sin(a)         # the slab's lowest corner exactly on the eave line
    o.box((x, d - half / 2, z + h / 2 + lift), (W, L + ov * 0.6, t), m, c1, c2, r=0.01, rot=(a, 0, 0))   # the near slope: +y end is the ridge
    o.box((x, d + half / 2, z + h / 2 + lift), (W, L + ov * 0.6, t), m, c1, c2, r=0.01, rot=(-a, 0, 0))  # the far slope
    o.box((x, d, z + h + 2 * lift), (W, 0.14, 0.12), 'wood', c1, c2, r=0.01)                           # the ridge beam


@part(BOX, 'metal', 'corrugated sheet standing upright', {'waves': 'integer number of ridges'})
def sheet(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx)
    pl = it.get('place')
    if pl and 'far' in pl:                          # a side-wall variant (R2): the sheet lies IN the wall plane, ridges upright
        o.add('corr', m, c1, c2, Location=(x, (d + pl['far']) / 2, z + h / 2),
              Rotation=(math.radians(90), 0, math.radians(90)), Width=pl['far'] - d, Length=h,
              Waves=float(it.get('waves', 8)), Amplitude=0.02)
        return
    o.add('corr', m, c1, c2, Location=(x, d - 0.03, z + h / 2), Rotation=(math.radians(90), 0, 0),
          Width=w, Length=h, Waves=float(it.get('waves', 8)), Amplitude=0.02)


@part(BOX, 'wood', 'broom, brush, bunch of sticks or dry grass (box from tip to base)')
def bristles(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx)
    o.add('straws', m, c1, c2, Count=200, Base=(x, d, z + 0.02), Tip=(x, d, z + h),
          Base_Radius=w / 2, Tip_Radius=w * 0.1, Thickness=0.003, Seed=3)


@part(BOX, 'wood', 'door, shutter, window frame or framed panel on a wall')
def panel(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx)
    pl = it.get('place')
    if it.get('on') in ('left_wall', 'right_wall') and not (pl and 'x' in pl):      # lies flat along the side wall
        u0, v0, u1, v1 = it['box']
        wx = ctx['room'][it['on']]
        a, b = sorted((cam.side_depth(u0, wx), cam.side_depth(u1, wx)))
        zt, zb = cam.world(u0, v0, b)[2], cam.world(u0, v1, b)[2]
        o.box((wx * 0.97, (a + b) / 2, (zt + zb) / 2), (0.05, b - a, zt - zb), m, c1, c2)
        return
    t = pl.get('t', 1.0) if pl else 1.0
    dep = thick(it, 0.04)
    if pl and 'x' in pl:                       # the solver's wall variant is the one box the gate reads
        o.box((x, d + 0.01 + dep / 2, z + h / 2), (w, dep, h), m, c1, c2)
        return
    door(o, it, x, d, z, w, h, dep, m, c1, c2)


# the panel grid of a real door (the Gemini elevation the owner had made for it, 26 Dec 2026 21:25): two tall
# panels above, two small square ones in the middle, two tall ones below, in two columns; three hinges on the
# left, a vertical pull handle with its keyhole escutcheon on the right. Fractions are of the leaf, bottom up.
DOOR_ROWS = ((0.66, 0.96), (0.44, 0.62), (0.04, 0.40))
DOOR_COLS = (-0.25, 0.25)


def door(o, it, x, d, z, w, h, dep, m, c1, c2):
    """a door: two jambs and a head slightly proud of the leaf, the leaf with six bevel-edged panels, three hinges,
    a pull handle and its escutcheon. `panels`: 'CxR' (default 2x3, the exam's door); `handle`: right|left (the
    hinge is the other side); `open_deg`: the leaf opens about its hinge edge by this many degrees into the room
    (the second leaf seen edge-on, a window's shutter at 10..15 degrees)."""
    cols, rows = it.get('panels', '2x3').lower().split('x')
    nc, nr = int(cols), int(rows)
    w = float(it.get('leaf_w', w))          # a leaf seen edge-on is pointed at by a sliver: its true width is given
    hinge_left = it.get('handle', 'right') == 'right'
    fj = max(0.04, 0.09 * w)                                   # the frame's jamb width
    if it.get('frame', True) and w >= 2.5 * fj:                 # no frame around a leaf seen edge-on (26 Dec: a 5 px
        for sx in (-1, 1):                                       # sliver got jambs wider than itself: drawn 21 px where
            o.box((x + sx * (w / 2 + fj / 2), d + 0.012, z + (h + fj) / 2), (fj, dep + 0.02, h + fj), m, c1, c2)   # 5 were pointed at)
        o.box((x, d + 0.012, z + h + fj / 2), (w + 2 * fj, dep + 0.02, fj), m, c1, c2)   # the jambs run from the leaf's foot: a door on a ledge does not poke into it
    theta = -math.radians(float(it.get('open_deg', 0.0)))
    hx = x - w / 2 if hinge_left else x + w / 2                # the hinge edge, in world x
    ct, st = math.cos(theta), math.sin(theta)

    def put(lx, ly, lz, sx, sy, sz, mat, col, col2=None):
        # a part of the leaf, in the hinge's own frame: lx along the leaf, ly along its thickness (toward the camera)
        wx = hx + (lx * ct + ly * st) * (1 if hinge_left else -1)
        wy = d + 0.01 + (-lx * st + ly * ct)
        o.box((wx, wy, z + lz), (sx, sy, sz), mat, col, col2, rot=(0, 0, theta * (1 if hinge_left else -1)))

    put(w / 2, dep / 2, h / 2, w, dep, h, m, c1, c2)           # the leaf itself
    if w < 2.5 * fj:                                          # a leaf seen edge-on (26 Dec: a 5 px sliver): its true width is
        return                                                # unknown, so it is the leaf alone, no frame, panels or handle
    sw = 0.06 * w                                              # the centre stile's width
    for b0, b1 in DOOR_ROWS[:nr]:
        ph = (b1 - b0) * h
        for cx in DOOR_COLS[:nc]:
            px, pw = w / 2 + cx * (w - 2 * sw), (w - 3 * sw) / 2
            pz = (b0 + b1) / 2 * h
            put(px, 0.006, pz, pw, 0.012, ph, m, c1, c2)        # the field, recessed 6 mm into the leaf
            for ex in (-1, 1):                                 # the bevel, proud of the leaf's face
                put(px + ex * (pw / 2 + 0.006), -0.005, pz, 0.012, 0.012, ph + 0.024, m, c2, c1)
            for ez in (-1, 1):
                put(px, -0.005, pz + ez * (ph / 2 + 0.006), pw + 0.024, 0.012, 0.012, m, c2, c1)
    xh = w - 0.06 if hinge_left else 0.06                      # the handle's column, opposite the hinges
    zh = 0.5 * h
    put(xh, -0.002, zh, 0.025, 0.012, 0.16, 'metal', c2, c2)
    put(xh, -0.018, zh, 0.016, 0.03, 0.12, 'metal', c2, c2)    # the vertical pull, standing 2 cm off the leaf
    put(xh, -0.002, zh - 0.16, 0.03, 0.01, 0.045, 'metal', c2, c2)   # the keyhole escutcheon below
    for f in (0.12, 0.5, 0.88):                                # three hinge knuckles at the hinge edge
        put(0.006, dep / 2, f * h, 0.018, 0.02, 0.06, 'metal', c2, c2)


@part(BOX, 'plastic', 'light bulb or small glass ball')
def bulb(o, cam, it, ctx, m, c1, c2):
    """pear glass (its lower part the widest), a shoulder, a neck, and a metal screw cap that reaches the top of the
    box (an E27 cap is 4 cm tall and 2 cm wide: the cap's radius is half the glass's); the cord above is its own rod
    (owner 26 Dec 2026, fault 4: "the bulb is just a sphere; bulbs don't look like that")"""
    x, d, z, w, h = frame(cam, it, ctx)
    r = w / 2
    o.blob((x, d, z + 0.95 * r), (r, r, r), 'plastic', c1)                       # the glass, widest low
    o.blob((x, d, z + 1.75 * r), (0.74 * r, 0.74 * r, 0.8 * r), 'plastic', c1)   # its shoulder narrowing to the neck
    o.tube((x, d, z + 2.4 * r), (x, d, z + 2.75 * r), 0.42 * r, 'plastic', c1)   # the neck
    o.tube((x, d, z + 2.7 * r), (x, d, z + h), 0.5 * r, 'metal', c2)             # the screw cap, up to the box's top


def stairs_layout(cam, it, room):
    """the flight a stairs item builds, in metres, before any geometry: parts.stairs builds from it and build_room
    reads it for the stair recess (E2), so the room and the part agree on where the flight ends. d: the first nosing y
    (the riser box's bottom row on the floor); h: the rise (the item's `rise` when measured, R5: the exam's nosings cross
    the horizon between nosings 7 and 8, 0.178 m; else the riser's pixel height at that depth, clamped 0.12..0.22);
    n: the steps; x0: the open flank's x at the bottom, xt: at the top (it leans 0.1 m towards the wall going up);
    x1: the closed flank (at least right_wall - 0.1); tread, landing: the graph's; reach: the flight's far y,
    d + n x tread + landing (the evaluated photo mesh runs 3.7 cm further, its slabs' inset and lip: measured, and
    the recess adds a gap for it); split: the open flank's x where the flight crosses the back wall's back face
    (room['back'] + 0.06), the line build_room splits the back wall on (x0 when the flight starts inside the wall)."""
    from blagent.smith import stairs_graph
    from blagent.smith.gates import SKIN
    u0, v0, u1, v1 = it['first_step_box']
    d = cam.floor_depth(v1)
    x0, _, _ = cam.world(u0, v1, d)
    x1 = cam.world(u1, v1, d)[0]
    if room.get('right_wall') and x1 > 0:
        x1 = max(x1, room['right_wall'] - 0.1)
    h = float(it['rise']) if it.get('rise') else max(0.12, min(0.22, cam.size(v1 - v0, d)))   # R5: a measured rise wins
    n = int(it['steps'])
    xt = x0 + 0.1
    # (26 Dec generalisation) the run from the pointed first step and the flight's end constraint: a pointed end
    # (top_step_box, the top riser; or a 'landing' row at z = n x rise) measures the run exactly; without one the room's
    # back wall is the end constraint when the flight would cross it (the STEPS' far edge at the wall); a flight whose
    # steps themselves cross the wall hugely (the exam's, climbing into its 'to_stairs' recess) keeps the graph's
    # tread. cut: the run was derived, so the landing is trimmed to the room (it never enters a bare wall).
    tread, cut, end = stairs_graph.TREAD, False, None
    b = it.get('top_step_box')
    row_end = b[1] if b else it.get('landing')
    if row_end is not None and n > 1 and abs(cam.vy - float(row_end)) > 2:
        end = (n * h - cam.z) * cam.f / (cam.vy - float(row_end))
        run = (end - d) / (n - 1)
        if 0.12 <= run <= 0.45:
            tread, cut = run, True
    back = room.get('back')
    if not cut and back and d + n * stairs_graph.TREAD + stairs_graph.LANDING > back - SKIN >= d + n * stairs_graph.TREAD:
        run = (back - SKIN - d) / n
        if 0.15 <= run <= 0.45:
            tread, cut = run, True
    landing = stairs_graph.LANDING
    if cut and back:
        landing = max(0.0, back - SKIN - (d + n * tread))
    k = min(n - 1, max(0, int((room['back'] + 0.06 - d) // tread)))
    return dict(d=d, h=h, n=n, x0=x0, x1=x1, xt=xt, tread=tread, landing=landing,
                reach=d + n * tread + landing, end=end, run_derived=cut,
                split=x0 + (xt - x0) * k / max(n - 1, 1))


@part({'first_step_box': '[left,top,right,bottom] of the front face (riser) of the LOWEST step',
       'steps': 'integer number of steps visible'}, 'concrete',
      'a staircase climbing away from the camera', {'seen_side': '"left" or "right": the flank the camera sees open',
                                                   'rise': 'one step\'s rise in metres, when measured (optional)'},
      place='stairs')
def stairs(o, cam, it, ctx, m, c1, c2):
    from blagent.smith import stairs_graph            # lazy: build imports parts, stairs_graph fetches build's tag lazily
    side = it.get('seen_side')            # optional: the flank the camera sees open (the damage task reads it)
    if side not in (None, 'left', 'right'):
        raise ValueError('seen_side must be "left" or "right"')
    lay = stairs_layout(cam, it, ctx['room'])
    d, h, n = lay['d'], lay['h'], lay['n']
    ctx['depth'][it['id']] = d
    ctx.setdefault('steps', {})[it['id']] = (d, h, n, lay['tread'])
    # Flanks and signs. The graph's Left X Bottom/Top is the open, seen flank (the damage lands on it) and Right X
    # the closed one at the wall. Owner's ruling 25 Dec: in our photo the open flank is the one nearer the camera
    # axis. x0 < 0: open = x0, closed = x1. x0 > 0 (our photo: the flight climbs along the right wall): the same
    # roles, so the open flank is still the smaller |x|, and it leans 0.1 m towards the wall going up.
    g = stairs_graph.build_graph(step_count=n, rise=h, tread=lay['tread'], first_nosing_y=d,
                                 right_x=lay['x1'], left_x_bottom=lay['x0'], left_x_top=lay['xt'])
    ob = stairs_graph.stair_object(g, it['id'], location=(0, 0, 0))
    ob['smith_item'] = it['id']
    if side:
        ob['smith_seen_side'] = side
    # the plaster fall (D5): damage.build_fall_cutter reads the flight as evaluated WITHOUT a fall cut (the graph's Fall
    # Cutter input is still unset), selects the exposed skin by an exposure field x warped noise, and returns a hidden,
    # tagged shell in the stair's frame; the graph's own EXACT boolean subtracts it and types the pockets by proximity.
    # The seed comes from the item id, so the same pointing gives the same damage and two stairs differ.
    from blagent.smith import damage
    seed = sum(ord(c) for c in it['id']) % 1000 or 1
    damage.set_fall_cutter(ob, damage.build_fall_cutter(ob, seed))
    o.extra(ob)
