"""I10 measured: the cost units calibrated to seconds (the committed benchmark table).

The table (docs/design/materials_2026-12-28/probe_out/cost_seconds.json) was produced by
probe_cost_seconds.py on this box: the harness's probe camera at 1080p (1920x1080, 8 samples, no
denoise), CPU fixed at 8 of 16 threads and GPU OptiX, seven materials at costs 10 to 40, five timed
renders each after a warmup (the table keeps the least-contended run; this box is shared), the
render operator alone timed (the EXR write and read are excluded via matclaim.RENDER_SECONDS).

These tests pin the COMMITTED measurement: the ladder is the schema's own cost, both devices are
present, the budget is restated in seconds against the cycle's 90 s rule, and the verdict line
AGREES with the measured R^2 — whichever way it came out (the card's pass line is R^2 above 0.8;
a below-0.8 fit is a valid measured outcome, recorded as falls-short with the better predictor
named). Re-running the probe on another box rewrites the table; these tests then check that box.
"""
import json
import pathlib

DOC = pathlib.Path(__file__).parent.parent.parent / 'docs' / 'design' / 'materials_2026-12-28'
TABLE = DOC / 'probe_out' / 'cost_seconds.json'


def table():
    return json.loads(TABLE.read_text())


def test_the_table_exists_with_both_devices():
    t = table()
    assert t['resolution'] == '1920x1080'
    assert t['cpu_threads'] == 8
    assert len(t['cpu']) == 7 and len(t['gpu']) == 7


def test_the_ladder_is_the_schema_cost():
    """cost 10 to 40 in steps of 5, ascending, exactly the schema's own count"""
    t = table()
    costs = [r['cost'] for r in t['cpu']]
    assert costs == [10, 15, 20, 25, 30, 35, 40]
    assert [r['cost'] for r in t['gpu']] == costs
    for r in t['cpu'] + t['gpu']:
        assert r['seconds'] > 0 and len(r['reps']) == 5 and r['layers'] >= 1
        assert min(r['reps']) <= r['seconds'] + 0.001  # the stat is the least-contended run (reps rounded to ms)


def test_the_fits_and_the_verdict_agree():
    """the pass line: R^2 above 0.8 says the units predict time; below, the verdict must say
    falls short AND name the better predictor (the layer count)"""
    t = table()
    for dev, f in t['fits'].items():
        assert f['cost']['slope_per_unit'] > 0 and f['layers']['slope_per_unit'] > 0
        if f['cost']['r2'] > 0.8:
            assert t['verdict'][dev].startswith('PASS')
        else:
            assert t['verdict'][dev].startswith('FALLS SHORT')
            assert 'layers' in t['verdict'][dev]


def test_the_budget_is_restated_in_seconds():
    """the 40-unit budget in seconds, against the cycle's 90 s rule"""
    t = table()
    for dev, f in t['fits'].items():
        assert abs(f['cost']['budget40_seconds'] -
                   (f['cost']['intercept'] + 40 * f['cost']['slope_per_unit'])) < 0.01
        assert '90 s' in t['budget_restatement'][dev]
        assert t['budget_restatement'][dev].startswith('the whole 40-unit budget')
