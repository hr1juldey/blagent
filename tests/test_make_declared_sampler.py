"""WRONG-COPY TEST for the make round's declared-pair sampler (20 Dec 2026).

Two synthetic clouds whose true nearest distance is known. The OLD sampler (the first 200 points of part b's
cloud, which came from the first 250 polys only, measured one direction against a 0.6 mm inset BVH, then
0.6 mm subtracted) must FAIL both; the NEW sampler (make._SAMPLER_SRC: the WHOLE clouds of both parts,
evenly subsampled to >= CONTACT_MIN_POINTS, both directions, TRUE surface, nothing subtracted) must PASS
within 0.05 mm. The same `declared_pair_gap` source is exec'd here and into the Blender session library.
"""
import numpy as np

from blagent.plugins import make as M

TOL_MM = 0.05


def _sampler():
    ns = {}
    exec(M._SAMPLER_SRC, ns)            # the SAME source the session library runs
    return ns["declared_pair_gap"]


def _closest_on_tris(p, tris):
    """Ericson's closest point on triangle, vectorized over tris (n, 3, 3)."""
    A, B, C = tris[:, 0], tris[:, 1], tris[:, 2]
    ab, ac, ap = B - A, C - A, p - A
    d1 = (ab * ap).sum(1); d2 = (ac * ap).sum(1)
    bp = p - B; d3 = (ab * bp).sum(1); d4 = (ac * bp).sum(1)
    cp = p - C; d5 = (ab * cp).sum(1); d6 = (ac * cp).sum(1)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    n = len(A); q = np.zeros((n, 3)); done = np.zeros(n, bool)

    def put(mask, val):
        idx = np.where(mask & ~done)[0]
        q[idx] = val[idx] if val.ndim == 2 else val
        done[idx] = True

    put((d1 <= 0) & (d2 <= 0), A)
    put((d3 >= 0) & (d4 <= d3), B)
    put((d6 >= 0) & (d5 <= d6), C)
    with np.errstate(divide="ignore", invalid="ignore"):
        put((vc <= 0) & (d1 >= 0) & (d3 <= 0), A + (d1 / np.where(d1 - d3 != 0, d1 - d3, 1))[:, None] * ab)
        put((vb <= 0) & (d2 >= 0) & (d6 <= 0), A + (d2 / np.where(d2 - d6 != 0, d2 - d6, 1))[:, None] * ac)
        den = (d4 - d3) + (d5 - d6)
        put((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), B + ((d4 - d3) / np.where(den != 0, den, 1))[:, None] * (C - B))
        s = va + vb + vc
        put(~done, A + (vb / np.where(s != 0, s, 1))[:, None] * ab + (vc / np.where(s != 0, s, 1))[:, None] * ac)
    return q


class FakeBVH:
    """The mathutils.bvhtree.BVHTree.find_nearest contract: (co, normal, index, dist); brute force."""

    def __init__(self, tris, inset_m=0.0):
        t = tris.copy()
        if inset_m:
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            n /= np.linalg.norm(n, axis=1)[:, None]
            t = t - n[:, None, :] * inset_m            # every polygon inset along its own normal
        self.tris = t

    def find_nearest(self, p):
        q = _closest_on_tris(np.asarray(p, float), self.tris)
        d = np.linalg.norm(q - np.asarray(p, float), axis=1)
        i = int(np.argmin(d))
        return (tuple(q[i]), (0.0, 0.0, 1.0), i, float(d[i]))


def to_mesh(tris):
    """Triangles (m) -> (co, polys): the world vertex array and index triples, as make_measure sees them."""
    v = np.unique(np.round(tris.reshape(-1, 3), 9), axis=0)
    idx = {tuple(x): i for i, x in enumerate(v)}
    polys = [[idx[tuple(np.round(x, 9))] for x in t] for t in tris]
    return v, polys


