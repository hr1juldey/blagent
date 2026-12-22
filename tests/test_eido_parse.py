from blagent.eido.parse import parse, EidoError


def test_a_full_minimal_file():
    src = '''eidograph 1
param bore = 86mm
part piston:
  cylinder r=bore/2 h=90mm
  use steel
check period(out) == 0.24s
'''
    d = parse(src)
    assert d["version"] == "1"
    ops = [s["op"] for s in d["stmts"]]
    assert "param" in ops and "block" in ops and "check" in ops
    block = [s for s in d["stmts"] if s["op"] == "block"][0]
    assert block["head"] == "part" and block["name"] == "piston"
    inner = block["body"][0]
    assert inner["op"] == "verb" and inner["verb"] == "cylinder"


def test_units_are_captured():
    src = 'eidograph 1\npart a:\n  box x=80mm y=40mm z=6mm\n'
    d = parse(src)
    v = [s for s in d["stmts"] if s["op"] == "block"][0]["body"][0]
    args = v["args"]
    assert args["x"] == {"v": "80", "u": "mm"}
    assert args["z"] == {"v": "6", "u": "mm"}


def test_a_rational_and_a_colour():
    src = 'eidograph 1\nmaterial m:\n  use c=#b5a642\n'
    d = parse(src)
    v = [s for s in d["stmts"] if s["op"] == "block"][0]["body"][0]
    assert v["args"]["c"] == {"v": "#b5a642", "u": "Color"}


def test_a_malformed_line_raises_a_named_error():
    # a statement that starts with a bare '=' is not a valid statement head
    try:
        parse("eidograph 1\n= 80mm\n")
        raise AssertionError("no error raised")
    except EidoError as e:
        assert e.line > 0
