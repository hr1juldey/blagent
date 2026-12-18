"""Tier-1 gates: pure code checks on audit numbers — fast, deterministic,
zero tokens, zero pixels. Flat by design.

The audit numbers carry their coordinate space (world, post-modifier);
the gates only ever judge those labeled numbers. Visual verdicts
(Mirage crops) are Tier 2 and run rarely — milestones or owner's word.
"""
from __future__ import annotations

from typing import Any


class Tier1Verdict:
    def __init__(self, ok: bool, failures: list[dict[str, Any]]):
        self.ok = ok
        self.failures = failures

    def one_line(self) -> str:
        if self.ok:
            return "TIER-1 PASS"
        parts = [f"{f['gate']}: {f['detail']}" for f in self.failures[:5]]
        more = len(self.failures) - 5
        if more > 0:
            parts.append(f"+{more} more")
        return "TIER-1 FAIL | " + " | ".join(parts)


def _objects(audit: dict[str, Any]) -> list[dict[str, Any]]:
    return audit.get("entries", [])


def check_min_objects(audit: dict[str, Any], minimum: int) -> dict | None:
    n = audit.get("n_audited", 0)
    if n < minimum:
        return {"gate": "min_objects", "detail": f"{n} < {minimum}"}
    return None


def check_no_floor_penetration(audit: dict[str, Any]) -> dict | None:
    bad = [i for i in audit.get("issues", []) if i.get("kind") == "below_floor"]
    if bad:
        first = bad[0]
        return {"gate": "floor", "detail": (
            f"{first.get('object')} zmin {first.get('world_zmin')} "
            f"< floor {first.get('floor_z')} ({len(bad)} total)")}
    return None


def check_max_overlaps(audit: dict[str, Any], maximum: int = 0) -> dict | None:
    n = audit.get("n_bbox_overlaps", 0)
    if n > maximum:
        return {"gate": "overlaps", "detail": f"{n} bbox overlaps > {maximum}"}
    return None


def check_vertices_grew(audit: dict[str, Any], before: int) -> dict | None:
    total = sum(e.get("evaluated_vertices", 0) for e in _objects(audit))
    if total <= before:
        return {"gate": "vertices_grew", "detail": f"{total} <= {before}"}
    return None


def run_tier1(audit: dict[str, Any], minimum: int = 1,
              max_overlaps: int = 0) -> Tier1Verdict:
    """Standard battery: objects exist, nothing below floor, overlaps
    within budget. Every check is a world-space number from the audit."""
    failures = []
    for check in (check_min_objects(audit, minimum),
                  check_no_floor_penetration(audit),
                  check_max_overlaps(audit, max_overlaps)):
        if check is not None:
            failures.append(check)
    return Tier1Verdict(not failures, failures)
