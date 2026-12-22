"""Tests for the task-30 full jet_exhaust_full.eido narration: all 278
source meshes op-ed as dense-verb mesh ops, running end-to-end through
the assembler's sub-plan chain against one shared store, with a real
`expect mesh 278` gate measuring the manifest-truth census.

Two tests:
  (a) compile_to_subplans splits the 280-op program into >=9 sub-plans,
      chain fields set, total ops preserved.
  (b) end-to-end run: exit 0, journal accumulates across sub-plans, the
      expect-mesh gate's subject string shows the real measured mesh
      count (PASS if 278, the honest number otherwise — asserted from
      the run output, not hardcoded to PASS).
"""
from __future__ import annotations

import re
from pathlib import Path

from blagent.contract.plan import MAX_OPS_PER_PLAN
from blagent.eido.compile import compile_to_subplans
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINE = REPO / "src" / "blagent" / "eido" / "machines" / "jet_exhaust_full.eido"


def _gate_str(res: dict) -> str:
    gates = res.get("gates") or []
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in gates)


# ---------------------------------------------------------------------------
# (a) the 280-op narration compiles into >=9 sub-plans with chain fields
# ---------------------------------------------------------------------------
def test_full_jet_compiles_to_nine_plus_subplans():
    text = MACHINE.read_text()
    subs = compile_to_subplans(text)

    # 278 mesh + 1 armature + 1 camera = 280 ops -> ~10 sub-plans of 30
    assert len(subs) >= 9, f"expected >=9 sub-plans, got {len(subs)}"
    # the cap holds: no sub-plan exceeds 30 ops
    assert all(len(p.ops) <= MAX_OPS_PER_PLAN for p in subs)
    # total ops preserved across the chain
    total = sum(len(p.ops) for p in subs)
    assert total >= 280, f"expected >=280 total ops, got {total}"
    # chain fields set on every sub-plan, one shared chain_id
    assert len({p.chain_id for p in subs}) == 1, "all sub-plans share one chain_id"
    for i, p in enumerate(subs):
        assert p.chain_total == len(subs), f"sub[{i}].chain_total={p.chain_total}"
        assert p.chain_index == i, f"sub[{i}].chain_index={p.chain_index}"
    # gates are shared across the whole chain (they measure the full
    # journal, not a per-sub-plan window)
    assert all(len(p.gates) >= 1 for p in subs), "gates shared across the chain"
    # the 278 mesh ops ride as eido.mesh (bridged dense verb)
    mesh_ops = [o for p in subs for o in p.ops if o.op == "mesh"]
    assert len(mesh_ops) == 278, f"expected 278 mesh ops, got {len(mesh_ops)}"
    # armature + camera present in the chain
    all_ops = [o.op for p in subs for o in p.ops]
    assert "armature" in all_ops, "the 135-bone armature op must be in the chain"
    assert "camera" in all_ops, "the narrated camera op must be in the chain"


# ---------------------------------------------------------------------------
# (b) end-to-end run: one store, accumulating journal, honest gate number
# ---------------------------------------------------------------------------
def test_full_jet_runs_end_to_end_with_honest_gate():
    store = _fake_store()
    res = _run_one(MACHINE, store)

    # no refusal: the whole 280-op chain was accepted
    assert "refusal" not in res, f"unexpected refusal: {res.get('refusal')}"
    # exit 0: the run completed (gate PASS or honestly non-FAIL)
    assert res["exit_code"] == 0, f"exit {res.get('exit_code')}: {_gate_str(res)}"
    # the chain actually split: >=9 sub-plans, the last sub-plan reported
    assert res["chain_total"] >= 9, f"chain_total={res.get('chain_total')}"
    assert res["chain_index"] == res["chain_total"] - 1, \
        f"chain_index={res.get('chain_index')} expected last sub-plan"
    assert res["ops"] >= 280, f"ops={res.get('ops')}"
    assert len(res["ops_per_subplan"]) == res["chain_total"], \
        "one op count per sub-plan in the run line"

    # journal accumulates across sub-plans on the shared store
    journal = store.last_journal
    assert journal is not None, "the journal must be attached to the shared store"
    # the store holds every object the chain built (278 meshes + armature + camera)
    assert len(store.objects) >= 280, f"store.objects={len(store.objects)} expected >=280"
    n_mesh = sum(1 for o in store.objects.values() if o.get("kind") == "mesh")
    assert n_mesh == 278, f"store mesh-kind objects={n_mesh} expected 278"

    # the expect-mesh gate's SUBJECT string shows the real measured count
    gates = res.get("gates") or []
    assert gates, "the run must report its gate"
    g = gates[0]
    subject = g.get("worst_subject") or ""
    m = re.search(r"mesh count=(\d+) expect=(\d+)", subject)
    assert m, f"gate subject does not carry the measured mesh census: {subject!r}"
    measured = int(m.group(1))
    expected = int(m.group(2))
    # honest assertion from the run output: the subject states the real
    # measured number; the outcome is PASS only when it reads 278
    if measured == 278:
        assert g["outcome"] == "pass", f"count is 278 but outcome={g['outcome']}"
    else:
        # the measured number is what it is — report it, do not force PASS
        assert g["value"] == abs(measured - expected), \
            f"gate value {g.get('value')} should equal |{measured}-{expected}|"
    assert measured == 278, \
        f"expect-mesh gate measured {measured} meshes, not 278 ({subject!r})"
