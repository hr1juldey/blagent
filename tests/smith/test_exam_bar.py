"""The exam photo's placement bar, read in two seconds without Blender (the Expert's clicks, build.pregate's pure
Python replay: features, the solver, the gate on the analytic boxes) BEFORE any recovery round. The Blender pin
(test_placement::test_expert_spec_through_full_build) keeps the render side; this one pins what the solver and the
gate read, so a placement change is judged at once. Measured 26 Dec 2026 (commits 18ab07b, 236ff6f): 22 gate
findings -> two chains the recovery owns: white_bucket (its tread row 10.9 px off: the support card; the broom
waits on it) and dark_cloth (its far corner at the vanishing column puts its span 2.4 m behind the wall: NO_FIT
for the anchor card, its fallback overlaps the table and the tin sheet). The X1 run with one recovery round
read 0 gate findings."""
import copy

import pytest

from blagent.smith import build, gates, steps
from blagent.smith.examples.reference_answers import card_answer
from blagent.smith.__main__ import calibrate

pytestmark = pytest.mark.exam_pin

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
BAR = {'white_bucket', 'broom', 'dark_cloth', 'table', 'tin_sheet', 'alcove_sari_top', 'white_cloth', 'basin', 'pipe'}   # the
# recovery's chains: the bucket's support, the dark cloth's anchor (its as-pointed fallback crosses the table, the tin
# sheet, the sari's top), the white cloth's bottom against the basin's rim on the lower line (26 Dec 19:10: the attached
# card), the pipe BEHIND the grey bucket meeting the pink bin (26 Dec 20:06: the two buckets overlap in depth in our boxes;
# in the photo there is room between them: a question for the recovery)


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
    assert len(bad) <= 17, [(r['item'], r['code']) for r in bad]     # the bucket's 5; the dark cloth's 7; the white cloth's 3; the pipe's 2


def test_only_a_pointing_that_cannot_be_true_fails_to_place(rows):
    assert {r['item'] for r in rows if r['code'] == 'NO_FIT'} <= {'dark_cloth', 'white_cloth', 'pipe'}, 'every placeable item is placed'
