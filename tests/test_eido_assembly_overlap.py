"""Task 18b: the assembly overlap gate measures DERIVED gear AABBs.

Task 31 named the gap: the assembly gate measures contact KIND from
the journal's edge set, but assembly_overlap() returned None/False for
gear pairs whose AABBs resolve only from the z/m/w facts — the
wristwatch's sub-5mm case was NOT exercised.  This test closes it in
Python (the Rattle-contract form is now a translation, not a redesign):

  1. MESHING pair (correct centre distance for the module): the
     journal measures a NON-None overlap depth, asserted within the
     [0.5*m, 3.0*m] band (the tooth engagement — a bounded positive
     number, not zero, not unbounded).  The band is the reference:
     standard addendum 1.0*m + dedendum 1.25*m per side, so a
     correctly-centred mesh measures exactly 2.0*m.
  2. FLOAT pair (two same-module gears on the same axis at TWICE the
     correct centre distance — the pitch circles do NOT touch): the
     depth measures 0.0 (the gears float — the honest NOT-ASSEMBLED
     reading the gate's float field was for).  The scratch narration
     lives in THIS file as a temp-file run (never committed).
  3. The gate form: 'assembly(a, b, lo, hi)' rides the existing
     eido.check half-string form; the eido_check predicate asserts the
     depth in a band, deviation 0.0 inside, the gap to the nearest
     band edge outside.  The wristwatch narration gains exactly two
     such check lines (the two meshing couples at correct centre
     distance) and its 9-gate run exits 0.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.contract.gates import GateOutcome, GatePack, GateSpec
from blagent.engine.eido_predicates import eido_check, parse_eido_check_expr
from blagent.engine.gates import GateEngine
from blagent.eido.assembly import (
    assembly_overlap,
    assembly_overlap_depth,
    check_assembly,
)
from blagent.run import _fake_store, _run_one

MACHINES = Path(__file__).resolve().parents[1] / "src" / "blagent" / "eido" / "machines"
WRISTWATCH = MACHINES / "wristwatch.eido"

# The scratch float-pair narration: two same-module (1mm) gears on the
# same axis, at TWICE the correct centre distance (correct for
# z=20, z=30 is m*(z1+z2)/2 = 25mm; the float pair sits at 40mm, so
# the pitch circles do not touch).  Kept here in the test via a temp
# file on purpose — it is deliberately NOT a committed machine.
_SCRATCH_FLOAT = """eidograph 1
material brass = metal(color=#b5a642, rough=0.3)

def gw(n: Int, pos: Vec3) "brass gear, 1 mm module":
  gear m=1mm z=n w=3mm at=pos
  use brass

assembly scratch_float "two gears that do NOT mesh (float)":
  part f1 = gw(20, (0mm,0mm,0mm))
  part f2 = gw(30, (40mm,0mm,0mm))
  check assembly(f1, f2, 0.0mm, 0.0mm)
"""


def _run_scratch(tmp_path: Path) -> "object":
    """Compile the scratch narration through the real pipeline (the
    temp file keeps the float case in the test, not in machines/)."""
    from blagent.eido.bridge import bridge_gates, bridge_plan
    from blagent.eido.compile import compile_to_subplans
    from blagent.engine.dispatch import Dispatcher
    from blagent.ops import build_p0_registry

    scratch = tmp_path / "scratch_float.eido"
    scratch.write_text(_SCRATCH_FLOAT)
    subplans = compile_to_subplans(scratch.read_text())
    store = _fake_store()
    full_raw_ops = [{"op": op.op, "args": op.args} for sub in subplans for op in sub.ops]
    for sub in subplans:
        plan = bridge_plan(sub)
        gate_res = bridge_gates(plan)
        assert gate_res.ok, gate_res.refusal
        distinct = [s.model_copy(update={"name": f"eido.check.{i}", "threshold": 1e-6})
                    for i, s in enumerate(gate_res.specs)]
        plan = plan.model_copy()
        plan.gates = [f"eido-checks.{s.name}" for s in distinct]
        pack = GatePack(name="eido-checks", version=1, gates=distinct)
        journal = getattr(store, "last_journal", None) or {}
        store.last_journal = {**journal, "raw_plan_ops": full_raw_ops}
        disp = Dispatcher(store=store, registry=build_p0_registry(),
                          gate_engine=GateEngine([pack], store), packs=[pack])
        from blagent.contract.envelope import Request
        resp = disp.dispatch(Request(method="act", payload=plan.model_dump()))
        assert resp.refusal is None, resp.refusal
    return store


def test_meshing_pair_depth_within_band():
    """Spec (1): a correctly-centred meshing pair measures a NON-None
    depth inside [0.5*m, 3.0*m].  The wristwatch's two gated couples
    (c2: m->m2, c3: esc->esc2) sit at exactly the module's correct
    centre distance (m2 at 14.4mm = 0.2*(64+80)/2 from m; esc2 at
    5.2mm = 0.2*(32+20)/2 from esc), so the journal measures 2.0*m
    (2*addendum, the standard addendum 1.0*m per side — the reference
    the band was chosen from): in band, not zero, not unbounded."""
    store = _fake_store()
    res = _run_one(WRISTWATCH, store)
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, [g for g in res.get("gates") or []]
    # both gated meshing couples: depth strictly positive AND in band
    m = 0.0002  # the narration's module (0.2mm), journal units
    for pair in (("m", "m2"), ("esc", "esc2")):
        depth = assembly_overlap_depth(store, *pair)
        assert depth is not None, f"{pair}: depth must be measurable"
        assert 0.5 * m <= depth <= 3.0 * m, (
            f"{pair}: depth={depth} outside [0.5m, 3.0m]=[{0.5*m}, {3.0*m}]"
        )
        assert assembly_overlap(store, *pair) is True, f"{pair}: meshing pair overlaps"
        # the reference math: correct centre distance -> exactly 2.0*m
        assert depth == pytest.approx(2.0 * m, rel=1e-9), f"{pair}: depth={depth}, expected 2.0*m={2.0*m}"


def test_float_pair_reports_zero_depth():
    """Spec (2): the deliberately-wrong pair (same module, same axis,
    centre distance 40mm = 2x the correct 25mm — the pitch circles do
    NOT touch) reports the float honestly: depth 0.0, overlap False,
    floating True, contact None.  A zero-band assertion on it PASSES
    (0.0 in [0, 0]); an engagement band would measure the gap and the
    gate could FAIL — the gate reports, it never forces."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        store = _run_scratch(Path(td))
    depth = assembly_overlap_depth(store, "f1", "f2")
    assert depth == 0.0, f"float pair must measure depth 0.0, got {depth}"
    assert assembly_overlap(store, "f1", "f2") is False
    report = check_assembly(store, "f1", "f2")
    assert report["overlap_depth"] == 0.0
    assert report["floating"] is True, f"expected floating=True, got {report['floating']}"
    assert report["contact"] is None, f"expected contact=None, got {report['contact']}"
    # the zero-band gate form: deviation 0.0 -> PASS (an honest 'floats')
    spec = GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity="warn", threshold=1e-6,
                    args={"expr": "assembly(f1, f2, 0.0, 0.0)"})
    measured = eido_check(spec, store)
    assert measured is not None and measured[0] == 0.0, measured
    # and the same pair asserted in an ENGAGEMENT band: deviation = the
    # gap to the band edge (0.5) — the gate FAILS honestly against a
    # meshing assertion on a float
    spec_bad = GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                        predicate="eido_check", severity="warn", threshold=1e-6,
                        args={"expr": "assembly(f1, f2, 0.5, 3.0)"})
    measured_bad = eido_check(spec_bad, store)
    assert measured_bad is not None and abs(measured_bad[0] - 0.5) < 1e-9, measured_bad


