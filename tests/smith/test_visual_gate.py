"""visual_gate (src/blagent/smith/visual_gate.py): the pure parts, proven the owner's way: the parser, the metrics,
the exposure anchor, and the G_VISUAL_READ rows that CAN fail (a wrong read, an uncertain read, a severe fault, a bad
answer, no answer, a flat patch) and pass the good one. No bpy, no network: the model's answer is a string."""
import numpy as np
import pytest

from blagent.smith import visual_gate as vg

GOOD = '{"reads_as": "hand-troweled limewash", "verdict": "pass", "confidence": 0.8, "faults": [{"what": "slight grain", "where": "9 mm", "severity": 1}], "fix": "none", "scores": {"grain": 7}}'
WRONG = '```json\n{"reads_as": "roughcast stucco", "verdict": "fail", "confidence": 0.9, "faults": [{"what": "sandpaper", "where": "everywhere", "severity": 3}, {"what": "no wash patches", "where": "broad", "severity": 2}], "fix": "broad low-frequency wash over fine grain"}\n```'
BANDS = {'patch_std_lime': [0.05, 0.085], 'patch_gradient_lime': [0.010, 0.025]}
M = dict(mean=0.55, std=0.06, grad=0.02, hp=0.03)


def test_the_answer_parser_takes_fences_and_prose_and_refuses_rubbish():
    assert vg.parse_json_answer(GOOD)['verdict'] == 'pass'
    assert vg.parse_json_answer(WRONG)['faults'][0]['severity'] == 3
    assert vg.parse_json_answer('Here: {"verdict": "pass"} done')['verdict'] == 'pass'
    with pytest.raises(ValueError):
        vg.parse_json_answer('no object here')
    with pytest.raises(ValueError):
        vg.parse_json_answer('{"verdict": "pass", ')


def test_G_VISUAL_READ_passes_the_good_read_and_fails_the_wrong_one_with_numbers():
    good = vg.visual_read('daub_close', answer=GOOD, metrics=M, bands=BANDS)
    assert not [r for r in good if not r['ok']], good
    assert {r['code'] for r in good} == {'OK'} and all(r['gate'] == 'G_VISUAL_READ' for r in good)
    bad = vg.run_visual([dict(view='daub_close', answer=WRONG, metrics=dict(M, std=0.03, grad=0.03))], bands=BANDS)
    codes = [r['code'] for r in bad if not r['ok']]
    assert codes[0] == 'READS_WRONG' and 'PATCH_FLAT' in codes and 'GRADIENT_HIGH' in codes, codes   # failures first
    row = bad[0]
    assert row['value'] == 0.9 and row['bar'] == vg.CONFIDENCE_MIN and row['evidence']['severity'] == 3
    assert 'stucco' in row['why'] and 'wash' in row['why']                          # the model's words travel in the row


def test_G_VISUAL_READ_fails_an_uncertain_read_a_severe_fault_a_bad_answer_and_no_answer():
    unsure = GOOD.replace('"confidence": 0.8', '"confidence": 0.3')
    assert [r['code'] for r in vg.visual_read('v', answer=unsure) if not r['ok']] == ['UNCERTAIN']
    severe = GOOD.replace('"severity": 1', '"severity": 3')
    assert [r['code'] for r in vg.visual_read('v', answer=severe) if not r['ok']] == ['SEVERE_FAULT']
    assert [r['code'] for r in vg.visual_read('v', answer='I think it looks fine') if not r['ok']] == ['BAD_JSON']
    assert [r['code'] for r in vg.visual_read('v', answer='') if not r['ok']] == ['BAD_JSON']
    assert [r['code'] for r in vg.visual_read('v', error='connection refused') if not r['ok']] == ['LLM_ERROR']
    assert [r['code'] for r in vg.visual_read('v') if not r['ok']] == ['NO_LLM']


def test_roi_metrics_separate_flat_from_textured_and_patches_from_grain():
    rng = np.random.default_rng(3)
    m0 = vg.roi_metrics(np.full((200, 200), 0.5, dtype=np.float32))
    assert m0['std'] == 0 and m0['grad'] == 0 and m0['hp'] == 0
    t1 = np.clip(0.5 + 0.08 * rng.standard_normal((200, 200)), 0, 1).astype(np.float32)
    t2 = np.clip(0.5 + 0.16 * rng.standard_normal((200, 200)), 0, 1).astype(np.float32)
    m1, m2 = vg.roi_metrics(t1), vg.roi_metrics(t2)
    assert 0.07 < m1['std'] < 0.09 and m2['std'] > 1.7 * m1['std'] and m1['hp'] > 0.05 and m1['grad'] > 0.05
    patch = np.full((200, 200), 0.5, dtype=np.float32); patch[:100, :] = 0.7
    m3 = vg.roi_metrics(patch)
    assert m3['std'] > 0.09 and m3['hp'] < 0.02


def test_the_exposure_anchor_puts_the_roi_on_linear_mid_grey():
    assert abs(float(vg.s2l(np.array([0.5], dtype=np.float32))[0]) - 0.2140) < 0.001
    lum = np.full((10, 10), 0.79, dtype=np.float32)                 # a probe that reads 0.79 display at -0.55
    assert -2.2 < vg.exposure_for(lum) < -1.8                       # about two stops down (measured -1.97..-2.01 on the v32-v37 probes)
