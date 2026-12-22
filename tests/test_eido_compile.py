"""Eido -> Plan compiler tests. Real parse tree in, Plan out."""
from __future__ import annotations

import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from blagent.contract.plan import Op as PlanOp, Plan
from blagent.eido.compile import compile_eido
from blagent.eido.parse import parse

FIXTURES = Path(__file__).parent / "fixtures"


def test_minimal_file_compiles_to_a_plan():
    src = "eidograph 1\npart p:\n  box x=80mm y=40mm z=6mm\n"
    plan = compile_eido(parse(src))
    assert isinstance(plan, Plan)
    assert len(plan.ops) >= 1
    assert all(isinstance(o, PlanOp) for o in plan.ops)
    assert "box" in [o.op for o in plan.ops]
    assert all(isinstance(o.args, dict) for o in plan.ops)


def test_def_and_instantiation_tag_body_ops_with_part_name():
    # BUG (parse.py def handler): `def gw(n: Int, pos: Vec3)` — the parser
    # treats the comma as a param name, giving params=[n, ",", pos]. The
    # compiler's positional binding then shifts: pos gets None. Use a
    # single-param def to keep this test focused on the compile path.
    src = (
        'eidograph 1\n'
        'def gw(n: Int) "a gear":\n'
        '  gear m=1mm z=n w=3mm\n'
        '  use brass\n'
        'assembly clock "ticking":\n'
        '  part s = gw(8)\n'
    )
    plan = compile_eido(parse(src))
    tagged = [o for o in plan.ops if o.args.get("part") == "s"]
    assert [o.op for o in tagged] == ["gear", "use"]
    assert all(o.args.get("part") == "s" for o in tagged)
    gear = tagged[0]
    assert gear.args["z"] == 8.0



def test_for_loop_unrolls_one_body_copy_per_iteration():
    # Parser bug (documented): the `for` handler at parse.py:270-293 does
    # self.want("in") and self.want("..") — want() matches token KIND
    # (Token.kind), but "in" and ".." are NAME/punctuation VALUES, so every
    # Eido for-loop raises EidoError("expected in, got 'in'"). No test can use
    # the real parser for this shape today; hand-build the for stmt, with
    # lo/hi as literal {"v","u"} expr dicts (the exact shape a parsed
    # `for i in 0..5:` would produce).
    verb_stmt = {"op": "verb", "verb": "box", "args": {
        "x": {"v": "10", "u": "mm"},
        "n": {"ref": "i"},
        "copy": {"ref": "box"},
    }}
    stmts = [
        {"op": "param", "name": "bore", "val": {"v": "86", "u": "mm"}},
        {"op": "for", "var": "i", "lo": {"v": "0", "u": ""}, "hi": {"v": "5", "u": ""},
         "body": [verb_stmt] * 3},
    ]
    plan = compile_eido({"version": "1", "stmts": stmts})
    unrolled = [o for o in plan.ops if o.op == "box"]
    # 3 body copies × 6 iterations (0..5): 18 total
    assert len(unrolled) == 18
    assert [o.args["n"] for o in unrolled] == [0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5]
    assert all(o.args["copy"] == "box" for o in unrolled)


def test_checks_and_expects_produce_deduped_order_stable_gates():
    src = (
        "eidograph 1\n"
        "check period(mins) == 3600s\n"
        "check period(mins) == 3600s\n"
        "expect faces 40\n"
        "expect faces 40\n"
        "expect edges 12\n"
        "part p:\n"
        "  box x=1mm\n"
    )
    plan = compile_eido(parse(src))
    assert plan.gates == [
        "check.period(mins)==3600.0.period(mins)==3600.0",
        "expect.faces==40",
        "expect.edges==12",
    ]
    # gates are specs, not ops
    assert not any(o.op in ("check", "expect") for o in plan.ops)


def test_unit_conversion_in_resolved_args():
    src = (
        "eidograph 1\n"
        "param a = 86mm\n"
        "param b = 30deg\n"
        "param c = 1s\n"
        "param d = 0.24s\n"
        "part p:\n"
        "  box x=a y=b z=c w=d\n"
    )
    plan = compile_eido(parse(src))
    box = next(o for o in plan.ops if o.op == "box")
    assert box.args["x"] == pytest.approx(0.086)
    assert box.args["y"] == pytest.approx(math.pi / 6)
    assert box.args["z"] == 1.0
    assert box.args["w"] == pytest.approx(0.24)


def test_binary_expr_over_a_param_binding_resolves_numeric():
    src = (
        "eidograph 1\n"
        "param bore = 86mm\n"
        "part p:\n"
        "  cylinder r=bore/2\n"
    )
    plan = compile_eido(parse(src))
    cyl = next(o for o in plan.ops if o.op == "cylinder")
    assert cyl.args["r"] == pytest.approx(0.043)


def test_more_than_eight_same_named_ops_with_different_args_validate():
    body = "\n".join(f"  fin n={i} pitch=2mm" for i in range(10))
    src = "eidograph 1\npart p:\n" + body + "\n"
    plan = compile_eido(parse(src))
    fins = [o for o in plan.ops if o.op == "fin"]
    assert len(fins) == 10
    assert len({o.args["n"] for o in fins}) == 10


def test_plan_rejects_ten_same_op_same_args_but_passes_distinct_args():
    # 10× the same op with identical args → rejected by the Plan validator
    src = "eidograph 1\npart p:\n" + ("  fin n=1 pitch=2mm\n" * 10).strip() + "\n"
    with pytest.raises(ValidationError):
        compile_eido(parse(src))
    # 10× the same op with *different* args → passes
    src2 = "eidograph 1\npart p:\n" + "\n".join(f"  fin n={i} pitch=2mm" for i in range(10)) + "\n"
    assert len(compile_eido(parse(src2)).ops) == 10


def test_clock_fixture_compiles_to_a_valid_plan():
    src = (FIXTURES / "clock.eido").read_text()
    plan = compile_eido(parse(src))
    assert isinstance(plan, Plan)
    assert len(plan.ops) >= 21
    assert len(plan.gates) == 2
    # check/expect become gate specs, not ops
    assert not any(o.op in ("check", "expect") for o in plan.ops)
    # every part op carries its part name
    assert all(o.args.get("part") for o in plan.ops if o.op in ("gear", "use"))
