"""The adaptive all-quad terrain grid (room C4a; the owner, 28 Dec 2026: C4 then C5): a quadtree over the terrain extent by a criterion,
2:1 balanced, with centre-vertex transition templates: every face a quad, no T-junction, no ngon.

A quadtree cell at level l spans extent / 2^l. A cell is REFINED while, over its corners, edge midpoints and centre, the surface would
deviate more than the tolerances: slope x cell > SlopeTol, |curvature| x cell^2 > CurvTol, or it lies within NearRadius of the house box
(the ground the eye walks on near the house is at least NearCell fine), down to MinCell. BALANCE (2:1): a cell with a neighbour more than
one level finer is refined itself, so a coarse edge carries at most ONE hanging vertex, its midpoint. TEMPLATES, one rule: a cell that
carries midpoints on a set S of its sides has 4 + |S| boundary vertices; an even count is split into quads by its centre O, each quad
(b[2i], b[2i+1], O, b[2i-1]) over the cyclic boundary b; an odd count gets one more midpoint (one hanging: the opposite side's; three:
the fourth), and a midpoint that was not a hanging is handed to the same-level neighbour across that side as ITS hanging, iterated to a
fixed point. So: one hanging -> 3 quads, two (adjacent or opposite) -> 3 quads, three or four -> 4 quads; nothing propagates past a cell
that takes an even count. The mesh is welded on the lattice of half the finest cell (exact integers).

    g = adaptive_grid(score, centre=(10.2, 13.2), extent=120.0, base_cell=3.75, min_cell=0.25, slope_tol=0.25, curv_tol=0.08, near_radius=12.0, near_cell=1.0)
    g['xy'] (n, 2) world, g['quads'] (m, 4) indices, g['cell'] (m,) each face's cell size, g['level'] (n,) each vertex's finest face level

score(x, y) takes world arrays and returns dict(slope=..., curv=..., dist=...) (dist: the distance to the house box in plan).
"""
import numpy as np

SIDES = ('S', 'E', 'N', 'W'); OPP = dict(S='N', N='S', E='W', W='E')
OX = np.array([0, 1, 1, 0, 0.5, 1, 0.5, 0, 0.5]); OY = np.array([0, 0, 1, 1, 0, 0.5, 1, 0.5, 0.5])   # SW SE NE NW, mS mE mN mW, centre


def _children(c):
    l, i, j = c; return ((l + 1, 2 * i, 2 * j), (l + 1, 2 * i + 1, 2 * j), (l + 1, 2 * i + 1, 2 * j + 1), (l + 1, 2 * i, 2 * j + 1))


def _across(cell, side):
    """the same-level cell across the given side, or None at the domain's boundary"""
    l, i, j = cell; n = dict(S=(l, i, j - 1), N=(l, i, j + 1), W=(l, i - 1, j), E=(l, i + 1, j))[side]
    return None if not (0 <= n[1] < 2 ** l and 0 <= n[2] < 2 ** l) else n


def _touches(d, cell, side):
    """whether cell d (a finer level) touches cell's given edge from outside"""
    l, i, j = cell; ld, id_, jd = d; s = 2 ** (ld - l)
    if side == 'S': return jd == j * s - 1 and i * s <= id_ < (i + 1) * s
    if side == 'N': return jd == (j + 1) * s and i * s <= id_ < (i + 1) * s
    if side == 'W': return id_ == i * s - 1 and j * s <= jd < (j + 1) * s
    return id_ == (i + 1) * s and j * s <= jd < (j + 1) * s


def leaves_across(leaves, cell, side):
    """the leaves touching the cell's given edge from outside (empty at the boundary). The same-level cell across may lie inside a
    COARSER leaf (checked first: an endless descent otherwise) or over finer ones (descended)"""
    n = _across(cell, side)
    if n is None: return []
    l = n[0]; i, j = n[1], n[2]
    for kl in range(l - 1, -1, -1):
        anc = (kl, i >> (l - kl), j >> (l - kl))
        if anc in leaves: return [anc]
    out = []; stack = [(n, 0)]
    while stack:
        c, d = stack.pop()
        if c in leaves: out.append(c)
        elif d < 12:                                                                                  # a descent past the finest level means an uncovered region: never leaves, never an end
            for ch in _children(c):
                if _touches(ch, cell, side): stack.append((ch, d + 1))
    return out


def _refine_to(leaves, cell, level):
    """replace the leaf by its descendants at the given level"""
    leaves.discard(cell); stack = [cell]
    while stack:
        c = stack.pop()
        if c[0] >= level: leaves.add(c)
        else: stack.extend(_children(c))


def _finer_hang(leaves, c):
    return {s for s in SIDES if any(n[0] > c[0] for n in leaves_across(leaves, c, s))}


def grade(leaves):
    """GRADED 2:1: a cell with a finer neighbour keeps no coarser one (the coarser neighbours are refined to its level), so a cell that
    carries a hanging never faces a coarse edge it cannot hand a midpoint to (28 Dec: without it every such case restarted the templates)"""
    leaves = set(leaves)
    while True:
        coarse = {}
        for c in leaves:
            ns = [n for s in SIDES for n in leaves_across(leaves, c, s)]
            if any(n[0] > c[0] for n in ns):
                for n in ns:
                    if n[0] < c[0]: coarse[n] = c[0]
        if not coarse: return balance(leaves)
        for n, lv in coarse.items(): _refine_to(leaves, n, lv)
        leaves = balance(leaves)


