"""Tests for check/ledger.py — Txn, Ledger, and check/expect.py primitives.

Covers:
- Ledger.commit: fresh commit, stale-conflict refusal
- Ledger.undo: append-only undo record, blocked-when-later-read refusal
- Ledger.rev: revision counter
- Txn.covers: commutation rule (disjoint vs. overlapping read+write sets)
- Txn.stale: staleness check against a changed-since-base set
- check_all: happy path and failing cases (match, mismatch, warn, missing)
- driver_rule_ok: real driver body shapes
"""
from __future__ import annotations

from blagent.check.expect import Expectation, check_all, driver_rule_ok
from blagent.check.ledger import Ledger, Txn


# ---------------------------------------------------------------------------
# Ledger.commit
# ---------------------------------------------------------------------------

def test_commit_fresh_transaction_lands():
    L = Ledger()
    t = Txn(rev=0, base=0, agent="a", reads=frozenset({"p1"}), writes=frozenset({"p2"}))
    r = L.commit(t)
    assert r["ok"] is True
    assert r["rev"] == 1
    assert L.rev == 1


def test_commit_stale_when_write_set_conflicts():
    L = Ledger()
    # agent a writes p2 at rev 1
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p2"})))
    # agent b started from base=0, wants to write p2 (conflict)
    b = Txn(rev=0, base=0, agent="b", writes=frozenset({"p2"}))
    r = L.commit(b)
    assert r["ok"] is False
    assert r["reason"] == "stale"
    assert "p2" in r["conflict"]


def test_commit_stale_when_read_set_conflicts():
    L = Ledger()
    # agent a writes p3 at rev 1
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p3"})))
    # agent b read p3 at base=0 (stale read)
    b = Txn(rev=0, base=0, agent="b", reads=frozenset({"p3"}), writes=frozenset({"p4"}))
    r = L.commit(b)
    assert r["ok"] is False
    assert r["reason"] == "stale"
    assert "p3" in r["conflict"]


def test_commit_fresh_when_disjoint():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p1"})))
    # agent b reads/writes disjoint paths — no conflict
    b = Txn(rev=1, base=1, agent="b", reads=frozenset({"p2"}), writes=frozenset({"p3"}))
    r = L.commit(b)
    assert r["ok"] is True


def test_commit_stale_head_reflects_current_rev():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p1"})))
    L.commit(Txn(rev=1, base=1, agent="b", writes=frozenset({"p2"})))
    # agent c started from base=0, wants to write p1
    c = Txn(rev=0, base=0, agent="c", writes=frozenset({"p1"}))
    r = L.commit(c)
    assert r["ok"] is False
    assert r["head"] == 2


# ---------------------------------------------------------------------------
# Ledger.undo
# ---------------------------------------------------------------------------

def test_undo_succeeds_when_no_later_read_dependency():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p"})))
    L.commit(Txn(rev=1, base=1, agent="b", writes=frozenset({"q"})))
    # undo rev 1: later transactions that read p? none.
    r = L.undo(1)
    assert r["ok"] is True
    assert r["rev"] == 3  # undo itself is a new revision


def test_undo_blocked_when_later_txn_read_the_path():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p"})))
    L.commit(Txn(rev=1, base=1, agent="b", reads=frozenset({"p"}), writes=frozenset({"q"})))
    # undo rev 1: rev 2 read p (which rev 1 wrote) — blocked
    r = L.undo(1)
    assert r["ok"] is False
    assert "p" in r["blocked"]


def test_undo_unknown_revision_refused():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", writes=frozenset({"p"})))
    r = L.undo(99)
    assert r["ok"] is False
    assert r["reason"] == "unknown revision"


# ---------------------------------------------------------------------------
# Ledger.log
# ---------------------------------------------------------------------------

def test_log_returns_sorted_read_write_sets():
    L = Ledger()
    L.commit(Txn(rev=0, base=0, agent="a", reads=frozenset({"z", "a"}), writes=frozenset({"b", "c"})))
    entries = L.log()
    assert len(entries) == 1
    assert entries[0]["reads"] == ["a", "z"]  # sorted
    assert entries[0]["writes"] == ["b", "c"]


# ---------------------------------------------------------------------------
# Txn.covers (commutation rule)
# ---------------------------------------------------------------------------

def test_covers_disjoint_sets_mutually_commute():
    a = Txn(rev=1, base=0, agent="a", reads=frozenset({"x"}), writes=frozenset({"y"}))
    b = Txn(rev=1, base=0, agent="b", reads=frozenset({"z"}), writes=frozenset({"w"}))
    # disjoint read+write => both directions commute
    assert a.covers(b) is True
    assert b.covers(a) is True


