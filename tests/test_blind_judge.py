"""The blind judge (ported from OpenSceneAnything's judge.py, Apache-2.0; the paper's acceptance rule):
a pair counts for a side only if that side wins in BOTH display orders; identical-image controls in every
batch; a two-sided exact sign test; early stopping by posterior draws; never before min_pairs."""
import numpy as np
import pytest
from hitch.smith import blind_judge as bj


def img(v):
    return np.full((8, 8, 3), v, np.uint8)


PAIRS = [(img(200), img(60), img(120))] * 30      # reference, parent, candidate (distinct values)


class Fake:
    """choose(ref, one, two, group) -> 1, 2 or 0 (tie). Identical images always tie."""
    def __init__(self, prefer):
        self.prefer, self.calls = prefer, 0

    def choose(self, ref, one, two, group):
        self.calls += 1
        if int(one[0, 0, 0]) == int(two[0, 0, 0]):
            return 0
        cand_pos = 1 if int(one[0, 0, 0]) == 120 else 2
        if self.prefer == 'candidate':
            return cand_pos
        if self.prefer == 'parent':
            return 3 - cand_pos
        if self.prefer == 'first':          # positional bias: always picks the left image
            return 1
        return 0


def test_sign_test_excludes_ties_and_is_two_sided():
    assert bj.sign_test(11, 0) < 0.05 and bj.sign_test(3, 0) >= 0.05
    assert bj.sign_test(0, 0) == 1.0 and bj.sign_test(4, 4) == 1.0
    assert bj.verdict(11, 0, 0.05) == 1 and bj.verdict(0, 11, 0.05) == -1 and bj.verdict(3, 0, 0.05) == 0


def test_a_true_preference_wins_and_the_control_is_tied():
    cfg = bj.JudgeConfig(min_pairs=8, batch=4)
    j = Fake('candidate')
    r = bj.compare(j, PAIRS, cfg, group='original', seed=1)
    assert r['verdict'] == 1 and r['losses'] == 0 and r['ties'] == 0
    assert r['control_tied'] is True
    assert r['wins'] == r['planned'] or r['wins'] >= 8            # early stop allowed only after min_pairs


def test_positional_bias_is_caught_by_the_both_orders_rule():
    r = bj.compare(Fake('first'), PAIRS, bj.JudgeConfig(min_pairs=8, batch=4), group='original', seed=1)
    assert r['verdict'] == 0 and r['wins'] == 0 and r['losses'] == 0
    assert r['ties'] >= 8 and r['ties'] <= 30 and r['control_tied'] is True


def test_a_losing_candidate_is_marked_lost():
    r = bj.compare(Fake('parent'), PAIRS, bj.JudgeConfig(min_pairs=8, batch=4), group='original', seed=1)
    assert r['verdict'] == -1 and r['losses'] >= 8


def test_early_stop_never_fires_before_min_pairs_and_saves_sheets():
    cfg = bj.JudgeConfig(min_pairs=8, batch=4, stop_prob=0.95)
    j = Fake('candidate')
    r = bj.compare(j, PAIRS, cfg, group='original', seed=3)
    judged = r['wins'] + r['losses'] + r['ties']
    assert judged >= 8 and judged < 30 and r['verdict'] == 1
    assert j.calls == 2 * judged + 1                           # two orders per pair plus one control


def test_without_early_stop_every_pair_is_judged():
    cfg = bj.JudgeConfig(min_pairs=8, batch=4, stop_prob=1.01)
    r = bj.compare(Fake('candidate'), PAIRS, cfg, group='original', seed=3)
    assert r['wins'] + r['losses'] + r['ties'] == 30


def test_stop_probability_is_one_when_nothing_remains():
    rng = np.random.default_rng(0)
    assert bj.stop_probability(3, 1, 0, 0, 0.05, rng) == 1.0
