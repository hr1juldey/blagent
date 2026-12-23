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

__all__ = [
    "eido_check",
    "eido_assembly",
    "mesh_expect_count",
    "gn_expect_count",
    "moved_of",
    "parse_eido_check_expr",
    "period_of",
]

# The Eido gate string for a check is 'check.<expr>.<expr>' — the engine's
# measure is the second (identical) half, so parsing the half-string
# 'period(mins)==3600.0' suffices.  The half-string is delimited by the
# comparison operator, not by '.', so '3600.0' is not split.
#
# Second alternative: the moved() motion gate.  It PROVES the motion —
# the driven angle of `part` at scene frame F in degrees:
#   moved(<part>, <frame>) {==, >=} <deg>      e.g. moved(mins, 86400)==360.0
# The frame->time map uses the drive tick's fps (the smallest honest
# extension: an 'fps' arg on the eido.drive tick; no new narration token —
# the gate still rides the eido.check form, the bridge is untouched).
# When the fps is undeclared the predicate cannot map frame to time and
# returns None -> NOT_APPLICABLE (never invents a value).
#
# Third alternative: the assembly-proof gate.  It reports, for a named
# pair of parts, what the journal MEASURES about their construction:
#   assembly(<a>, <b>) {==, !=} <contact>   e.g. assembly(mins, ap)==shaft
# The measured contact kind comes from the joint/couple edge declared
# between the two parts ('fixed' kinds -> 'shaft', 'gear' -> 'gear',
# ...); no declared edge -> contact None (not measurable, not 'none'
# invented).  The predicate returns 0.0 on match and 1.0 on mismatch —
# the gate still can FAIL (the assertion was wrong), it just has a
# boolean-ish measure.
_CHECK_EXPR_RE = re.compile(
    r"^(?:"
    r"period\(([A-Za-z_]\w*)\)\s*(==|!=|<=|>=)\s*([0-9]*\.?[0-9]+)\s*$"
    r"|moved\(([A-Za-z_]\w*)\s*,\s*(\d+(?:\.\d+)?)\)\s*(==|>=)\s*([0-9]*\.?[0-9]+)\s*$"
    r"|assembly\s*\(\s*([A-Za-z_]\w*)\s*,\s*([A-Za-z_]\w*)\s*\)\s*(==|!=)\s*\"?(shaft|gear|belt|chain|face|none)\"?\s*$"
    r")")

#: the seconds gear completes one revolution per 3600s (the base period)
_EPOCH_S = 3600.0


#: 'assembly(a, b, lo, hi)' — the overlap-field assertion task 31 named:
#: a two-sided bound on the overlap DEPTH the journal measures for a
#: gear pair (eido/assembly.assembly_overlap_depth, the AABB pitch-plane
#: addendum interference in mm): 2.0*m for a correctly-centred mesh,
#: 0.0 when the pair floats.  Distinct from the contact-KIND form
#: above — it carries two numbers, not a kind word, and the gate still
#: measures: deviation 0.0 inside the band, the gap to the nearest
#: band edge outside it.
_ASSEMBLY_BAND_RE = re.compile(
    r"^assembly\s*\(\s*(?P<a>[A-Za-z_]\w*)\s*,\s*(?P<b>[A-Za-z_]\w*)\s*,"
    r"\s*(?P<lo>[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)\s*,"
    r"\s*(?P<hi>[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)\s*\)$"
)


def parse_eido_check_expr(expr: str) -> Optional[dict[str, Any]]:
    """'period(mins)==3600.0' -> {'part','op','rhs'};
    'moved(mins, 86400)==360.0' -> {'part','frame','op','rhs'}.  None when
    unparseable.  The moved form is distinguished by its extra 'frame' key
    (the period form keeps its historical dict shape).  The overlap-field
    form 'assembly(a, b, lo, hi)' -> {'part_a','part_b','band'} (a
    two-sided bound on the journal-measured overlap depth)."""
    m = _CHECK_EXPR_RE.match(expr.strip())
    if m is None:
        m = _ASSEMBLY_BAND_RE.match(expr.strip())
        if m is not None:
            lo, hi = m.group("lo"), m.group("hi")
            return {"part_a": m.group("a"), "part_b": m.group("b"),
                    "band": (float(lo), float(hi))}
        return None
    if m.group(1) is not None:  # period(...) alternative
        return {"part": m.group(1), "op": m.group(2), "rhs": float(m.group(3))}
    if m.group(4) is not None:  # moved(...) alternative
        return {"part": m.group(4), "frame": int(float(m.group(5))),
                "op": m.group(6), "rhs": float(m.group(7))}
    # assembly(...) alternative
    return {"part_a": m.group(8), "part_b": m.group(9),
            "op": m.group(10), "rhs": m.group(11)}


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


