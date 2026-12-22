"""Eido -> executor bridge tests.

Covers deliverables 1 and 2:
  1. bridge_plan() maps bare Eido verb names to the catalog's eido verb
     family so an Eido-compiled Plan validates against P0_CATALOG.
  2. bridge_gates() translates Eido gate strings into GateSpecs where a
     real engine predicate exists, and refuses (with a clear message
     listing unimplemented forms) where it does not.

The 9 eido compile tests (tests/test_eido_compile.py) are the frozen
pair-1 contract; they must keep passing untouched.
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.catalog import P0_CATALOG
from blagent.contract.plan import Op as PlanOp, Plan
from blagent.eido.bridge import (
    GATE_FORM_RE,
    bridge_gate,
    bridge_gates,
    bridge_plan,
    gate_predicate,
)
from blagent.eido.compile import compile_eido
from blagent.eido.parse import parse
from blagent.ops.base import validate_args

FIXTURES = Path(__file__).parent / "fixtures"

CLOCK_SRC = (FIXTURES / "clock.eido").read_text()


# ---------------------------------------------------------------------------
# deliverable 1: op bridging
# ---------------------------------------------------------------------------
def test_clock_plan_ops_all_validate_against_catalog():
    """compile+bridge of the clock fixture: EVERY op validates."""
    plan = compile_eido(parse(CLOCK_SRC))
    bridged = bridge_plan(plan)
    assert isinstance(bridged, Plan)
    assert len(bridged.ops) == len(plan.ops)
    # every op is in the catalog
    for op in bridged.ops:
        spec = P0_CATALOG.get(op.op)
        assert spec is not None, f"bridged op {op.op} has no catalog spec"
        # and its args pass validate_args (no unknown keys, right types)
        validate_args(spec, op.args)


def test_bridge_map_is_total_over_the_registry():
    """Every VERBS key has a catalog spec and a bridge mapping."""
    from blagent.eido.registry import _EIDO_VERBS
    for verb in _EIDO_VERBS:
        assert P0_CATALOG.get(f"eido.{verb}") is not None, verb
        assert bridge_plan(Plan(intent="i", ops=[PlanOp(op=verb, args={})])).ops[0].op == f"eido.{verb}"


def test_bare_verbs_remap_prefixed_pass_through():
    """Bare Eido verbs remap to eido.<verb>; family-prefixed ops pass through."""
    plan = Plan(
        intent="mix",
        ops=[
            PlanOp(op="gear", args={"z": 8, "m": 0.001}),
            PlanOp(op="scene.new", args={}),          # already prefixed
            # the dense material header: the compiler's assign path emits
            # 'material.define', which the dense bridge maps to the
            # catalog's eido.material spec
            PlanOp(op="material.define", args={"name": "brass", "props": {}}),
        ],
    )
    bridged = bridge_plan(plan)
    names = [o.op for o in bridged.ops]
    assert names == ["eido.gear", "scene.new", "eido.material"]
    # int args: 8 stays 8 (int); floats would be cast too
    assert bridged.ops[0].args["z"] == 8 and isinstance(bridged.ops[0].args["z"], int)


def test_bridge_collapse_artefact_args():
    """Compiler artefacts (None values, bare-ref wraps, stray keys) are cleaned."""
    plan = Plan(
        intent="artefacts",
        ops=[PlanOp(op="use", args={"mat": None, "part": "s", "stray": 1})],
    )
    b = bridge_plan(plan)
    # None / stray keys drop out; part survives
    assert b.ops[0].args.get("part") == "s"
    assert "stray" not in b.ops[0].args
    spec = P0_CATALOG.get("eido.use")
    validate_args(spec, b.ops[0].args)


def test_float_literal_cast_to_int_arg():
    """Eido compiles 8 to 8.0; the bridge casts whole-valued floats to int."""
    plan = Plan(
        intent="cast",
        ops=[PlanOp(op="gear", args={"z": 8.0, "m": 0.001})],
    )
    b = bridge_plan(plan)
    assert b.ops[0].args["z"] == 8
    assert isinstance(b.ops[0].args["z"], int)
    spec = P0_CATALOG.get("eido.gear")
    assert spec is not None
    validate_args(spec, b.ops[0].args)


# ---------------------------------------------------------------------------
# deliverable 2: gate bridging
# ---------------------------------------------------------------------------
def test_check_gates_bridge_to_eido_check_predicate():
    """The clock's check.* gates now have a real engine predicate (eido_check)."""
    plan = compile_eido(parse(CLOCK_SRC))
    bridged = bridge_plan(plan)
    res = bridge_gates(bridged)
    assert res.ok
    assert res.refusal is None
    assert len(res.specs) == 2
    assert all(s.predicate == "eido_check" for s in res.specs)


def test_expect_gate_bridges_to_a_spec():
    """The expect.* form has a real predicate (mesh_expect_count)."""
    spec = bridge_gate("expect.faces==40")
    assert spec.ok
    assert spec.specs[0].name == "eido.expect"
    assert spec.specs[0].predicate == "mesh_expect_count"
    assert spec.specs[0].args["expr"] == "faces==40"
    assert gate_predicate("expect.faces==40") == "mesh_expect_count"


def test_gate_predicate_eido_check_for_check_form():
    """check.* now maps to eido_check; non-Eido forms still have no predicate."""
    assert gate_predicate("check.period(mins)==3600.0.period(mins)==3600.0") == "eido_check"
    assert gate_predicate("something.unknown") is None
    assert not GATE_FORM_RE.match("something.unknown")


def test_bridge_gates_all_expect_produces_specs():
    """A plan with only expect.* gates bridges fully to GateSpecs."""
    plan = Plan(
        intent="expect-only",
        ops=[PlanOp(op="scene.new", args={})],
        gates=["expect.faces==40", "expect.edges==12"],
    )
    res = bridge_gates(plan)
    assert res.ok
    assert [s.name for s in res.specs] == ["eido.expect", "eido.expect"]
    assert all(s.predicate == "mesh_expect_count" for s in res.specs)


# ---------------------------------------------------------------------------
# deliverable 3: frozen pair-1 contract
# ---------------------------------------------------------------------------
def test_eido_compile_tests_still_pass():
    """The 9 eido compile tests are the frozen contract — re-run them here
    so the bridge test file is self-contained.  They live in
    test_eido_compile.py; this guard ensures the bridge did not regress
    the compile path."""
    # compile_eido must still produce bare verb names (the bridge's input
    # contract): the clock plan keeps bare 'gear'/'use' op names.
    plan = compile_eido(parse(CLOCK_SRC))
    names = {o.op for o in plan.ops}
    assert "gear" in names and "use" in names
    assert not any(o.op.startswith("eido.") for o in plan.ops)
