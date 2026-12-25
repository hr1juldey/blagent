import math
import place


class Cam:                       # the exam camera
    w, h, f, vx, vy, z = 675, 899, 850.0, 325.0, 390.0, 1.35


STAIRS = dict(d=2.758, h=0.162, n=11, tread=0.25, landing=0.542, x0=0.509, xt=0.609, x1=0.931)


def row(z, d):
    return Cam.vy + (Cam.z - z) * Cam.f / d


def test_bottom_row_on_a_tread_lands_on_that_tread():
    y = STAIRS['d'] + STAIRS['tread'] + 0.12                        # middle of tread 2
    s = place.supports(Cam, row(2 * STAIRS['h'], y), lambda d: (0.6, 0.8), STAIRS)
    assert s[0][1] == 'tread 2' and s[0][0] < 1e-6


def test_same_row_off_the_stair_footprint_is_floor_only():
    y = STAIRS['d'] + 0.37
    s = place.supports(Cam, row(2 * STAIRS['h'], y), lambda d: (-0.3, -0.1), STAIRS)
    assert [x[1] for x in s] == ['floor']


def test_row_between_treads_has_no_stair_support():
    assert not [x for x in place.supports(Cam, 648, lambda d: (0.6, 0.8), STAIRS) if x[1] != 'floor']


def test_solver_takes_the_cheapest_variant_that_fits():
    wall = {'back': [[-9, 4.25, 0, 9, 99, 3]]}
    v = [(c, c, [[0, 4.0, 0, 0.5, 4.0 + t, 1]]) for c, t in ((0, 0.4), (0.2, 0.3), (0.4, 0.2))]
    tag, boxes, cost = place.solve(v, wall)
    assert cost == 0.4 and boxes[0][4] <= 4.255


def test_wholly_behind_a_wall_is_rejected():
    wall = {'back': [[-9, 4.25, 0, 9, 99, 3]]}
    tag, blockers, cost = place.solve([(0, 'x', [[0, 4.5, 0, 0.5, 4.8, 1]])], wall)
    assert tag is None and blockers['back'] > 0.2


def test_union_of_boxes_is_not_its_bounding_box():
    table = [[0, 0, .9, 1, 1, 1]] + [[x, y, 0, x + .05, y + .05, .9] for x in (0, .95) for y in (0, .95)]
    shoe = [[.4, .4, 0, .6, .6, .1]]
    assert place.pen(table, shoe) <= 0 < place.pen([[0, 0, 0, 1, 1, 1]], shoe)


def test_relation():
    assert place.relation([327, 434, 411, 482], [314, 482, 425, 677], 'barrel', 'bucket') == 'atop'
    assert place.relation([542, 540, 592, 685], [531, 668, 604, 762], 'bucket', 'bristles') == 'inside'
    assert place.relation([178, 473, 312, 566], [178, 470, 312, 655], 'table', 'sheet') == 'in_front'


def test_many_items_asking_one_wall_is_one_wall_failure():
    n = {'a': ('left_wall', .15), 'b': ('left_wall', .13), 'c': ('left_wall', .12), 'd': ('right_wall', .03)}
    assert place.shared_cause(n) == [('left_wall', .15, ['c', 'b', 'a'])]
    assert place.shared_cause({k: n[k] for k in 'ab'}) == []


def test_floor_inside_the_flight_is_not_a_support():
    y = STAIRS['d'] + STAIRS['tread'] + 0.12
    names = [s[1] for s in place.supports(Cam, row(2 * STAIRS['h'], y), lambda d: (0.6, 0.8), STAIRS)]
    assert names == ['tread 2']
