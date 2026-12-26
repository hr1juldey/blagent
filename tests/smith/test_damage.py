"""D1: the organic damage gates (red until damage.py lands in D2)."""
import numpy as np, pytest
from blagent.smith.damage import fall_stats, gates
def test_two_seeds_differ_and_pass_gates():
    a = fall_stats(seed=1); b = fall_stats(seed=2)
    assert gates(a) == []
    assert a['centroids'] != b['centroids']          # seeds change the layout
def test_grid_layout_is_rejected():
    c = [(0.25 * i, 0.065 + 0.13 * j) for i in range(4) for j in range(2)]
    assert any('lattice' in g for g in gates(dict(centroids=c, areas=[0.01] * 8, near_exposure=1.0)))
