from blagent.check.expect import Expectation, check_all, driver_rule_ok


def test_expect_passes_when_counts_match():
    e = Expectation(path="g.g3", sel="edges(sharp>30deg)", expect=4)
    v = check_all([e], {("g.g3", "edges(sharp>30deg)"): 4})
    assert v[0]["verdict"] == "pass"


def test_expect_fails_loudly_when_topology_moved():
    e = Expectation(path="g.g3", sel="edges(sharp>30deg)", expect=4)
    v = check_all([e], {("g.g3", "edges(sharp>30deg)"): 7})
    assert v[0]["verdict"] == "fail" and v[0]["actual"] == 7


def test_warn_does_not_refuse():
    e = Expectation(path="g.g3", sel="edges(sharp>30deg)", expect=4, on_break="warn")
    v = check_all([e], {("g.g3", "edges(sharp>30deg)"): 9})
    assert v[0]["verdict"] == "warn"


def test_driver_rule_rejects_power_operator():
    assert not driver_rule_ok("x**2 + x*2")
    assert driver_rule_ok("x*x + x*2")
