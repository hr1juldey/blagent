"""The asset phase: cards parse, the typed line becomes a pack or is refused with a reason, the gates class faults."""
import pytest
from blagent.plugins import cards as C


def _card(**kw):
    base = dict(id="a001", name="bowl_plastic_white_450", cls="bowl", recipe="revolve", slots="profile | wall | lip",
                example='profile 0 6 140 6 158 0 160 0 160 4 225 250 221 258 156 8 0 8 0 6 OWNER "rim 450" wall 4 STANDARD',
                gates="parts 1 | bounds 450 450 258")
    base.update(kw)
    return C.Card(**base)


def test_card_parses_and_gates_split():
    c = C.Card.parse((C.CARDS_DIR / "a001_bowl.card").read_text())
    assert c.id == "a001" and c.recipe == "revolve"
    assert c.gate() == {"parts": [1], "bounds": [450, 450, 258]}


@pytest.mark.parametrize("answer, reason_part", [
    ("size 10 10 10 OWNER \"x\"", "profile"),
    ("profile 0 0 160 0 160 4 225 250 OWNER \"x\"", "axis"),
    ("profile 0 4 160 4 160 250 150 258 0 258 0 4", "lowest point"),
    ("profile 0 0 160 0 160 4 225 250 225 258 221 258 221 250 156 8 0 8 0 0", "source"),
    ("profile 0 0 160 0 160 4 225 250 225 258 221 258 221 250 156 8 0 8 0 0 5", "even"),
])
def test_revolve_refusals_name_the_fault(answer, reason_part):
    with pytest.raises(C.Refused) as e:
        C.pack_text(_card(), answer)
    assert reason_part in e.value.reason and e.value.major


def test_revolve_box_table_stair_lines():
    c = _card()
    text = C.pack_text(c, c.example)
    assert any(l.strip() == ".pack Bowl" for l in text.splitlines()[:6]) and "rv bowl 1 10 " in text and 'nm bowl_p6r 225 OWNER "card a001"' in text
    t = _card(recipe="table", example="top 900 600 25 leg 40 40 725 inset 40 OWNER \"table\"")
    tl = C.pack_text(t, t.example)
    assert "bx top 1 top_sx" in tl and all("bx leg_%d 1 leg_%d_sx" % (i, i) in tl for i in (1, 2, 3, 4))
    st = C.Card.parse((C.CARDS_DIR / "a049_stair.card").read_text())
    sl = C.pack_text(st, st.example)
    assert all("bx step_%d 1" % i in sl for i in range(1, 10)) and "bx landing 1" in sl and 'nm landing_sy 600 OWNER "card a049"' in sl


def _m(bounds, parts=1, faces=1200):
    return {"bounds": bounds, "parts": parts, "faces": faces, "sheet": None}


def test_gate_classes_major_and_minor():
    c = _card()
    ref = {"bounds": [-225, 225, -225, 225, 0, 258], "faces": 1200, "sheet": None}
    assert C.gate(c, _m([-225, 225, -225, 225, 0, 258]), ref) == []
    minor = C.gate(c, _m([-227, 227, -225, 225, 0, 258]), ref)
    assert minor and not minor[0][1]                      # 4 mm off is a note
    major = C.gate(c, _m([-300, 300, -225, 225, 0, 258]), ref)
    assert major and all(f[1] for f in major)             # 150 mm off blocks
    z = C.gate(c, _m([-225, 225, -225, 225, 8, 266]), ref)
    assert ("lowest z 8 mm, must be 0 (the base sits on the floor)", True) in z
    p = C.gate(c, _m([-225, 225, -225, 225, 0, 258], parts=3), ref)
    assert ("parts 3, the card says 1", True) in p
    wrong = C.gate(c, _m([-225, 225, -2, 2, 0, 258]), ref)   # a slab where a bowl should be
    assert any(f.startswith("shape: bounds overlap") for f, _ in wrong)


def test_iou_and_status():
    assert C._iou([0, 2, 0, 2, 0, 2], [0, 2, 0, 2, 0, 2]) == 1.0
    assert C._iou([0, 2, 0, 2, 0, 2], [1, 3, 0, 2, 0, 2]) == pytest.approx(1 / 3)
    assert C._iou([0, 2, 0, 2, 0, 2], [5, 6, 0, 2, 0, 2]) == 0.0
