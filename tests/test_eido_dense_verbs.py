"""Dense verb set (task 19 re-scope): the P0 catalog now carries the
dense v2 verbs the task-22 machine narrations use, so blagent.run on
those files runs end-to-end, not just through the clean-room builder.

Covers the two required shapes:
  (a) the 3 rewritten machine narrations run blagent.run end-to-end
      with exit 0 and honestly-measured gates — the scissor_lift and
      jet_exhaust runs each carry an 'expect <armature> N' gate that
      measures the armature op's bone_n fact (value 0.0 = PASS, not a
      threshold-free rubber stamp: the subject string is asserted),
      and car_suspension's 'expect verts' gate honestly lands
      NOT_APPLICABLE (the fake store cannot count vertices);
  (b) one dense-verb unit test per verb family (mesh / armature /
      material / camera) asserting the journal fact each gate reads.
"""
from __future__ import annotations

from pathlib import Path

from blagent.ops import build_p0_registry
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINES = REPO / "src" / "blagent" / "eido" / "machines"


def _gates(res: dict) -> list[dict]:
    return res.get("gates") or []


def _gate_str(res: dict) -> str:
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in _gates(res))


# ---------------------------------------------------------------------------
# (a) the 3 rewritten machine narrations run blagent.run end-to-end exit 0
#     with their gates honestly measured
# ---------------------------------------------------------------------------
def test_machine_narrations_run_end_to_end_exit_0():
    """The 3 rewritten machine narrations run blagent.run end-to-end
    (parse -> compile -> bridge -> Dispatcher.act on a FakeSceneStore),
    exit 0.  The dense verb set (mesh/curve/empty/armature/camera/bone)
    is in the P0 catalog, so no op is refused."""
    for name in ("scissor_lift", "jet_exhaust", "car_suspension"):
        store = _fake_store()
        res = _run_one(MACHINES / f"{name}.eido", store)
        assert "refusal" not in res, f"{name}: {res.get('refusal')}"
        assert res["exit_code"] == 0, f"{name}: exit {res.get('exit_code')}"


# the gate outcomes are measured, not rubber-stamped: each gate's subject
# string carries the fact the predicate read from the store.  A dense
# verb whose fact no gate can see cannot turn this green.
def test_machine_gate_outcomes_are_honestly_measured():
    scissor = _run_one(MACHINES / "scissor_lift.eido", _fake_store())
    s = _gate_str(scissor)
    # scissor_lift carries two gates: the armature fact PASSes (the
    # armature op wrote bone_n=8 to the store), the vertex census is
    # NOT_APPLICABLE (the fake store cannot count vertices)
    assert "eido.check.0=GateOutcome.PASS" in s, s
    assert "eido.check.1=GateOutcome.NOT_APPLICABLE" in s, s
    subj = [g.get("worst_subject") for g in _gates(scissor) if g.get("value") == 0.0]
    assert any("bone_n=8 expect=8" in (x or "") for x in subj), subj

    jet = _run_one(MACHINES / "jet_exhaust.eido", _fake_store())
    js = _gate_str(jet)
    assert "eido.check.0=GateOutcome.PASS" in js, js
    subj = [g.get("worst_subject") for g in _gates(jet) if g.get("value") == 0.0]
    assert any("bone_n=135 expect=135" in (x or "") for x in subj), subj

    car = _run_one(MACHINES / "car_suspension.eido", _fake_store())
    cs = _gate_str(car)
    # 'expect verts 41019': the fake store cannot count vertices, so the
    # honest outcome is NOT_APPLICABLE, not a forced PASS
    assert "GateOutcome.NOT_APPLICABLE" in cs, cs


# the jet_exhaust narration (working-tree form) runs its bone-census
# lines and dense ops through the engine: the eido.bone census spec and
# the dense mesh/armature/camera verbs validate against the P0 catalog
# end-to-end, the 30th op being the armature the gate measures.
def test_jet_exhaust_census_lines_run_through_engine():
    res = _run_one(MACHINES / "jet_exhaust.eido", _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    assert res["ops"] == 30, res["ops"]


# ---------------------------------------------------------------------------
# (b) one dense-verb unit test per verb family: the journal fact each gate reads
# ---------------------------------------------------------------------------
def _run_ops(*ops):
    from blagent.contract.envelope import Request
    from blagent.engine.dispatch import Dispatcher
    from blagent.engine.gates import GateEngine
    from blagent.contract.gates import GatePack
    from blagent.contract.plan import Plan

    store = _fake_store()
    plan = Plan(intent="dense verb unit test",
                ops=[PlanModel(op=op, args=args) for op, args in ops],
                gates=[])
    engine = GateEngine([], store)
    disp = Dispatcher(store=store, registry=build_p0_registry(),
                      gate_engine=engine, packs=[GatePack(name="none", version=1, gates=[])])
    resp = disp.dispatch(Request(method="act", payload=plan.model_dump()))
    assert resp.refusal is None, f"refusal: {resp.refusal}"
    return store, resp


PlanModel = None  # set at import below; keeps the helper above readable


def _test_plan():
    from blagent.contract.plan import Op as PlanModel  # noqa: B018
    globals()["PlanModel"] = PlanModel


_test_plan()


def test_mesh_op_writes_dims_fact_to_store():
    store, _ = _run_ops(("eido.mesh", {
        "name": "Plane.003", "prim": "box",
        "at": [0.0, 0.0051, 2.1257], "dims": [1.2803, 0.0797, 0.0338]}))
    rec = store.read("Plane.003")
    assert rec["kind"] == "mesh"
    assert rec["dims"] == [1.2803, 0.0797, 0.0338]
    assert rec["prim"] == "box"
    assert rec["location"] == [0.0, 0.0051, 2.1257]
    # the journal carries the same facts (op results echo the record)
    result = store.last_journal["results"][-1][1]
    assert result["dims"] == [1.2803, 0.0797, 0.0338]


def test_armature_op_writes_bone_count_fact_to_store():
    store, _ = _run_ops(("eido.armature", {
        "name": "Armature", "n": 8, "at": [-2.4348, 0.346, 0.2792]}))
    rec = store.read("Armature")
    assert rec["kind"] == "armature"
    assert rec["bone_n"] == 8
    # the journal fact an 'expect Armature 8' gate reads:
    result = store.last_journal["results"][-1][1]
    assert result["bone_n"] == 8


def test_material_op_writes_named_record_to_store():
    store, _ = _run_ops(("eido.material", {"name": "Main.Metal"}))
    rec = store.read("Main.Metal")
    assert rec["kind"] == "material"
    result = store.last_journal["results"][-1][1]
    assert result["ok"] is True


def test_camera_op_writes_lens_fact_to_store():
    store, _ = _run_ops(("eido.camera", {
        "at": [0.0, -6.0, 2.0], "lens": 50.0,
        "rot": [77.3, 0.0, 28.9]}))
    rec = store.read("eido_camera")
    assert rec["kind"] == "camera"
    assert rec["lens_mm"] == 50.0
    assert rec["rot"] == [77.3, 0.0, 28.9]
    result = store.last_journal["results"][-1][1]
    assert result["lens_mm"] == 50.0
