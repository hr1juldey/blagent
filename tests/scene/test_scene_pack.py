"""The pack check on temp dirs (no repo needed) and on the real pack (docs/scene + the Hermes router)."""
from blagent.scene.pack_check import EXPECTED, check

ROUTER_LINE = "see /home/riju279/Documents/code/blagent/docs/scene/00_README.md, then the leaf it routes to\n"


def test_a_clean_pack_has_no_problems(tmp_path):
    for name in EXPECTED:
        (tmp_path / name).write_text("# title\n1. rule\n")
    router = tmp_path / "SKILL.md"
    router.write_text("see /home/riju279/Documents/code/blagent/docs/scene/00_README.md\n")
    assert check(str(tmp_path), str(router)) == []


def test_a_long_doc_and_a_dangling_router_path_are_faults(tmp_path):
    for name in EXPECTED:
        (tmp_path / name).write_text("x\n" * 130 if name == "00_README.md" else "# t\n")
    router = tmp_path / "SKILL.md"
    router.write_text("see /home/riju279/Documents/code/blagent/docs/scene/nope.md\n")
    problems = check(str(tmp_path), str(router))
    assert any("130 lines" in p for p in problems) and any("nope.md" in p for p in problems)


def test_a_missing_doc_and_a_missing_named_path_are_faults(tmp_path):
    for name in EXPECTED[1:]:
        (tmp_path / name).write_text("# t\n")
    (tmp_path / "01-photo-metrology.md").write_text("run `scripts/nope.py` and `src/blagent/scene/nope.py`; see docs/research/X.md\n")
    router = tmp_path / "SKILL.md"
    router.write_text(ROUTER_LINE)                                  # a comma right after the path is prose, not part of the path
    problems = check(str(tmp_path), str(router))
    assert any("missing doc 00_README.md" in p for p in problems)
    assert sum("names a missing path" in p for p in problems) == 2    # scripts/nope.py and src/blagent/scene/nope.py
    assert not any("router" in p for p in problems)
    assert not any("X.md" in p for p in problems)                     # a relative path outside scripts/ and src/ is not checked


def test_a_missing_router_is_a_fault(tmp_path):
    for name in EXPECTED:
        (tmp_path / name).write_text("# t\n")
    assert check(str(tmp_path), str(tmp_path / "no_router.md")) == ["router missing"]


def test_the_real_pack_has_no_problems():
    assert check() == []
