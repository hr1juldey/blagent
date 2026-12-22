"""The assembly-proof layer: overlap / float / contact for a named pair of parts.

The clock story's missing third leg: the ratios are proved (period gate),
the motion is proved (moved gate), and now the ASSEMBLY is proved — from
MEASUREMENTS in the plan journal, never from design math.

``check_assembly(store, part_a, part_b)`` reads the journal's object/edge
facts and reports, for a named pair of parts:

  overlap  bool|None — do the two parts share volume (their declared
                        extents intersect)?
  floating bool|None — do they ride the same joint/couple-connected
                        chain, or is the pair unconnected to the rest of
                        the assembly?
  contact  str|None   — are they in contact BY CONSTRUCTION: the kind of
                        joint/couple declared between them ('shaft',
                        'gear', 'belt', 'chain', 'face', 'none')

Honesty law (same as the other gates): every value that the journal
cannot measure comes back None, never invented.  A part absent from the
journal is all-None; a pair with no declared joint and no declared
contact measure is contact=None — the gate refuses to guess.
"""
from __future__ import annotations

from typing import Any, Optional

__all__ = [
    "check_assembly",
    "assembly_contacts",
    "assembly_overlap",
    "assembly_overlap_depth",
]

#: joint kinds that imply shared-axial contact (a shaft, a face, an axis)
_SHAFT_KINDS = frozenset({"fixed", "hinge", "slider", "screw", "ball", "planar"})


def _journal_facts(store: Any) -> list[dict]:
    """The plan's op results: the object facts (eido.gear / geometry specs
    carry 'at' positions and sizes).  Mirrors eido_predicates._journal_facts."""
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


def _raw_edges(store: Any) -> list[tuple[str, tuple[str, str], str]]:
    """(edge_id, (part_a, part_b), kind) from the raw plan's joint/couple
    op args.  A joint's inner call is 'fixed'(a,b) -> the two parts share
    a shaft; a couple's is 'gear'(a,b) -> the two gears mesh.  Kinds the
    journal does not name default to 'shaft' for joints and 'gear' for
    couples (the only kinds the clock declares)."""
    journal = getattr(store, "last_journal", None)
    if journal is None:
        return []
    edges: list[tuple[str, tuple[str, str], str]] = []
    for op in journal.get("raw_plan_ops", []):
        op_name = op.get("op", "")
        if op_name in ("eido.joint", "joint"):
            default_kind = "shaft"
        elif op_name in ("eido.couple", "couple"):
            default_kind = "gear"
        else:
            continue
        args = op.get("args", {})
        for key, val in args.items():
            if not isinstance(val, dict):
                continue
            inner = val.get("args") or {}
            pos = inner.get("_pos") or []
            if len(pos) < 2:
                continue
            kind = str(inner.get("kind") or default_kind)
            edges.append((str(key), (str(pos[0]), str(pos[1])), kind))
    return edges


def _positions(store: Any, part: str) -> dict[str, Optional[tuple[float, ...]]]:
    """A part's declared extents from the journal's geometry specs:
    {'at': (x,y,z), 'size': (half_x, half_y, half_z)} when measurable.

    The gear verb's AABB is derived from the journal's z/m/w facts
    (task 31: the sub-5mm tier): pitch diameter m*z, so the box is
    (m*z, m*z, w) centred at 'at' — half-extents (r, r, h) with
    r = m*z/2, h = w/2.  Task 18b closes the finding here: the
    gear-pair overlap DEPTH is measured from the SAME derivation
    (assembly_overlap_depth), not just the kind of contact on the
    journal's edge set."""
    for rec in _journal_facts(store):
        part_name = rec.get("part") or rec.get("created")
        if part_name != part:
            continue
        spec = (rec.get("eido") or {})
        for verb, body in spec.items():
            if not isinstance(body, dict) or "at" not in body:
                continue
            at = tuple(float(v) for v in body["at"])
            match verb:
                case "gear":
                    r = abs(float(body.get("m", 0.0))) * int(body.get("z", 0)) / 2.0
                    h = abs(float(body.get("w", 0.0))) / 2.0
                    return {"at": at, "size": (r, r, h)}
                case "box" | "plate" | "fin":
                    hx = abs(float(body.get("x", 0.0))) / 2.0
                    hy = abs(float(body.get("y", 0.0))) / 2.0
                    hz = abs(float(body.get("z" if verb != "fin" else "thk", 0.0))) / 2.0
                    return {"at": at, "size": (hx, hy, hz)}
                case "sphere":
                    r = abs(float(body.get("r", 0.0)))
                    return {"at": at, "size": (r, r, r)}
                case "cylinder":
                    r = abs(float(body.get("r", 0.0)))
                    h = abs(float(body.get("h", 0.0))) / 2.0
                    return {"at": at, "size": (r, r, h)}
                case _:
                    return {"at": at, "size": None}
    return {}


