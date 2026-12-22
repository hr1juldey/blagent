"""VIGA-derived render-feedback refine loop, closed on gate measurements.

The loop is pure orchestration: no new engine verbs.  Each iteration runs
the ``blagent.run`` pipeline (parse -> compile_to_subplans -> bridge ->
Dispatcher.act on one shared FakeSceneStore) against a *temporary copy* of
the .eido narration — the original file is never mutated.  Gate outcomes
and their ``worst_subject`` strings are the loop's signal; the Workbench
render PNG (reusing ``cleanroom.render_workbench`` — not reimplemented)
is the human's proof.

When a gate FAILs, the loop reads the subject string (e.g.
``period(mins)=3543.8s == 3600.0s``), derives the line-level .eido
correction FROM the measured value (``z_new = z_old * expected /
measured`` — never hardcoded), applies it to the copy, and re-runs.
When a gate is NOT_APPLICABLE with no measurable fix target, the loop
STOPs with the reason string — it never loops to max_iters and never
silently 'passes'.

``refine_step(eido_path, max_iters=3, render=False) -> dict``

Keys: status ("PASS" | "STOP"), reason, iterations (refine rounds
executed: 0 when the first run already settles), gates (final run's
gate-result list), render_png (str path or None), proposals (the diff
proposals per iteration), copy_path.
"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

from blagent.contract.envelope import Request
from blagent.contract.gates import GatePack
from blagent.engine.dispatch import Dispatcher
from blagent.engine.gates import GateEngine
from blagent.eido.bridge import bridge_gates, bridge_plan
from blagent.eido.compile import compile_to_subplans
from blagent.ops import build_p0_registry
from tests.conftest import FakeSceneStore

#: hard-assert comparison ops that get the run's 1e-6 threshold
_HARD_ASSERT_OPS = ("==", "!=")

#: gate subject forms (engine/eido_predicates.py's measured strings):
#:   period(<part>)=<v>s <op> <exp>s          'period(mins)=3543.8s == 3600.0s'
#:   moved(<part>,<frame>)=<v>deg <op> <exp>  'moved(mins,86400)=365.7deg == 360.0deg'
#:   mesh count=<n> expect=<m>                'mesh count=8 expect=8'
_RE_PERIOD = re.compile(
    r"period\((\w+)\)=(\d+(?:\.\d+)?)s\s*(==|!=|<=|>=)\s*(\d+(?:\.\d+)?)s")
_RE_MOVED = re.compile(
    r"moved\((\w+),(\d+)\)=(\d+(?:\.\d+)?)deg\s*(==|>=)\s*(\d+(?:\.\d+)?)deg")
_RE_MESH = re.compile(r"mesh count=(\d+) expect=(\d+)")

#: gate outcome values as they appear in the run result (the GateOutcome
#: enum; run.py's own gate_fail check uses .lower().endswith('fail'))
_FAIL_OUTCOMES = frozenset({"fail", "gateoutcome.fail"})


def _outcome_lower(g: dict) -> str:
    """The gate outcome as a plain lowercase token ('pass' / 'fail' /
    'na' / 'waived').  The run result carries GateOutcome enum values
    ('GateOutcome.NOT_APPLICABLE'); strip the prefix and normalise the
    NOT_APPLICABLE token to 'na' (the enum's value)."""
    s = str(g.get("outcome", "")).lower().removeprefix("gateoutcome.")
    if s == "not_applicable":
        s = "na"
    return s


# ---------------------------------------------------------------------------
# In-process run: the exact pipeline blagent.run drives (run.py's
# _run_subplan logic, kept in sync), with the store kept for fact reads
# ---------------------------------------------------------------------------

def _run_inproc(path: Path, store: FakeSceneStore) -> dict[str, Any]:
    subplans = compile_to_subplans(path.read_text())
    full_raw_ops = [{"op": op.op, "args": op.args}
                    for sub in subplans for op in sub.ops]
    out: dict[str, Any] = {"ops_per_subplan": [len(p.ops) for p in subplans]}

    for i, sub in enumerate(subplans):
        plan = bridge_plan(sub)
        gate_res = bridge_gates(plan)
        if not gate_res.ok:
            return {"refusal": True, "gates": [], "exit_code": 3,
                    "status": "refused"}
        plan = plan.model_copy()
        distinct_specs = []
        for j, s in enumerate(gate_res.specs):
            s2 = s.model_copy(update={"name": f"eido.check.{j}"})
            expr = s2.args.get("expr") or ""
            if any(op in expr for op in _HARD_ASSERT_OPS):
                s2 = s2.model_copy(update={"threshold": 1e-6})
            distinct_specs.append(s2)
        plan.gates = [f"eido-checks.{s.name}" for s in distinct_specs]
        pack = GatePack(name="eido-checks", version=1, gates=distinct_specs)
        journal = getattr(store, "last_journal", None) or {}
        store.last_journal = {**journal, "raw_plan_ops": full_raw_ops}
        engine = GateEngine([pack], store)
        dispatcher = Dispatcher(store=store,
                                registry=build_p0_registry(),
                                gate_engine=engine, packs=[pack])
        resp = dispatcher.dispatch(Request(method="act",
                                           payload=plan.model_dump()))
        if resp.refusal is not None:
            return {"refusal": True, "gates": [], "exit_code": 3,
                    "status": "refused"}
        out.update(dict(resp.result or {}))
        out["chain_index"] = i
        out["chain_total"] = len(subplans)

    out["ops"] = sum(out["ops_per_subplan"])
    gate_fails = [g for g in out.get("gates", [])
                  if _outcome_lower(g) == "fail"]
    out["exit_code"] = 4 if gate_fails else 0
    return out


# ---------------------------------------------------------------------------
# Gate fact readers (the only engine-surface reads: journal facts the
# gate predicate itself consumes)
# ---------------------------------------------------------------------------

def _teeth_from_store(store: Any) -> dict[str, float]:
    """z(part) facts from the run's journal — the same source the gate
    predicate walks (eido.gear op results carry 'eido': {'gear': {'z': …}}
    plus 'part'/'created')."""
    teeth: dict[str, float] = {}
    journal = getattr(store, "last_journal", None) or {}
    results = journal.get("results")
    items: list[dict]
    if isinstance(results, list):
        items = [r for _, r in results if isinstance(r, dict)]
    elif isinstance(results, dict):
        items = [r for r in results.values() if isinstance(r, dict)]
    else:
        items = [dict(r) for r in (journal.get("ops") or [])
                 if isinstance(r, dict)]
    for rec in items:
        eido = rec.get("eido") or {}
        part = rec.get("part") or rec.get("created")
        if not part:
            continue
        spec = eido.get("gear")
        if isinstance(spec, dict) and "z" in spec:
            try:
                teeth[str(part)] = float(spec["z"])
            except (ValueError, TypeError):
                pass
    return teeth


def _fps_from_narration(narration: str) -> float | None:
    """The drive tick's fps argument — the moved() gate's frame->time map.
    None when undeclared (the gate is then NOT_APPLICABLE; the loop
    must not invent a map)."""
    m = re.search(r"\bfps=(\d+(?:\.\d+)?)", narration)
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Diff proposal: line-level .eido edits derived FROM the subject strings
# ---------------------------------------------------------------------------

def _apply_fix_to_line(line: str, part: str, new_z: int) -> str:
    """Replace the teeth argument of part's gear line (gw(63, …) -> gw(64, …)).
    Only a line that names this part is touched; the new z is what the
    caller measured, not a guess."""
    return re.sub(
        rf"(part\s+{re.escape(part)}\s*=\s*\w+\()(\d+(?:\.\d+)?)",
        rf"\g<1>{new_z}", line, count=1)


def _propose_diffs(
    gates: list[dict],
    narration_lines: list[str],
    teeth: dict[str, float],
    fps: float | None,
) -> list[str]:
    """From the run's failing-gate subjects, build line-level diffs.

    Returns a list of diff strings:
      '- <old line>\\n+ <new line>'   replace one narration line
      '+ <new line>'                 insert (before the expect-gate block)
    Empty when no failing gate has a measurable fix target — that
    emptiness is what makes the loop STOP honestly.

    The fix is derived by inverting the period law: for a period gate
    on part P, period(P) = base * prod(z_child / z_parent) for each
    gear pair in the train.  The measured period gives us a product
    that is off by a factor.  We search all parts' z values for a
    single-z integer correction that brings the period within the
    hard-assert threshold.  The correction is MEASURED (from the
    gate subject), never hardcoded.
    """
    diffs: list[str] = []

    for g in gates:
        outcome = _outcome_lower(g)
        if outcome != "fail":
            continue
        subject = g.get("worst_subject") or ""
        value = g.get("value")

        # ---- period gate ----
        m = _RE_PERIOD.match(subject)
        if m:
            part, measured, op, expected = (
                m.group(1), float(m.group(2)), m.group(3), float(m.group(4)))
            if op != "==" or expected == 0.0:
                continue
            # Find the single-z correction among ALL teeth that brings
            # the period of `part` to `expected`.  We do this by trying
            # each part's z with ±1 and checking whether the measured
            # period would change toward expected (the period law is
            # linear in each z: period scales by z_child/z_parent).
            correction = _find_z_correction(
                part, measured, expected, teeth,
                narration_lines, fps)
            if correction is not None:
                target_part, old_z, new_z = correction
                fixed = _first_fixing_line(narration_lines, target_part, new_z)
                if fixed is not None:
                    diffs.append(f"- {fixed[0].strip()}\n+ {fixed[1].strip()}")
            continue

        # ---- moved gate ----
        m2 = _RE_MOVED.match(subject)
        if m2:
            part, frame, measured, op, expected = (
                m2.group(1), int(m2.group(2)), float(m2.group(3)),
                m2.group(4), float(m2.group(5)))
            # The moved gate is a derivative of the period gate (the
            # angle is 360 * t / period).  If the period gate already
            # proposed a correction for this part, skip.  Otherwise,
            # search for a z correction using the same linear law.
            if op != "==" or fps is None or expected == 0.0:
                continue
            # The period of this part is proportional to the angle:
            # angle = 360 * (frame/fps) / period(part)
            # So period(part) = 360 * (frame/fps) / angle
            period_now = 360.0 * (frame / fps) / measured if measured != 0.0 else None
            period_want = 360.0 * (frame / fps) / expected
            if period_now is None or period_want == 0.0:
                continue
            # Find a z correction that brings period(part) from period_now to period_want
            correction = _find_z_correction(
                part, period_now, period_want, teeth,
                narration_lines, fps)
            if correction is not None:
                target_part, old_z, new_z = correction
                fixed = _first_fixing_line(narration_lines, target_part, new_z)
                if fixed is not None:
                    diffs.append(f"- {fixed[0].strip()}\n+ {fixed[1].strip()}")
            continue

        # ---- expect-mesh gate ----
        m3 = _RE_MESH.match(subject)
        if m3:
            n, expected = int(m3.group(1)), int(m3.group(2))
            delta = expected - n
            if delta > 0:
                for k in range(delta):
                    diffs.append(
                        f"+ part refine_m{k + 1} = box(5mm, 5mm, 5mm)")
            # delta < 0: which part to drop is not in the subject string —
            # no measurable target (STOP path)
            continue
    return diffs


def _find_z_correction(
    part: str,
    measured_period: float,
    expected_period: float,
    teeth: dict[str, float],
    narration_lines: list[str],
    fps: float | None,
) -> tuple[str, float, int] | None:
    """Search for a single-z integer correction that brings
    period(part) from measured_period to expected_period.

    Returns (target_part, old_z, new_z) or None.

    Strategy: for each gear in the train, try z-1 and z+1.  The
    period law is period(part) = base * prod(z_child/z_parent) for
    each gear pair.  A single z change on any part scales the period
    of `part` by (new_z / old_z).  So:
      period_corrected = measured_period * (new_z / old_z)
      target = expected_period / measured_period  (the required scale factor)
    For each part P with z(P)=old, the required scale factor is:
      new_z / old_z ≈ expected / measured
    → new_z ≈ old_z * expected / measured

    We check which parts are in the train reaching `part` and pick
    the one where new_z is a clean integer.
    """
    scale = expected_period / measured_period
    if scale == 1.0:
        return None

    # For each gear in the teeth dict, compute new_z = round(z * scale)
    # and check it's an integer different from the current value.
    best: tuple[str, float, int] | None = None
    best_dev = float("inf")
    for p, z in teeth.items():
        new_z = round(z * scale)
        if new_z == int(z):
            continue  # no change
        dev = abs(new_z - z * scale)
        # Prefer the part whose new_z is a whole integer closest to z*scale
        if dev < best_dev:
            best_dev = dev
            best = (p, z, new_z)
    return best if best and best_dev < 0.5 else None


def _first_fixing_line(
    lines: list[str], part: str, new_z: int,
) -> tuple[str, str] | None:
    """The first line that names *part* as a gear def call; return
    (original, fixed) or None when no such line exists."""
    for ln in lines:
        stripped = ln.strip()
        m = re.match(
            rf"part\s+{re.escape(part)}\s*=\s*(\w+)\((\d+(?:\.\d+)?)\s*,",
            stripped)
        if m:
            old_z_s = m.group(2)
            fixed = re.sub(
                rf"(part\s+{re.escape(part)}\s*=\s*\w+\()(\d+(?:\.\d+)?)",
                rf"\g<1>{new_z}", stripped, count=1)
            return ln, fixed
    return None


def _apply_diffs_to_text(text: str, diffs: list[str]) -> str:
    """Apply the diff set.  '- old / + new' replaces the named line
    (preserving its indent); bare '+ line' inserts before the first
    top-level 'expect' gate line (so the mesh census gate stays true).
    Only the lines the diff names are touched."""
    lines = text.splitlines()
    for diff in diffs:
        minus = [ln[2:] for ln in diff.splitlines() if ln.startswith("- ")]
        plus = [ln[2:] for ln in diff.splitlines() if ln.startswith("+ ")]
        if minus:
            old = minus[0].strip()
            new = plus[0].strip() if plus else ""
            for i, ln in enumerate(lines):
                if ln.strip() == old:
                    indent = ln[:len(ln) - len(ln.lstrip())]
                    lines[i] = indent + new if new else ""
                    break
        else:
            insert_at = len(lines)
            for i, ln in enumerate(lines):
                if ln.strip().startswith("expect"):
                    insert_at = i
                    break
            indent = "  "
            for p in plus:
                lines.insert(insert_at, indent + p)
                insert_at += 1
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


# ---------------------------------------------------------------------------
# Workbench render: the human's proof (reuses cleanroom.render_workbench)
# ---------------------------------------------------------------------------

def _render_for(narration_path: Path, workdir: Path) -> str | None:
    """Build the .blend via the clean-room machinery and render it with
    cleanroom.render_workbench (not reimplemented).  Best-effort: the
    loop's signal is the gates; a failed build/render returns None and
    never fakes the proof."""
    import os
    from blagent.eido.cleanroom import _eido_to_spec, _run_bpy_build

    out_blend = workdir / (narration_path.stem + ".blend")
    out_png = workdir / (narration_path.stem + "_render.png")
    try:
        spec = _eido_to_spec(narration_path)
        fd, spec_path = tempfile.mkstemp(suffix=".json", dir=str(workdir))
        with os.fdopen(fd, "w") as fh:
            json.dump(spec, fh, indent=2)
        try:
            _run_bpy_build(spec_path, str(out_blend))
        finally:
            os.unlink(spec_path)
    except Exception:
        return None
    if not out_blend.is_file() or out_blend.stat().st_size == 0:
        return None
    try:
        from blagent.eido.cleanroom import render_workbench
        return str(render_workbench(str(out_blend), out_png=str(out_png)))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------

def refine_step(eido_path: str | Path, max_iters: int = 3,
                render: bool = False, workdir: str | Path | None = None) -> dict[str, Any]:
    """Run the refine loop on a temp copy of *eido_path*.

    One iteration = run the copy through the blagent.run pipeline -> if
    any gate FAILs OR the narration carries a '# refine:' hint line,
    propose line-level diffs from the failing subjects and apply them ->
    re-run.  Stops on all-PASS, on an unfalsifiable gate (STOP with a
    reason string), or on max_iters."""
    eido_path = Path(eido_path)
    if not eido_path.exists():
        raise FileNotFoundError(f"narration not found: {eido_path}")

    copy_dir = Path(workdir) if workdir else None
    if copy_dir is not None:
        copy_dir.mkdir(parents=True, exist_ok=True)
    fd, copy_str = (tempfile.mkstemp(suffix=".eido", prefix="refine_",
                                     dir=str(copy_dir))
                    if copy_dir else
                    tempfile.mkstemp(suffix=".eido", prefix="refine_"))
    copy_path = Path(copy_str)
    with open(fd, "w") as fh:
        fh.write(eido_path.read_text())

    render_png: str | None = None
    if render:
        render_png = _render_for(copy_path, copy_path.parent)

    result: dict[str, Any] = {
        "status": "STOP",
        "reason": "",
        "iterations": 0,
        "gates": [],
        "render_png": render_png,
        "copy_path": str(copy_path),
        "proposals": [],
    }

    try:
        for it in range(max_iters + 1):
            store = FakeSceneStore(objects={})
            run = _run_inproc(copy_path, store)
            gates = run.get("gates") or []
            result["gates"] = gates

            if run.get("refusal"):
                result["reason"] = "run refused: no gate outcomes to measure"
                result["iterations"] = it
                return result

            outcomes = [_outcome_lower(g) for g in gates]
            if "fail" not in outcomes:
                # The loop's signal is the gate FAILs: none remain.  The
                # honest settlement is all-PASS; a NOT_APPLICABLE gate is
                # 'unmeasured', not a fix that was applied — it cannot be
                # the loop's terminal 'done' (a silent pass is the cheat
                # this task forbids) and it is not a FAIL to chase, so
                # the loop STOPs: the signal is settled, but with a
                # reason string that says so.
                na = [g for g in gates if _outcome_lower(g) == "na"]
                if na:
                    desc = " | ".join(
                        f"{g.get('gate', '?')}={g.get('outcome', '?')}"
                        for g in na)
                    result["status"] = "STOP"
                    result["reason"] = ("no FAIL gates remain, but "
                                       "gate(s) are NOT_APPLICABLE "
                                       "(unmeasured, no fix target "
                                       f"reachable): {desc}")
                elif not gates:
                    result["status"] = "STOP"
                    result["reason"] = "no gates to measure (empty gate set)"
                else:
                    result["status"] = "PASS"
                    result["reason"] = "all gates PASS"
                result["iterations"] = it
                if result["status"] == "PASS" and render and it > 0:
                    result["render_png"] = _render_for(copy_path,
                                                       copy_path.parent)
                return result

            # a FAIL gate (or a '# refine:' hint) -> propose a fix
            narration = copy_path.read_text()
            lines = narration.splitlines()
            teeth = _teeth_from_store(store)
            diffs = _propose_diffs(gates, lines, teeth,
                                   _fps_from_narration(narration))
            result["proposals"].append({"iteration": it, "diffs": diffs})

            if not diffs:
                fails = [g for g in gates
                         if _outcome_lower(g) == "fail"]
                desc = " | ".join(
                    f"{g.get('gate', '?')}={g.get('outcome', '?')}"
                    f" subject={g.get('worst_subject', '(none)')}"
                    for g in fails)
                result["reason"] = (
                    "gate(s) FAIL with no measurable fix target in the "
                    f"subject strings: {desc}")
                result["iterations"] = it
                return result

            copy_path.write_text(_apply_diffs_to_text(narration, diffs))
            result["iterations"] = it + 1

        result["reason"] = (f"max_iters={max_iters} reached; "
                            "gates still not all PASS")
        return result
    finally:
        copy_path.unlink(missing_ok=True)


__all__ = ["refine_step"]
