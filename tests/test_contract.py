import pytest
from pydantic import ValidationError

from blagent.contract.common import did_you_mean
from blagent.contract.plan import Plan, Selector


def test_strict_models_refuse_unknown_fields():
    with pytest.raises(ValidationError):
        Plan.model_validate({"intent": "x", "ops": [{"op": "scene.new"}], "surprise": 1})


def test_selector_is_strict():
    with pytest.raises(ValidationError):
        Selector.model_validate({"kind": "named", "evil": True})


def test_plan_op_cap():
    ops = [{"op": "transform.set_location", "args": {"target": {"kind": "named", "value": "Cube"},
            "location": [0, 0, 0]}}] * 31
    with pytest.raises(ValidationError):
        Plan.model_validate({"intent": "too big", "ops": ops})


def test_did_you_mean_shape():
    cands, fix = did_you_mean("roughnes", ["base_color", "roughness", "metallic"])
    assert "roughness" in cands
    assert "did you mean 'roughness'" in fix


def test_did_you_mean_no_match():
    cands, fix = did_you_mean("zzz", ["alpha", "beta"])
    assert cands == ()
    assert "2 valid names" in fix