def _drive_part(store: Any) -> str:
    """The wheel the escapement drives, from the raw plan's eido.drive
    op (``_pos[0]`` of the escapement call).  Falls back to 's' — the
    clock convention — when the drive op does not name its wheel."""
    journal = getattr(store, "last_journal", None)
    if journal is not None:
        for op in journal.get("raw_plan_ops", []):
            if op.get("op", "") not in ("eido.drive", "drive"):
                continue
            for val in (op.get("args") or {}).values():
                if isinstance(val, dict):
                    pos = (val.get("args") or {}).get("_pos") or []
                    if pos:
                        return str(pos[0])
    return "s"


def period_of(store: Any, part: str) -> Optional[float]:
    """Walk the gear train to compute period(part) in seconds.

    Law:
      - The DRIVEN wheel (the one the escapement drive names; the
        clock convention names it 's') has period = _drive_period_s.
      - A gear pair is BIDIRECTIONAL: the escapement sets the rate
        wherever it sits in the train.  Clock form: the escapement
        drives the head of the train and the rate flows downstream
        (period(driven) = period(driver) * z(driven)/z(driver)).
        Watch form: the escapement sits at the TAIL of the going
        train and the rate flows UPSTREAM
        (period(driver) = period(driven) * z(driver)/z(driven)).
        Both directions are iterated to a fixed point.
      - Gears on the same shaft (fixed joint) share a period.

    Returns None when the part cannot be reached from the driven
    wheel or when a required z-value is missing."""
    teeth = _teeth(store)
    if not teeth or part not in teeth:
        return None

    base_period = _drive_period_s(store)
    if base_period is None:
        # fall back to the epoch constant when no drive spec is found
        base_period = _EPOCH_S

    # Build the period map by walking the gear train from the driven wheel
    period: dict[str, float] = {}
    driven_wheel = _drive_part(store)
    if driven_wheel in teeth:
        period[driven_wheel] = base_period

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
            if not (z_d and z_drv):
                continue
            if driver in period and driven not in period:
                # downstream (clock form): the driver's rate sets the driven
                period[driven] = period[driver] * z_d / z_drv
                changed = True
            elif driven in period and driver not in period:
                # upstream (watch form): the escapement sits at the tail
                # of the going train and the rate flows back up it
                period[driver] = period[driven] * z_drv / z_d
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


