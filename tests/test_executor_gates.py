"""Tests for PlanExecutor._gate_specs_for — the gate-spec resolution logic.

Verifies:
- bare known pack name ("contact") => all gates in that pack
- bare unknown pack name ("nope") => did-you-mean refusal
- unknown gate within a known pack ("contact.bogus") => did-you-mean refusal
- blocking-gate rollback: a blocking FAIL rolls the scene back
- non-blocking gate passes (WARN gates don't trigger rollback)
- allow_save path: save only when gates pass AND allow_save=True
"""
from __future__ import annotations

import pytest

from blagent.contract.common import ExitCode, Refusal, RefusalError, Severity
from blagent.contract.gates import (
    CORE_GEOMETRY_PACK,
    CONTACT_PACK,
    GateOutcome,
    GatePack,
    GateSpec,
)
from blagent.contract.journal import PlanStatus
from blagent.contract.plan import Plan
from blagent.engine.executor import PlanExecutor
from blagent.engine.gates import GateEngine
from blagent.ops import build_p0_registry
from tests.conftest import FakeSceneStore, penetration_predicate


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_executor(packs=None) -> PlanExecutor:
    store = FakeSceneStore(objects={
        "Cube": {"kind": "mesh", "location": [0.0, 0.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
        "Floor": {"kind": "mesh", "location": [0.0, -1.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
    })
    packs = packs or [CORE_GEOMETRY_PACK, CONTACT_PACK]
    engine = GateEngine(packs, store)
    engine.register_predicate("mesh_penetration", penetration_predicate)
    return PlanExecutor(store, build_p0_registry(), engine, packs)


def _plan(gates: list[str], allow_save: bool = False, sink: bool = False) -> Plan:
    z = -1.0 if sink else 2.0
    return Plan.model_validate({
        "intent": "test plan",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [1.0, 0.0, z]}}],
        "gates": gates,
        "allow_save": allow_save,
    })


# ---------------------------------------------------------------------------
# _gate_specs_for: bare pack name
# ---------------------------------------------------------------------------

def test_bare_known_pack_name_expands_to_all_its_gates():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan(["contact"]))
    names = sorted(g.name for g in specs)
    expected = sorted(g.name for g in CONTACT_PACK.gates)
    assert names == expected
    # should NOT include core-geometry gates
    assert not any(n.startswith("topology.") for n in names)


def test_bare_known_pack_name_expands_to_all_gates_core_geometry():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan(["core-geometry"]))
    names = sorted(g.name for g in specs)
    assert names == sorted(g.name for g in CORE_GEOMETRY_PACK.gates)


def test_multiple_bare_pack_names_merge():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan(["contact", "core-geometry"]))
    names = sorted(g.name for g in specs)
    expected = sorted(g.name for g in list(CONTACT_PACK.gates) + list(CORE_GEOMETRY_PACK.gates))
    assert names == expected


# ---------------------------------------------------------------------------
# _gate_specs_for: unknown pack / gate refusal
# ---------------------------------------------------------------------------

def test_unknown_bare_pack_name_refuses_with_did_you_mean():
    ex = _make_executor()
    with pytest.raises(RefusalError) as exc_info:
        ex._gate_specs_for(_plan(["nope"]))
    refusal = exc_info.value.refusal
    assert "unknown gate pack" in refusal.message
    assert refusal.code == ExitCode.INVALID
    # fix should list valid packs
    assert "core-geometry" in (refusal.fix or "")
    assert "contact" in (refusal.fix or "")


def test_unknown_bare_pack_name_tinytyp_gets_did_you_mean_suggestion():
    ex = _make_executor()
    with pytest.raises(RefusalError) as exc_info:
        ex._gate_specs_for(_plan(["contac"]))
    refusal = exc_info.value.refusal
    assert "unknown gate pack" in refusal.message
    # "contac" is close to "contact" — did-you-mean should surface it
    assert "contact" in (refusal.fix or "")
    assert refusal.candidates


def test_unknown_gate_in_known_pack_refuses():
    ex = _make_executor()
    with pytest.raises(RefusalError) as exc_info:
        ex._gate_specs_for(_plan(["contact.bogus"]))
    refusal = exc_info.value.refusal
    assert "unknown gate" in refusal.message
    assert refusal.code == ExitCode.INVALID
    # did-you-mean should suggest "contact.touch_band" (close to "bogus")
    assert "touch_band" in (refusal.fix or "")