def test_wristwatch_nine_gates_all_pass():
    """Spec (3): the narration gains exactly two overlap-in-band check
    lines (one per gated meshing couple) and the full run exits 0 with
    all 9 gates (the old 7 + the 2 new) PASSing — the old assembly
    kind gates and the new depth gates measure different fields of the
    same journal facts."""
    store = _fake_store()
    res = _run_one(WRISTWATCH, store)
    assert "refusal" not in res, res.get("refusal")
    gates = res.get("gates") or []
    assert len(gates) == 9, f"expected 9 gates (7 old + 2 new), got {len(gates)}"
    assert all(g["outcome"] == GateOutcome.PASS for g in gates), [
        f"{g.get('gate')}={g.get('outcome')}" for g in gates]
    assert res["exit_code"] == 0
    # the two new band lines are measured through the real predicate
    parsed = parse_eido_check_expr("assembly(m, m2, 0.0001, 0.0006)")
    assert parsed and parsed["band"] == (0.0001, 0.0006), parsed
    measured = eido_check(GateSpec(name="eido.check", pack="eido-checks",
                                    pack_version=1, predicate="eido_check",
                                    args={"expr": "assembly(m, m2, 0.0001, 0.0006)"}), store)
    assert measured is not None and measured[0] == 0.0, measured
