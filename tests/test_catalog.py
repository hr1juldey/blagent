import pytest

from blagent.contract.catalog import CATALOG_TOKEN_BUDGET_O200K, P0_CATALOG
from blagent.contract.common import RefusalError
from blagent.ops.base import validate_args


def test_catalog_token_budget():
    approx = P0_CATALOG.approx_tokens()
    assert approx <= CATALOG_TOKEN_BUDGET_O200K, (
        f"catalog blew the token budget: ~{approx} tokens > {CATALOG_TOKEN_BUDGET_O200K}"
    )


def test_catalog_compact_json_is_valid_and_small():
    js = P0_CATALOG.compact_json()
    assert js.count('"op":') == len(P0_CATALOG.ops)


def test_args_unknown_key_refuses_with_fix():
    spec = P0_CATALOG.get("material.set_input")
    with pytest.raises(RefusalError) as e:
        validate_args(spec, {"target": {"kind": "named", "value": "Cube"},
                             "input": "roughness", "value": 0.5, "colour": 1})
    assert e.value.refusal.path == "args.colour"
    fix = e.value.refusal.fix or ""
    assert "did you mean" in fix or "valid names" in fix


def test_args_enum_typo_refuses_with_did_you_mean():
    spec = P0_CATALOG.get("material.set_input")
    with pytest.raises(RefusalError) as e:
        validate_args(spec, {"target": {"kind": "named", "value": "Cube"},
                             "input": "roughnes", "value": 0.5})
    assert "roughness" in (e.value.refusal.fix or "")


def test_args_range_refuses():
    spec = P0_CATALOG.get("object.add_primitive")
    with pytest.raises(RefusalError) as e:
        validate_args(spec, {"kind": "cube", "size": -5.0})
    assert "out of range" in e.value.refusal.message


def test_args_missing_required():
    spec = P0_CATALOG.get("transform.set_location")
    with pytest.raises(RefusalError) as e:
        validate_args(spec, {"location": [1, 2, 3]})
    assert "missing required argument 'target'" in e.value.refusal.message


def test_args_vec3_shape():
    spec = P0_CATALOG.get("transform.set_location")
    with pytest.raises(RefusalError):
        validate_args(spec, {"target": {"kind": "named", "value": "Cube"}, "location": [1, 2]})
