"""The automatic watch: the SECONDS-wheel law, positional `use`, true-size prims.

watch_auto.eido is the same train as Automatic.html / the Bob-Pipe build
(barrel 80 -> center 64/12 -> third 60/8 -> fourth 96/8 -> escape 15/8,
motion works 12:1).  Three engine fixes ride on it:

  1. `use <material>` is POSITIONAL (applies to the op before it) and
     is folded into that part's material in the spec, so the build assigns
     it.  Before: a standalone op, 0 materials ever reached Blender.
  2. Narration-authored prims are true-size data: no 1 mm floor on dims
     (a 0.07 mm marker WAS 1 mm), no object-space scale (the owner's named
     crime), cylinder axis = Z.  The builder verifies eval bbox == dims.
  3. The plan loop detector exempts positional `use` ops (identical `use`
     on different parts is structure, not a loop) and still refuses a
     real repeated op.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from blagent.contract.plan import Op, Plan
from blagent.eido.cleanroom import _eido_to_spec
from blagent.engine.eido_predicates import period_of
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
MACHINE = REPO / "src" / "blagent" / "eido" / "machines" / "watch_auto.eido"


def _spec():
    return _eido_to_spec(MACHINE)


def test_watch_auto_all_gates_pass_and_fourth_is_the_seconds_wheel():
    store = _fake_store()
    res = _run_one(MACHINE, store)
    assert res["exit_code"] == 0, " ".join(
        f"{g.get('gate')}={g.get('outcome')}:{g.get('worst_subject')}" for g in res["gates"])
    assert res.get("ops_per_subplan") == [30, 30, 29]
    assert len([g for g in res["gates"] if str(g["outcome"]).endswith("PASS")]) == 16
    # the watchmaker's laws, measured upstream from the escapement at the tail
    assert period_of(store, "s") == pytest.approx(5.0)
    assert period_of(store, "fourth") == pytest.approx(60.0)   # seconds wheel
    assert period_of(store, "center") == pytest.approx(3600.0)  # minute hand
    assert period_of(store, "barrel") == pytest.approx(24000.0)


def test_positional_use_lands_as_material_in_the_spec():
    spec = _spec()
    by = {o["name"]: o for o in spec["objects"]}
    assert by["rotor"]["material"] == "gold"
    assert by["jewel_b"]["material"] == "ruby"
    assert by["barrel_gear"]["material"] == "gilt"
    assert by["dial"]["material"] == "enamel"
    # every object got a material from its `use`
    assert all(o.get("material") for o in spec["objects"]), [
        o["name"] for o in spec["objects"] if not o.get("material")]


def test_narrated_prims_keep_true_dims_and_flag():
    spec = _spec()
    by = {o["name"]: o for o in spec["objects"]}
    assert by["marker_0"]["narrated"] is True
    assert by["marker_0"]["dims"][2] == pytest.approx(0.00007)   # 0.07 mm, not 1 mm
    assert by["hour_hand"]["dims"][2] == pytest.approx(0.00006)
    assert by["rotor"]["dims"] == pytest.approx([0.0104, 0.0104, 0.0004])
    assert by["barrel_gear"]["narrated"] is True


def test_loop_detector_exempts_positional_use_but_not_real_ops():
    uses = [Op(op="eido.use", args={"gold": None}) for _ in range(12)]
    Plan(intent="t", ops=uses)  # positional: fine
    meshes = [Op(op="eido.mesh", args={"name": "x", "dims": [1, 1, 1]}) for _ in range(12)]
    with pytest.raises(Exception, match="repeats op"):
        Plan(intent="t", ops=meshes)
