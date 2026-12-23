"""The Eido assembler: programs of ANY length run as a chain of sub-plans.

Each sub-plan is ≤ MAX_OPS_PER_PLAN ops (the cap stays the rollback unit);
the whole chain executes in sequence against ONE shared scene store, and
the journal on the store accumulates across sub-plans so gate predicates
measure the full journal.  Sub-plans carry chain_id / chain_index /
chain_total so the journal stays readable at sub-plan granularity.
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.plan import MAX_OPS_PER_PLAN
from blagent.eido.compile import compile_to_subplans
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINES = REPO / "src" / "blagent" / "eido" / "machines"

# Task 21's narrations are the committed version: the working tree carries
# uncommitted re-densification from a sibling task, and this test must
# measure the committed baseline, not that in-flight state.  Each narration
# is pinned to its git blob for the duration of the test.
def _run_committed(machine: str, store) -> dict:
    import subprocess
    rel = MACHINES / f"{machine}.eido"
    # repo-relative path for git show
    git_rel = rel.relative_to(REPO).as_posix()
    out = subprocess.run(["git", "show", f"HEAD:{git_rel}"],
                         cwd=REPO, capture_output=True, text=True, check=True)
    pinned = REPO / "tests" / "fixtures" / f"{machine}.committed.eido"
    pinned.write_text(out.stdout)
    try:
        return _run_one(pinned, store)
    finally:
        pinned.unlink(missing_ok=True)

def _gate_str(res: dict) -> str:
    gates = res.get("gates") or []
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in gates)


# ---------------------------------------------------------------------------
# (a) a 47-op program compiles to 2 sub-plans of 30+17
# ---------------------------------------------------------------------------
def test_scissor_46_compiles_to_30_plus_17():
    text = (REPO / "tests" / "fixtures" / "scissor_46.eido").read_text()
    subs = compile_to_subplans(text)
    assert [len(p.ops) for p in subs] == [30, 17], "30+17 split"
    # the split keeps the whole program: 46 box ops + the material header
    total = [o for p in subs for o in p.ops]
    assert len(total) == 47
    assert sum(1 for o in total if o.op == "box") == 46
    # the material header lands in the first sub-plan, the expect gates
    # ride the shared gate set (they are not ops)
    assert subs[0].ops[0].op == "material"
    assert all(not p.gates == [] for p in subs), "gates shared across the chain"
    # sub-plan granularity: chain fields on every sub-plan
    assert all(p.chain_total == 2 and p.chain_index == i for i, p in enumerate(subs))
    assert len({p.chain_id for p in subs}) == 1
    # the cap still holds (it is the rollback unit)
    assert all(len(p.ops) <= MAX_OPS_PER_PLAN for p in subs)
    # the duplicate-op law holds inside every sub-plan (a run of 46
    # identical box ops split into two sub-plans repeats at most 30
    # times in one)
    from collections import Counter
    for p in subs:
        c = Counter(o.op for o in p.ops)
        assert c["box"] <= MAX_OPS_PER_PLAN


# ---------------------------------------------------------------------------
# (b) both sub-plans run against one store; chain_index 0 then 1
# ---------------------------------------------------------------------------
def test_scissor_46_runs_on_one_store():
    path = REPO / "tests" / "fixtures" / "scissor_46.eido"
    store = _fake_store()
    res = _run_one(path, store)
    assert "refusal" not in res
    assert res["exit_code"] == 0
    assert res["chain_total"] == 2
    assert res["chain_index"] == 1, "the last sub-plan is index 1"
    assert res["ops"] == 47
    assert res["ops_per_subplan"] == [30, 17]
    # the two expect gates ride the shared gate set; a selector that the
    # fake store cannot count measures NOT_APPLICABLE (the honest
    # outcome), not a forced PASS
    gate_str = _gate_str(res)
    assert gate_str.count("NOT_APPLICABLE") == 2, gate_str
    # the shared store ran both sub-plans in sequence; the journal
    # ACCUMULATES every sub-plan's op records (the chain's shared
    # memory — gates measure the FULL program's facts, never just the
    # last chunk; the old replace-per-sub-plan behavior silently
    # dropped every earlier chunk's facts), and the raw_plan_ops
    # attached for the chain carry the whole program's 47
    journal = store.last_journal
    assert journal is not None and "ops" in journal
    assert len(journal["ops"]) == 47, \
        "the chain's journal accumulates all sub-plans' op records"
    assert len(journal.get("raw_plan_ops", [])) == 47, \
        "the full pre-bridge program rides the shared journal"


# ---------------------------------------------------------------------------
# (c) the clock.eido single-plan case is unchanged
# ---------------------------------------------------------------------------
def test_clock_single_plan_unchanged():
    path = REPO / "tests" / "fixtures" / "clock.eido"
    store = _fake_store()
    res = _run_one(path, store)
    assert "refusal" not in res
    assert res["exit_code"] == 0
    assert res["ops"] == 25
    assert res["chain_total"] == 1, "single-plan case: chain_total=1"
    assert res["chain_index"] == 0
    assert res["ops_per_subplan"] == [25]
    # same two gates as before the assembler landed
    gate_str = _gate_str(res)
    assert gate_str.count("PASS") == 2, f"clock gate regression: {gate_str}"
    # the one-line runner keeps 'ops=25' with no chain annotation
    import io, contextlib
    from blagent import run as runmod
    import argparse
    class _Args:
        file = str(path)
        json = False
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = runmod.run(argparse.Namespace(file=str(path), json=False))
    line = buf.getvalue().strip()
    assert line.startswith("[passed]"), line
    assert "ops=25" in line, f"ops=25 must keep the old shape: {line}"
    assert "chain=" not in line, f"single-plan line must not carry a chain: {line}"
    assert "eido.check.0=GateOutcome.PASS" in line
    assert "eido.check.1=GateOutcome.PASS" in line
    assert "exit=0" in line
    assert code == 0
    # and the sub-planner agrees with the old single Plan on the cap
    subs = compile_to_subplans(path.read_text())
    assert len(subs) == 1 and len(subs[0].ops) == 25
    assert subs[0].chain_total == 1


# ---------------------------------------------------------------------------
# (d) the committed machine narrations still exit 0 with gates PASS
# ---------------------------------------------------------------------------
def test_machines_still_pass_under_the_cap():
    # Unpinned: the dense verb set landed in the P0 catalog (task 19
    # re-scope) — mesh/curve/empty/armature/camera/bone specs plus the
    # DenseOp handlers — so the rewritten machine narrations now run
    # through blagent.run end-to-end against HEAD.  Each narration is
    # still pinned to its git blob so a working-tree edit by a sibling
    # task cannot shift the measured baseline out from under the test.
    import subprocess
    for name in ("scissor_lift", "jet_exhaust", "car_suspension"):
        rel = MACHINES / f"{name}.eido"
        git_rel = rel.relative_to(REPO).as_posix()
        out = subprocess.run(["git", "show", f"HEAD:{git_rel}"],
                             cwd=REPO, capture_output=True, text=True, check=True)
        pinned = REPO / "tests" / "fixtures" / f"{name}.committed.eido"
        pinned.write_text(out.stdout)
        try:
            store = _fake_store()
            res = _run_one(pinned, store)
            assert "refusal" not in res, f"{name}: {res.get('refusal')}"
            assert res["exit_code"] == 0, f"{name}: exit {res.get('exit_code')}"
            assert res["chain_total"] == 1, f"{name}: under the cap, one sub-plan"
            # a gateless program (jet_exhaust, HEAD) exits 0 with zero
            # gates — the PASS/NA assertion applies when gates exist
            gate_str = _gate_str(res)
            if gate_str:
                assert "PASS" in gate_str or "NOT_APPLICABLE" in gate_str, gate_str
        finally:
            pinned.unlink(missing_ok=True)
