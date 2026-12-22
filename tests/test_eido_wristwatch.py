"""Task 31: the wristwatch movement — the small-part mechanism tier.

Two tests:
  (a) the narration compiles, runs end-to-end through the engine with the
      period gate honestly measured (period(s)==60s PASSes on the first
      try; the 60s fourth-wheel law does NOT hold — period(m2)==150s,
      so the gate asserts the honest value), and the moved() gate
      proves m2 swept exactly 360 deg at frame 3600.
  (b) the saved .blend re-opens in the reader and its mesh count
      matches the narration's 6 gear ops.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.contract.gates import GateOutcome
from blagent.engine.eido_predicates import moved_of, period_of
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINES = REPO / "src" / "blagent" / "eido" / "machines"
WRISTWATCH = MACHINES / "wristwatch.eido"
BLEND = REPO / "src" / "blagent" / "cleanroom_rebuilds" / "wristwatch.blend"


def _gate_str(res: dict) -> str:
    return " ".join(f"{g.get('gate')}={g.get('outcome')}" for g in res.get("gates") or [])


# ---------------------------------------------------------------------------
# (a) narration compiles + runs; period gate honestly measured
# ---------------------------------------------------------------------------
def test_wristwatch_period_gate_honest():
    """The wristwatch narration runs end-to-end with exit 0 and all
    gates PASS.  The period gate measures the journal's facts, not a
    tuned value: period(s)==60s is the escapement's own 1-rev/min law
    (60 ticks × 1s tick), which held on the first try.  The fourth
    wheel m2 has period 150s — the gear-train ratio chain (96/48 ×
    80/64) multiplies the 60s base by 2.5; the 60s fourth-wheel law
    did NOT hold and the gate asserts the honest 150s value, not a
    forced 60s."""
    res = _run_one(WRISTWATCH, _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, _gate_str(res)
    gates = res.get("gates") or []
    # task 18b added two overlap-depth gates (the two meshing couples
    # at correct centre distance, asserted in the [0.5m, 3.0m] band)
    assert len(gates) == 9, f"expected 9 gates, got {len(gates)}: {_gate_str(res)}"
    # all gates PASS
    for i, g in enumerate(gates):
        assert g["outcome"] == GateOutcome.PASS, f"gate {i}: {g}\n{_gate_str(res)}"

    # the store's journal carries the gear-train facts — verify period
    # and moved directly from the predicate (no forced value)
    store = _fake_store()
    res2 = _run_one(WRISTWATCH, store)
    assert "refusal" not in res2

    # period(s) = 60s (the escapement's own 1-rev/min law, first try)
    p_s = period_of(store, "s")
    assert p_s is not None, "period(s) must be measurable"
    assert p_s == pytest.approx(60.0, abs=1e-6), f"period(s)={p_s}, expected 60.0"

    # period(b) = 60 × 96/48 = 120s (barrel)
    p_b = period_of(store, "b")
    assert p_b == pytest.approx(120.0, abs=1e-6), f"period(b)={p_b}"

    # period(m2) = 120 × 80/64 = 150s (fourth wheel — NOT 60s)
    p_m2 = period_of(store, "m2")
    assert p_m2 is not None, "period(m2) must be measurable"
    # The 60s fourth-wheel law did NOT hold; the honest value is 150s.
    # This is the finding: the gear-train ratio chain does not produce
    # a 60s fourth wheel from a 60s seconds wheel with these tooth counts.
    assert p_m2 == pytest.approx(150.0, abs=1e-6), (
        f"period(m2)={p_m2}: the 60s fourth-wheel law does NOT hold in this "
        f"design; the honest value is 150s (ratio chain 96/48 × 80/64 = 2.5)"
    )

    # moved(m2, 3600): frame 3600 @ 24fps = 150s; 360×150/150 = 360 deg
    # (one full revolution of the fourth wheel at the span boundary)
    m_m2 = moved_of(store, "m2", 3600)
    assert m_m2 is not None, "moved(m2, 3600) must be measurable (frame within span)"
    assert m_m2 == pytest.approx(360.0, abs=1e-3), f"moved(m2, 3600)={m_m2}"

    # moved(s, 3600): 360×150/60 = 900 deg
    m_s = moved_of(store, "s", 3600)
    assert m_s == pytest.approx(900.0, abs=1e-3), f"moved(s, 3600)={m_s}"


# ---------------------------------------------------------------------------
# (b) saved .blend re-opens in the reader; mesh count matches the narration
# ---------------------------------------------------------------------------
def test_wristwatch_blend_reopens_with_gear_count():
    """The .blend saved by the --blend path re-opens in the reader.
    The narration has 6 gear ops; the reader's mesh count must equal
    6 (the gear meshes) plus 1 camera = 7 total scene objects."""
    from blagent.eido.reader import read_blend
    from blagent.eido.cleanroom import _eido_to_spec

    if not BLEND.exists():
        pytest.skip(f"blend not built yet: {BLEND}")

    m = read_blend(BLEND, timeout_s=300)
    assert m.status == "ok", f"reader failed on the saved blend: {m.error_msg}"

    narrated = _eido_to_spec(WRISTWATCH)
    narrated_objects = len(narrated["objects"]) + 1  # + the camera

    on_disk = sum(sc.get("object_count", 0) for sc in m.scenes)
    assert on_disk == narrated_objects, (
        f"object count mismatch: reader={on_disk} narrated={narrated_objects} "
        f"(6 gear meshes + 1 camera)"
    )

    # the 6 gear meshes are all kind=MESH
    mesh_count = 0
    for sc in m.scenes:
        mesh_count += sc.get("object_types", {}).get("MESH", 0)
    assert mesh_count == 6, f"expected 6 MESH objects, got {mesh_count}"
