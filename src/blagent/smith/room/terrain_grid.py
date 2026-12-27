"""The adaptive all-quad terrain grid (room C4a; the owner, 28 Dec 2026: C4 then C5): a quadtree over the terrain extent by a criterion,
2:1 balanced, with GENERAL centre-vertex transition templates: every face a quad, no T-junction, no ngon.

A quadtree cell at level l spans extent / 2^l. A cell is REFINED while, over its corners, edge midpoints and centre, the surface would
deviate more than the tolerances: slope x cell > SlopeTol, |curvature| x cell^2 > CurvTol, or it lies within NearRadius of the house box
(the ground the eye walks on near the house is at least NearCell fine), down to MinCell. BALANCE (2:1): a cell with a neighbour more
than one level finer is refined itself, so a coarse edge is shared by at most two finer cells and every vertex a cell receives sits at a
quarter, the middle or three quarters of one of its edges.

TEMPLATES, one rule for all cases. A cell CARRIES the vertices it is given: the middle of each edge it shares with finer cells (their
common corner), and whatever its neighbours hand on (a middle from a same-level neighbour, a quarter or three quarters from a coarser
one, a middle from a coarser neighbour's quarter). Its boundary is its 4 corners plus the carried vertices in order; an EVEN count is
split into quads by the cell's centre O, each quad (b[2i], b[2i+1], O, b[2i-1]) over the cyclic boundary b; an ODD count gains the middle
of one more edge, the one that hands on least (the domain's boundary, then a same-level neighbour, then a coarser one), and that vertex is
handed across: a same-level neighbour takes it as its own middle (mirrored), a coarser one as its quarter or three quarters (by which
half of its edge this cell is), a finer pair needs nothing (their common corner). Handed vertices change a neighbour's count, so the
neighbour goes on the agenda; nothing is ever refined for a template (28 Dec: refining coarser neighbours re-graded the whole tree 290
times on the real site). The mesh is welded on the lattice of a quarter of the finest cell (exact integers).

    g = adaptive_grid(score, centre=(10.2, 13.2), extent=120.0, base_cell=3.75, min_cell=0.25, slope_tol=0.25, curv_tol=0.08, near_radius=12.0, near_cell=1.0)
    g['xy'] (n, 2) world, g['quads'] (m, 4) indices, g['cell'] (m,) each face's cell size, g['level'] (n,) each vertex's finest face level

score(x, y) takes world arrays and returns dict(slope=..., curv=..., dist=...) (dist: the distance to the house box in plan).
"""
import numpy as np

SIDES = ('S', 'E', 'N', 'W'); OPP = dict(S='N', N='S', E='W', W='E')   # the facing side (as a dict; OPP(s) below calls it)
OX = np.array([0, 1, 1, 0, 0.5, 1, 0.5, 0, 0.5]); OY = np.array([0, 0, 1, 1, 0, 0.5, 1, 0.5, 0.5])   # SW SE NE NW, mS mE mN mW, centre (the criterion's sample points)
_MEMO = {}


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
    COARSER leaf (checked first: an endless descent otherwise) or over finer ones (descended). Memoised per (cell, side) until the
    tree changes (_MEMO.clear())"""
    key = (cell, side); hit = _MEMO.get(key)
    if hit is not None: return hit
    n = _across(cell, side)
    if n is None: _MEMO[key] = []; return []
    l = n[0]; i, j = n[1], n[2]
    for kl in range(l - 1, -1, -1):
        anc = (kl, i >> (l - kl), j >> (l - kl))
        if anc in leaves: _MEMO[key] = [anc]; return [anc]
    out = []; stack = [(n, 0)]
    while stack:
        c, d = stack.pop()
        if c in leaves: out.append(c)
        elif d < 12:                                                                                  # a descent past the finest level means an uncovered region: never leaves, never an end
            for ch in _children(c):
                if _touches(ch, cell, side): stack.append((ch, d + 1))
    out.sort(); _MEMO[key] = out; return out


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
        _MEMO.clear()
        grow = [c for c in leaves if any(n[0] > c[0] + 1 for s in SIDES for n in leaves_across(leaves, c, s))]
        if not grow: return leaves
        for c in grow: leaves.discard(c); leaves.update(_children(c))


def _abs(side, p):
    """a position along a side's traversal as a fraction of the low coordinate (+x, +y): S and E run +, N and W run -"""
    return p if side in ('S', 'E') else 1.0 - p


