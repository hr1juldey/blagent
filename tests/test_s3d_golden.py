"""sand3d is the standard blagent's solids are held to (owner, 19 Dec 2026).

What the owner needs, over the corpus, every time:
1. every program builds, under THIS Blender, without an error;
2. two fresh Blender processes (different hash seeds, the second reversed) print the same digest;
3. every mesh a program builds is a closed solid with positive volume;
4. the digests are the recorded ones: tests/golden/bpy-<major.minor>.json.
A failure here means the code (ours or sand3d's) is wrong, never the test.
"""
import json

import pytest

from blagent.plugins import s3d

needs_blender = pytest.mark.skipif(
    not __import__("shutil").which("flatpak") and not __import__("shutil").which("blender"),
    reason="no Blender on this machine")


def _corpus():
    try:
        return s3d.CORPUS
    except FileNotFoundError:
        pytest.skip("sand3d checkout not available")


def test_the_corpus_is_sand3d_examples_with_a_head_each():
    """The corpus is named programs, each with the function that builds it."""
    assert s3d.CORPUS and all(":" in c and c.endswith(".py:" + c.split(":")[1]) for c in s3d.CORPUS)
    assert "docs/examples/bracket.py:bracket" in s3d.CORPUS


@needs_blender
def test_every_program_builds_twice_identically_as_closed_solids_and_holds_its_digest():
    _corpus()
    out = s3d.golden(quiet=True)
    assert out["errors"] == {}, f"programs that failed to build: {out['errors']}"
    assert out["agree"], "two fresh processes disagreed:\n" + "\n".join(
        f"  {k}: {out['first']['digests'][k]} vs {out['second']['digests'][k]}"
        for k in out["first"]["digests"] if out["first"]["digests"][k] != out["second"]["digests"].get(k))
    d = out["first"]["digests"]
    assert d["programs/washing_machine.py:washer"] != d["programs/washing_machine.py:washer_open"], \
        "a posed joint must move the digest: the open machine is not the closed one"
    not_solid = [k for k, v in out["first"]["solid"].items() if not v]
    assert not_solid == [], f"programs that built an open mesh: {not_solid}"
    assert out["drift"] == {}, f"digests drifted from {out['golden']}:\n" + "\n".join(
        f"  {k}: held {h}, now {v}" for k, (h, v) in out["drift"].items())
    held = json.loads(open(out["golden"], encoding="utf-8").read())
    assert held["digests"] == out["first"]["digests"]


@needs_blender
def test_a_fresh_process_reports_a_broken_program_as_an_error_never_a_digest():
    """A program that raises is named as an error; it can never pass as a digest."""
    _corpus()
    import tempfile, pathlib
    bad = pathlib.Path(tempfile.mkdtemp()) / "broken.py"
    bad.write_text("def broken():\n    return 1 / 0\n", encoding="utf-8")
    try:
        first = s3d._fresh_run([f"{bad}:broken"], "0")
    finally:
        bad.unlink()
    v = first["digests"][next(iter(first["digests"]))]
    assert v.startswith("error:ZeroDivisionError"), v


def test_the_golden_file_is_per_blender_version_and_names_the_bpy():
    held = json.loads((s3d.GOLDEN_DIR / "bpy-5.3.json").read_text(encoding="utf-8"))
    assert held["bpy"].startswith("5.3"), held["bpy"]
    assert set(held) == {"bpy", "digests", "solid"}
    assert set(held["digests"]) == set(held["solid"]) and len(held["digests"]) >= len(s3d.CORPUS)
    assert all(len(d) == 16 and not d.startswith("error") for d in held["digests"].values())
