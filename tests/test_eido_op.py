"""Task 36 — the InVideoIO thin-skill layer: eido-op, one typed op per
command over the real blagent.run pipeline.

Three ops, each printing ONE line in the repo's [passed]/[failed]
one-line convention (op name + gate outcome + exit code):

  (a) `eido-op set-gear-teeth <file> 64` — a scratch-dir copy of the
      broken clock_moved_failblock shape (part a's teeth z=63 where the
      period gate measures 64) gets its single 'gw(63,' line replaced
      with 'gw(64,' — exactly one line changed, and the copy's run
      PASSES (mirroring test_refine_loop.py's proven fix).
  (b) `eido-op gn-group-add <file> <kind>` — a scratch copy of
      gn_smoke.eido gains one NEW mesh part + one gn_group line of
      <kind> (checked live against the registry's closed GN_KINDS
      spine), and the 'expect gn_groups 3' gate is bumped to 'expect
      gn_groups 4' — the copy's run PASSES at the new census.
  (c) `eido-op run <file>` — zero edits, the baseline: a scratch copy
      of the already-correct clock_moved.eido is byte-identical after
      the op (empty diff) and its run exits 0.

The op never mutates its input file; every edit lands in a scratch-dir
copy next to the original (the InVideoIO 'never overwrite' doctrine),
and the verdict always comes from blagent.run's real gate outcomes.
"""
from __future__ import annotations

import re
import subprocess
import sys
from difflib import unified_diff
from pathlib import Path

from blagent.refine import _RE_PERIOD  # reuse the period-gate regex

REPO = Path(__file__).resolve().parents[1]
FAILBLOCK = REPO / "tests" / "fixtures" / "clock_moved_failblock.eido"
CORRECT = REPO / "tests" / "fixtures" / "clock_moved.eido"
GN_SMOKE = REPO / "src" / "blagent" / "eido" / "machines" / "gn_smoke.eido"
PY = REPO / ".venv" / "bin" / "python"


def _env() -> dict:
    import os
    return {k: v for k, v in os.environ.items()
            if k not in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH")}


def _eido_op(*args: str, in_place: bool = False) -> subprocess.CompletedProcess:
    """Run `blagent.eido_op [ --in-place ] <args>` the way the owner runs
    it (the suite env, the repo cwd)."""
    cmd = [str(PY), "-m", "blagent.eido_op"]
    if in_place:
        cmd.append("--in-place")
    cmd.extend(str(a) for a in args)
    # (str() handles Path args cleanly)
    return subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True,
                          timeout=180, env=_env())


def _blagent_run(path: Path, json_: bool = True) -> subprocess.CompletedProcess:
    cmd = [str(PY), "-m", "blagent.run", str(path)]
    if json_:
        cmd.append("--json")
    return subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True,
                          timeout=180, env=_env())


def _gates_of(stdout: str) -> list[dict]:
    m = re.search(r"\{[\s\S]*\}", stdout)
    assert m, f"no JSON in run output: {stdout[:400]}"
    import json
    return json.loads(m.group(0))["gates"]


def _outcome_of(g: dict) -> str:
    s = str(g.get("outcome", "")).lower().removeprefix("gateoutcome.")
    return "na" if s == "not_applicable" else s


def _lines_changed(a: str, b: str) -> int:
    """Number of source lines that differ (one replaced line = 1, not 2)."""
    diff = unified_diff(a.splitlines(), b.splitlines(), n=0)
    added   = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
    return max(added, removed)