def assembly_overlap(store: Any, a: str, b: str) -> Optional[bool]:
    """Do *a* and *b* share volume, measured from their declared extents?

    Two axis-aligned boxes with corners at +/- size/2 around 'at'
    overlap when they are NOT separated along ANY axis.  Returns None
    when either part's extents are not in the journal (never invents)."""
    depth = assembly_overlap_depth(store, a, b)
    if depth is None:
        return None
    return depth > 0.0


def assembly_overlap_depth(store: Any, a: str, b: str) -> Optional[float]:
    """The overlap DEPTH the journal measures for a pair.

    Task 18b closes the wristwatch sub-5mm finding here: a gear pair's
    AABBs are derived from the journal's z/m/w facts (pitch diameter
    ``m*z`` — note: the journal's z is the tooth COUNT, not the axis —
    so box (m*z_tooth, m*z_tooth, w) centred at 'at') and the depth is
    the addendum-circle interference in the pitch plane:

        depth = (r_a + r_b) + 2*addendum - in-plane centre distance

    with r = m*z_tooth/2 and the standard addendum 1.0*m per side — the
    reference the assertion band [0.5*m, 3.0*m] was chosen from.  The
    depth is the honest quantity a MESHING pair carries: at the correct
    centre distance m*(z_a+z_b)/2 it measures exactly 2.0*m (a bounded
    positive number — the tooth engagement by construction, NOT zero);
    a pair whose tooth tips clear (twice the correct distance: a gear
    pair that is NOT meshed) clamps to 0.0 — the float, the honest
    NOT-ASSEMBLED reading the gate must be able to report.

    The 3D boxes of two meshing gears are separated along the gear
    axis (the z-stack) yet the teeth mesh in-plane: the 3D
    separation does NOT float a gear pair.  A gear pair floats only
    when the 2D pitch-plane centre distance exceeds the addendum
    reach (|r_a + r_b + 2*addendum| < in-plane distance, the tooth
    tips clear) — that is when the depth clamps to 0.0.  Non-gear
    AABB pairs keep the legacy penetration law (the minimum per-axis
    penetration), so the shaft-kind checks measure the same way they
    always did.  Returns None only when a part's extents are not in
    the journal (never invents)."""
    pa, pb = _positions(store, a), _positions(store, b)
    sa = pa.get("size") if pa else None
    sb = pb.get("size") if pb else None
    if sa is None or sb is None or len(sa) != 3 or len(sb) != 3:
        return None
    a_gear = _gear_metric(store, a)
    b_gear = _gear_metric(store, b)
    if a_gear and b_gear:
        # gear pair: the depth is a 2D pitch-plane quantity (the z
        # stack does not add to it — the teeth interlock in-plane)
        m = a_gear[1] if a_gear[1] > 0.0 else b_gear[1]
        addendum = m  # standard addendum: 1.0 * module
        r_a = m * int(a_gear[0]) / 2.0
        r_b = m * int(b_gear[0]) / 2.0
        dx = pa["at"][0] - pb["at"][0]
        dy = pa["at"][1] - pb["at"][1]
        in_plane = (dx * dx + dy * dy) ** 0.5
        return max(0.0, r_a + r_b + 2.0 * addendum - in_plane)
    # non-gear AABB pair: the legacy penetration law, reported as a depth
    for i in range(3):
        if abs(pa["at"][i] - pb["at"][i]) > sa[i] + sb[i]:
            return 0.0  # separated along this axis: the pair floats
    return min(
        sa[i] + sb[i] - abs(pa["at"][i] - pb["at"][i]) for i in range(3)
    )