def test_covers_blocked_when_other_reads_own_write():
    a = Txn(rev=1, base=0, agent="a", writes=frozenset({"y"}))
    b = Txn(rev=1, base=0, agent="b", reads=frozenset({"y"}))
    # b reads y which a wrote => not commutable
    assert a.covers(b) is False


def test_covers_blocked_when_own_reads_other_write():
    a = Txn(rev=1, base=0, agent="a", reads=frozenset({"y"}))
    b = Txn(rev=1, base=0, agent="b", writes=frozenset({"y"}))
    # a reads y which b wrote => not commutable
    assert a.covers(b) is False


def test_covers_disjoint_reads_only_mutually_commute():
    a = Txn(rev=1, base=0, agent="a", reads=frozenset({"x"}))
    b = Txn(rev=1, base=0, agent="b", reads=frozenset({"y"}))
    assert a.covers(b) is True
    assert b.covers(a) is True


# ---------------------------------------------------------------------------
# Txn.stale
# ---------------------------------------------------------------------------

def test_stale_true_when_read_set_overlaps_since_base():
    t = Txn(rev=1, base=0, agent="a", reads=frozenset({"p1", "p2"}), writes=frozenset())
    assert t.stale({"p1"}) is True
    assert t.stale({"p3"}) is False
    assert t.stale(set()) is False


def test_stale_true_when_write_set_overlaps_since_base():
    t = Txn(rev=1, base=0, agent="a", reads=frozenset(), writes=frozenset({"q1"}))
    assert t.stale({"q1"}) is True
    assert t.stale({"q2"}) is False


def test_stale_false_when_disjoint():
    t = Txn(rev=1, base=0, agent="a",
            reads=frozenset({"r"}), writes=frozenset({"w"}))
    assert t.stale({"x", "y"}) is False


# ---------------------------------------------------------------------------
# check_all
# ---------------------------------------------------------------------------

def _exp(path="g.g3", sel="edges(sharp>30deg)", expect=4, on_break="fail"):
    return Expectation(path=path, sel=sel, expect=expect, on_break=on_break)


def test_check_all_pass_when_counts_match():
    e = _exp(expect=4)
    counts = {("g.g3", "edges(sharp>30deg)"): 4}
    v = check_all([e], counts)
    assert len(v) == 1
    assert v[0]["verdict"] == "pass"
    assert v[0]["ok"] is True


def test_check_all_fail_when_counts_mismatch():
    e = _exp(expect=4)
    counts = {("g.g3", "edges(sharp>30deg)"): 7}
    v = check_all([e], counts)
    assert v[0]["verdict"] == "fail"
    assert v[0]["actual"] == 7
    assert v[0]["expected"] == 4


def test_check_all_warn_does_not_refuse():
    e = _exp(expect=4, on_break="warn")
    counts = {("g.g3", "edges(sharp>30deg)"): 9}
    v = check_all([e], counts)
    assert v[0]["verdict"] == "warn"
    assert v[0]["ok"] is False


def test_check_all_missing_key_defaults_to_minus_one():
    e = _exp(expect=0)
    # no matching key in counts → actual = -1
    v = check_all([e], {})
    assert v[0]["actual"] == -1
    assert v[0]["verdict"] == "fail"


def test_check_all_multiple_expectations_order_stable():
    e1 = _exp(path="a", sel="s1", expect=1)
    e2 = _exp(path="b", sel="s2", expect=2)
    counts = {("a", "s1"): 1, ("b", "s2"): 2}
    v = check_all([e1, e2], counts)
    assert [r["path"] for r in v] == ["a", "b"]
    assert all(r["verdict"] == "pass" for r in v)


# ---------------------------------------------------------------------------
# driver_rule_ok
# ---------------------------------------------------------------------------

def test_driver_rule_ok_rejects_power_operator():
    assert driver_rule_ok("x**2") is False
    assert driver_rule_ok("x*x") is True


def test_driver_rule_ok_on_real_driver_body_shapes():
    # Blender driver bodies: x*x is a valid "simple expression"
    assert driver_rule_ok("x*x") is True
    assert driver_rule_ok("x*2 + x*x") is True
    assert driver_rule_ok("x*x + 1.0") is True
    # ** requires Python auto-run — rejected
    assert driver_rule_ok("x**2") is False
    assert driver_rule_ok("2**x") is False
    assert driver_rule_ok("x**3 + y**2") is False


def test_driver_rule_ok_empty_string():
    # no ** in empty body → technically ok
    assert driver_rule_ok("") is True