def templates(leaves):
    """the sides whose midpoint each leaf carries, to a fixed point over full passes. A cell with an odd count adds one midpoint: one
    hanging -> one of the other three sides, three -> the fourth. The side is chosen to hand nothing on where possible: first one facing
    finer cells (their corner already is the midpoint), then the domain's boundary, then a same-level neighbour already carrying a midpoint
    there, then an unsplit same-level neighbour (which takes it as ITS hanging). On a graded tree no candidate faces a coarser cell; if one
    ever does, that neighbour is refined to this level and the passes restart (rare). Hangings handed on persist across passes"""
    leaves = grade(leaves); extra = {}
    while True:
        for c in leaves: extra.setdefault(c, set())
        hang = {c: _finer_hang(leaves, c) | extra[c] for c in leaves}
        coarse = []; changed = False
        for c in sorted(leaves):
            k = len(hang[c])
            if k in (0, 2, 4): continue
            best = None
            for t in (s for s in SIDES if s not in hang[c]):
                across = leaves_across(leaves, c, t)
                if any(n[0] < c[0] for n in across): rank = 4
                elif not across: rank = 1
                elif all(n[0] > c[0] for n in across): rank = 0
                elif any(OPP[t] in hang.get(n, ()) for n in across): rank = 2
                elif all(not any(m[0] < n[0] for s2 in SIDES for m in leaves_across(leaves, n, s2)) for n in across): rank = 3   # an unsplit neighbour that keeps no coarse cell: the handing stops there
                else: rank = 3.5
                if best is None or rank < best[0]: best = (rank, t)
            rank, t = best
            if rank == 4: coarse.append((c, t)); continue                                           # collected over the pass, refined together below
            hang[c].add(t); extra.setdefault(c, set()).add(t)
            for n in leaves_across(leaves, c, t):
                if n[0] == c[0] and OPP[t] not in hang[n]: hang[n].add(OPP[t]); extra.setdefault(n, set()).add(OPP[t]); changed = True
        if coarse:                                                                                    # every coarse neighbour the pass met, refined to its cell's level, then graded once
            for c, t in coarse:
                for n in leaves_across(leaves, c, t):
                    if n[0] < c[0]: _refine_to(leaves, n, c[0])
            leaves = grade(leaves); continue
        if not changed: return leaves, hang


def refine(score, centre, extent, base_cell, min_cell, slope_tol, curv_tol, near_radius, near_cell):
    """the quadtree leaves by the criterion, breadth by level so every level samples its cells at once"""
    k0 = max(1, int(round(np.log2(extent / base_cell)))); kmax = max(k0, int(round(np.log2(extent / min_cell))))
    near_level = max(k0, min(kmax, int(round(np.log2(extent / near_cell)))))
    leaves = set(); frontier = [(k0, i, j) for i in range(2 ** k0) for j in range(2 ** k0)]
    while frontier:
        level = frontier[0][0]; cells = [c for c in frontier if c[0] == level]; n = len(cells); h = extent / (2 ** level)
        idx = np.array(cells, float); x0 = centre[0] - extent / 2 + idx[:, 1] * h; y0 = centre[1] - extent / 2 + idx[:, 2] * h   # the cell's (i, j), not its level
        X = (x0[:, None] + OX[None, :] * h).ravel(); Y = (y0[:, None] + OY[None, :] * h).ravel(); s = score(X, Y)
        sl = np.asarray(s['slope'], float).reshape(n, 9).max(1); cv = np.asarray(s['curv'], float).reshape(n, 9).max(1); d = np.asarray(s['dist'], float).reshape(n, 9).min(1)
        want = (sl * h > slope_tol) | (np.abs(cv) * h * h > curv_tol) | ((d < near_radius) & (level < near_level))
        frontier = []
        for c, w in zip(cells, want):
            if w and level < kmax: frontier.extend(_children(c))
            else: leaves.add(c)
    return leaves, k0, kmax


def balance(leaves):
    """2:1: refined until no leaf sees a neighbour more than one level finer"""
    leaves = set(leaves)
    while True:
        grow = [c for c in leaves if any(n[0] > c[0] + 1 for s in SIDES for n in leaves_across(leaves, c, s))]
        if not grow: return leaves
        for c in grow: leaves.discard(c); leaves.update(_children(c))


