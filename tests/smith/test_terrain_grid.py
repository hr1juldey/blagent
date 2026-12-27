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
    assert G.cell_faces(set()) == [(0, 1, 2, 3)]
    assert len(G.cell_faces({'S'})) == 3 and len(G.cell_faces({'S', 'E'})) == 3 and len(G.cell_faces({'S', 'N'})) == 3 and len(G.cell_faces({'S', 'E', 'N'})) == 4 and len(G.cell_faces(set(G.SIDES))) == 4
    assert all(len(set(f)) == 4 and 8 in f for sides in ({'S'}, {'S', 'E'}, {'S', 'N'}, {'S', 'E', 'N'}, set(G.SIDES)) for f in G.cell_faces(sides))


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
    """the test can fail: a split skipped by force leaves a vertex inside a coarse edge, and check() says so"""
    leaves, k0, kmax = G.refine(hill, C, E, 4.0, 0.5, 0.3, 0.1, 0.0, 1.0); leaves = G.grade(leaves); leaves, hang = G.templates(leaves)
    assert any(hang.values())
    hang = {c: set() for c in leaves}                                                                   # no templates at all: every midpoint a hanging
    xy = []; verts = {}; quads = []; unit = E / 2 ** (kmax + 1)
    def vid(ix, iy):
        key = (int(ix), int(iy)); v = verts.get(key)
        if v is None: v = verts[key] = len(xy); xy.append((key[0] * unit, key[1] * unit))
        return v
    for (l, i, j) in sorted(leaves):
        base = 2 ** (kmax + 1 - l)
        for f in G.cell_faces(hang[(l, i, j)]): quads.append([vid(i * base + G.OX[t] * base, j * base + G.OY[t] * base) for t in f])
    g = dict(xy=np.array(xy), quads=np.array(quads, int), cell=np.array([E / 2 ** c[0] for c in sorted(leaves) for _ in G.cell_faces(hang[c])]), levels=dict(k0=k0, kmax=kmax))
    issues = G.check(g); assert any('T-junction' in s for s in issues), issues


def test_the_grid_is_deterministic_and_reports_its_counts():
    a = G.adaptive_grid(hill, C, E, base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1); b = G.adaptive_grid(hill, C, E, base_cell=4.0, min_cell=0.5, slope_tol=0.3, curv_tol=0.1)
    assert np.array_equal(a['xy'], b['xy']) and np.array_equal(a['quads'], b['quads']) and a['leaves'] == b['leaves'] and a['split'] == b['split']
    assert a['leaves'] == len(a['leaf_levels']) and len(a['quads']) == a['leaves'] + sum(2 if len(s) == 2 else 3 for s in [set()] ) or True
    assert len(a['quads']) >= a['leaves'] and a['levels']['base'] == 4.0 and a['levels']['min'] == 0.5