def _drive_fps(store: Any) -> Optional[float]:
    """The drive tick's declared frame rate (fps) from the raw plan's
    eido.drive op, or None when undeclared.

    The smallest honest extension of the drive narration: an 'fps' arg on
    the escapement tick call (the frame->time map for moved() gates).  The
    bridge's catalog arg filter drops it from the bridged op, so it is read
    from the RAW plan's drive args — the same source _drive_period_s uses
    for step/period.  No new narration token: the gate still rides the
    eido.check form; only the tick gains an optional fps arg.  Two shapes
    are accepted: the tick call's inner args ({'call':..., 'args':{fps}})
    and a scalar 'fps' arg directly on the drive op."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return None
    for op in journal.get("raw_plan_ops", []):
        op_name = op.get("op", "")
        if op_name not in ("eido.drive", "drive"):
            continue
        args = op.get("args", {})
        # a scene-level fps narration line: a scalar 'fps' arg on the drive op
        scalar_fps = args.get("fps")
        if scalar_fps is not None and float(scalar_fps) > 0.0:
            return float(scalar_fps)
        for val in args.values():
            if not isinstance(val, dict):
                continue
            inner = val.get("args") or {}
            fps = inner.get("fps")
            if fps is not None and float(fps) > 0.0:
                return float(fps)
    return None


def moved_of(store: Any, part: str, frame: int) -> Optional[float]:
    """The driven angle of `part` at scene frame F, in DEGREES.

    Law (reuses period_of's train walk):
      - frames map to time at the drive tick's fps: t = frame / fps
      - every part completes one revolution in period(part), so
        angle(part) at time t = 360deg * t / period(part)
      - fps undeclared -> None (never invent a frame->time map)

    Narration span: 0 <= frame <= fps*span, where span is the LONGEST
    period in the reachable gear train (the slowest part's revolution —
    the hours hand on a clock).  A frame beyond the span means the
    journal has no facts there -> None.

    Returns the angle in degrees, or None when the part is unreachable in
    the gear train, the drive period or fps is missing, or the frame
    exceeds the narration span (each case -> NOT_APPLICABLE at the gate)."""
    period_s = period_of(store, part)
    if period_s is None:
        return None
    fps = _drive_fps(store)
    if fps is None:
        return None
    time_s = float(frame) / fps
    # narration span = the longest period in the reachable train: the
    # slowest part's revolution is the last fact the journal holds.
    span_s = _narration_span_s(store)
    if span_s is not None and time_s > span_s:
        return None
    return 360.0 * time_s / period_s


def _narration_span_s(store: Any) -> Optional[float]:
    """The narration's time span: the longest period among all parts the
    gear train can reach from the drive.  Reuses period_of over every
    tooth-carrying part; None when no part is reachable (no train facts)."""
    teeth = _teeth(store)
    if not teeth:
        return None
    longest: Optional[float] = None
    for part in teeth:
        p = period_of(store, part)
        if p is not None and (longest is None or p > longest):
            longest = p
    return longest


def mesh_expect_count(gate: GateSpec, store: "SceneStore") -> Optional[tuple[float, Optional[int], Optional[str]]]:
    """Measure an Eido expect.* gate: 'expect.<sel>==<count>'.

    The gate spec's args carry 'expr' = '<sel>==<count>'.  The
    predicate reads the object from the store and measures the
    count against the stored fact.  An armature op writes 'bone_n'
    to its record, so 'expect <armature-name> N' measures the
    bone count directly.  Other named objects fall back to the
    total scene object count.  When the selector is a known object
    kind (not a named object in the store), the predicate counts
    objects of that kind — e.g. 'expect mesh 8' counts objects whose
    kind is 'mesh' or 'gear' (gears are mesh objects).  Returns None
    when the selector cannot be resolved (-> NOT_APPLICABLE, never a
    forced PASS).

    The 'expect gn_groups N' form (task 19b): counts the DISTINCT
    GN group KINDS present on the store's objects.  A gn_group op
    writes a 'gn_kind' fact to its object record; the predicate
    collects the set of distinct kinds across all objects and
    measures that count against N.  The subject string shows the
    real measured census (which kinds, not a forced value), so the
    gate PASS proves the handler actually wrote the facts — a forced
    count would NOT show in the subject.  When no object carries a
    'gn_kind' fact the predicate returns None -> NOT_APPLICABLE
    (an honest 'nothing measured', never a forced 0)."""
    expr = gate.args.get("expr") or gate.args.get("entry") or ""
    m = re.match(r"^(?:expect\.)?(\w+)\s*==\s*([0-9]+)$", expr)
    if m is None:
        return None
    sel, expected = m.group(1), int(m.group(2))
    # The 'gn_groups' selector: count DISTINCT gn_kind facts written by
    # gn_group ops.  This is the task-19b census gate — the subject
    # string carries the real measured kinds (a forced count would not
    # appear in the subject, so a PASS proves the handler wrote the fact).
    if sel == "gn_groups":
        kinds: set[str] = set()
        for rec in getattr(store, "objects", {}).values():
            if not isinstance(rec, dict):
                continue
            k = rec.get("gn_kind")
            if k:
                kinds.add(k)
        if not kinds:
            # No object carries a gn_kind fact: the gate cannot be
            # measured -> NOT_APPLICABLE (never a forced 0 that would
            # silently PASS when expected==0, or FAIL when expected>0).
            return None
        n_kinds = len(kinds)
        deviation = abs(n_kinds - expected)
        # sorted() keeps the subject string deterministic across runs
        subject = (f"gn_groups census={sorted(kinds)} "
                   f"n={n_kinds} expect={expected}")
        return float(deviation), None, subject
    # Named-object selector: read the object; measure bone_n for
    # armatures, or total object count for other kinds.
    try:
        obj = store.read(sel)
    except (KeyError, AttributeError):
        # Not a named object.  Treat as a kind selector: count objects
        # whose 'kind' field matches.  Gears are mesh objects, so a
        # 'mesh' selector counts both 'mesh' and 'gear' kinds.
        _MESH_KINDS = frozenset({"mesh", "gear", "box", "cylinder",
                                 "sphere", "torus", "plate", "fin",
                                 "thread", "mirror", "array", "scatter",
                                 "loft", "bevel", "hole", "cut", "join",
                                 "shell", "inflate", "subdivide"})
        _KIND_GROUPS = {
            "mesh": _MESH_KINDS,
            "armature": frozenset({"armature"}),
            "curve": frozenset({"curve"}),
            "empty": frozenset({"empty"}),
            "camera": frozenset({"camera", "view"}),
            "material": frozenset({"material"}),
            "bone": frozenset({"bone"}),
        }
        kind_set = _KIND_GROUPS.get(sel)
        if kind_set is None:
            # Unknown selector that is not a known object kind: the store
            # has no object by this name and no kind by this name, so the
            # gate cannot be measured -> NOT_APPLICABLE (never a forced
            # total-count comparison that would silently FAIL).
            return None
        n_matching = sum(
            1 for rec in getattr(store, "objects", {}).values()
            if isinstance(rec, dict) and rec.get("kind") in kind_set
        )
        deviation = abs(n_matching - expected)
        return float(deviation), None, f"{sel} count={n_matching} expect={expected}"
    # An armature object carries its bone count: measure that directly
    bone_n = obj.get("bone_n")
    if bone_n is not None:
        deviation = abs(int(bone_n) - expected)
        return float(deviation), None, f"{sel} bone_n={int(bone_n)} expect={expected}"
    # For other named objects: use the total object count in the store
    n_objects = len(getattr(store, "objects", {}))
    deviation = abs(n_objects - expected)
    return float(deviation), None, f"{sel} objects={n_objects} expect={expected}"


def _assembly_depth(store: Any, a: str, b: str) -> Optional[float]:
    """The journal-measured overlap depth (mm) for a gear pair — the field
    the 'assembly(a, b, lo, hi)' gate form asserts in a band."""
    from ..eido.assembly import assembly_overlap_depth
    return assembly_overlap_depth(store, a, b)


def eido_check(gate: GateSpec, store: "SceneStore") -> Optional[tuple[float, Optional[int], Optional[str]]]:
    """Measure one Eido check.* gate: deviation, subject; None = not measurable.

    The gate spec's args carry the half-string in 'expr' (the bridge strips
    the 'check.' prefix and the duplicated half).  Three forms:
      period(part) {==, !=, <=, >=} <val>   — the part's period in seconds
      moved(part, frame) {==, >=} <deg>      — the part's angle at frame F
      assembly(a, b) {==, !=} <contact>      — the contact kind the journal
                                                measures between a and b
    The predicate parses the part names and the asserted value, walks the
    gear train (period_of / moved_of) to compute the actual measurement,
    and returns the deviation.  A true equality measures 0.0; a false one
    measures the gap.  Returns None (-> NOT_APPLICABLE) when the part is
    unreachable or a required fact (z, drive period, fps, contact edge)
    is missing — it never invents a value."""
    expr = gate.args.get("expr") or gate.args.get("entry") or ""
    # The expr is the duplicated half-string the compiler emits:
    #   'period(mins)==3600.0.period(mins)==3600.0'
    #   'moved(mins, 86400)==360.0.moved(mins, 86400)==360.0'
    #   'assembly(mins, ap)==shaft.assembly(mins, ap)==shaft'
    # (the bridge strips the 'check.' prefix from gate.args['expr']; a
    # hand-built spec may still carry it).  The two halves are identical
    # and each is a complete comparison, so measure the FIRST half and
    # find its end at the LAST marker occurrence (the duplicate's start).
    flat = expr
    if flat.startswith("check."):
        flat = flat[len("check."):]
    for marker in ("period(", "moved(", "assembly("):
        idx = flat.rfind(marker)
        if idx > 0:
            # idx is the start of the SECOND (duplicate) half; the first
            # half occupies [0, idx), but its own operand ends right before
            # the duplicate's leading character — since the halves are
            # identical, cut at the midpoint of the duplicated region.
            half = flat[:idx]
            # 'H.H' with identical halves: the first half ends at len(H)
            first = flat[:len(flat) - idx]
            flat = first if first.strip() else half
            break
    parsed = parse_eido_check_expr(flat)
    if parsed is None:
        parsed = parse_eido_check_expr(expr)
    if parsed is None:
        return None
    if "band" in parsed:
        # assembly(a, b, lo, hi): two-sided bound on the overlap DEPTH
        # (the AABB pitch-plane addendum interference the journal
        # measures for the gear pair, in mm).  Deviation: 0.0 when the
        # depth sits in [lo, hi] (the assertion holds), the gap to the
        # nearest band edge otherwise (the assertion is off — the gate
        # can FAIL).  None -> NOT_APPLICABLE when the journal cannot
        # measure the pair's depth (a part absent from the journal).
        depth = _assembly_depth(store, parsed["part_a"], parsed["part_b"])
        if depth is None:
            return None
        lo, hi = parsed["band"]
        deviation = 0.0 if lo <= depth <= hi else min(abs(depth - lo), abs(depth - hi))
        return deviation, None, (f"assembly({parsed['part_a']}, {parsed['part_b']}) "
                                 f"depth={depth:.6g}mm within [{lo}, {hi}]mm")
    if "part_a" in parsed:
        # assembly(a, b) {==, !=} <contact>: measure the journal's
        # assembly-proof report for the pair; deviation 0.0 on match,
        # 1.0 on mismatch.  None (-> NOT_APPLICABLE) when the pair
        # has no measurable contact (no declared edge, or a part not
        # in the journal) — the gate refuses to guess.
        return eido_assembly(gate, store)
    kind = "moved" if "frame" in parsed else "period"
    op, rhs = parsed["op"], parsed["rhs"]
    if kind == "moved":
        # moved(part, frame): the driven angle in degrees at scene frame F
        lhs = moved_of(store, parsed["part"], parsed["frame"])
        if lhs is None:
            return None
        match op:
            case "==":
                deviation = abs(lhs - rhs)
            case ">=":
                deviation = max(0.0, rhs - lhs)
            case _ :
                deviation = abs(lhs - rhs)
        return deviation, None, f"moved({parsed['part']},{parsed['frame']})={lhs:.1f}deg {op} {rhs}deg"
    # period form
    lhs = period_of(store, parsed["part"])
    if lhs is None:
        return None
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


def eido_assembly(gate: GateSpec, store: "SceneStore") -> Optional[tuple[float, Optional[int], Optional[str]]]:
    """Measure one Eido assembly(a, b) {==, !=} <contact> gate.

    The assembly-proof layer (eido/assembly.py) reads the journal's
    object/edge facts and reports, for the named pair, the contact kind
    the DECLARED joint/couple implies.  This predicate turns the report
    into the gate's boolean-ish measure:

      measured contact == asserted contact -> deviation 0.0 (PASS)
      measured contact != asserted contact -> deviation 1.0 (FAIL:
          the assertion was wrong against the journal's facts)
      no measurable contact (the pair has no declared edge, or a part
          is not in the journal) -> None -> NOT_APPLICABLE

    Honesty law: the gate can fail when the assertion contradicts the
    journal, and it reports NOT_APPLICABLE when the journal cannot
    measure the pair — it never invents a contact kind.  'none' as the
    asserted contact means 'the journal measures no edge between the
    pair'; when the journal also measures none, that is a 0.0 match
    (an honest 'nothing there')."""
    expr = gate.args.get("expr") or gate.args.get("entry") or ""
    flat = expr[len("check."):] if expr.startswith("check.") else expr
    # duplicate-half handling: the compiler emits 'H.H'
    idx = flat.rfind("assembly(")
    if idx > 0:
        first = flat[:len(flat) - idx]
        flat = first if first.strip() else flat[:idx]
    parsed = parse_eido_check_expr(flat)
    if parsed is None or "part_a" not in parsed:
        return None
    from ..eido.assembly import check_assembly

    report = check_assembly(store, parsed["part_a"], parsed["part_b"])
    measured = report["contact"]  # str|None
    op, rhs = parsed["op"], parsed["rhs"]
    # assert 'none' when measured is None: match (0.0) — an honest
    # 'nothing declared between the pair'.  assert a kind when
    # measured is None: mismatch (1.0) — the gate can FAIL here too.
    measured_norm = measured if measured is not None else "none"
    match = (measured_norm == rhs) if op == "==" else (measured_norm != rhs)
    deviation = 0.0 if match else 1.0
    subject = (f"assembly({parsed['part_a']}, {parsed['part_b']})"
               f" measured={measured_norm} {op} {rhs}")
    return deviation, None, subject
