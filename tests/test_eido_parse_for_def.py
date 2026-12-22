"""Eido parser regression tests: for-loops and multi-param defs.

These tests guard the two parser bugs fixed in this commit:
  1. for-loop: want("in") / want("..") compared token kind instead of value,
     so any real Eido for-loop raised EidoError.  Fixed in parse.py want().
  2. def param list: the comma was tokenized as a NAME/param, so a 2-param
     def produced 3 entries with a phantom name ",".  Fixed in parse.py.

Baseline constant: CLOCK_STMT_COUNT is captured from the clean main branch
before this fix; clock.eido must still parse to exactly 3 top-level stmts.
"""
from pathlib import Path
from blagent.eido.parse import parse

# clock.eido top-level stmt count as of commit 8c8b873 (before this fix)
CLOCK_STMT_COUNT = 3


def test_for_loop_parses_with_body():
    """A for-loop parses to op='for' with var, lo, hi, body."""
    src = (
        "eidograph 1\n"
        "for i in 0..3:\n"
        "  check i == 3\n"
    )
    result = parse(src)
    assert len(result["stmts"]) == 1
    s = result["stmts"][0]
    assert s["op"] == "for"
    assert s["var"] == "i"
    assert s["lo"]["v"] == "0"
    assert s["hi"]["v"] == "3"
    # body must contain the indented check statement
    assert len(s["body"]) == 1
    assert s["body"][0]["op"] == "check"


def test_for_loop_empty_body():
    """A for-loop with no indented body parses with body == []."""
    src = (
        "eidograph 1\n"
        "for i in 0..3:\n"
    )
    result = parse(src)
    s = result["stmts"][0]
    assert s["op"] == "for"
    assert s["body"] == []


def test_def_two_typed_params_no_phantom():
    """def gw(n: Int, pos: Vec3): produces exactly 2 param entries."""
    src = (
        "eidograph 1\n"
        "def gw(n: Int, pos: Vec3):\n"
        "  gear m=1mm\n"
    )
    result = parse(src)
    assert len(result["stmts"]) == 1
    s = result["stmts"][0]
    assert s["op"] == "def"
    assert s["name"] == "gw"
    assert len(s["params"]) == 2
    assert s["params"][0] == {"name": "n", "type": "Int"}
    assert s["params"][1] == {"name": "pos", "type": "Vec3"}
    # no phantom comma param
    assert not any(p["name"] == "," for p in s["params"])


def test_def_single_untyped_param():
    """def f(x): produces one param with type 'Any'."""
    src = (
        "eidograph 1\n"
        "def f(x):\n"
        "  gear m=1mm\n"
    )
    result = parse(src)
    s = result["stmts"][0]
    assert s["op"] == "def"
    assert len(s["params"]) == 1
    assert s["params"][0] == {"name": "x", "type": "Any"}


def test_eido_file_with_for_and_def_together():
    """A .eido file with both a 2-param def and a for-loop parses cleanly."""
    src = (
        "eidograph 1\n"
        "def gw(n: Int, pos: Vec3):\n"
        "  gear m=1mm z=n\n"
        "for i in 0..3:\n"
        "  check i == 2\n"
    )
    result = parse(src)
    ops = [s["op"] for s in result["stmts"]]
    assert "def" in ops
    assert "for" in ops
    defs = [s for s in result["stmts"] if s["op"] == "def"]
    assert len(defs) == 1
    assert len(defs[0]["params"]) == 2
    fors = [s for s in result["stmts"] if s["op"] == "for"]
    assert len(fors) == 1
    assert len(fors[0]["body"]) == 1


def test_clock_eido_fixture_stmt_count_unchanged():
    """clock.eido must parse to exactly CLOCK_STMT_COUNT top-level stmts."""
    path = Path(__file__).parent / "fixtures" / "clock.eido"
    result = parse(path.read_text())
    assert len(result["stmts"]) == CLOCK_STMT_COUNT
    # the def in clock.eido must have 2 clean params (regression guard)
    defs = [s for s in result["stmts"] if s["op"] == "def"]
    assert len(defs) == 1
    assert len(defs[0]["params"]) == 2
    assert defs[0]["params"][0] == {"name": "n", "type": "Int"}
    assert defs[0]["params"][1] == {"name": "pos", "type": "Vec3"}
