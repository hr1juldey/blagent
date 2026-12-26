"""The exam photo's placement bar, read in two seconds without Blender (the Expert's clicks, build.pregate's pure
Python replay: features, the solver, the gate on the analytic boxes). The Blender pin
(test_placement::test_expert_spec_through_full_build) keeps the render side; this one pins what the solver and the
gate read, so a placement change is judged at once. Measured 26 Dec 2026 (commit 18ab07b): 22 gate findings -> 3,
every one of them the white_bucket chain (its tread row 10.9 px off, the support card's; the broom waits on it)."""
import copy

import pytest

from blagent.smith import build, gates, steps
from blagent.smith.examples.reference_answers import card_answer
from blagent.smith.__main__ import calibrate

pytestmark = pytest.mark.exam_pin

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
BAR = {'white_bucket', 'broom'}          # the support chain the recovery's support card owns; nothing else may fail


@pytest.fixture(scope='module')
def rows(tmp_path_factory):
    p = steps.Project.new(str(tmp_path_factory.mktemp('exam_bar')), PHOTO)
    calibrate(p, '850,325,390,1.35')
    for _ in range(300):
        c = steps.with_notes(p, steps.next_card(p))
        if c['step'] == 'human':
            steps.human_reply(p, 'x')
            continue
        if c['step'] == 'build':
            break
        steps.answer(p, c['step'], card_answer(c['step'], c['text']))
    spec = copy.deepcopy(p.spec)
    pre = build.pregate(spec, p.d['photo'], recover=True)
    return build.gate_rows_of(spec, pre, recover=True)


def test_the_expert_clicks_leave_only_the_bucket_chain(rows):
    bad = [r for r in rows if r['code'] in ('PENETRATES', 'FLOATING', 'NO_FIT', 'NO_SUPPORT', 'BLOCKED_BY', 'OUTSIDE_ROOM')]
    assert {r['item'] for r in bad} <= BAR, [(r['item'], r['code'], round(r['value'], 4)) for r in bad]
    assert len(bad) <= 5, [(r['item'], r['code']) for r in bad]      # 3 gate rows + the solver's NO_SUPPORT, BLOCKED_BY


def test_every_cloth_the_rope_and_the_bulb_are_placed(rows):
    assert not [r for r in rows if r['code'] == 'NO_FIT'], 'no item may fail to place'
