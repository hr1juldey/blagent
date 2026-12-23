import pytest

from blagent.scene.checks import (corridor_intrusions, cloth_report_ok, intersections, overlap_mm,
                                  support_gaps)

B = lambda x0, y0, z0, x1, y1, z1: [[x0, y0, z0], [x1, y1, z1]]
FLOOR = B(-1.2, 0, -0.1, 1.0, 6, 0.0)
BRICK = B(0.2, 5.5, 0.0, 0.5, 5.7, 0.075)
DRUM = B(0.06, 5.31, 0.075, 0.64, 5.89, 0.955)
HOSE = B(-0.7, 0.4, 0.0, -0.17, 1.15, 0.05)


def test_overlap_is_per_axis_and_zero_when_apart():
    assert overlap_mm(DRUM, BRICK) == [300, 200, 0]


def test_drum_on_bricks_touches_without_intersecting():
    assert intersections({"drum": DRUM, "brick": BRICK}) == []


def test_two_things_in_one_place_is_a_hit():
    a = B(0, 0, 0, 0.3, 0.3, 0.3)
    assert intersections({"a": a, "b": B(0.1, 0.1, 0.1, 0.4, 0.4, 0.4)}) == [("a", "b", [200, 200, 200])]


def test_ignore_lets_the_shell_out():
    assert intersections({"room_floor": FLOOR, "a": B(0, 0, -0.05, 0.3, 0.3, 0.3)}, ignore=lambda n: n.startswith("room_")) == []


def test_support_gap_for_a_thing_on_a_brick_and_a_floating_thing():
    gaps = support_gaps({"drum": DRUM, "float": B(0, 1, 0.5, 0.3, 1.3, 0.9)}, {"brick": BRICK, "floor": FLOOR})
    assert gaps == {"float": ("floor", 500.0)}


def test_the_stair_route_is_clear_and_a_blocker_is_caught():
    assert corridor_intrusions({"hose": HOSE}, 0.0, 0.95, 0.0, 1.2) == []
    assert corridor_intrusions({"box": B(0.3, 0.5, 0, 0.6, 0.8, 0.4)}, 0.0, 0.95, 0.0, 1.2) == ["box"]


def test_cloth_report():
    good = {"rag": {"bounds": {"inside_bucket": 0, "nan": 0, "z": [0.151, 0.48]}}}
    bad = {"rag": {"bounds": {"inside_bucket": 12, "nan": 0, "z": [0.151, 0.48]}}}
    assert cloth_report_ok(good) == (True, {"inside_bucket": 0, "nan": 0, "z_min": 0.151})
    assert cloth_report_ok(bad)[0] is False
