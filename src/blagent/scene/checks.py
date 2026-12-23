"""Numeric scene checks on plain dicts, no bpy. Bounds are [[x0, y0, z0], [x1, y1, z1]] in metres."""
import math


def overlap_mm(a, b):
    """Per-axis overlap of two axis-aligned bounds in mm; 0 where they are apart."""
    return [round(1000.0 * max(0.0, min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]))) for i in range(3)]


def intersections(bounds, ignore=lambda name: False, min_mm=2.0):
    """Pairs overlapping on all three axes by more than min_mm."""
    names = [n for n in sorted(bounds) if not ignore(n)]
    hits = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ov = overlap_mm(bounds[a], bounds[b])
            if min(ov) > min_mm:
                hits.append((a, b, ov))
    return hits


def support_gaps(items, supports, tol_mm=3.0):
    """For each item the support whose top lies under its footprint, and the vertical gap in mm (negative: sunk).
    Returns only the items with no support or a gap outside tol."""
    out = {}
    for n, b in items.items():
        best = None
        for s, sb in supports.items():
            if s == n:
                continue
            ox = min(b[1][0], sb[1][0]) - max(b[0][0], sb[0][0])
            oy = min(b[1][1], sb[1][1]) - max(b[0][1], sb[0][1])
            if ox > 0 and oy > 0 and sb[1][2] <= b[0][2] + 1e-6:
                gap = round(1000.0 * (b[0][2] - sb[1][2]), 1)
                if best is None or abs(gap) < abs(best[1]):
                    best = (s, gap)
        if best is None or abs(best[1]) > tol_mm:
            out[n] = best
    return out


def corridor_intrusions(bounds, x0, x1, y0, y1, head_m=2.0):
    """Bounds that intrude into a walking corridor (axis-aligned, metres) below head height."""
    return [n for n, b in sorted(bounds.items())
            if min(b[1][0], x1) - max(b[0][0], x0) > 0 and min(b[1][1], y1) - max(b[0][1], y0) > 0 and b[0][2] < head_m]


def cloth_report_ok(report):
    """A NeDO rag bake result: no vertex inside the proxy, no NaN, nothing under the floor."""
    r = report["rag"]["bounds"]
    ok = r["inside_bucket"] == 0 and r["nan"] == 0 and r["z"][0] >= -0.001
    return ok, {"inside_bucket": r["inside_bucket"], "nan": r["nan"], "z_min": r["z"][0]}


def run_report(rep):
    """A bounds report ({'bounds', 'items', 'supports', 'corridor', 'ignore_prefixes'}) through every check; ok = all empty."""
    ign = tuple(rep.get("ignore_prefixes", ()))
    skip = lambda n: n.startswith(ign) if ign else False   # the shell (and cloth) by name prefix: things stand ON it, it is never an intrusion
    hit = intersections(rep["bounds"], ignore=skip)
    gaps = support_gaps(rep.get("items", {}), rep.get("supports", {}))
    intr = corridor_intrusions({n: b for n, b in rep["bounds"].items() if not skip(n)}, *rep["corridor"]) if "corridor" in rep else []
    return {"intersections": hit, "support_gaps": gaps, "corridor": intr, "ok": not (hit or gaps or intr)}
