"""Comparative checks (the paper's rule): a candidate may not have more findings of a kind than its parent;
tracked-mask IoU may fall by at most 0.005; physical corrections are retained with their findings."""
from hitch.smith import gates


def row(cls, code, item='x'):
    return {'cls': cls, 'item': item, 'code': code}


def test_a_candidate_with_more_findings_of_a_kind_is_blocked():
    parent = [row('placement', 'PENETRATES'), row('placement', 'FLOATING')]
    cand = [row('placement', 'PENETRATES'), row('placement', 'PENETRATES', 'y'), row('placement', 'FLOATING')]
    r = gates.compare(parent, cand)
    assert r['blocked'] and r['worse'] == {'placement:PENETRATES': [1, 2]}
    assert r['kinds'] == {'placement:PENETRATES': [1, 2], 'placement:FLOATING': [1, 1]}


def test_equal_or_fewer_findings_pass_and_a_new_kind_is_worse():
    assert not gates.compare([row('a', 'B')], [row('a', 'B')])['blocked']
    assert not gates.compare([row('a', 'B'), row('a', 'C')], [row('a', 'B')])['blocked']
    r = gates.compare([], [row('support', 'FLOATING')])
    assert r['blocked'] and r['worse'] == {'support:FLOATING': [0, 1]}


def test_motion_drop_over_the_tolerance_blocks():
    r = gates.compare([], [], motion=(0.91, 0.90))
    assert r['blocked'] and abs(r['motion_drop'] - 0.01) < 1e-9
    assert not gates.compare([], [], motion=(0.91, 0.9051))['blocked']


def test_a_physical_correction_is_retained_with_its_findings_unless_lost_views_say_otherwise():
    r = gates.compare([row('placement', 'FLOATING')], [row('placement', 'FLOATING'), row('placement', 'PENETRATES')], physical=True)
    assert r['blocked_by_findings'] and not r['blocked'] and r['retained'] == 'physical'
    assert gates.compare([], [], motion=(0.9, 0.5), physical=True)['blocked']