def _from_abs(side, a):
    return a if side in ('S', 'E') else 1.0 - a


def _opp(side):
    return OPP[side]


def _hand(n, side, p, c):
    """the position, on the neighbour's own edge across (the opposite side, whose traversal runs the other way), of a vertex this
    cell hands on at p along its `side`; in absolute coordinates so facing sides agree. A same-level neighbour takes the same
    absolute spot; a coarser one the spot in its first or second half by this cell's index along the side; a finer pair takes
    nothing for a middle (their common corner), else the same absolute spot on the leaf covering that half"""
    a = _abs(side, p); r = _opp(side)
    if n[0] == c[0]: return round(_from_abs(r, a), 6)
    if n[0] == c[0] - 1:
        k = c[1] if side in ('S', 'N') else c[2]                                                     # this cell's index along the side's axis
        return round(_from_abs(r, a / 2 if k % 2 == 0 else 0.5 + a / 2), 6)
    if abs(a - 0.5) < 1e-9: return None                                                             # the finer pair's common corner: nothing to hand
    return round(_from_abs(r, 2 * a if a < 0.5 else 2 * a - 1), 6)                                  # the finer leaf on that half: the same absolute spot doubled


def templates(leaves):
    """per leaf the vertices it carries: {cell: {side: sorted positions}}; the middles shared with finer cells, plus what the
    neighbours hand on, to a fixed point over an agenda (see the module docstring). Every point added on a side is handed across that
    edge to every leaf there (the giver gets its own point back and stops); an odd cell gains the point that hands on least: one the
    neighbour across already carries (nothing to hand), then the boundary, a same-level neighbour, a coarser one"""
    leaves = balance(set(leaves)); carry = {c: {} for c in leaves}
    def total(c): return 4 + sum(len(v) for v in carry[c].values())
    agenda = []; queued = set()
    def add(c, t, p, frm=None):
        """the cell carries p on side t, and hands it across that edge; an odd cell goes on the agenda"""
        lst = carry[c].setdefault(t, [])
        if any(abs(p - x) < 1e-9 for x in lst): return
        lst.append(p); lst.sort()
        if total(c) % 2 and c not in queued: agenda.append(c); queued.add(c)
        across = leaves_across(leaves, c, t); a = _abs(t, p)
        for n in across:
            if n == frm: continue
            if len(across) >= 2 and abs(p - 0.5) > 1e-9: n = across[0] if a < 0.5 else across[-1]      # the finer leaf on that half
            q = _hand(n, t, p, c)
            if q is not None: add(n, _opp(t), q, frm=c)
    for c in leaves:
        for s in SIDES:
            if any(n[0] > c[0] for n in leaves_across(leaves, c, s)): add(c, s, 0.5)
    while agenda:
        c = agenda.pop(); queued.discard(c)
        if total(c) % 2 == 0: continue
        best = None
        for p_cand in (0.5, 0.25, 0.75, 0.125, 0.375, 0.625, 0.875):
            for t in SIDES:
                if any(abs(p_cand - x) < 1e-9 for x in carry[c].get(t, [])): continue
                across = leaves_across(leaves, c, t); a = _abs(t, p_cand)
                targets = [across[0] if (len(across) < 2 or abs(p_cand - 0.5) < 1e-9 or a < 0.5) else across[-1]] if across else []
                carried = any(any(abs(_hand(n, t, p_cand, c) - x) < 1e-9 for x in carry[n].get(_opp(t), [])) for n in targets if _hand(n, t, p_cand, c) is not None)
                odd_receiver = any(total(n) % 2 for n in targets)                                              # an odd neighbour turns even and the chain ends there
                rank = 0 if carried else (0.5 if odd_receiver else 1 if not across else (2 if across[0][0] == c[0] else 3))
                if best is None or rank < best[0]: best = (rank, t, p_cand)
            if best is not None and best[0] == 0: break
        rank, t, p_new = best; add(c, t, p_new)
    return leaves, carry


