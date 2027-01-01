"""The erosion layer's law in numpy (room C6; the owner, 28 Dec: a SIMULATION zone in the Terrain group, its bake the cache, the frame
the stage). This module is the REFERENCE of that law, tested here: D8 steepest descent, the drained area summed down the flow tree,
stream-power incision dz = -k x A^m x S^n (A the drained area in cells, S the drop to the receiver over the cell), one smoothing pass.
The group runs the same law a frame at a time over its own lattice (templates_snippet.py, gn_terrain: THE EROSION LAYER) and re-routes
the water on the cut surface each frame, so the rills deepen and join; this module routes once on a given height map. The map writer
and reader stay for proofs and tests only (the harness bakes nothing to disk: the owner ruled the map out).

    dz = erode(z, cell=0.5, k=0.03, m=0.7, n=1.0, blur=1)      z (n, n) metres, row = y, column = x; returns dz (n, n) metres
    write_map(path, dz, rng) / read_map(path, rng)             the incision as an unsigned 16 bit map (tests and proofs)
"""
import numpy as np

OFFS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def flow(z):
    """D8 steepest descent on z (n, n): the receiver's flat index per cell (-1 for a pit or a border cell, which drains out of the
    domain) and the drained area per cell in cells (a cell's own 1 plus everything that reaches it)"""
    n = z.shape[0]; zz = np.pad(z, 1, mode='edge'); best = np.full(z.shape, -1, int); drop = np.zeros(z.shape)
    idx = np.arange(z.size).reshape(z.shape)
    for dy, dx in OFFS:
        d = z - zz[1 + dy:1 + dy + n, 1 + dx:1 + dx + n]
        better = (d > drop) & (d > 0)
        best[better] = idx[better] + dy * n + dx; drop[better] = d[better]
    border = np.zeros(z.shape, bool); border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    best[border] = -1
    rec = np.where(best >= 0, best, -1)
    ry, rx = np.divmod(np.where(rec >= 0, rec, 0), n); cy, cx = np.divmod(idx, n)
    outside = (rec >= 0) & ((ry < 0) | (ry >= n) | (rx < 0) | (rx >= n) | (np.abs(ry - cy) > 1) | (np.abs(rx - cx) > 1))   # a wrap at the border
    rec[outside] = -1
    acc = np.ones(z.size); rf = rec.ravel()
    for c in np.argsort(-z.ravel()):                                                              # from the highest cell down: each hands its water on
        r = rf[c]
        if r >= 0: acc[r] += acc[c]
    return rec, acc.reshape(z.shape)


def erode(z, cell=0.5, k=0.03, m=0.7, n=1.0, blur=1):
    """stream-power incision: dz = -k x A^m x S^n (A the drained area in cells, S the slope to the receiver in metres per metre); a pit
    or a border cell incises nothing; `blur` mass-keeping 3 x 3 passes so the cuts read as valleys, not as a staircase"""
    rec, acc = flow(z); zz = np.pad(z, 1, mode='edge'); n_ = z.shape[0]; idx = np.arange(z.size).reshape(z.shape)
    has = rec >= 0; ry, rx = np.divmod(np.where(has, rec, 0), n_)
    dist = np.hypot(ry - idx // n_, rx - idx % n_) * float(cell); dist[dist == 0] = cell
    slope = np.where(has, (z - zz[1 + ry, 1 + rx]) / dist, 0.0)
    dz = -np.where(has, k * np.power(acc, m) * np.power(np.maximum(slope, 0.0), n), 0.0)
    for _ in range(int(blur)): dz = _smooth(dz)
    return dz


def _smooth(A):
    """one 3 x 3 pass keeping the mass: the interior takes a ninth of each neighbour"""
    B = A.copy(); k = 1.0 / 9.0
    B[1:-1, 1:-1] = k * (A[:-2, :-2] + A[:-2, 1:-1] + A[:-2, 2:] + A[1:-1, :-2] + A[1:-1, 1:-1] + A[1:-1, 2:] + A[2:, :-2] + A[2:, 1:-1] + A[2:, 2:])
    return B


def encode(dz, rng):
    """the incision as the map's values in [0, 1] (UNSIGNED: black is no incision, so a missing image is neutral); row 0 is the south
    edge (Blender's pixels start at the bottom row and its UV v = 0 is the south). Returns (q, clipped), the clipped fraction being the
    cells cut more than rng, or raised, which the law never does"""
    q = np.clip(-dz / float(rng), 0.0, 1.0); return q, float(((-dz > rng) | (dz > 0)).mean())


def write_map(path, dz, rng):
    """the map as a 16 bit PNG through Pillow (the tests); Blender's own image API writes it in the harness"""
    from PIL import Image
    q, clipped = encode(dz, rng); Image.fromarray((q * 65535.0).astype(np.uint16)[::-1]).save(path); return clipped


def read_map(path, rng):
    """the map back as dz (metres, zero or negative)"""
    from PIL import Image
    return -(np.asarray(Image.open(path)).astype(np.float64) / 65535.0)[::-1] * float(rng)
