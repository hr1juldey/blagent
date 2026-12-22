"""Block 3: the one-step compile-to-asset.

`blagent run <file>.eido --blend` must end by saving a REAL .blend on
disk — the narration is the program, like Python runs: write the .eido,
one step, the whole asset.  The build reuses the clean-room builder
machinery (blagent.eido.cleanroom: _eido_to_spec + _run_bpy_build, the
Blender 5.3 armature pattern already fixed there) and the saved file is
verified by reading it back with the reader — not by trusting the save
call.

Two tests:
  (a) clock_moved.eido through the runner path (blagent.run) produces
      tests/fixtures/clock_moved.blend; it exists on disk, re-opens in
      the reader, and its object count matches the narration's mesh-op
      count + camera.
  (b) a deliberately gate-FAILing copy of the narration does NOT save
      the blend, and the run line shows the FAIL (the refusal/FAIL
      prints first, no traceback, exit 4).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
CLOCK = FIXTURES / "clock_moved.eido"

ENV = {k: v for k, v in
       __import__("os").environ.items()
       if k not in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH")}
ENV["OMP_NUM_THREADS"] = "8"
ENV["OMP_THREAD_LIMIT"] = "8"


def _venv_python() -> str:
    return str(REPO / ".venv" / "bin" / "python")


def _mesh_op_count(narration_path: Path) -> int:
    """Count the narration's mesh ops (one scene object each) the way the
    builder sees them: the clean-room spec flatten, plus the camera the
    builder always creates."""
    from blagent.eido.cleanroom import _eido_to_spec

    spec = _eido_to_spec(narration_path)
    return len(spec["objects"]) + 1  # + the camera


# ---------------------------------------------------------------------------
# (a) the passing run saves a real .blend that re-opens in the reader
# ---------------------------------------------------------------------------

def test_run_saves_real_blend_that_reopens_in_reader():
    out_blend = FIXTURES / "clock_moved.blend"
    if out_blend.exists():
        out_blend.unlink()  # the test must prove the run wrote it

    proc = subprocess.run(
        [_venv_python(), "-m", "blagent.run", str(CLOCK), "--blend"],
        cwd=REPO, capture_output=True, text=True, timeout=600, env=ENV,
    )
    run_lines = [ln for ln in (proc.stdout or "").splitlines()
                 if ln.startswith("[passed]")]
    assert proc.returncode == 0, f"run failed: {(proc.stderr or '')[-400:]}"
    assert run_lines, f"no run line on stdout:\n{proc.stdout}"
    line = run_lines[0]
    assert f" blend={out_blend}" in line, f"run line missing blend=:\n{line}"
    assert out_blend.is_absolute() or Path(line.split(" blend=")[1]).is_absolute()

    # the .blend is a real file on disk, not a spec JSON or a fake dump
    assert out_blend.exists(), f"blend not on disk: {out_blend}"
    assert out_blend.stat().st_size > 0
    blend_path = Path(line.split(" blend=", 1)[1])
    assert blend_path.is_absolute(), f"run line must state the absolute path: {line}"
    assert blend_path == out_blend, f"run line named {blend_path}, expected {out_blend}"
    from blagent.eido.reader import read_blend
    m = read_blend(out_blend, timeout_s=300)
    assert m.status == "ok", f"reader failed on the saved blend: {m.error_msg}"

    # object count matches the narration's mesh-op count + camera
    narrated = _mesh_op_count(CLOCK)
    on_disk = sum(sc.get("object_count", 0) for sc in m.scenes)
    assert on_disk == narrated, (
        f"object count mismatch: reader={on_disk} narrated={narrated} "
        f"(mesh ops + camera)"
    )
    types = {}
    for sc in m.scenes:
        for t, n in sc.get("object_types", {}).items():
            types[t] = types.get(t, 0) + n
    assert types.get("CAMERA", 0) == 1, "the saved blend must carry the camera"
    assert types.get("MESH", 0) == narrated - 1, "mesh objects = the narration's mesh ops"


# ---------------------------------------------------------------------------
# (b) a gate-FAILing narration does NOT save the blend; the line shows FAIL
# ---------------------------------------------------------------------------

def _failing_narration() -> Path:
    """A copy of clock_moved.eido with the moved assertion set to ==90.0
    where the truth is 360: the gate measures the 270 gap and FAILs."""
    text = CLOCK.read_text()
    lines = [ln.replace("== 360.0", "== 90.0")
             if ln.strip().startswith("check moved") else ln
             for ln in text.splitlines()]
    p = FIXTURES / "clock_moved_failblock.eido"
    p.write_text("\n".join(lines) + "\n")
    return p


def test_gate_fail_run_saves_no_blend_and_line_shows_fail(tmp_path):
    p = _failing_narration()
    out_blend = p.with_suffix(".blend")
    if out_blend.exists():
        out_blend.unlink()

    proc = subprocess.run(
        [_venv_python(), "-m", "blagent.run", str(p), "--blend",
         str(out_blend)],
        cwd=REPO, capture_output=True, text=True, timeout=300, env=ENV,
    )
    stdout = proc.stdout or ""

    # the run line shows the FAIL — the gate outcome on the one-liner
    # (eido.check.N=GateOutcome.FAIL) is the owner's requirement
    run_lines = [ln for ln in stdout.splitlines()
                 if "clock_moved_failblock" in ln and "FAIL" in ln]
    assert run_lines, (
        f"run line must show the gate FAIL:\n{stdout}"
    )
    assert " blend=" not in stdout, f"no blend= on a failing run:\n{stdout}"
    assert not out_blend.exists(), f"gate FAIL must not save the blend: {out_blend}"
    assert "Traceback" not in stdout, f"gate FAIL must not leak a traceback:\n{stdout}"
    # exit 4 = gate failed (the run's own convention)
    assert proc.returncode == 4, f"expected exit 4 on gate FAIL, got {proc.returncode}"


# ---------------------------------------------------------------------------
# (c) an explicit --blend OUT path OUTSIDE the repo must land there exactly
# ---------------------------------------------------------------------------

def test_blend_out_out_of_tree_lands_where_named(tmp_path):
    """--blend <absolute path outside the repo>: the saved .blend must be
    created AT that exact path, not in the repo's cleanroom_rebuilds/.
    The out path lives in a fresh tmp dir (always out-of-tree), and the
    file is verified by reading it back in the reader."""
    out_blend = tmp_path / "clock_moved_outoftree.blend"
    assert out_blend.is_absolute()
    assert not out_blend.exists()
    # sanity: tmp_path is not under the repo
    try:
        out_blend.relative_to(REPO)
        raise AssertionError(f"tmp_path must be out-of-tree, got {out_blend}")
    except ValueError:
        pass

    proc = subprocess.run(
        [_venv_python(), "-m", "blagent.run", str(CLOCK),
         "--blend", str(out_blend)],
        cwd=REPO, capture_output=True, text=True, timeout=600, env=ENV,
    )
    stdout = proc.stdout or ""
    run_lines = [ln for ln in stdout.splitlines() if ln.startswith("[passed]")]
    assert proc.returncode == 0, (
        f"out-of-tree --blend run failed: {stdout}\n{proc.stderr or ''}"
    )
    assert run_lines, f"no run line on stdout:\n{stdout}"
    line = run_lines[0]
    assert f" blend={out_blend}" in line, (
        f"run line must name the out-of-tree path it saved to:\n{line}"
    )
    # the .blend actually landed at the named out-of-tree path
    assert out_blend.exists() and out_blend.stat().st_size > 0, (
        f"out-of-tree blend missing at {out_blend}"
    )
    # and it re-opens in the reader (the no-cheating verification)
    from blagent.eido.reader import read_blend
    m = read_blend(out_blend, timeout_s=300)
    assert m.status == "ok", f"reader failed on the out-of-tree blend: {m.error_msg}"
    narrated = _mesh_op_count(CLOCK)
    on_disk = sum(sc.get("object_count", 0) for sc in m.scenes)
    assert on_disk == narrated, (
        f"object count mismatch: reader={on_disk} narrated={narrated}"
    )
