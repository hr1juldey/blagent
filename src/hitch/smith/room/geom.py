"""Exact collision and clearance between bodies, in numpy only (no Blender), so the executor's action can be refused
before anything is built and the same test can audit the built scene.

A body is one connected island: (name, verts, tris). Convex pairs use the separating axis test (oriented boxes, prisms);
anything else (a panel with a cut, a gable) uses triangle against triangle plus containment. `gap` is signed: positive =
clearance in metres, negative = penetration depth (an estimate for non-convex pairs)."""
import numpy as np

CLEAR = 0.001          # members that meet keep a millimetre
TOL = 0.0001           # float noise on coordinates of tens of metres

BOX_TRIS = np.array([(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                     (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])


class Body:
    def __init__(s, name, verts, tris, owner=None):
        s.name, s.owner = name, owner or name
        s.v = np.asarray(verts, float)
        s.t = np.asarray(tris, int)
        s.lo, s.hi = s.v.min(0), s.v.max(0)
        s.tri = s.v[s.t]                                     # (n, 3, 3)
        n = np.cross(s.tri[:, 1] - s.tri[:, 0], s.tri[:, 2] - s.tri[:, 0])
        length = np.linalg.norm(n, axis=1)
        keep = length > 1e-12
        s.tri, n = s.tri[keep], n[keep] / length[keep][:, None]
        s.n = n
        d = np.einsum('ij,ij->i', n, s.tri[:, 0])
        s.convex = False
        if 0 < len(n) <= 256:                                # a dense mesh (displaced wood) goes the triangle way; this test is V x F
            side = s.v @ n.T - d                             # convex: every vertex behind every face (or every one in front)
            s.convex = bool(side.max() < 1e-5 or side.min() > -1e-5)
        if s.convex:
            s.axes = _unique_dirs(n)
            e = np.concatenate([s.tri[:, 1] - s.tri[:, 0], s.tri[:, 2] - s.tri[:, 1], s.tri[:, 0] - s.tri[:, 2]])
            s.edges = _unique_dirs(e)


def _unique_dirs(vectors):
    length = np.linalg.norm(vectors, axis=1)
    u = vectors[length > 1e-12] / length[length > 1e-12][:, None]
    first = np.argmax(np.abs(u) > 1e-6, axis=1)
    u = u * np.sign(u[np.arange(len(u)), first])[:, None]
    _, i = np.unique(np.round(u, 4), axis=0, return_index=True)
    return u[np.sort(i)]


def box_verts(centre, size, axes=np.eye(3)):
    """8 corners of an oriented box; axes rows are the box's local x, y, z in the world"""
    s = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float)
    return np.asarray(centre, float) + (s * np.asarray(size, float) / 2) @ np.asarray(axes, float)


def box(name, lo, hi, owner=None):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return Body(name, box_verts((lo + hi) / 2, hi - lo), BOX_TRIS, owner)


def _sat(a, b):
    """convex pair -> (largest signed separation over all axes, that axis pointing from a to b). <= 0 means overlap."""
    cross = np.cross(a.edges[:, None, :], b.edges[None, :, :]).reshape(-1, 3)
    length = np.linalg.norm(cross, axis=1)
    axes = np.concatenate([a.axes, b.axes, cross[length > 1e-6] / length[length > 1e-6][:, None]])
    pa, pb = a.v @ axes.T, b.v @ axes.T
    ab = pb.min(0) - pa.max(0)                               # b above a
    ba = pa.min(0) - pb.max(0)                               # a above b
    sep = np.maximum(ab, ba)
    i = int(sep.argmax())
    return float(sep[i]), axes[i] * (1.0 if ab[i] >= ba[i] else -1.0)


def _point_tri(p, tri):
    """distance from every point to every triangle -> min"""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, ac = b - a, c - a
    ap = p[:, None, :] - a
    d00, d01, d11 = (ab * ab).sum(1), (ab * ac).sum(1), (ac * ac).sum(1)
    d20, d21 = (ap * ab).sum(2), (ap * ac).sum(2)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    plane = np.linalg.norm(ap - v[..., None] * ab - w[..., None] * ac, axis=2)
    best = plane[inside].min() if inside.any() else np.inf
    for s, e in ((a, b), (b, c), (c, a)):
        d = e - s
        t = np.clip(((p[:, None, :] - s) * d).sum(2) / np.maximum((d * d).sum(1), 1e-18), 0, 1)
        best = min(best, np.linalg.norm(p[:, None, :] - s - t[..., None] * d, axis=2).min())
    return float(best)


def _edges_of(tri):
    s = np.concatenate([tri[:, 0], tri[:, 1], tri[:, 2]])
    e = np.concatenate([tri[:, 1], tri[:, 2], tri[:, 0]])
    return s, e


def _edge_edge(a, b):
    """min distance between the interiors of two edge sets (end points are covered by point-triangle)"""
    (p1, q1), (p2, q2) = _edges_of(a), _edges_of(b)
    d1, d2 = (q1 - p1)[:, None, :], (q2 - p2)[None, :, :]
    r = p1[:, None, :] - p2[None, :, :]
    A, E, B = (d1 * d1).sum(2), (d2 * d2).sum(2), (d1 * d2).sum(2)
    C, F = (d1 * r).sum(2), (d2 * r).sum(2)
    den = A * E - B * B
    ok = den > 1e-12
    s = np.where(ok, (B * F - C * E) / np.where(ok, den, 1), -1)
    t = np.where(ok, (A * F - B * C) / np.where(ok, den, 1), -1)
    ok &= (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    if not ok.any():
        return np.inf
    gap = r + s[..., None] * d1 - t[..., None] * d2
    return float(np.linalg.norm(gap, axis=2)[ok].min())


def _distance(a_tri, b_tri):
    return min(_point_tri(a_tri.reshape(-1, 3), b_tri), _point_tri(b_tri.reshape(-1, 3), a_tri), _edge_edge(a_tri, b_tri))


def _pierce(a_tri, b_tri):
    """does an edge of a pass through the interior of a triangle of b (strictly: touching does not count)"""
    s, e = _edges_of(a_tri)
    a, b, c = b_tri[:, 0], b_tri[:, 1], b_tri[:, 2]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-18)[:, None]
    ds = ((s[:, None, :] - a) * n).sum(2)
    de = ((e[:, None, :] - a) * n).sum(2)
    cross = ((ds > TOL) & (de < -TOL)) | ((ds < -TOL) & (de > TOL))
    if not cross.any():
        return False
    i, j = np.nonzero(cross)
    x = s[i] + (e[i] - s[i]) * (ds[i, j] / (ds[i, j] - de[i, j]))[:, None]
    for p, q in ((a, b), (b, c), (c, a)):
        side = (np.cross(q[j] - p[j], x - p[j]) * n[j]).sum(1) / np.maximum(np.linalg.norm(q[j] - p[j], axis=1), 1e-18)
        keep = side > TOL
        x, j = x[keep], j[keep]
    return len(x) > 0


def _inside(point, body):
    """ray parity along a skewed direction"""
    d = np.array([0.5773, 0.5701, 0.5846])
    a, e1, e2 = body.tri[:, 0], body.tri[:, 1] - body.tri[:, 0], body.tri[:, 2] - body.tri[:, 0]
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = 1 / np.where(ok, det, 1)
    tv = point - a
    u = (tv * p).sum(1) * inv
    q = np.cross(tv, e1)
    v = (q @ d) * inv
    t = (q * e2).sum(1) * inv
    return int((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > TOL)).sum()) % 2 == 1


