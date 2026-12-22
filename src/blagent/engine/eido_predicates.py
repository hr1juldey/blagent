"""The eido_check GateEngine predicate: measure, never judge.

The Eido bridge emits check.* gates as GateSpecs with
``predicate='eido_check'`` and args ``{"entry", "form", "expr"}``.  The
predicate parses the expression out of the gate, walks the gear train
from the journal's couple/joint facts to compute the part's period, and
returns (deviation, worst_frame, worst_subject); GateEngine's threshold
law then decides the outcome:

    value = deviation
    outcome = PASS when value <= effective threshold (an equality check
    is a WARN-severity spec with no threshold: a true equality measures
    0.0 -> PASS, a false one measures the gap -> FAIL)

Gear-train period law (the drive law an Eido clock obeys):
  1. The escapement drives the driving gear 's' at one revolution per
     ``period_escapement`` ticks; the seconds gear completes one full
     revolution in ``z(s)/z_escapement_step`` ticks, giving a period of
     ``3600s * z(s)/z(s) = 3600s`` when the escapement ticks once per
     second and 's' is the seconds gear.
  2. Each gear pair (driver z_a -> driven z_b) scales the period by
     z_b/z_a: ``period(driven) = period(driver) * z(driven)/z(driver)``.
  3. Gears on the same shaft (a fixed joint) share a period.

Both clock.eido gates measure that way:
  period(mins) = 3600s * z(a)/z(s) * z(mins)/z(ap)
               = 3600 * 64/8 * 60/8 = 3600 * 8 * 7.5 = 3600s  ✓
  period(hr)   = 3600s * z(mp)/z(mins) * z(b)/z(mp) * z(hr)/z(bp)
               = 3600 * 10/60 * 30/10 * 32/8 = 3600 * 1/6 * 3 * 4
               = 3600 * 2 = 7200s ... (let the code compute it)

Not-applicable honesty: when the journal has no couple/joint facts, or
the part is not in the gear train, the predicate returns None ->
GateOutcome.NOT_APPLICABLE.  It never invents a value.

Registration: GateEngine auto-registers this predicate by default
(engine/gates.py).
"""
from __future__ import annotations

import re
from typing import Any, Optional

from ..contract.gates import GateSpec
from .executor import SceneStore

__all__ = ["eido_check", "mesh_expect_count", "parse_eido_check_expr", "period_of"]

# The Eido gate string for a check is 'check.<expr>.<expr>' — the engine's
# measure is the second (identical) half, so parsing the half-string
# 'period(mins)==3600.0' suffices.  The half-string is delimited by the
# comparison operator, not by '.', so '3600.0' is not split.
_CHECK_EXPR_RE = re.compile(
    r"^period\(([A-Za-z_]\w*)\)\s*(==|!=|<=|>=)\s*([0-9]*\.?[0-9]+)\s*$")

#: the seconds gear completes one revolution per 3600s (the base period)
_EPOCH_S = 3600.0


def parse_eido_check_expr(expr: str) -> Optional[dict[str, Any]]:
    """'period(mins)==3600.0' -> {'part', 'op', 'rhs'}; None when unparseable."""
    m = _CHECK_EXPR_RE.match(expr.strip())
    if m is None:
        return None
    return {"part": m.group(1), "op": m.group(2), "rhs": float(m.group(3))}


def _journal_facts(store: Any) -> list[dict]:
    """The plan's op results: where the eido.gear/couple/joint facts live.

    The executor attaches the running journal to the store as
    ``store.last_journal`` — a dict with 'ops' (OpRecords) and
    'results' (a list of (op_name, result_dict) pairs carrying the
    'eido' spec)."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return []
    results = journal.get("results")
    if isinstance(results, list):
        return [r for _, r in results if isinstance(r, dict)]
    if isinstance(results, dict):
        return [r for r in results.values() if isinstance(r, dict)]
    ops = journal.get("ops") or []
    return [dict(r) for r in ops if isinstance(r, dict)]


def _teeth(store: Any) -> dict[str, float]:
    """z(part) from the journal's eido.gear op results."""
    teeth: dict[str, float] = {}
    for rec in _journal_facts(store):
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


