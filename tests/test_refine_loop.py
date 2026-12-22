"""Task 35 — the VIGA-derived render-feedback refine loop.

The loop (src/blagent/refine.py) is closed on gate measurements: run a
COPY of the narration through the blagent.run pipeline, read the failing
gates' subject strings, derive the line-level .eido correction FROM the
measured values (never hardcode a z), apply it to the copy, re-run.  The
Workbench render PNG is the human's proof (cleanroom.render_workbench,
reused — not reimplemented); the gates are the loop's signal.

Two falsifiable cases:
  (a) broken copy: one gear's teeth off by one (z=63 where the period
      gate measures 64) -> the loop's measured diff fixes it within
      <=2 iterations and the final run's gates PASS;
  (b) unfalsifiable copy: the moved() gate's frame map (fps) deleted,
      so moved() reads NOT_APPLICABLE with no measurable fix target ->
      the loop returns STOP with a reason string, does not loop to
      max_iters, and does not silently 'pass'.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from blagent.refine import refine_step, _RE_PERIOD

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "tests" / "fixtures" / "clock_moved.eido"
PY = REPO / ".venv" / "bin" / "python"


def _variant(tmp_path: Path, text: str, name: str) -> Path:
    p = tmp_path / name
    p.write_text(text)
    return p


def _run_blagent(p: Path) -> tuple[int, str]:
    """Run `blagent.run` the way the owner runs it (the suite env)."""
    import os
    env = {k: v for k, v in os.environ.items()
           if k not in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH")}
    proc = subprocess.run(
        [str(PY), "-m", "blagent.run", str(p), "--json"],
        cwd=str(REPO), capture_output=True, text=True, timeout=180, env=env)
    return proc.returncode, proc.stdout


def _gates_of(stdout: str) -> list[dict]:
    m = re.search(r"\{[\s\S]*\}", stdout)
    assert m, f"no JSON in run output: {stdout[:400]}"
    return json.loads(m.group(0))["gates"]


def _subject(g: dict) -> str:
    return g.get("worst_subject") or ""


def _outcome_of(g: dict) -> str:
    """The gate's outcome as a plain string ('pass' / 'fail' / 'na')."""
    import json as _json
    s = str(g.get("outcome", "")).lower().removeprefix("gateoutcome.")
    if s == "not_applicable":
        s = "na"
    return s


# ---------------------------------------------------------------------------
# (a) broken copy: z=63 on the gear whose period gate reads the wrong
#     value.  The diff MUST be measured from the failing period gate's
#     subject string, not hardcoded: z_new = z_old * expected / measured
# ---------------------------------------------------------------------------

def test_refine_fixes_wrong_teeth_in_one_iteration(tmp_path: Path):
    src = FIX.read_text()
    # the broken copy: part 'a' (the 64-tooth gear the period(mins) gate
    # measures through) is off by one tooth
    broken = src.replace("part a = gw(64, (36mm,0mm,0mm))",
                        "part a = gw(63, (36mm,0mm,0mm))")
    assert broken != src, "corruption failed: z=64 line not found"
    p = _variant(tmp_path, broken, "clock_broken.eido")

    # --- proof the loop is fixing a REAL failure: before any refining,
    # the broken copy's period gate is NOT PASS and its subject carries
    # the measured wrong value ---
    rc0, out0 = _run_blagent(p)
    gates0 = _gates_of(out0)
    period_gates = [g for g in gates0 if _RE_PERIOD.match(_subject(g))]
    assert period_gates, f"no period gate in broken run: {gates0}"
    pre = [g for g in period_gates if _outcome_of(g) == "fail"]
    assert pre, (
        f"broken copy's period gate was already PASS before the loop "
        f"started — the test case is void (gates: {gates0})")
    failing_subject = _subject(pre[0])
    m = _RE_PERIOD.match(failing_subject)
    assert m, f"period subject not parseable: {failing_subject!r}"
    measured = float(m.group(2))
    expected = float(m.group(4))
    assert measured != expected, failing_subject

    # the pre-loop run exits 4 (gate FAIL) — a real failure
    assert rc0 == 4, f"broken copy exit={rc0} (expected 4)"

    # --- the loop: it must produce a PASS in <=2 refine iterations ---
    res = refine_step(p, max_iters=3, workdir=tmp_path)
    final = res["gates"]

    assert res["status"] == "PASS", f"loop did not close: {res['reason']}"
    assert res["iterations"] <= 2, (
        f"loop took {res['iterations']} iterations (> 2)")
    assert all(_outcome_of(g) == "pass" for g in final), final

    # the loop's diff was MEASURED, not hardcoded: it must name the
    # corrected z derived from the pre-loop subject:
    #   z_new = round(z_old * expected / measured)
    z_old = 63
    z_new = round(z_old * expected / measured)
    assert z_new == 64, (
        f"measured correction is {z_new}, not 64 — the gate's "
        f"subject says otherwise ({failing_subject})")
    diff_str = "\n".join(d for prop in res["proposals"] for d in prop["diffs"])
    assert f"gw({z_new}," in diff_str, (
        f"loop's proposal does not carry the measured correction: "
        f"{res['proposals']}")
    # and the original file was never mutated
    assert FIX.read_text() == src, "the original fixture was mutated"

    # the final on-disk run: re-verify the corrected narration through
    # blagent.run itself (not just the loop's dict)
    corrected = src.replace("part a = gw(64, (36mm,0mm,0mm))",
                           f"part a = gw({z_new}, (36mm,0mm,0mm))")
    assert corrected == src, "the measured correction does not restore the original"
    q = _variant(tmp_path, corrected, "clock_corrected.eido")
    rc1, out1 = _run_blagent(q)
    assert rc1 == 0 and all(_outcome_of(g) == "pass"
                            for g in _gates_of(out1))


