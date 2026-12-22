"""The assembly-proof layer: measure overlap / float / contact for a pair of parts.

Tests:
  (a) two gears in clock.eido that share a shaft:
      contact='shaft', overlap=False, floating=False
  (b) two parts with no joint/couple between them and a gap:
      overlap=False, floating=True, contact=None (or 'none' if you prefer a string)
  (c) a part not in the journal: all three None

The store is the one a real run attaches: the raw plan ops (the
gear-train facts: z from op results, joint/couple/drive from
raw_plan_ops) plus the executor's op results.  _clock_assembly_store()
runs the program through the dispatcher (with gate bridging disabled,
so no pack) to get exactly that journal without depending on gate
outcomes.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.contract.gates import GateOutcome, GatePack, GateSpec, Severity
from blagent.engine.eido_predicates import eido_assembly
from blagent.engine.gates import GateEngine
from blagent.eido.assembly import assembly_overlap_depth, check_assembly

FIXTURES = Path(__file__).parent / "fixtures"


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from blagent.engine.executor import SceneStore


def _clock_assembly_store() -> "SceneStore":
    """A FakeSceneStore carrying the clock+assembly program's facts."""
    from tests.conftest import FakeSceneStore
    from blagent.eido.compile import compile_to_subplans
    from blagent.eido.bridge import bridge_plan
    from blagent.engine.dispatch import Dispatcher
    from blagent.ops import build_p0_registry
    from blagent.contract.envelope import Request

    text = (FIXTURES / "clock_assembly.eido").read_text()
    store = FakeSceneStore(objects={})
    subs = compile_to_subplans(text)
    full_raw_ops = [{"op": op.op, "args": op.args} for sub in subs for op in sub.ops]
    store.last_journal = {"raw_plan_ops": full_raw_ops}

    for sub in subs:
        plan = bridge_plan(sub).model_copy()
        plan.gates = []  # no gate pack: we want the journal only
        engine = GateEngine([], store)
        disp = Dispatcher(store=store, registry=build_p0_registry(),
                          gate_engine=engine, packs=[])
        disp.dispatch(Request(method="act", payload=plan.model_dump()))
    return store


def _gate(expr: str) -> GateSpec:
    """A bare half-string expr (the bridge's duplicated form also parses)."""
    return GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_assembly", severity=Severity.WARN,
                    args={"expr": f"{expr}.{expr}"})


# (a) two gears that share a shaft: contact='shaft', overlap=False, floating=False
def test_assembly_shaft_pair():
    store = _clock_assembly_store()
    r = check_assembly(store, "a", "ap")
    assert r["contact"] == "shaft", f"expected 'shaft', got {r['contact']}"
    # a shaft pair: the depth law is a 2D pitch-plane quantity for
    # gears (the z-stack does not add to it).  The clock's shaft pair
    # a/ap co-rotate at the SAME centre (in-plane distance 0), so
    # their addendum circles fully overlap — depth > 0, overlap True.
    # The legacy 3D-bool law returned False (the z boxes are separated);
    # the depth law is the honest one: two gears on one shaft are
    # interlocked in-plane, not floating.
    depth = assembly_overlap_depth(store, "a", "ap")
    assert depth is not None and depth > 0.0, f"shaft pair depth={depth}"
    assert r["overlap"] is True, f"expected overlap=True, got {r['overlap']}"
    assert r["floating"] is False, f"expected floating=False, got {r['floating']}"


# (b) two parts with a gap and no joint/couple: overlap=False, floating=True, contact=None
def test_assembly_floating_gap_pair():
    store = _clock_assembly_store()
    r = check_assembly(store, "mins", "plate")
    # overlap: the plate is 500mm away; gears are ~30-40mm radius; no volume shared
    assert r["overlap"] is False, f"expected overlap=False, got {r['overlap']}"
    # floating: no joint/couple between mins and plate; the plate is unconnected
    assert r["floating"] is True, f"expected floating=True, got {r['floating']}"
    # contact: no declared edge between them
    assert r["contact"] is None, f"expected contact=None, got {r['contact']}"


# (c) a part not in the journal: all three None
def test_assembly_unknown_part_all_none():
    store = _clock_assembly_store()
    r = check_assembly(store, "hr", "ghost")
    assert r["overlap"] is None, f"expected overlap=None, got {r['overlap']}"
    assert r["floating"] is None, f"expected floating=None, got {r['floating']}"
    assert r["contact"] is None, f"expected contact=None, got {r['contact']}"


# The gate predicate itself: 'assembly(a, ap) == shaft' through GateEngine
def test_eido_assembly_predicate_pass():
    store = _clock_assembly_store()
    spec = _gate("assembly(a, ap) == shaft")
    engine = GateEngine([GatePack(name="eido-checks", version=1, gates=[spec])], store)
    res = engine.evaluate([spec])[0]
    assert res.outcome == GateOutcome.PASS, f"expected PASS, got {res.outcome}"
    assert res.value == 0.0


def test_eido_assembly_predicate_fail():
    """Assert 'gear' on a shaft pair: measures 1.0; with a zero threshold, FAIL."""
    store = _clock_assembly_store()
    spec = GateSpec(name="eido.assembly", pack="eido-checks", pack_version=1,
                    predicate="eido_assembly", severity=Severity.WARN,
                    threshold=0.0,
                    args={"expr": "assembly(a, ap) == gear"})
    engine = GateEngine([GatePack(name="eido-checks", version=1, gates=[spec])], store)
    res = engine.evaluate([spec])[0]
    assert res.outcome == GateOutcome.FAIL, f"expected FAIL, got {res.outcome}"
    assert res.value == 1.0