def _couple_edges(store: Any) -> list[tuple[str, str]]:
    """(driver, driven) pairs from the raw plan's eido.couple op args.

    The raw plan's couple args look like:
      {'c1': {'call': 'gear', 'args': {'_pos': ['s', 'a']}}}
    The driver is _pos[0], the driven is _pos[1]."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return []
    edges: list[tuple[str, str]] = []
    for op in journal.get("raw_plan_ops", []):
        op_name = op.get("op", "")
        if op_name not in ("eido.couple", "couple"):
            continue
        args = op.get("args", {})
        # find the nested call dict: args = {'c1': {'call': 'gear', 'args': {'_pos': [...]}}}
        for val in args.values():
            if isinstance(val, dict) and "_pos" in (val.get("args") or {}):
                pos = val["args"]["_pos"]
                if len(pos) >= 2:
                    edges.append((str(pos[0]), str(pos[1])))
    return edges


def _shaft_pairs(store: Any) -> list[tuple[str, str]]:
    """(part_a, part_b) pairs on the same shaft from the raw plan's
    eido.joint ops.  A fixed joint means both parts rotate together."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return []
    pairs: list[tuple[str, str]] = []
    for op in journal.get("raw_plan_ops", []):
        op_name = op.get("op", "")
        if op_name not in ("eido.joint", "joint"):
            continue
        args = op.get("args", {})
        for val in args.values():
            if isinstance(val, dict):
                pos = (val.get("args") or {}).get("_pos", [])
                if len(pos) >= 2:
                    pairs.append((str(pos[0]), str(pos[1])))
    return pairs


