from blagent.eido.registry import REGISTRY_CODE, nearest, _KNOWN


def test_the_registry_code_is_self_contained():
    import ast
    ast.parse(REGISTRY_CODE)
    for verb in ("box", "fin", "gear", "scatter", "joint", "couple", "expect", "check"):
        assert verb in REGISTRY_CODE


def test_every_declarative_verb_carries_requires_ensures_units():
    import re
    m = re.search(r"VERBS = \{.*?\n\}", REGISTRY_CODE, re.DOTALL)
    assert m, "VERBS block not found"
    ns = {}
    exec(compile(m.group(0), "<v>", "exec"), ns)
    verbs = ns["VERBS"]
    assert len(verbs) >= 24, "expected at least 24 verbs, got %d" % len(verbs)
    for name, spec in verbs.items():
        assert "requires" in spec, f"{name}: no requires"
        assert "ensures" in spec, f"{name}: no ensures"
        assert "units" in spec, f"{name}: no units"
        assert "args" in spec, f"{name}: no args"


def test_nearest_suggests_close_verbs():
    global _KNOWN
    _KNOWN = ["box", "fin", "gear", "scatter", "joint", "couple", "expect", "check"]
    assert "fin" in nearest("fn")
    assert "gear" in nearest("gera")
    assert nearest("zzzz") == []
