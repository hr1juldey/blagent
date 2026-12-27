"""terrain variants with control (room C5): the spec, the readings, the diversity filter"""
import numpy as np
import pytest

from blagent.smith.room import terrain_variants as V


def test_a_variant_is_the_archetype_knobs_the_seed_and_the_explicit_overrides():
    v = V.variant('basin_3', 'basin', 21, GullyErosion=0.0, TiltDir=45.0)
    assert v['inputs']['Rise'] == 6.0 and v['inputs']['Seed'] == 21 and v['inputs']['GullyErosion'] == 0.0 and v['inputs']['TiltDir'] == 45.0
    assert set(v['inputs']) >= {'Tilt', 'Rise', 'MaxHeight', 'MidAmp', 'NearAmp', 'GullyErosion', 'Seed'} and 'BoxMin' not in v['inputs']   # the box is never a variant's


def test_candidates_spread_the_archetypes_and_the_seeds():
    c = V.candidates(7); assert [x['archetype'] for x in c] == list(V.ARCHETYPES) and len({x['inputs']['Seed'] for x in c}) == 7
    assert len({round(x['inputs']['TiltDir']) for x in c}) == 7


def _mesh(kind, seed=0):
    rng = np.random.default_rng(seed); g = np.linspace(-60, 60, 121); x, y = np.meshgrid(g, g); r = np.hypot(x, y); far = np.clip((r - 16) / 40, 0, 1)
    if kind == 'plain': z = 0.1 * np.sin(x / 7) * far
    elif kind == 'hills': z = (6 * np.abs(np.sin(x / 23 + seed) * np.cos(y / 19)) * far)
    elif kind == 'hillside': z = 0.1 * x * far + 0.3 * np.sin(y / 9) * far
    elif kind == 'basin': z = 6 * far ** 2
    else: z = np.zeros_like(x)
    slope = np.abs(np.gradient(z)[0]) + np.abs(np.gradient(z)[1])
    return dict(co=np.c_[x.ravel(), y.ravel(), z.ravel()], slope=slope.ravel())


@pytest.mark.parametrize('kind,check', [
    ('plain', lambda m: m['relief_far'] < 0.5 and m['slope_p90'] < 0.05),
    ('hills', lambda m: m['relief_far'] > 4.0 and m['steep_frac'] > 0.05),
    ('hillside', lambda m: 0.07 < m['tilt_fit'] < 0.14 and m['rise_fit'] < 0.05),
    ('basin', lambda m: m['rise_fit'] > 0.05 and m['relief_far'] > 3.0),
])
def test_the_readings_tell_the_landforms_apart(kind, check):
    m = V.measure(**_mesh(kind), centre=(0.0, 0.0), extent=120.0); assert check(m), m
    assert set(m) == set(V.READINGS) and all(np.isfinite(list(m.values())))


def test_the_diversity_filter_keeps_variants_apart_and_drops_the_twins():
    twins = [dict(id='a', readings=V.measure(**_mesh('hills', 1), centre=(0.0, 0.0), extent=120.0))] * 3          # the same hill three times
    others = [dict(id=k, readings=V.measure(**_mesh(k), centre=(0.0, 0.0), extent=120.0)) for k in ('plain', 'hillside', 'basin')]
    keep = V.select(twins + others, min_gap=0.25)
    assert keep[0] == 0 and 1 not in keep and 2 not in keep and {3, 4, 5} <= set(keep)                            # one twin, every other landform
    assert len(V.select([dict(id='x', readings=V.measure(**_mesh('hills', s), centre=(0.0, 0.0), extent=120.0)) for s in range(6)], min_gap=0.05)) >= 4   # six seeds of one archetype: several differ


def test_the_archetypes_are_diverse_by_design():
    """every archetype differs from every other in at least one landform knob: a variant set drawn from them can never collapse to one look"""
    keys = ('Tilt', 'Rise', 'MaxHeight', 'GullyErosion'); A = list(V.ARCHETYPES.items())
    for i, (na, a) in enumerate(A):
        for nb, b in A[i + 1:]:
            assert any(abs(a[k] - b[k]) > 1e-9 for k in keys), (na, nb)
