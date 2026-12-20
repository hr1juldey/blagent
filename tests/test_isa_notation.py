"""Tests for the ISA notation v0 (blagent.isa).

- the station pack parses and its three forms (ISA notation, JSON, TOON)
  load to the SAME model;
- wrong copies (2 mm clearance joint, joint on a mismatched surface, a number
  without a source, an unknown opcode, a wrong operand count) each raise an
  assembler error carrying the exact line number, asserted to FAIL;
- the parser contains no regular expressions (source grep, no re module).
"""

import pathlib

import pytest

from blagent.isa import IsaError, load_isa, load_json, load_toon

PACKS = pathlib.Path(__file__).resolve().parents[1] / "src" / "blagent" / "isa" / "packs"
ISA_TEXT = (PACKS / "station_pack.isa").read_text()
JSON_TEXT = (PACKS / "station_pack.json").read_text()
TOON_TEXT = (PACKS / "station_pack.toon").read_text()


def _edit(old: str, new: str) -> tuple[str, int]:
    """Replace the first occurrence of `old` with `new`; return (text, 1-based
    line number of the edited line)."""
    assert old in ISA_TEXT, "wrong-copy anchor not found in the pack"
    txt = ISA_TEXT.replace(old, new, 1)
    prefix = txt[: txt.index(new.splitlines()[0] if "\n" in new else new)]
    line = prefix.count("\n") + 1
    return txt, line


def test_station_parses() -> None:
    scene = load_isa(ISA_TEXT)
    assert scene.name == "Station"
    assert len(scene.frames) == 19   # 21 Dec: + the two fork cheek frames
    assert len(scene.parts) == 17         # 21 Dec: + fork_cheek_m
    assert len(scene.joints) == 9
    assert len(scene.contacts) == 9
    assert len(scene.rings) == 4          # bolt ring, lugs, roots, drum rivets
    assert len(scene.grids) == 1          # pad bolts
    assert len(scene.sources) >= 30
    # the five joints, one frame read on both parts, non-empty ranges
    for j in scene.joints:
        assert j.bore_a == j.frame and j.pin_b == j.frame
        assert j.range[0] < j.range[1]
    # every part placed exactly once (move semantics)
    assert all(p.frame for p in scene.parts)


def test_three_forms_load_to_the_same_model() -> None:
    isa = load_isa(ISA_TEXT)
    jsn = load_json(JSON_TEXT)
    toon = load_toon(TOON_TEXT)
    assert isa == jsn
    assert isa == toon
    assert jsn == toon


def test_wrong_copy_clearance_joint_fails() -> None:
    # stage B's eye bore cut 2 mm off the joint frame: a declared gap does not
    # typecheck - the assembler must refuse with the exact line and distance.
    txt, line = _edit(
        "lc f_pad f_fork zero zero pad_face\n",
        "lc f_pad f_fork zero zero pad_face\nlc f_ab2 f_ab zero zero 2@seat\n",
    )
    txt = txt.replace("hl stage_b f_ab\n", "hl stage_b f_ab2\n", 1)
    line = txt.splitlines().index("jo swing_b rev f_ab stage_a f_ab stage_b f_ab "
                                  "1 0 0 swing_neg swing swing_a") + 1
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    msg = str(ei.value)
    assert msg.startswith(f"line {line}: "), msg
    assert "2.000 mm" in msg, msg
    assert "clearance" in msg, msg


def test_wrong_copy_joint_on_mismatched_surface_fails() -> None:
    # the block has no bore cut at the fork frame: attachment precondition fails
    txt, _ = _edit("hl block f_fork\n", "; hl block f_fork removed\n")
    line = txt.splitlines().index("jo pad_pitch rev f_fork stage_c f_fork block f_fork "
                                  "1 0 0 padpitch_neg padpitch stroke") + 1
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    msg = str(ei.value)
    assert msg.startswith(f"line {line}: "), msg
    assert "no bore cut" in msg, msg
    assert "hl block f_fork" in msg, msg


def test_wrong_copy_number_without_source_fails() -> None:
    txt, line = _edit("bx pad 3000 pad_d pad_w pad_t ; axial straddle 280, tangential width 650, radial thickness 170\n", "bx pad 3000 pad_d 650 pad_t ; axial straddle 280, tangential width 650, radial thickness 170\n")
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    msg = str(ei.value)
    assert msg.startswith(f"line {line}: "), msg
    assert "number without a source" in msg, msg
    assert "650@name" in msg, msg


def test_wrong_copy_unknown_opcode_fails() -> None:
    txt, line = _edit("bx pad 3000 pad_d pad_w pad_t ; axial straddle 280, tangential width 650, radial thickness 170\n",
                      "bx pad 3000 pad_d pad_w pad_t\nzz foo 1 2\n")
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    msg = str(ei.value)
    assert msg.startswith(f"line {line + 1}: "), msg
    assert "unknown opcode 'zz'" in msg, msg
    assert "nearest valid opcode" in msg, msg


def test_wrong_copy_wrong_operand_count_fails() -> None:
    txt, line = _edit("fr f_hub zero zero axle_z 1 0 0\n",
                      "fr f_hub zero zero axle_z 1 0\n")
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    msg = str(ei.value)
    assert msg.startswith(f"line {line}: "), msg
    assert "expects 7+1 (roll deg) operands, got 6" in msg, msg
    assert "fr NAME NUM NUM NUM DIR DIR DIR" in msg, msg


def test_wrong_copy_placed_twice_fails() -> None:
    txt, _ = _edit("at pad f_pad\n", "at pad f_pad\nat pad f_stag\n")
    with pytest.raises(IsaError) as ei:
        load_isa(txt)
    assert "already placed" in str(ei.value), str(ei.value)


def test_parser_contains_no_regex() -> None:
    src_dir = pathlib.Path(__file__).resolve().parents[1] / "src" / "blagent" / "isa"
    for py in sorted(src_dir.glob("*.py")):
        src = py.read_text()
        assert "import re" not in src, f"{py.name} imports the re module"
        assert "re.compile" not in src, f"{py.name} uses re.compile"
        assert "re.match" not in src, f"{py.name} uses re.match"
        assert "re.search" not in src, f"{py.name} uses re.search"
        assert "re.findall" not in src, f"{py.name} uses re.findall"
        assert "re.split" not in src, f"{py.name} uses re.split"
