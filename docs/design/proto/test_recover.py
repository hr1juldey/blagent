"""one failing fixture per class must converge within budget; the gate must be able to stay failed"""
import copy
from recover import Failure, recover, choose, BUDGET, ACTIONS


def world(cls, fixed_by, **kw):
    state = {'bad': True, 'evidence': {'v': 1}}
    detect = lambda: [Failure(cls, 'x', 'C', 0.2, 0.005, evidence=dict(state['evidence']), **kw)] if state['bad'] else []
    def execute(a, f):
        if a == fixed_by:
            state['bad'] = False
        if a == 'placeholder':
            state['bad'] = False
    return detect, execute


def run(cls, fixed_by, **kw):
    ledger = []
    out = recover(*world(cls, fixed_by, **kw), ledger)
    return out, ledger


def test_each_class_converges_within_budget():
    for cls, fix in (('room', 'recalibrate'), ('placement', 'solve'), ('geometry', 'change_part'),
                     ('material', 'reask')):
        out, led = run(cls, fix)
        assert out['open'] == [] and out['degraded'] == [], (cls, led)
        assert led[-1]['action'] == fix and led[-1]['outcome'] == 'fixed'
        assert out['spent']['tokens'] <= BUDGET['tokens'] and len(led) <= 3


def test_unfixable_item_degrades_and_never_repeats_an_action_on_same_evidence():
    out, led = run('placement', 'never')
    acts = [r['action'] for r in led]
    assert acts == ['solve', 'second_view', 'reask', 'ask_human', 'placeholder'], acts
    assert out['degraded'] == ['placement:x:C']


def test_unfixable_room_stays_open_not_silently_done():
    out, led = run('room', 'never')
    assert [f.key() for f in out['open']] == ['room:x:C']


def test_unsure_detector_only_asks():
    f = Failure('room', 'right_wall', 'SILHOUETTE', 0.11, 0.34, conf=0.3)
    assert choose(f, set(), dict(tokens=0, seconds=0, questions=0)) == 'ask_human'


def test_no_token_budget_skips_model_actions():
    f = Failure('placement', 'x', 'PEN', 0.1, 0.005)
    tried = {('solve', f.sig())}
    spent = dict(tokens=BUDGET['tokens'], seconds=0, questions=0)
    assert choose(f, tried, spent) == 'ask_human'


def test_room_is_handled_before_items():
    order = []
    bad = {'room', 'placement'}
    detect = lambda: [Failure(c, c, 'C', 1, 0) for c in ('placement', 'room') if c in bad]
    def execute(a, f):
        order.append(f.cls)
        bad.discard(f.cls)
    recover(detect, execute, [])
    assert order == ['room', 'placement']


def test_a_later_run_reads_the_ledger_and_skips_what_failed():
    ledger = []
    recover(*world('placement', 'never'), ledger)
    n = len(ledger)
    recover(*world('placement', 'never'), ledger)
    assert [r['action'] for r in ledger[n:]] == ['placeholder']


def test_without_video_the_second_view_is_never_chosen():
    ledger = []
    recover(*world('placement', 'never'), ledger, available=tuple(a for a in ACTIONS if a != 'second_view'))
    assert 'second_view' not in [r['action'] for r in ledger]
