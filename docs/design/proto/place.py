"""Q1 prototype: support inference and placement. Pure Python (no bpy), for src/blagent/smith/place.py.
A box is [x0,y0,z0,x1,y1,z1]. A solid is a LIST of boxes (stairs = one prism per step), never one AABB."""

SKIN = 0.005      # m: penetration allowed
TAU_PX = 8        # px: how far a support may move the item's bottom row from the pointed row
TIE_PX = 4        # px: two supports closer than this are ambiguous
CONTAINERS = ('bucket', 'barrel')


def depth(a, b):
    """penetration depth of two boxes (min axis overlap); <= 0 when apart"""
    return min(min(a[3 + i], b[3 + i]) - max(a[i], b[i]) for i in range(3))


def pen(A, B):
    return max((depth(a, b) for a in A for b in B), default=-1.0)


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


def supports(cam, v1, x_of, stairs, tau=TAU_PX):
    """candidate horizontal supports for a bottom row v1. x_of(d) -> (x0, x1) of the item at depth d.
    stairs: dict(d, h, n, tread, landing, x0, xt, x1) or None. Returns [(err_px, name, z, d_lo, d_hi)] by err."""
    out = []
    planes = [('floor', 0.0, 0.3, 1e9)]
    if stairs:
        for k in range(1, stairs['n'] + 1):
            y0 = stairs['d'] + (k - 1) * stairs['tread']
            y1 = y0 + stairs['tread'] + (stairs['landing'] if k == stairs['n'] else 0)
            planes.append((f'tread {k}', k * stairs['h'], y0, y1))
    for name, z, y0, y1 in planes:
        drop = cam.z - z
        if abs(v1 - cam.vy) <= 2 or drop * (v1 - cam.vy) <= 0:
            continue                                  # this plane cannot show at this row
        d = drop * cam.f / (v1 - cam.vy)
        near = min(max(d, y0), y1)                    # nearest depth that is really on the plane
        err = abs(cam.vy + drop * cam.f / near - v1)
        if err > tau:
            continue
        x0, x1 = x_of(near)
        if stairs:
            over = x1 > stairs['x0'] + SKIN and x0 < stairs['x1']
            top = stairs['d'] + stairs['n'] * stairs['tread'] + stairs['landing']
            if name != 'floor' and not over:
                continue
            if name == 'floor' and over and stairs['d'] < near < top:
                continue                              # that floor is inside the flight: not a support
        ends = sorted((drop * cam.f / (v1 - cam.vy + tau),
                       drop * cam.f / max(v1 - cam.vy - tau, 1e-3)))
        lo, hi = max(ends[0], y0), min(ends[1], y1)
        if lo <= hi:
            out.append((err, name, z, lo, hi))
    return sorted(out)


def solve(variants, solids, skin=SKIN):
    """variants: [(cost, tag, boxes)]. solids: {name: [boxes]} the item may not enter (its support left out by the
    caller only when the contact is 'inside'). Returns (tag, boxes, cost) or (None, blockers, None) where blockers is
    {solid: least penetration any variant achieved} for the finding."""
    best, least = None, {}
    for cost, tag, boxes in sorted(variants, key=lambda v: v[0]):
        hits = {n: pen(boxes, s) for n, s in solids.items()}
        hits = {n: p for n, p in hits.items() if p > skin}
        if not hits:
            return tag, boxes, cost
        worst = max(hits.values())
        if best is None or worst < best[0]:
            best, least = (worst, tag), hits
    return None, least, None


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