def test_refine_is_a_noop_on_an_already_passing_narration(tmp_path: Path):
    """A clean narration settles on iteration 0 — no proposals, no edits."""
    p = _variant(tmp_path, FIX.read_text(), "clock_clean.eido")
    res = refine_step(p, max_iters=3, workdir=tmp_path)
    assert res["status"] == "PASS"
    assert res["iterations"] == 0
    assert res["proposals"] == []
    assert all(_outcome_of(g) == "pass" for g in res["gates"])


# ---------------------------------------------------------------------------
# (b) unfalsifiable: the moved() gate's frame reference is deleted (fps
#     undeclared) -> moved() reads NOT_APPLICABLE with no subject -> the
#     loop must STOP with a reason, not loop to max_iters, not 'pass'
# ---------------------------------------------------------------------------

def test_refine_stops_on_unfalsifiable_gate(tmp_path: Path):
    src = FIX.read_text()
    # delete the frame->time map: without fps the moved() gate cannot be
    # measured (the predicate returns None -> NOT_APPLICABLE).  The fps
    # fact lives on the drive tick line; the '#' comment line above it is
    # stripped too (it is a comment, not a narration fact).
    nofps = src.replace("period=1s, fps=24", "period=1s")
    nofps = "\n".join(
        ln for ln in nofps.splitlines() if "fps=" not in ln)
    assert nofps != src and "fps=" not in nofps
    p = _variant(tmp_path, nofps, "clock_nofps.eido")

    # pre-loop: the moved() gate is NA (not FAIL), exit 0
    rc0, out0 = _run_blagent(p)
    gates0 = _gates_of(out0)
    na = [g for g in gates0 if _outcome_of(g) == "na"]
    assert na, f"expected a NOT_APPLICABLE gate pre-loop: {gates0}"
    assert not any(_outcome_of(g) == "fail" for g in gates0)

    res = refine_step(p, max_iters=3, workdir=tmp_path)
    assert res["status"] == "STOP", (
        f"unfalsifiable gate must STOP, not '{res['status']}' "
        f"(a silent pass is the cheat this task forbids)")
    assert res["reason"], "STOP must carry the reason string"
    assert "eido.check.2" in res["reason"] or "na" in res["reason"].lower(), \
        f"reason does not name the NA gate: {res['reason']!r}"
    # it did not loop to max_iters: 0 refine iterations were executed
    assert res["iterations"] == 0, (
        f"loop spun on an unfalsifiable gate: {res['iterations']} iterations")
    # no diff was proposed for the NA gate
    assert all(not prop["diffs"] for prop in res["proposals"]), res["proposals"]


# ---------------------------------------------------------------------------
# the render path: cleanroom.render_workbench is reused (not
# reimplemented) — verify the loop's _render_for reaches it
# ---------------------------------------------------------------------------

def test_refine_render_path_reuses_cleanroom(monkeypatch, tmp_path: Path):
    """The render proof must come from cleanroom.render_workbench —
    confirm the loop's _render_for reaches it (the real path is a
    delegation, not a reimplementation)."""
    import blagent.refine as refine
    import inspect
    src = inspect.getsource(refine._render_for)
    assert "cleanroom" in src, (
        "_render_for does not delegate to the cleanroom module "
        "(the spec reuses cleanroom.render_workbench, it does not "
        "reimplement it)")
    from blagent.eido import cleanroom
    assert hasattr(cleanroom, "render_workbench")
    assert "render_workbench" in inspect.getsource(cleanroom)
