"""Tests for the jet_exhaust_full.eido narration — the first over-cap
narration that runs via sub-plan chains.

Task 30 densified this narration: every one of the source's 278 meshes
is a `mesh` dense op (manifest name + position + dims), plus the
135-bone armature op and the narrated camera — 280 ops split into 10
sub-plans (30+30+...+30+10) by the assembler and run against ONE
shared scene store.  The `expect mesh 278` gate measures the full
census through the accumulating journal (PASS: mesh count=278).
The compile test here is kept loose (the shape holds at any density);
the task-30 assertions live in tests/test_eido_full_jet.py.
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.plan import MAX_OPS_PER_PLAN
from blagent.eido.compile import compile_to_subplans
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINE = REPO / "src" / "blagent" / "eido" / "machines" / "jet_exhaust_full.eido"


def test_jet_exhaust_full_compiles_to_subplans():
    """The over-cap narration compiles to >=2 sub-plans with chain fields."""
    text = MACHINE.read_text()
    subs = compile_to_subplans(text)

    # Must exceed the 30-op cap → ≥2 sub-plans
    assert len(subs) >= 2, f"expected ≥2 sub-plans, got {len(subs)}"
    total_ops = sum(len(p.ops) for p in subs)
    assert total_ops >= 130, f"expected ≥130 ops, got {total_ops}"
    # The cap holds: no sub-plan exceeds 30 ops
    assert all(len(p.ops) <= MAX_OPS_PER_PLAN for p in subs)
    # Chain fields are set on every sub-plan
    for i, p in enumerate(subs):
        assert p.chain_total == len(subs), f"sub[{i}] chain_total={p.chain_total}"
        assert p.chain_index == i, f"sub[{i}] chain_index={p.chain_index}"
    # All sub-plans share the same chain_id
    assert len({p.chain_id for p in subs}) == 1, "all sub-plans must share chain_id"
    # Gates are shared across the chain
    assert all(len(p.gates) >= 1 for p in subs), "gates shared across the chain"


def test_jet_exhaust_full_runs_end_to_end():
    """The full narration runs end-to-end against one store, with the
    journal accumulating across sub-plans and the expect-mesh gate
    measuring the full census (PASS: mesh count=278 — the dense mesh
    ops' kind facts let the gate count every op-ed mesh)."""
    store = _fake_store()
    res = _run_one(MACHINE, store)

    # No refusal: the pipeline accepted the program
    assert "refusal" not in res, f"unexpected refusal: {res.get('refusal')}"
    # Exit 0: the run completed (the gate is PASS, not FAIL)
    assert res["exit_code"] == 0, f"exit {res.get('exit_code')}"
    # Chain total ≥2 (over the cap)
    assert res["chain_total"] >= 2, f"chain_total={res.get('chain_total')}"
    # The last sub-plan's chain_index = chain_total - 1
    assert res["chain_index"] == res["chain_total"] - 1, \
        f"chain_index={res.get('chain_index')} expected {res.get('chain_total', 0) - 1}"
    # Total ops
    assert res["ops"] >= 130, f"ops={res.get('ops')}"
    # The gate verdict: `expect mesh 278` measures the full accumulated
    # census — a real PASS with the measured count in its subject
    gate_str = " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in (res.get("gates") or []))
    assert "PASS" in gate_str, f"expected the expect-mesh gate to PASS: {gate_str}"
    subject = " ".join(str(g.get("worst_subject") or "") for g in (res.get("gates") or []))
    assert "mesh count=278" in subject, f"gate subject must state the measured census: {subject!r}"
    # The journal on the shared store accumulated across all sub-plans
    journal = store.last_journal
    assert journal is not None, "the journal must be attached to the store"
    assert "raw_plan_ops" in journal, "the full pre-bridge program rides the journal"
    # raw_plan_ops = every op across all sub-plans (the full program)
    assert len(journal["raw_plan_ops"]) >= 130, \
        f"raw_plan_ops={len(journal.get('raw_plan_ops', []))} expected ≥130"