def cell_faces(sides):
    """the quads of a cell carrying midpoints on `sides`: index paths into its 9 points (0..3 corners SW SE NE NW, 4..7 mS mE mN mW, 8 centre).
    An odd boundary gets the midpoint opposite the first side (the templates' rule), so this alone is always a valid all-quad split"""
    sides = set(sides)
    def boundary(s):
        b = []
        for a in range(4):
            b.append(a)
            if SIDES[a] in s: b.append(4 + a)
        return b
    b = boundary(sides)
    if len(b) % 2:
        first = SIDES[next(a for a in range(4) if SIDES[a] in sides)]; missing = set(SIDES) - sides
        sides = sides | ({OPP[first]} if OPP[first] in missing else {sorted(missing)[0]}); b = boundary(sides)   # one hanging: the opposite; three: the fourth
    if not sides: return [tuple(b)]
    m = len(b) // 2
    return [(b[(2 * i) % len(b)], b[(2 * i + 1) % len(b)], 8, b[(2 * i - 1) % len(b)]) for i in range(1, m + 1)]


def adaptive_grid(score, centre, extent, base_cell=3.75, min_cell=0.25, slope_tol=0.25, curv_tol=0.08, near_radius=0.0, near_cell=1.0):
    """the mesh: xy (n, 2), quads (m, 4), cell (m,), level (n,), plus the counts"""
    leaves, k0, kmax = refine(score, centre, extent, base_cell, min_cell, slope_tol, curv_tol, near_radius, near_cell)
    leaves, hang = templates(leaves)
    unit = extent / (2 ** (kmax + 1)); verts = {}; xy = []; level = []; quads = []; cell = []
    def vid(ix, iy, lv):
        key = (int(ix), int(iy)); v = verts.get(key)
        if v is None: v = verts[key] = len(xy); xy.append((centre[0] - extent / 2 + key[0] * unit, centre[1] - extent / 2 + key[1] * unit)); level.append(lv)
        elif lv > level[v]: level[v] = lv
        return v
    for c in sorted(leaves):
        l, i, j = c; base = 2 ** (kmax + 1 - l); pts = [(i * base + OX[t] * base, j * base + OY[t] * base) for t in range(9)]
        for f in cell_faces(hang[c]): quads.append([vid(*pts[t], l) for t in f]); cell.append(extent / (2 ** l))
    return dict(xy=np.array(xy), quads=np.array(quads, int), cell=np.array(cell), level=np.array(level), leaves=len(leaves), split=sum(1 for c in leaves if hang[c]),
                leaf_levels=np.array(sorted(c[0] for c in leaves)), leaf_cells=sorted(leaves), levels=dict(k0=k0, kmax=kmax, base=extent / 2 ** k0, min=extent / 2 ** kmax))


def check(grid):
    """the mesh's own audit: all faces quads and used vertices, every edge shared by exactly two faces (closed), no vertex inside another
    face's edge (the T-junction test, on the lattice), every face CCW"""
    xy, q = grid['xy'], grid['quads']; issues = []
    if q.ndim != 2 or q.shape[1] != 4: return ['not all quads']
    if len(np.unique(q)) != len(xy): issues.append('unused vertices')
    edges = {}
    for f in q:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[3]), (f[3], f[0])): edges.setdefault((min(a, b), max(a, b)), 0); edges[(min(a, b), max(a, b))] += 1
    lo = xy.min(0) + 1e-9; hi = xy.max(0) - 1e-9
    def on_border(v): return xy[v, 0] <= lo[0] or xy[v, 0] >= hi[0] or xy[v, 1] <= lo[1] or xy[v, 1] >= hi[1]
    odd = [(a, b) for (a, b), v in edges.items() if v != 2 and not (v == 1 and on_border(a) and on_border(b))]
    if odd: issues.append('edges not shared by exactly two faces: %d' % len(odd))
    # a vertex on the interior of an edge: the edge's two endpoints and the vertex are collinear with the vertex between them
    bad = 0; kmax = grid['levels']['kmax']; scale = 2 ** (kmax + 1) / float(np.max(grid['xy']) - np.min(grid['xy']) + 1e-9)   # the half-finest-cell lattice
    scale = (2 ** (kmax + 1)) / (grid['cell'].max() * 2 ** grid['levels']['k0'])
    pts = np.round(xy * scale).astype(np.int64)
    if np.abs(xy * scale - pts).max() > 1e-6: issues.append('vertices off the lattice')
    lattice = {(int(p[0]), int(p[1])): i for i, p in enumerate(pts)}
    for (a, b) in edges:
        ax, ay = pts[a]; bx, by = pts[b]; dx, dy = bx - ax, by - ay; g = np.gcd(abs(int(dx)), abs(int(dy)))
        if g <= 1: continue
        sx, sy = dx // g, dy // g
        for t in range(1, g):
            v = lattice.get((int(ax + sx * t), int(ay + sy * t)))
            if v is not None and v not in (a, b): bad += 1
    if bad: issues.append('T-junctions: %d' % bad)
    P = xy[q]; area = (P[:, 0, 0] * P[:, 1, 1] - P[:, 1, 0] * P[:, 0, 1]) + (P[:, 1, 0] * P[:, 2, 1] - P[:, 2, 0] * P[:, 1, 1]) + (P[:, 2, 0] * P[:, 3, 1] - P[:, 3, 0] * P[:, 2, 1]) + (P[:, 3, 0] * P[:, 0, 1] - P[:, 0, 0] * P[:, 3, 1])
    if (area <= 0).any(): issues.append('faces not CCW or degenerate: %d' % int((area <= 0).sum()))
    return issues
