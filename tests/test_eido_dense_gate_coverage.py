"""Task 29: every dense verb is measured by a real gate across all 3 machine
narrations + the clock fixture — no verb left unwatched.

For each of the 4 programs, one test asserts:
  - the dense-verb gate's outcome is GateOutcome.PASS (not NOT_APPLICABLE,
    not a forced value), and
  - its subject string shows the real measured fact (bone_n=N for armature
    gates, mesh count=N for the clock's dense mesh gate).

The dense verbs added in task 27 are eido.mesh, eido.curve, eido.empty,
eido.armature, eido.camera, eido.bone.  The armature verb's journal fact
(bone_n) is what 'expect <armature> N' gates measure.  The mesh verb's
journal fact (object kind=mesh) is what 'expect mesh N' gates measure.

Handlers touched:
  - eido_ops.py EidoOp._declarative: the 'use' verb on an existing object
    now preserves the object's original kind instead of overwriting it with
    'assignment'.  Without this fix, the 8 gear meshes in the clock lose
    their kind and 'expect mesh 8' cannot count them.
  - eido_ops.py EidoOp._geometry: gear ops now record their tooth count
    ('teeth') alongside kind/eido facts, making the journal fact richer.
  - eido_predicates.py mesh_expect_count: when the selector is not a named
    object in the store, it treats it as a kind selector and counts objects
    with a matching kind.  'mesh' counts objects of kind 'mesh' or 'gear'.
    Unknown selectors return None -> NOT_APPLICABLE (never a forced value).
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.gates import GateOutcome
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINES = REPO / "src" / "blagent" / "eido" / "machines"
CLOCK = REPO / "tests" / "fixtures" / "clock_moved.eido"


def _find_gate(res: dict, gate_substr: str) -> dict | None:
    """Find the first gate whose name contains *gate_substr*."""
    for g in res.get("gates") or []:
        if gate_substr in (g.get("gate") or ""):
            return g
    return None


def _gate_str(res: dict) -> str:
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in res.get("gates") or [])


# ---------------------------------------------------------------------------
# scissor_lift: already has 'expect Armature 8' — verify it PASSes
# ---------------------------------------------------------------------------
def test_scissor_lift_dense_gate_passes():
    """The scissor_lift narration's 'expect Armature 8' gate measures the
    armature op's bone_n fact: value 0.0, outcome PASS, subject shows the
    real measured fact."""
    res = _run_one(MACHINES / "scissor_lift.eido", _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    # the dense armature gate is eido.check.0 (the first gate)
    g = _find_gate(res, "eido.check.0")
    assert g is not None, _gate_str(res)
    assert g["outcome"] == GateOutcome.PASS, g
    assert g["value"] == 0.0, g
    # subject shows the real bone_n fact, not a forced value
    assert "bone_n=8 expect=8" in (g.get("worst_subject") or ""), g


# ---------------------------------------------------------------------------
# jet_exhaust: already has 'expect Armature 135' — verify it PASSes
# ---------------------------------------------------------------------------
def test_jet_exhaust_dense_gate_passes():
    """The jet_exhaust narration's 'expect Armature 135' gate measures the
    armature op's bone_n fact: value 0.0, outcome PASS, subject shows the
    real measured fact (bone_n=135)."""
    res = _run_one(MACHINES / "jet_exhaust.eido", _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    g = _find_gate(res, "eido.check.0")
    assert g is not None, _gate_str(res)
    assert g["outcome"] == GateOutcome.PASS, g
    assert g["value"] == 0.0, g
    assert "bone_n=135 expect=135" in (g.get("worst_subject") or ""), g


# ---------------------------------------------------------------------------
# car_suspension: 'expect verts 41019' is NOT_APPLICABLE (fake store cannot
# count vertices); the new 'expect Armature 9' gate measures the dense
# armature verb's bone_n fact so at least ONE of its dense verbs is measured
# by a real gate, not just the verts census.
# ---------------------------------------------------------------------------
def test_car_suspension_dense_gate_passes():
    """The car_suspension narration now carries an 'expect Armature 9' gate
    that measures the armature op's bone_n fact.  The verts gate remains
    NOT_APPLICABLE (the fake store cannot count vertices) — that is honest.
    The armature gate is the one that is really measured."""
    res = _run_one(MACHINES / "car_suspension.eido", _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    # eido.check.0 is the new armature gate (first in the file)
    g = _find_gate(res, "eido.check.0")
    assert g is not None, _gate_str(res)
    assert g["outcome"] == GateOutcome.PASS, g
    assert g["value"] == 0.0, g
    assert "bone_n=9 expect=9" in (g.get("worst_subject") or ""), g
    # the verts gate is honestly NOT_APPLICABLE (the fake store cannot count
    # vertices) — not a forced PASS
    gv = _find_gate(res, "eido.check.1")
    assert gv is not None, _gate_str(res)
    assert gv["outcome"] == GateOutcome.NOT_APPLICABLE, gv


# ---------------------------------------------------------------------------
# clock_moved: 'expect mesh 8' measures the 8 gear meshes (kind=mesh/gear).
# Without the 'use' op handler fix, the 8 gears would have kind=assignment
# after the use ops ran, and 'expect mesh 8' would be NOT_APPLICABLE.
# ---------------------------------------------------------------------------
def test_clock_moved_dense_gate_passes():
    """The clock fixture now carries an 'expect mesh 8' gate that measures
    the 8 gear meshes (objects with kind in {mesh, gear}).  The gate is
    PASS with value 0.0 and the subject shows the real measured count.
    All three period/moved gates also remain PASS."""
    res = _run_one(CLOCK, _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    # eido.check.3 is the new 'expect mesh 8' gate (4th gate in the file)
    g = _find_gate(res, "eido.check.3")
    assert g is not None, _gate_str(res)
    assert g["outcome"] == GateOutcome.PASS, g
    assert g["value"] == 0.0, g
    # subject shows the real mesh count fact, not a forced value
    assert "count=8 expect=8" in (g.get("worst_subject") or ""), g
    # the 3 original check gates are still PASS
    for i in range(3):
        g = _find_gate(res, f"eido.check.{i}")
        assert g is not None and g["outcome"] == GateOutcome.PASS, g
