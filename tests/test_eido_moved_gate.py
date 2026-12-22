"""The moved() motion gate: prove a driven part moved the right amount at a frame.

Tests:
  (a) clock.eido-style program: moved(mins, frame_at_3600s) == 360.0 passes
      with deviation 0 when the train math says 360.
  (b) a WRONG assertion measures the gap and FAILs the gate honestly.
  (c) moved(unreachable_part, ...) returns NOT_APPLICABLE.

The store is always the one a real run attaches: the raw plan ops (the
gear-train facts: z from op results, joint/couple/drive from raw_plan_ops)
plus the executor's op results.  _clock_store() runs the plan through the
dispatcher (with gate bridging disabled, so no pack) to get exactly that
journal without depending on gate outcomes."""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.contract.gates import GateOutcome, GatePack, GateSpec, Severity
from blagent.engine.eido_predicates import eido_check, moved_of
from blagent.engine.gates import GateEngine

FIXTURES = Path(__file__).parent / "fixtures"


def _clock_store(src=None):
    """A FakeSceneStore carrying the clock's gear-train facts + drive."""
    from tests.conftest import FakeSceneStore
    from blagent.run import _run_subplan
    from blagent.eido.compile import compile_to_subplans
    from blagent.eido.parse import parse

    text = src if src is not None else (FIXTURES / "clock_moved.eido").read_text()
    store = FakeSceneStore(objects={})
    subs = compile_to_subplans(text)
    # run the ops (no gate pack: _run_subplan bridges gates, so disable the
    # pack by passing through — bridge_gates succeeds but the pack has the
    # specs; pass a store with the raw ops attached and empty-gate specs).
    full_raw_ops = [{"op": op.op, "args": op.args} for sub in subs for op in sub.ops]
    store.last_journal = {"raw_plan_ops": full_raw_ops}
    # execute each sub-plan's ops against the shared store; bridge_plan keeps
    # the eido ops, and we drop the gate pack so no gate runs (we only need
    # the journal the executor attaches: results + raw_plan_ops).
    from blagent.eido.bridge import bridge_plan, bridge_gates
    from blagent.engine.dispatch import Dispatcher
    from blagent.engine.gates import GateEngine as _GE
    from blagent.ops import build_p0_registry
    from blagent.contract.envelope import Request

    for sub in subs:
        plan = bridge_plan(sub).model_copy()
        plan.gates = []  # no gate pack: we want the journal only
        engine = _GE([], store)
        disp = Dispatcher(store=store, registry=build_p0_registry(),
                          gate_engine=engine, packs=[])
        disp.dispatch(Request(method="act", payload=plan.model_dump()))
    return store


def _gate(expr: str) -> GateSpec:
    """A bare half-string expr (the bridge's duplicated form also parses)."""
    return GateSpec(name="eido.check", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    args={"expr": f"{expr}.{expr}"})


# (a) true assertion: the clock at frame 86400 (3600s @ 24fps) — the
# minutes hand has swept exactly one revolution: deviation measures 0.
def test_moved_true_gate_passes():
    store = _clock_store()
    result = eido_check(_gate("moved(mins, 86400)==360.0"), store)
    assert result is not None, "moved() gate must be measurable on the clock"
    deviation, worst_frame, subject = result
    assert deviation < 1e-6, f"expected 0.0 deviation, got {deviation}"
    assert "mins" in (subject or "")
    # the >= form is honest too: 360 >= 350 measures 0.0
    assert eido_check(_gate("moved(mins, 86400)>=350.0"), store)[0] < 1e-6


# (b) wrong assertion: the gate must be able to FAIL
def test_moved_false_gate_measures_gap():
    """moved(mins, 86400)==90.0 when the truth is 360.0: measures the 270
    gap; through the GateEngine with a zero threshold, that is a FAIL."""
    store = _clock_store()
    result = eido_check(_gate("moved(mins, 86400)==90.0"), store)
    assert result is not None
    deviation, worst_frame, subject = result
    assert deviation > 269.0, f"expected a large deviation (~270), got {deviation}"
    spec = GateSpec(name="eido.check.0", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    threshold=0.0,
                    args={"expr": "moved(mins, 86400)==90.0"})
    engine = GateEngine([GatePack(name="eido-checks", version=1, gates=[spec])], store)
    assert engine.evaluate([spec])[0].outcome == GateOutcome.FAIL


# (c) unreachable part: NOT_APPLICABLE, never invented
def test_moved_unreachable_part_not_applicable():
    store = _clock_store()
    assert moved_of(store, "ghost", 86400) is None
    assert eido_check(_gate("moved(ghost, 86400)==360.0"), store) is None
    spec = GateSpec(name="eido.check.0", pack="eido-checks", pack_version=1,
                    predicate="eido_check", severity=Severity.WARN,
                    args={"expr": "moved(ghost, 86400)==360.0"})
    engine = GateEngine([GatePack(name="eido-checks", version=1, gates=[spec])], store)
    assert engine.evaluate([spec])[0].outcome == GateOutcome.NOT_APPLICABLE
    # fps undeclared (the plain clock drive) is also NOT_APPLICABLE:
    # the predicate can never invent a frame->time map.
    plain = _clock_store((FIXTURES / "clock.eido").read_text())
    assert moved_of(plain, "mins", 86400) is None
    assert eido_check(_gate("moved(mins, 86400)==360.0"), plain) is None
    # and a frame beyond the narration span is NA even with fps declared
    store = _clock_store()
    assert moved_of(store, "mins", 1036800 * 10) is None


def test_moved_of_direct_law():
    """moved_of reuses period_of's train: angle(deg) at frame F =
    360 * (F/fps) / period(part).  Clock: period(mins)=3600s, fps=24."""
    store = _clock_store()
    # 3600s of motion -> frame 3600*24=86400 -> 360 deg of the minutes hand
    assert moved_of(store, "mins", 86400) == pytest.approx(360.0, abs=1e-6)
    # half the time -> 180 deg
    assert moved_of(store, "mins", 43200) == pytest.approx(180.0, abs=1e-6)
    # the seconds hand completes one rev per 60s, so at 3600s it has
    # swept 60 revolutions = 21600 deg (a fast part, a large angle)
    assert moved_of(store, "s", 86400) == pytest.approx(21600.0, abs=1e-3)