def gap(a, b, limit=0.01):
    """signed gap in metres between two bodies; values above `limit` are reported as a lower bound only"""
    box_gap = float(np.maximum(b.lo - a.hi, a.lo - b.hi).max())
    if box_gap > limit:
        return box_gap
    if a.convex and b.convex:
        sep, _ = _sat(a, b)
        if sep <= TOL:
            return min(sep, 0.0)
        if sep > limit:
            return sep
        return _distance(a.tri, b.tri)
    lo, hi = np.maximum(a.lo, b.lo) - limit, np.minimum(a.hi, b.hi) + limit
    near = lambda body: body.tri[((body.tri.max(1) >= lo) & (body.tri.min(1) <= hi)).all(1)]
    ta, tb = near(a), near(b)
    if len(ta) and len(tb) and (_pierce(ta, tb) or _pierce(tb, ta)):
        return -float(max(TOL * 2, np.minimum(a.hi - b.lo, b.hi - a.lo).min()))
    # no edge crosses: containment, or coplanar volume overlap (sample each body's inside just under its faces)
    for one, other in ((a, b), (b, a)):
        cent = one.tri.mean(1)
        for sign in (1, -1):
            probe = cent - sign * one.n * 0.0005
            sel = probe[((probe > lo + limit) & (probe < hi - limit)).all(1)][:24]
            if any(_inside(p, one) and _inside(p, other) for p in sel):
                return -float(max(TOL * 2, np.minimum(a.hi - b.lo, b.hi - a.lo).min()))
    if not len(ta) or not len(tb):
        return limit
    return _distance(ta, tb)


def pairs(bodies, margin=CLEAR):
    """broad phase: index pairs whose axis boxes come within margin (sweep on x)"""
    order = sorted(range(len(bodies)), key=lambda i: bodies[i].lo[0])
    active = []
    for i in order:
        B = bodies[i]
        active = [j for j in active if bodies[j].hi[0] + margin >= B.lo[0]]
        for j in active:
            A = bodies[j]
            if (A.lo - margin <= B.hi).all() and (B.lo - margin <= A.hi).all():
                yield (j, i)
        active.append(i)


def check(bodies, clearance=CLEAR, allow=lambda a, b: False):
    """every pair closer than the clearance, grouped by the two owners, worst first. A pair inside one construction is
    reported under (owner, owner)."""
    agg = {}
    for i, j in pairs(bodies, clearance):
        a, b = bodies[i], bodies[j]
        if allow(a, b):
            continue
        g = gap(a, b)
        if g < clearance - TOL:
            key = tuple(sorted((a.owner, b.owner)))
            n, worst = agg.get(key, (0, clearance))
            agg[key] = (n + 1, min(worst, g))
    return [dict(a=a, b=b, pairs=n, gap_mm=round(g * 1000, 2)) for (a, b), (n, g) in sorted(agg.items(), key=lambda kv: kv[1][1])]


def say(row):
    what = f"runs {-row['gap_mm']:.1f} mm into" if row['gap_mm'] < -0.1 else ('touches' if row['gap_mm'] <= 0.1 else f"is only {row['gap_mm']:.1f} mm from")
    other = 'itself' if row['a'] == row['b'] else row['b']
    return f"{row['a']} {what} {other} ({row['pairs']} pair{'s' if row['pairs'] > 1 else ''})"
