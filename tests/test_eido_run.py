"""Eido end-to-end run tests: executor + eido_check predicate + CLI.

Covers deliverables 1-3:
  1. The OpRegistry binds every catalog eido.* op (build_p0_registry).
  2. The eido_check predicate passes a true period gate and fails a false one.
  3. The CLI 'run' subcommand on clock.eido returns PASSED with real gate
     outcomes (PASS), not refusals.
  4. A refusal case (unknown gate form) exits cleanly with a message.
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.gates import GateOutcome, GatePack, GateSpec, Severity
from blagent.contract.plan import Op as PlanOp, Plan
from blagent.engine.dispatch import Dispatcher
from blagent.engine.gates import GateEngine
from blagent.engine.eido_predicates import (
    _drive_period_s,
    _shaft_pairs,
    _teeth,
    eido_check,
    period_of,
    parse_eido_check_expr,
)
from blagent.eido.bridge import bridge_gates, bridge_plan, gate_predicate
from blagent.eido.compile import compile_eido
from blagent.eido.parse import EidoError, parse
from blagent.ops import build_p0_registry

FIXTURES = Path(__file__).parent / "fixtures"
CLOCK_SRC = (FIXTURES / "clock.eido").read_text()


def _clock_store():
    """A FakeSceneStore with the gear-train facts seeded for eido_check."""
    from tests.conftest import FakeSceneStore
    from blagent.run import _attach_gear_train_facts

    store = FakeSceneStore(objects={})
    raw_plan = compile_eido(parse(CLOCK_SRC))
    _attach_gear_train_facts(raw_plan, store)
    return store, raw_plan


# ---------------------------------------------------------------------------
# 1. OpRegistry binds every eido.* op
# ---------------------------------------------------------------------------
def test_registry_binds_all_eido_ops():
    """build_p0_registry() binds every catalog eido.* op — executor.get()
    must not raise 'unknown op' for any of them.  28 registry verbs +
    6 dense v2 verbs (mesh/curve/empty/armature/camera/bone, task 19) +
    1 GN node-group verb (gn_group, task 19b)."""
    from blagent.contract.catalog import P0_CATALOG

    reg = build_p0_registry()
    eido_names = [n for n in P0_CATALOG.names() if n.startswith("eido.")]
    assert len(eido_names) == 35
    for name in eido_names:
        impl = reg.get(name)
        assert impl.spec.name == name


def test_executor_runs_eido_box_op():
    """A eido.box op runs through the real OpRegistry + FakeSceneStore:
    the store gains a 'box' object and the op reports ok=True."""
    from tests.conftest import FakeSceneStore

    store = FakeSceneStore(objects={})
    reg = build_p0_registry()
    plan = Plan(
        intent="eido box",
        ops=[PlanOp(op="eido.box", args={"x": 0.1, "y": 0.2, "z": 0.3,
                                         "at": [0.0, 0.0, 0.0], "part": "base"})],
        gates=[],
    )
    engine = GateEngine([], store)
    dispatcher = Dispatcher(store=store, registry=reg, gate_engine=engine, packs=[])
    from blagent.contract.envelope import Request

    resp = dispatcher.dispatch(Request(method="act", payload=plan.model_dump()))
    assert resp.ok, f"unexpected refusal: {resp.refusal}"
    assert resp.result["status"] == "passed"
    # the store gained the 'base' object with the gear spec
    assert "base" in store.objects
    assert store.objects["base"]["kind"] == "mesh"
    assert store.objects["base"]["eido"]["box"]["z"] == 0.3


# ---------------------------------------------------------------------------
# 2. eido_check predicate: passes a true gate, fails a false one
# ---------------------------------------------------------------------------
def test_eido_check_passes_true_gate():
    """period(mins)==3600.0 measures ~0.0 (PASS) through the gear train."""
    store, raw_plan = _clock_store()
    # Seed the op results so the teeth are available: run the ops
    # through the executor to populate store.last_journal['results']
    from blagent.eido.bridge import bridge_plan as _bp
    from blagent.ops import build_p0_registry
    from blagent.engine.gates import GateEngine
    from blagent.engine.dispatch import Dispatcher
    from blagent.contract.envelope import Request
    from blagent.contract.gates import GatePack

    bridged = _bp(raw_plan)
    bridged = bridged.model_copy()
    bridged.gates = []
    pack = GatePack(name="eido-checks", version=1, gates=[])
    engine = GateEngine([pack], store)
    dispatcher = Dispatcher(store=store, registry=build_p0_registry(),
                            gate_engine=engine, packs=[pack])
    dispatcher.dispatch(Request(method="act", payload=bridged.model_dump()))

    gate = GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    args={"expr": "period(mins)==3600.0.period(mins)==3600.0"})
    result = eido_check(gate, store)
    assert result is not None, "eido_check returned None for a measurable gate"
    deviation, worst_frame, subject = result
    assert deviation < 1e-6, f"expected ~0.0 deviation, got {deviation}"
    assert "mins" in (subject or "")


def test_eido_check_fails_false_gate():
    """period(mins)==7200.0 (wrong value) measures a large deviation (FAIL)."""
    store, raw_plan = _clock_store()
    from blagent.eido.bridge import bridge_plan as _bp
    from blagent.ops import build_p0_registry
    from blagent.engine.gates import GateEngine
    from blagent.engine.dispatch import Dispatcher
    from blagent.contract.envelope import Request
    from blagent.contract.gates import GatePack

    bridged = _bp(raw_plan)
    bridged = bridged.model_copy()
    bridged.gates = []
    pack = GatePack(name="eido-checks", version=1, gates=[])
    engine = GateEngine([pack], store)
    dispatcher = Dispatcher(store=store, registry=build_p0_registry(),
                            gate_engine=engine, packs=[pack])
    dispatcher.dispatch(Request(method="act", payload=bridged.model_dump()))

    gate = GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    args={"expr": "period(mins)==7200.0.period(mins)==7200.0"})
    result = eido_check(gate, store)
    assert result is not None
    deviation, worst_frame, subject = result
    assert deviation > 3000.0, f"expected large deviation, got {deviation}"


def test_eido_check_na_when_no_facts():
    """A store with no gear-train facts returns None (NOT_APPLICABLE)."""
    from tests.conftest import FakeSceneStore

    store = FakeSceneStore(objects={})
    gate = GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    args={"expr": "period(mins)==3600.0.period(mins)==3600.0"})
    assert eido_check(gate, store) is None


def test_parse_eido_check_expr():
    """The expr parser handles the duplicated half-string form."""
    p = parse_eido_check_expr("period(mins)==3600.0")
    assert p == {"part": "mins", "op": "==", "rhs": 3600.0}
    assert parse_eido_check_expr("bogus") is None


# ---------------------------------------------------------------------------
# 3. CLI run on clock.eido returns PASSED with real PASS gates
# ---------------------------------------------------------------------------
def test_cli_run_clock_eido_returns_passed():
    """blagent run clock.eido -> PASSED, 2 gates, both PASS with real values."""
    from blagent.run import _run_one, _fake_store

    out = _run_one(FIXTURES / "clock.eido", _fake_store())
    assert "refusal" not in out
    assert out["status"] == "passed"
    gates = out.get("gates", [])
    assert len(gates) == 2, f"expected 2 gate results, got {len(gates)}"
    assert all(g["outcome"] == "pass" for g in gates)
    # the gate values are real measurements (near-zero deviation)
    assert all(g["value"] < 1e-6 for g in gates)
    assert out["exit_code"] == 0


# ---------------------------------------------------------------------------
# 4. Refusal case: unknown gate form exits cleanly
# ---------------------------------------------------------------------------
def test_bridge_refuses_unknown_gate_form():
    """A plan with an unknown gate form ('bogus.foo==1') is refused by
    bridge_gates with a clean message, not a traceback."""
    plan = Plan(
        intent="bogus gate",
        ops=[PlanOp(op="scene.new", args={})],
        gates=["bogus.foo==1"],
    )
    res = bridge_gates(plan)
    assert not res.ok
    assert res.refusal is not None
    assert "bogus.foo==1" in (res.refusal.path or "")


def test_gate_predicate_none_for_unknown_form():
    """gate_predicate returns None for non-Eido gate forms."""
    assert gate_predicate("something.unknown") is None