def test_unknown_gate_in_known_pack_exact_match_still_works():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan(["contact.penetration"]))
    assert [g.name for g in specs] == ["contact.penetration"]
    assert len(specs) == 1


def test_pack_dotted_entry_form_exact_match():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan(["core-geometry.topology.manifold"]))
    assert [g.name for g in specs] == ["topology.manifold"]
    assert len(specs) == 1


def test_unknown_gate_in_pack_with_unknown_pack_refuses():
    ex = _make_executor()
    with pytest.raises(RefusalError) as exc_info:
        ex._gate_specs_for(_plan(["nope.something"]))
    refusal = exc_info.value.refusal
    assert "unknown gate pack" in refusal.message


# ---------------------------------------------------------------------------
# blocking-gate rollback
# ---------------------------------------------------------------------------

def test_blocking_gate_failure_rolls_back():
    ex = _make_executor()
    journal = ex.execute(_plan(["contact"], sink=True))
    assert journal.status == PlanStatus.ROLLED_BACK
    assert journal.exit_code == ExitCode.GATE_FAILED
    # scene rolled back: cube position restored, penetration gone
    assert ex.store.objects["Cube"]["location"] == [0.0, 0.0, 0.0]
    assert "penetration" not in ex.store.objects["Cube"]


def test_blocking_gate_passes_and_no_rollback():
    ex = _make_executor()
    journal = ex.execute(_plan(["contact"], sink=False))
    assert journal.status == PlanStatus.PASSED
    assert journal.exit_code == ExitCode.OK
    assert ex.store.objects["Cube"]["location"] == [1.0, 0.0, 2.0]


def test_non_blocking_warn_gate_does_not_trigger_rollback():
    """A WARN-severity gate failing should not roll back (only BLOCK does)."""
    store = FakeSceneStore(objects={
        "Cube": {"kind": "mesh", "location": [0.0, 0.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
        "Floor": {"kind": "mesh", "location": [0.0, -1.0, 0.0], "rotation_euler": [0.0, 0.0, 0.0]},
    })
    # Build a pack with only a WARN gate that will fail on the mutation
    warn_pack = GatePack(
        name="warn-only",
        version=1,
        gates=[
            GateSpec(
                name="warn-only.always_fails",
                predicate="always_fail",
                threshold=0.0,
                severity=Severity.WARN,
            ),
        ],
    )
    engine = GateEngine([warn_pack], store)

    def always_fail(spec, store):
        return (100.0, None, "forced")

    engine.register_predicate("always_fail", always_fail)
    ex = PlanExecutor(store, build_p0_registry(), engine, [warn_pack])

    journal = ex.execute(_plan(["warn-only"], sink=False))
    # WARN gate fails (value=100 > threshold=0) but severity is WARN, not BLOCK
    # so no rollback — plan passes
    assert journal.status == PlanStatus.PASSED
    assert any(
        g.outcome == GateOutcome.FAIL and g.severity == Severity.WARN
        for g in journal.gate_results
    )
    # scene NOT rolled back
    assert store.objects["Cube"]["location"] == [1.0, 0.0, 2.0]


# ---------------------------------------------------------------------------
# allow_save path
# ---------------------------------------------------------------------------

def test_allow_save_only_writes_when_gates_pass():
    ex = _make_executor()
    # gates pass (no sink), allow_save=True
    journal = ex.execute(_plan(["contact"], allow_save=True, sink=False))
    assert journal.status == PlanStatus.PASSED
    assert journal.saved is True
    assert ex.store.saved is True


def test_allow_save_not_written_when_gate_fails():
    ex = _make_executor()
    # gate fails (sink), allow_save=True
    journal = ex.execute(_plan(["contact"], allow_save=True, sink=True))
    assert journal.status == PlanStatus.ROLLED_BACK
    assert journal.saved is False
    assert ex.store.saved is False


def test_no_allow_save_never_writes_even_when_gates_pass():
    ex = _make_executor()
    journal = ex.execute(_plan(["contact"], allow_save=False, sink=False))
    assert journal.status == PlanStatus.PASSED
    assert journal.saved is False
    assert ex.store.saved is False


# ---------------------------------------------------------------------------
# _gate_specs_for: empty gates list
# ---------------------------------------------------------------------------

def test_empty_gates_returns_empty_specs():
    ex = _make_executor()
    specs = ex._gate_specs_for(_plan([]))
    assert specs == []