def old_cloud(polys, co):
    """The pre-20-Dec cloud: verts of the FIRST 250 polys (<= 250) + <= 250 spread face centres."""
    idx = np.unique(np.concatenate([np.asarray(p) for p in polys[:250]]))
    v = co[idx]
    if len(v) > 250:
        v = v[::max(1, len(v) // 250)]
    sel = polys if len(polys) <= 250 else polys[::max(1, len(polys) // 250)]
    return np.vstack([v, np.array([co[np.asarray(q)].mean(axis=0) for q in sel])])


def new_cloud(polys, co):
    """The whole cloud: EVERY vertex + EVERY face centre, evenly subsampled to >= CONTACT_MIN_POINTS."""
    arr = np.asarray(polys)
    cloud = np.vstack([co[np.unique(arr.reshape(-1))], co[arr].mean(axis=1)])
    if len(cloud) > M.CONTACT_MIN_POINTS:
        cloud = cloud[::max(1, len(cloud) // M.CONTACT_MIN_POINTS)]
    return cloud


def old_gap_mm(cloud_a, cloud_b, tris_a):
    """The old measure verbatim: pts[b][:200] against part a's 0.6 mm-inset BVH, then g = nearest - 0.6."""
    tree = FakeBVH(tris_a, inset_m=M.CLASH_INSET_M)
    g = min(tree.find_nearest(p)[3] for p in cloud_b[:200])
    return round(max(0.0, g * 1000.0 - 0.6), 2)


def new_gap_mm(tris_a, tris_b):
    pa, ca = to_mesh(tris_a)
    pb, cb = to_mesh(tris_b)
    gap = _sampler()(new_cloud(ca, pa), new_cloud(cb, pb), FakeBVH(tris_a), FakeBVH(tris_b), lambda xyz: xyz)
    return round(gap[0] * 1000.0, 3), gap[1], gap[2]


def _quads_to_tris(quads):
    return np.array([[q[0], q[1], q[2]] for q in quads] + [[q[0], q[2], q[3]] for q in quads])


def box_with_dense_far_face(lo, hi, n=20):
    """Box lo..hi whose face x = hi.x is an n x n grid and comes FIRST in the poly list."""
    ys = np.linspace(lo[1], hi[1], n + 1); zs = np.linspace(lo[2], hi[2], n + 1)
    quads = [[[hi[0], ys[i], zs[j]], [hi[0], ys[i + 1], zs[j]], [hi[0], ys[i + 1], zs[j + 1]], [hi[0], ys[i], zs[j + 1]]]
             for i in range(n) for j in range(n)]
    x0, x1, y0, y1, z0, z1 = lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]
    rest = [[[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]],       # z0
            [[x0, y0, z1], [x0, y1, z1], [x1, y1, z1], [x1, y0, z1]],       # z1
            [[x0, y0, z0], [x0, y0, z1], [x1, y0, z1], [x1, y0, z0]],       # y0
            [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]],       # y1
            [[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]]]       # x0 (the face that touches A)
    return _quads_to_tris(quads + rest)


def washer(r_in, r_out, z0, z1, n=64):
    """A plate with an n-gon hole: faces z0/z1 (r_in..r_out), the hole wall, the outer wall."""
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    quads = []
    for i in range(n):
        a, b = ang[i], ang[(i + 1) % n]
        quads += [[[r_out * np.cos(a), r_out * np.sin(a), z0], [r_out * np.cos(b), r_out * np.sin(b), z0],
                   [r_in * np.cos(b), r_in * np.sin(b), z0], [r_in * np.cos(a), r_in * np.sin(a), z0]],      # bottom
                  [[r_in * np.cos(a), r_in * np.sin(a), z1], [r_in * np.cos(b), r_in * np.sin(b), z1],
                   [r_out * np.cos(b), r_out * np.sin(b), z1], [r_out * np.cos(a), r_out * np.sin(a), z1]],  # top
                  [[r_in * np.cos(a), r_in * np.sin(a), z0], [r_in * np.cos(b), r_in * np.sin(b), z0],
                   [r_in * np.cos(b), r_in * np.sin(b), z1], [r_in * np.cos(a), r_in * np.sin(a), z1]],      # hole wall
                  [[r_out * np.cos(b), r_out * np.sin(b), z0], [r_out * np.cos(a), r_out * np.sin(a), z0],
                   [r_out * np.cos(a), r_out * np.sin(a), z1], [r_out * np.cos(b), r_out * np.sin(b), z1]]]  # outer wall
    return _quads_to_tris(quads)


def cylinder(r, z0, z1, n=64, bands=15):
    """An n-gon cylinder: end caps FIRST (the old first-250-polys cloud), then the wall bands from the TOP down."""
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    tris = []
    for z in (z0, z1):
        c = [0.0, 0.0, z]
        for i in range(n):
            a, b = ang[i], ang[(i + 1) % n]
            tris.append([c, [r * np.cos(a), r * np.sin(a), z], [r * np.cos(b), r * np.sin(b), z]][::(1 if z == z0 else -1)])
    zs = np.linspace(z0, z1, bands + 1)
    for k in range(bands, 0, -1):                 # top band first
        za, zb = zs[k], zs[k - 1]
        for i in range(n):
            a, b = ang[i], ang[(i + 1) % n]
            pa, pb = [r * np.cos(a), r * np.sin(a)], [r * np.cos(b), r * np.sin(b)]
            tris.append([[pa[0], pa[1], zb], [pa[0], pa[1], za], [pb[0], pb[1], za]])
            tris.append([[pa[0], pa[1], zb], [pb[0], pb[1], za], [pb[0], pb[1], zb]])
    return np.array(tris, float)


def test_boxes_touching_on_a_face():
    """True nearest distance 0: box B sits on box A's +x face, but B's first 250 polys are its FAR face (10 mm)."""
    mm = 0.001
    a = box_with_dense_far_face([-10 * mm, -10 * mm, -10 * mm], [0.0, 10 * mm, 10 * mm])
    b = box_with_dense_far_face([0.0, -10 * mm, -10 * mm], [10 * mm, 10 * mm, 10 * mm])
    pa, ca = to_mesh(a); pb, cb = to_mesh(b)
    old = old_gap_mm(old_cloud(ca, pa), old_cloud(cb, pb), a)
    new, qa, qb = new_gap_mm(a, b)
    print(f"\n[boxes touching] true 0.0 mm | OLD sampler (first 200 pts, inset -0.6): {old} mm -> "
          f"{'PASS' if abs(old) <= TOL_MM else 'FAIL'} | NEW sampler (whole clouds, both dirs): {new} mm -> "
          f"{'PASS' if abs(new) <= TOL_MM else 'FAIL'}; nearest points a={[round(x * 1000, 3) for x in qa]} "
          f"b={[round(x * 1000, 3) for x in qb]} mm")
    assert abs(old) > TOL_MM, "the old sampler must FAIL this copy"
    assert abs(new) <= TOL_MM


def test_shank_in_hole_1mm():
    """True nearest distance 1.0 mm: a 16 mm shank (64-gon) in an 18 mm hole (64-gon) in a 10 mm plate."""
    mm = 0.001
    plate = washer(9 * mm, 20 * mm, 0.0, 10 * mm, n=64)
    shank = cylinder(8 * mm, -10 * mm, 20 * mm, n=64)
    pp, cp = to_mesh(plate); ps, cs = to_mesh(shank)
    old = old_gap_mm(old_cloud(cp, pp), old_cloud(cs, ps), plate)
    new, qa, qb = new_gap_mm(plate, shank)
    print(f"\n[shank in hole] true 1.0 mm | OLD sampler: {old} mm -> {'PASS' if abs(old - 1.0) <= TOL_MM else 'FAIL'} "
          f"| NEW sampler: {new} mm -> {'PASS' if abs(new - 1.0) <= TOL_MM else 'FAIL'}; "
          f"nearest points plate={[round(x * 1000, 3) for x in qa]} shank={[round(x * 1000, 3) for x in qb]} mm")
    assert abs(old - 1.0) > TOL_MM, "the old sampler must FAIL this copy"
    assert abs(new - 1.0) <= TOL_MM
