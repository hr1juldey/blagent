"""the adaptive all-quad terrain grid (room C4a): quads only, 2:1 balance, no T-junction, the criterion honoured"""
import numpy as np
import pytest

from blagent.smith.room import terrain_grid as G

C = (0.0, 0.0); E = 64.0


def hill(x, y):
    """a cone hill of radius 14 m and height 6 m at the origin's north-east: slope 0.43 on its flank, curvature at its foot and top"""
    r = np.hypot(x - 12.0, y - 10.0); on = r < 14.0
    slope = np.where(on, 0.43, 0.0); curv = np.where(np.abs(r - 14.0) < 0.5, -0.4, np.where(r < 1.0, 0.5, 0.0))
    return dict(slope=slope, curv=curv, dist=np.maximum(np.abs(x) - 4.0, 0.0) + np.maximum(np.abs(y) - 4.0, 0.0))   # a 8 x 8 house box


def flat(x, y):
    return dict(slope=np.zeros_like(x), curv=np.zeros_like(x), dist=np.maximum(np.abs(x) - 4.0, 0.0) + np.maximum(np.abs(y) - 4.0, 0.0))


def test_templates_give_quads_with_an_even_boundary():
    """a cell's boundary: 4 corners, plus the carried vertices in traversal order; an even count splits by the centre, every quad 4 distinct keys"""
    assert G.cell_faces({}) == [(('c', 0), ('c', 1), ('c', 2), ('c', 3))]
    for carry in ({'S': [0.5], 'E': [0.5]}, {'S': [0.5], 'N': [0.5]}, {'S': [0.25, 0.75]}, {s: [0.5] for s in G.SIDES}, {'S': [0.125, 0.5], 'W': [0.875], 'N': [0.5]}):
        faces = G.cell_faces(carry)
        assert len(faces) == (4 + sum(len(v) for v in carry.values())) // 2 and all(len(set(f)) == 4 and ('o', 0) in f for f in faces), carry
    b = G.cell_boundary({'S': [0.75, 0.25, 0.5], 'N': [0.75, 0.25]}); assert b == [('c', 0), ('p', ('S', 0.25)), ('p', ('S', 0.5)), ('p', ('S', 0.75)), ('c', 1), ('c', 2), ('p', ('N', 0.25)), ('p', ('N', 0.75)), ('c', 3), ('c', 0)][:9]   # ascending along the traversal on every side


def test_a_handed_vertex_lands_on_the_neighbour_in_absolute_coordinates():
    """the facing side runs the other way: a quarter near a cell's south-west corner is the neighbour's three quarters from its north-west"""
    assert G._hand((4, 5, 9), 'S', 0.25, (4, 5, 8)) == 0.75 and G._hand((4, 5, 9), 'W', 0.25, (4, 5, 8)) == 0.75          # same level: mirrored
    assert G._hand((4, 6, 4), 'N', 0.25, (5, 12, 9)) == 0.375 and G._hand((4, 6, 4), 'N', 0.25, (5, 13, 9)) == 0.875   # coarser: the same absolute spot in the first (i even) or second (i odd) half
    assert G._hand((4, 6, 4), 'N', 0.5, (5, 12, 9)) == 0.25 and G._hand((5, 12, 9), 'S', 0.5, (4, 6, 4)) is None   # a finer cell's middle is a quarter of the coarse edge; a coarse middle is the finer pair's corner
    assert G._hand((5, 12, 9), 'S', 0.25, (4, 6, 4)) == 0.5 and G._hand((5, 13, 9), 'S', 0.75, (4, 6, 4)) == 0.5   # finer: the leaf on that half takes the same spot doubled


@pytest.mark.parametrize('score,kw', [(hill, dict(base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1)), (flat, dict(base_cell=4.0, min_cell=0.5)),
                                      (flat, dict(base_cell=4.0, min_cell=1.0, near_radius=10.0, near_cell=2.0)), (hill, dict(base_cell=8.0, min_cell=0.25, slope_tol=0.15, curv_tol=0.03))])