def cell_boundary(carry_c):
    """the cyclic boundary of a cell as keys in order: corner a, then the carried vertices on side a by position along the side's
    traversal (S +x, E +y, N -x, W -y)"""
    b = []
    for a, s in enumerate(SIDES):
        b.append(('c', a))
        ps = sorted(set(round(float(p), 6) for p in carry_c.get(s, [])))                               # along the traversal, so ascending p on every side
        b += [('p', (s, p)) for p in ps]
    return b


def cell_faces(carry_c):
    """the quads of a cell from its boundary: none carried -> the corner quad; else the centre split of an even boundary"""
    b = cell_boundary(carry_c)
    if len(b) == 4: return [(('c', 0), ('c', 1), ('c', 2), ('c', 3))]
    assert len(b) % 2 == 0, carry_c
    m = len(b) // 2
    return [(b[(2 * i) % len(b)], b[(2 * i + 1) % len(b)], ('o', 0), b[(2 * i - 1) % len(b)]) for i in range(1, m + 1)]


def _point_xy(cell, key, kmax):
    """the lattice coordinates (integers; the unit is the extent over 2^(2 kmax + 2), so a level-l cell spans f = 2^(2 kmax + 2 - l)
    units and every position a chain of hands can produce is a whole number of them) of a boundary key of a cell"""
    l, i, j = cell; f = 2 ** (2 * kmax + 2 - l); x0, y0 = i * f, j * f
    kind, v = key
    if kind == 'c': return [(x0, y0), (x0 + f, y0), (x0 + f, y0 + f), (x0, y0 + f)][v]
    if kind == 'o': return (x0 + f // 2, y0 + f // 2)
    s, p = v; q = int(round(p * f))
    return dict(S=(x0 + q, y0), E=(x0 + f, y0 + q), N=(x0 + f - q, y0 + f), W=(x0, y0 + f - q))[s]


def adaptive_grid(score, centre, extent, base_cell=3.75, min_cell=0.25, slope_tol=0.25, curv_tol=0.08, near_radius=0.0, near_cell=1.0):
    """the mesh: xy (n, 2), quads (m, 4), cell (m,), level (n,), plus the counts"""
    leaves, k0, kmax = refine(score, centre, extent, base_cell, min_cell, slope_tol, curv_tol, near_radius, near_cell)
    _MEMO.clear(); leaves, carry = templates(leaves)
    unit = extent / (2 ** (2 * kmax + 2)); verts = {}; xy = []; level = []; quads = []; cell = []
    def vid(pt, lv):
        v = verts.get(pt)
        if v is None: v = verts[pt] = len(xy); xy.append((centre[0] - extent / 2 + pt[0] * unit, centre[1] - extent / 2 + pt[1] * unit)); level.append(lv)
        elif lv > level[v]: level[v] = lv
        return v
    owner = []
    for c in sorted(leaves):
        for f in cell_faces(carry[c]): quads.append([vid(_point_xy(c, k, kmax), c[0]) for k in f]); cell.append(extent / (2 ** c[0])); owner.append(c)
    return dict(xy=np.array(xy), quads=np.array(quads, int), cell=np.array(cell), level=np.array(level), extent=extent, leaves=len(leaves), split=sum(1 for c in leaves if carry[c]),
                leaf_levels=np.array(sorted(c[0] for c in leaves)), leaf_cells=sorted(leaves), face_leaf=owner, carry={c: {k: list(v) for k, v in d.items()} for c, d in carry.items()}, levels=dict(k0=k0, kmax=kmax, base=extent / 2 ** k0, min=extent / 2 ** kmax))


def check(grid):
    """the mesh's own audit: all faces quads and used vertices, every edge shared by exactly two faces (closed), no vertex inside another
    face's edge (the T-junction test, on the lattice), every face CCW and non-degenerate"""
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
    bad = 0; kmax = grid['levels']['kmax']; scale = 2 ** (2 * kmax + 2) / float(grid.get('extent') or (grid['xy'].max() - grid['xy'].min()))
    rel = xy - xy.min(0)                                                                             # the lattice from the domain's corner (the centre need not sit on it)
    pts = np.round(rel * scale).astype(np.int64)
    if np.abs(rel * scale - pts).max() > 1e-5: issues.append('vertices off the lattice')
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
    if (area <= 1e-12).any(): issues.append('faces not CCW or degenerate: %d' % int((area <= 1e-12).sum()))
    return issues