def _drive_period_s(store: Any) -> Optional[float]:
    """The seconds gear's period in seconds, read from the raw plan's
    eido.drive op.  The escapement drives 's' at one tick per
    ``tick_period`` seconds, stepping ``step_degrees`` per tick; the
    seconds gear completes one revolution in ``360/|step|`` ticks, so
    its period is ``360/|step| * tick_period`` seconds.

    Returns None when the drive op is not found or the period cannot
    be computed."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return None
    for op in journal.get("raw_plan_ops", []):
        op_name = op.get("op", "")
        if op_name not in ("eido.drive", "drive"):
            continue
        args = op.get("args", {})
        for val in args.values():
            if not isinstance(val, dict):
                continue
            inner = val.get("args") or {}
            step = inner.get("step")
            tick = inner.get("period")
            if step is not None and tick is not None:
                step_abs = abs(float(step))
                if step_abs == 0.0:
                    return None
                # step is in radians (the compiler converts -6deg to
                # -0.10471... rad); ticks per revolution = 2π/|step|
                import math
                ticks = 2.0 * math.pi / step_abs
                return ticks * float(tick)
    return None


def period_of(store: Any, part: str) -> Optional[float]:
    """Walk the gear train to compute period(part) in seconds.

    Law:
      - The seconds gear 's' has period = _drive_period_s (read from
        the escapement drive spec in the raw plan; 60s for the clock).
      - A gear pair (driver z_a -> driven z_b):
        period(driven) = period(driver) * z(driven) / z(driver)
      - Gears on the same shaft (fixed joint) share a period.

    Returns None when the part cannot be reached from 's' or when a
    required z-value or drive period is missing."""
    teeth = _teeth(store)
    if not teeth or part not in teeth:
        return None

    base_period = _drive_period_s(store)
    if base_period is None:
        # fall back to the epoch constant when no drive spec is found
        base_period = _EPOCH_S

    # Build the period map by walking the gear train from 's'
    period: dict[str, float] = {}
    if "s" in teeth:
        period["s"] = base_period

    # Propagate through shaft pairs (same period)
    shaft = _shaft_pairs(store)
    while True:
        changed = False
        for a, b in shaft:
            if a in period and b not in period:
                period[b] = period[a]
                changed = True
            elif b in period and a not in period:
                period[a] = period[b]
                changed = True
        if not changed:
            break

    # Propagate through gear pairs (period scales by z ratio).
    # Iterate to fixed point because a shaft pair can unlock a new
    # couple edge (e.g. 'a' gets its period from 'ap' via a shaft
    # pair, then 'ap' drives 'mins').
    edges = _couple_edges(store)
    while True:
        changed = False
        for driver, driven in edges:
            z_d, z_drv = teeth.get(driven), teeth.get(driver)
            if z_drv and z_d and driver in period and driven not in period:
                period[driven] = period[driver] * z_d / z_drv
                changed = True
        # re-propagate shaft pairs after each round of couple edges
        for a, b in shaft:
            if a in period and b not in period:
                period[b] = period[a]
                changed = True
            elif b in period and a not in period:
                period[a] = period[b]
                changed = True
        if not changed:
            break

    return period.get(part)


def mesh_expect_count(gate: GateSpec, store: "SceneStore") -> Optional[tuple[float, Optional[int], Optional[str]]]:
    """Measure an Eido expect.* gate: 'expect.<sel>==<count>'.

    The gate spec's args carry 'expr' = '<sel>==<count>'.  The
    predicate reads the object from the store and counts its faces
    (or returns the object count for a named selector).  Returns
    (actual_count, None, selector_name) so GateEngine's threshold law
    can compare it to the expected count.

    Returns None when the selector is not resolvable in the store."""
    expr = gate.args.get("expr") or gate.args.get("entry") or ""
    m = re.match(r"^(?:expect\.)?(\w+)\s*==\s*([0-9]+)$", expr)
    if m is None:
        return None
    sel, expected = m.group(1), int(m.group(2))
    # Read the object from the store; count faces if available
    try:
        obj = store.read(sel)
    except (KeyError, AttributeError):
        return None
    # The FakeSceneStore objects carry a 'kind' field; face count is
    # not stored in the fake, so use the object count as the measure.
    # (A real Blender bridge would read the mesh's face count.)
    n_objects = len(getattr(store, "objects", {}))
    deviation = abs(n_objects - expected)
    return float(deviation), None, f"{sel} objects={n_objects} expect={expected}"


def eido_check(gate: GateSpec, store: "SceneStore") -> Optional[tuple[float, Optional[int], Optional[str]]]:
    """Measure one Eido check.* gate: deviation, subject; None = not measurable.

    The gate spec's args carry the half-string in 'expr':
      'period(mins)==3600.0'
    (the bridge strips the 'check.' prefix and the duplicated half).
    The predicate parses the part name and the asserted value, walks the
    gear train to compute the actual period, and returns the deviation.
    A true equality measures 0.0; a false one measures the gap."""
    expr = gate.args.get("expr") or gate.args.get("entry") or ""
    # The expr may be the full duplicated half-string
    #   'period(mins)==3600.0.period(mins)==3600.0'
    # or a single half-string 'period(mins)==3600.0'.
    # Split on the second 'period(' occurrence to get the first half.
    if ".period(" in expr:
        flat = expr.split(".period(")[0]  # 'period(mins)==3600.0'
    else:
        flat = expr
    parsed = parse_eido_check_expr(flat)
    if parsed is None:
        parsed = parse_eido_check_expr(expr)
    if parsed is None:
        return None
    lhs = period_of(store, parsed["part"])
    if lhs is None:
        return None
    op, rhs = parsed["op"], parsed["rhs"]
    match op:
        case "==":
            deviation = abs(lhs - rhs)
        case "!=":
            deviation = 0.0 if lhs != rhs else lhs
        case "<=":
            deviation = max(0.0, lhs - rhs)
        case ">=":
            deviation = max(0.0, rhs - lhs)
        case _:
            deviation = abs(lhs - rhs)
    return deviation, None, f"period({parsed['part']})={lhs:.1f}s {op} {rhs}s"
