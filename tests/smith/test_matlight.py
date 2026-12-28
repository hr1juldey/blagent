"""I9 measured: reflectance from two lights, not a model's guess.

The experiment (matlight.run, 8 samples x 5 seeds, results committed to fixtures/matlight_i9.json):
roughness recovered within 0.1 on the five dielectrics, metalness right on the owner's trusted
metals, error bars from the seed spread and the loss plateau. The default test verifies the
COMMITTED results (the pin pattern: the probe re-records them, the tests demand them); the live
fit runs only with SMITH_MATLIGHT_LIVE=1 (a two-light fit is ~2 s of renders, too heavy for the
suite's every run).
"""
import json
import os
import pathlib

import pytest

from blagent.smith import matlight

FIX = pathlib.Path(__file__).parent / 'fixtures' / 'matlight_i9.json'
LIVE = os.environ.get('SMITH_MATLIGHT_LIVE') == '1'


def test_the_committed_results_meet_the_pass_bars():
    r = json.loads(FIX.read_text())
    v = r.pop('verdict')
    assert v['rough_within_0p1_on_dielectrics'], v
    assert v['metalness_right_on_metals'], v
    for name, s in r.items():
        if s['metal_sample']:
            assert s['metal_err'] <= 0.1, (name, s)     # metalness right on the metals
        else:
            assert s['rough_err'] <= 0.1, (name, s)     # roughness within 0.1 on the dielectrics
        # error bars: the seed spread and the fit's own plateau, both recorded
        assert s['rough_std'] <= 0.05 and s['rough_plateau'] <= 0.31, (name, s)


def test_the_samples_are_the_owner_s_trusted_set():
    metals = {k for k, v in matlight.MATERIALS.items() if v['metal']}
    assert metals == {'steel', 'copper', 'gold'}
    dielectrics = [v for v in matlight.MATERIALS.values() if not v['metal']]
    assert len(dielectrics) == 5
    roughs = sorted(v['rough'] for v in dielectrics)
    assert roughs[0] < 0.15 and roughs[-1] > 0.8         # gloss to matte, the finish classes


def test_claims_carry_the_fit_s_provenance():
    fitted = dict(rough_mean=0.42, rough_std=0.01, metal_mean=0.0, metal_std=0.0)
    c = matlight.claims('satin_paint', fitted)
    assert c['rough']['v'] == 0.42 and c['rough']['tag'] == 'measured'
    assert 'two-light fit' in c['rough']['src'] and '0.01' in c['rough']['src']
    assert c['metal']['tag'] == 'measured'


@pytest.mark.skipif(not LIVE, reason='the live fit is ~2 s of renders; run with SMITH_MATLIGHT_LIVE=1')
def test_a_live_fit_recovers_one_sample():
    import bpy
    m = matlight.sample_material('satin_paint')
    white, sun = matlight.render_pair(m, 1)
    bpy.data.materials.remove(m)
    f = matlight.fit(matlight.MATERIALS['satin_paint']['color'], white, sun)
    assert abs(f['rough'] - 0.22) < 0.05 and f['metal'] < 0.1, f
