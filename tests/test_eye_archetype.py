from blagent.eye.archetype import families, archetype_of, signature


def _part(nv=8, nf=6, asp=(0.5, 0.4, 0.01), mat="steel", name="o"):
    # default is a thin wide fin: a=0.5, b=0.4, c=0.01 -> c < 0.08*max(a,b)=0.04
    return {"name": name, "nv": nv, "ne": 12, "nf": nf, "asp": list(asp),
            "material": mat, "modifiers": []}


def _sig(asp=(1.0, 1.0, 1.0), nf=6, mat="", mods=None):
    return signature({"nv": 8, "ne": 12, "nf": nf, "asp": list(asp),
                     "material": mat, "modifiers": mods or []})


def test_fin_is_thin_in_z():
    assert archetype_of(_sig(asp=(1.0, 0.98, 0.03), nf=120)) == "fin"


def test_frame_is_thin_in_one_horizontal_and_tall():
    # scissor-lift X arm: wide in x and z, thin in y -> a frame
    assert archetype_of(_sig(asp=(1.0, 0.04, 1.0), nf=36)) == "frame"


def test_post_is_tall_and_thin_and_smooth():
    # a low-face-count column -> post
    assert archetype_of(_sig(asp=(0.15, 0.15, 1.0), nf=6)) == "post"


def test_dense_tall_part_is_a_body_not_a_post():
    assert archetype_of(_sig(asp=(0.15, 0.15, 1.0), nf=354)) == "body"


def test_cylinder_is_round():
    assert archetype_of(_sig(asp=(0.57, 0.61, 1.0), nf=26)) == "cylinder"


def test_body_is_dense_sculpted():
    assert archetype_of(_sig(asp=(0.57, 0.38, 1.0), nf=216)) == "body"


def test_block_is_the_catch_all_for_simple_irregular():
    # not fin, not frame, not post, not cylinder, not plate, not dense -> block
    assert archetype_of(_sig(asp=(0.4, 1.0, 1.0), nf=20)) == "block"


def test_plate_is_flat_wide():
    assert archetype_of(_sig(asp=(1.0, 1.0, 0.02), nf=4)) == "plate"


def test_bolt_is_tiny():
    assert archetype_of(_sig(asp=(0.01, 0.01, 0.01), nf=4)) == "bolt"


def test_rename_does_not_split_a_family():
    a = _part(name="Cube.001")
    b = _part(name="zzz")
    fams = families([a, b])
    assert len(fams) == 1 and fams[0]["n"] == 2
