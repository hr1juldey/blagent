"""Blockout via sculta (owner, 18 Dec: 'then what stops you from
doing the same in blagent?'): deterministic room scripts, strict
watertight gate, contact critique, engine-ready export."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from blagent.engine.blockout import (  # noqa: E402
    RoomSpec, Doorway, Partition, emit_sculta, build_blockout,
    _parse)


def room():
    return RoomSpec(size=(8.0, 4.0, 3.0),
                    partitions=[Partition(
                        at_x=3.5, doorway=Doorway(y0=0.9, y1=2.1,
                                                 height=2.1))])


def test_emit_script_has_both_parts_and_cut():
    s = emit_sculta(room())
    assert "shell = box(W, D, H" in s
    assert "| cut(box(" in s              # hollow shell
    assert "part = box(" in s            # partition
    assert "(0.9+2.1)/2" in s and "2.1, at=" in s


def test_validation():
    with pytest.raises(ValidationError):
        RoomSpec(size=(0.0, 4.0, 3.0))    # degenerate
    with pytest.raises(ValidationError):
        RoomSpec(size=(8.0, 4.0, 3.0),
                 partitions=[Partition(
                     at_x=99.0, doorway=Doorway())])  # outside


def test_parse_verdict_ok():
    js = {"ok": True, "lint": {"clean": True, "contacts": [
        {"a": "part", "b": "shell", "kind": "FlushContact",
         "min_distance": 0.0}], "findings": []},
        "parts": {"shell": {"watertight": True, "verts": 16,
                            "faces": 12, "tris": 24,
                            "non_manifold_edges": 0}}}
    v = _parse(js)
    assert v.watertight and v.lint_clean and v.accepted


def test_parse_verdict_rejects_leaky():
    js = {"ok": True, "lint": {"clean": False, "contacts": [],
                               "findings": ["open shell"]},
        "parts": {"shell": {"watertight": False, "verts": 16,
                            "faces": 12, "tris": 24,
                            "non_manifold_edges": 4}}}
    v = _parse(js)
    assert not v.watertight and not v.accepted


def test_build_runs_sculta_when_present():
    import shutil
    exe = (shutil.which("sculta")
           or str(Path.home() / ".hermes/tools/sculta/sculta"))
    if not Path(exe).exists():
        pytest.skip("sculta binary not installed")
    v = build_blockout(room(), out_dir=str(
        Path.home() / ".hermes/cache/scratch/blockout_test"))
    assert v.accepted, v
    bt = Path.home() / ".hermes/cache/scratch/blockout_test"
    assert (bt / "audioroom.blend").exists()
    assert (bt / "audioroom.glb").exists()
    assert v.elapsed_ms is not None and v.elapsed_ms < 5000