def _gear_metric(store: Any, part: str) -> Optional[tuple[int, float]]:
    """(z, m) from the journal's eido.gear fact for *part*; None when the
    part's fact is not a gear (the depth law needs both parts to carry a
    gear fact so the module — and hence the addendum — is shared)."""
    for rec in _journal_facts(store):
        if (rec.get("part") or rec.get("created")) != part:
            continue
        body = (rec.get("eido") or {}).get("gear")
        if isinstance(body, dict) and "at" in body:
            return (int(body.get("z", 0)), abs(float(body.get("m", 0.0))))
    return None


def _connected_components(names: set[str], edges: list[tuple[str, tuple[str, str], str]]):
    """Union-find over the journal's part names and its joint/couple edges."""
    parent = {n: n for n in names}
    for _, (x, y), _ in edges:
        rx, ry = parent.get(x, x), parent.get(y, y)
        while parent[rx] != rx:
            rx = parent[rx]
        while parent[ry] != ry:
            ry = parent[ry]
        if rx != ry:
            parent[rx] = ry
    return parent


def assembly_contacts(store: Any, a: str, b: str) -> Optional[str]:
    """The joint kind declared BETWEEN *a* and *b* (lowercased, 'gear'
    -> 'gear', 'fixed' -> 'shaft'), or None when no direct edge exists.
    Transitive contact is NOT reported: the journal measures one edge,
    not a chain — the float check handles the chain."""
    for _, (x, y), kind in _raw_edges(store):
        if {x, y} == {a, b} and x != y:
            return "shaft" if kind in _SHAFT_KINDS else kind
    return None


def check_assembly(store: Any, part_a: str, part_b: str) -> dict:
    """Measure the pair (part_a, part_b) against the journal's facts.

    Returns {'overlap': bool|None, 'overlap_depth': float|None,
    'floating': bool|None, 'contact': str|None}.  'overlap_depth' is
    the journal-measured overlap depth in mm (0.0 when the pair floats);
    'overlap' is its bool reading (None when unmeasurable, not False
    invented).  A part absent from the journal makes the whole report
    all-None (the honest form of 'nothing measurable')."""
    names: set[str] = set()
    for rec in _journal_facts(store):
        p = rec.get("part") or rec.get("created")
        if p:
            names.add(str(p))
    for _, (x, y), _ in _raw_edges(store):
        names.add(x)
        names.add(y)
    if part_a not in names or part_b not in names:
        return {"overlap": None, "overlap_depth": None,
                "floating": None, "contact": None}

    edges = _raw_edges(store)
    overlap_depth = assembly_overlap_depth(store, part_a, part_b)
    overlap = (None if overlap_depth is None else overlap_depth > 0.0)
    contact = assembly_contacts(store, part_a, part_b)

    # floating: connected components over the journal's edge set; two
    # parts in DIFFERENT components are unconnected to each other — the
    # pair floats relative to the assembly.  One component, or a direct
    # edge between them, means connected.
    parent = _connected_components(names, edges)
    def find(n: str) -> str:
        while parent[n] != n:
            n = parent[n]
        return n
    floating = find(part_a) != find(part_b)
    return {"overlap": overlap, "overlap_depth": overlap_depth,
            "floating": floating, "contact": contact}