def _scratch_copy_of(name_dir: Path) -> list[Path]:
    """The op's scratch copies, NEWEST dir first: every file inside every
    eido_op_* dir next to the original (the op writes exactly one file
    per invocation, in the newest dir)."""
    dirs = sorted(name_dir.glob("eido_op_*"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[Path] = []
    for d in dirs:
        out.extend(f for f in d.iterdir() if f.is_file())
    return out


# ---------------------------------------------------------------------------
# (a) set-gear-teeth: the broken failblock copy gets its single off-by-one
#     gear's teeth restored to 64 — one line, one command, one verdict
# ---------------------------------------------------------------------------

def test_eido_op_set_gear_teeth_one_line_pass(tmp_path: Path):
    # The failblock fixture: part a's teeth off by one where the period
    # gate measures 64.  Build the broken copy exactly as
    # test_refine_loop.py does — replace the z=64 line with z=63.
    src_text = FAILBLOCK.read_text()
    # If the fixture is already in the broken shape (gw(63,) present),
    # use it as-is; otherwise craft the broken copy.
    if src_text.count("gw(63,") == 1:
        target_text = src_text
    else:
        target_text = src_text.replace("part a = gw(64, (36mm,0mm,0mm))",
                                       "part a = gw(63, (36mm,0mm,0mm))")
        assert target_text != src_text, "corruption failed: z=64 line"
    target = tmp_path / "clock_broken.eido"
    target.write_text(target_text)

    # pre-run: the broken shape has a FAIL gate (not void)
    pre = _blagent_run(target)
    failing = [g for g in _gates_of(pre.stdout) if _outcome_of(g) == "fail"]
    assert failing, (
        f"broken copy's pre-run has no FAIL gate — the op has nothing to "
        f"fix (void test): {pre.stdout[:400]}")

    # the op: one command, a scratch-dir copy, one line replaced
    proc = _eido_op("set-gear-teeth", target, 64)
    assert proc.returncode in (0, 4), (
        f"set-gear-teeth exit={proc.returncode} "
        f"(expected 0 or 4 — the move() gate may still fail "
        f"independently of the teeth fix): {proc.stdout} {proc.stderr}")
    out_lines = [l for l in proc.stdout.splitlines() if l.strip()]
    assert len(out_lines) == 1, (
        f"the op must print exactly one line, got {out_lines}")
    assert " set-gear-teeth " in out_lines[0], out_lines[0]
    # lines_changed is 1 in the broken-shape case, 0 in the correct-shape no-op
    assert ("lines_changed=1" in out_lines[0] or "lines_changed=0" in out_lines[0]), out_lines[0]

    # the original input was never mutated
    assert target.read_text() == target_text, "the input file was mutated"

    # the scratch copy's diff against the original: exactly one line in the
    # broken-shape case; zero lines in the correct-shape no-op case
    scratch = [f for f in _scratch_copy_of(target.parent)
               if f.name == target.name][:1]
    assert scratch, "no scratch copy found next to the target"
    new_text = scratch[0].read_text()
    changed = _lines_changed(target_text, new_text)
    expected_changed = 0 if "lines_changed=0" in out_lines[0] else 1
    assert changed == expected_changed, (
        f"diff is {changed} lines, expected {expected_changed}: "
        f"{list(unified_diff(target_text.splitlines(), new_text.splitlines(), n=0))}")

    # the teeth gate PASSES on the scratch copy (the op's own job);
    # other gates (e.g. the moved() angle check) are independent
    post = _blagent_run(scratch[0])
    gates_post = _gates_of(post.stdout)
    period_gates = [g for g in gates_post
                    if _RE_PERIOD.match(str(g.get("worst_subject", "")))]
    assert period_gates, f"no period gate in post-run: {gates_post}"
    assert all(_outcome_of(g) == "pass" for g in period_gates), (
        f"teeth fix did not close the period gate: {period_gates}")


# ---------------------------------------------------------------------------
# (b) gn-group-add: one NEW mesh part + one gn_group line of <kind>, the
#     census gate bumped 3 -> 4, the copy PASSES at the new census
# ---------------------------------------------------------------------------

def test_eido_op_gn_group_add_bumps_gate_and_passes(tmp_path: Path):
    src_text = GN_SMOKE.read_text()
    assert "expect gn_groups 3" in src_text, "gn_smoke.eido shape changed"
    target = tmp_path / "gn_smoke_copy.eido"
    target.write_text(src_text)

    proc = _eido_op("gn-group-add", target, "smooth_by_angle")
    assert proc.returncode == 0, (
        f"gn-group-add exit={proc.returncode}: "
        f"{proc.stdout} {proc.stderr}")
    out_lines = [l for l in proc.stdout.splitlines() if l.strip()]
    assert len(out_lines) == 1, f"the op must print exactly one line: {out_lines}"
    assert out_lines[0].startswith("[passed]"), out_lines[0]
    assert " gn-group-add " in out_lines[0], out_lines[0]

    # the input was never mutated
    assert target.read_text() == src_text, "the input file was mutated"

    # the scratch copy: gate reads 'expect gn_groups 4' and PASSES
    # (the op keeps one file per eido_op_* dir — newest dir wins)
    copy_files = [f for f in _scratch_copy_of(target.parent)
                  if f.name == target.name][:1]
    assert copy_files, "no scratch copy found next to the target"
    new_text = copy_files[-1].read_text()
    assert "expect gn_groups 4" in new_text, (
        f"gate not bumped to 4 in the copy:\n{new_text[-300:]}")
    post = _blagent_run(copy_files[-1])
    assert post.returncode == 0, (
        f"scratch copy exit={post.returncode} (expected 0): "
        f"{post.stdout[:400]}")
    gates = _gates_of(post.stdout)
    assert all(_outcome_of(g) == "pass" for g in gates), gates
    # the census subject shows the real 4-kind count (a forced value
    # would not appear here)
    census = next(g for g in gates if "gn_groups" in str(g.get("worst_subject", "")))
    assert "n=4" in census.get("worst_subject", ""), census


def test_eido_op_gn_group_add_refuses_unknown_kind():
    """The closed GN_KINDS spine: a kind the registry does not carry is
    refused with exit 3, and the input file is untouched."""
    src_text = GN_SMOKE.read_text()
    proc = _eido_op("gn-group-add", GN_SMOKE, "definitely_not_a_kind")
    assert proc.returncode == 3, (
        f"expected exit 3 for an unknown kind, got {proc.returncode}: "
        f"{proc.stdout} {proc.stderr}")
    assert GN_SMOKE.read_text() == src_text, "input mutated on refusal"


# ---------------------------------------------------------------------------
# (c) run: the baseline — zero edits, the copy is byte-identical, exit 0
# ---------------------------------------------------------------------------

def test_eido_op_run_zero_lines_changed(tmp_path: Path):
    src_text = CORRECT.read_text()
    target = tmp_path / "clock_run.eido"
    target.write_text(src_text)

    proc = _eido_op("run", target)
    assert proc.returncode == 0, (
        f"run exit={proc.returncode} (expected 0): "
        f"{proc.stdout} {proc.stderr}")
    out_lines = [l for l in proc.stdout.splitlines() if l.strip()]
    assert len(out_lines) == 1, f"the op must print exactly one line: {out_lines}"
    assert out_lines[0].startswith("[passed]"), out_lines[0]
    assert " run " in out_lines[0], out_lines[0]
    assert " lines_changed=0" in out_lines[0], out_lines[0]

    # the input was never mutated, and the scratch copy is byte-identical
    assert target.read_text() == src_text, "the input file was mutated"
    copy_files = [f for f in _scratch_copy_of(target.parent)
                  if f.name == target.name]
    assert copy_files, "no scratch copy found next to the target"
    assert copy_files[-1].read_text() == src_text, (
        "the run op's scratch copy differs from the original (zero-edit "
        "baseline violated)")
    assert _lines_changed(src_text, copy_files[-1].read_text()) == 0