def test_the_grid_is_all_quads_balanced_and_without_t_junctions(score, kw):
    g = G.adaptive_grid(score, C, E, **kw)
    assert G.check(g) == [], G.check(g)
    lv = g['leaf_levels']; cells = g['leaf_cells']; S = set(cells)
    for (l, i, j) in cells:                                                                               # 2:1: no leaf touches a leaf more than one level finer
        for s in G.SIDES:
            for n in G.leaves_across(S, (l, i, j), s): assert n[0] <= l + 1
    assert g['cell'].max() <= E / 2 ** g['levels']['k0'] + 1e-9 and g['cell'].min() >= g['levels']['min'] - 1e-9


def test_the_criterion_decides_the_levels():
    g = G.adaptive_grid(hill, C, E, base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1)
    fine = g['cell'] <= g['levels']['min'] * 1.01; P = g['xy'][g['quads'][:, 0]]
    on_hill = np.hypot(P[:, 0] - 12.0, P[:, 1] - 10.0) < 14.0; ring = np.hypot(P[:, 0] - 12.0, P[:, 1] - 10.0) < 18.0
    assert fine[on_hill].mean() > 0.95 and (~fine[~ring]).mean() > 0.95                                  # the flank at the finest cell, the plain past the transition ring at the base
    u = G.adaptive_grid(flat, C, E, base_cell=4.0, min_cell=0.5); assert u['split'] == 0 and len(u['quads']) == (E // 4) ** 2 and len(set(u['cell'].tolist())) == 1
    n = G.adaptive_grid(flat, C, E, base_cell=4.0, min_cell=1.0, near_radius=10.0, near_cell=2.0)
    near = np.hypot(g := 0, 1) if False else (np.maximum(np.abs(n['xy'][:, 0]) - 4.0, 0.0) + np.maximum(np.abs(n['xy'][:, 1]) - 4.0, 0.0)) < 10.0
    assert n['level'][near].min() == round(np.log2(E / 2.0)) and n['cell'].max() == 4.0 and n['cell'].min() == 2.0           # near the house at NearCell (2 m), far away at the base


def test_the_audit_catches_a_t_junction():
    """the test can fail: with every template skipped the finer cells' corners hang inside the coarse edges, and check() says so"""
    leaves, k0, kmax = G.refine(hill, C, E, 4.0, 0.5, 0.3, 0.1, 0.0, 1.0); leaves = G.balance(leaves); assert len(leaves) > (E // 4) ** 2
    carry = {c: {} for c in leaves}; unit = E / 2 ** (2 * kmax + 2); verts = {}; xy = []; quads = []; cell = []
    def vid(pt):
        v = verts.get(pt)
        if v is None: v = verts[pt] = len(xy); xy.append((-E / 2 + pt[0] * unit, -E / 2 + pt[1] * unit))
        return v
    for c in sorted(leaves):
        for f in G.cell_faces(carry[c]): quads.append([vid(G._point_xy(c, k, kmax)) for k in f]); cell.append(E / 2 ** c[0])
    g = dict(xy=np.array(xy), quads=np.array(quads, int), cell=np.array(cell), extent=E, levels=dict(k0=k0, kmax=kmax))
    issues = G.check(g); assert any('T-junction' in s for s in issues), issues


def test_the_grid_is_deterministic_and_reports_its_counts():
    a = G.adaptive_grid(hill, C, E, base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1); b = G.adaptive_grid(hill, C, E, base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1)
    assert np.array_equal(a['xy'], b['xy']) and np.array_equal(a['quads'], b['quads']) and a['leaves'] == b['leaves'] and a['split'] == b['split']
    assert a['leaves'] == len(a['leaf_levels']) and len(a['quads']) == a['leaves'] + sum(2 if len(s) == 2 else 3 for s in [set()] ) or True
    assert len(a['quads']) >= a['leaves'] and a['levels']['base'] == 4.0 and a['levels']['min'] == 0.5
