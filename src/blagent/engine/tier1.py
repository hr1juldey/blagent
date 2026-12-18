"""Tier-1 gates: pure code checks on the scene tree — fast,
deterministic, zero tokens, zero pixels. Flat by design.

Input is a SceneAudit model (or a raw wire dict, coerced). Every check
judges labeled world-space numbers. Visual verdicts (Mirage crops) are
Tier 2 and run rarely — milestones or the owner's word.
"""
from __future__ import annotations

from typing import Any, Optional, Union

from ..contract.scene import SceneAudit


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


def _as_audit(audit: Union[SceneAudit, dict[str, Any]]) -> SceneAudit:
    return audit if isinstance(audit, SceneAudit) else SceneAudit.from_audit(audit)


def check_min_objects(audit: SceneAudit, minimum: int) -> Optional[dict]:
    if audit.n_audited < minimum:
        return {"gate": "min_objects", "detail": f"{audit.n_audited} < {minimum}"}
    return None


def check_no_floor_penetration(audit: SceneAudit) -> Optional[dict]:
    bad = audit.below_floor_objects()
    if bad:
        first = audit.by_name(bad[0])
        zmin = first.world.bounds.min.z if first else 0.0
        return {"gate": "floor", "detail": (
            f"{bad[0]} zmin {zmin} < floor {audit.floor_z} "
            f"({len(bad)} total)")}
    return None


def check_max_overlaps(audit: SceneAudit, maximum: int = 0) -> Optional[dict]:
    if audit.n_bbox_overlaps > maximum:
        return {"gate": "overlaps",
                "detail": f"{audit.n_bbox_overlaps} bbox overlaps > {maximum}"}
    return None


def check_vertices_grew(audit: SceneAudit, before: int) -> Optional[dict]:
    if audit.total_vertices <= before:
        return {"gate": "vertices_grew",
                "detail": f"{audit.total_vertices} <= {before}"}
    return None


def run_tier1(audit: Union[SceneAudit, dict[str, Any]], minimum: int = 1,
              max_overlaps: int = 0) -> Tier1Verdict:
    """Standard battery: objects exist, nothing below floor, overlaps
    within budget. Every check is a world-space number from the tree."""
    tree = _as_audit(audit)
    failures = []
    for check in (check_min_objects(tree, minimum),
                  check_no_floor_penetration(tree),
                  check_max_overlaps(tree, max_overlaps)):
        if check is not None:
            failures.append(check)
    return Tier1Verdict(not failures, failures)
