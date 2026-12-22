from blagent.eye.archetype import families, archetype_of, signature


def _part(nv=8, nf=6, asp=(0.1, 0.1, 0.02), mat="steel", name="o"):
    return {"name": name, "nv": nv, "ne": 12, "nf": nf, "asp": list(asp), "material": mat}


def test_families_group_by_signature_not_name():
    parts = [_part(name="a"), _part(name="b"), _part(name="c", asp=(0.5, 0.5, 0.2))]
    fams = families(parts)
    # two of the same signature collapse to one family, regardless of name
    assert fams[0]["n"] == 2 and fams[0]["members"] == ["a", "b"]
    assert fams[0]["arch"] == "fin"  # thin wide -> fin
    assert fams[1]["n"] == 1


def test_archetype_words_are_the_real_machine_ones():
    # a thin wide plate
    assert archetype_of(signature(_part(asp=(0.5, 0.4, 0.01)))) in ("fin", "plate")
    # a tall thin post
    assert archetype_of(signature(_part(asp=(0.04, 0.04, 0.24)))) == "post"
    # a round upright cylinder
    assert archetype_of(signature(_part(asp=(0.16, 0.16, 0.20)))) in ("cylinder", "plate")
    # a tiny bolt
    assert archetype_of(signature(_part(asp=(0.01, 0.01, 0.01)))) == "bolt"


def test_rename_does_not_split_a_family():
    a = _part(name="Cube.001")
    b = _part(name="zzz")  # same geometry, renamed
    fams = families([a, b])
    assert len(fams) == 1 and fams[0]["n"] == 2
