"""The watch-form going train: the escapement at the TAIL of the train.

This test guards five engine fixes that all failed the same way — every
gate reading NOT_APPLICABLE while the narration was fine:

  1. journal ACCUMULATION across a sub-plan chain (executor.py): a 36-op
     program runs as 30+6; the old replace-per-sub-plan journal kept only
     the last 6 results, so teeth read {} and every period gate was NA.
  2. the period walk seeds from the DRIVE's wheel, not a hardcoded 's'
     (eido_predicates._drive_part).
  3. the walk propagates UPSTREAM: in a watch the escapement sets the
     rate at the train's tail and the rate flows back up the couples.
  4. signed unit literals: '-22.5deg' parsed as -22.0 raw degrees (the
     missing $ anchor in compile.py) — period(s) read 0.29 s, not 16 s.
  5. the assembly-band gate regex accepts scientific-notation edges
     (0.05mm serializes as 5e-05).

The watchmaker's own laws are the assertions: escape 16 s, fourth 120 s,
third 600 s, CENTER 3600 s (the minute hand), barrel 25920 s (one turn
per 7.2 h) — all MEASURED from the journal's tooth counts, upstream
through the train.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.engine.eido_predicates import period_of, _teeth
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINE = REPO / "src" / "blagent" / "eido" / "machines" / "watch_train.eido"


def _gate_str(res: dict) -> str:
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in res.get("gates") or [])


def test_watch_train_all_gates_measured_and_passing():
    """36 ops -> chain of 2 sub-plans -> the FULL journal feeds the gates.

    No NOT_APPLICABLE is the point: an NA gate here means one of the five
    fixes regressed (facts lost across the chain, drive not found, walk
    not reaching upstream, unit misparse, or band regex)."""
    store = _fake_store()
    res = _run_one(MACHINE, store)
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, _gate_str(res)
    assert res.get("ops_per_subplan") == [30, 6], res.get("ops_per_subplan")
    gates = res.get("gates") or []
    assert len(gates) == 13, f"expected 13 gates: {_gate_str(res)}"
    for i, g in enumerate(gates):
        assert str(g.get("outcome")) == "GateOutcome.PASS", \
            f"gate {i} not PASS: {g}\n{_gate_str(res)}"


def test_watch_train_chain_journal_accumulates():
    """The chain's shared memory: results from BOTH sub-plans survive."""
    store = _fake_store()
    _run_one(MACHINE, store)
    journal = store.last_journal
    assert len(journal.get("results") or []) >= 30, \
        "sub-plan 1's results were dropped from the chain journal"
    assert len(_teeth(store)) == 11, _teeth(store)


def test_watch_train_period_laws_measured_upstream():
    """The escapement sits at the tail; the rate flows UP the train."""
    store = _fake_store()
    _run_one(MACHINE, store)
    laws = {"s": 16.0, "fourth": 120.0, "third": 600.0,
            "center": 3600.0, "barrel": 25920.0}
    for part, want in laws.items():
        got = period_of(store, part)
        assert got is not None, f"period({part}) must be measurable upstream"
        assert got == pytest.approx(want, abs=1e-6), \
            f"period({part})={got}, expected {want}"
