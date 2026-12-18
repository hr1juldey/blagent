"""Gates as DATA, not code (G1); the anti-fossilization contract (G2-G7)."""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Optional, Sequence

from pydantic import Field

from .common import Severity, StrictModel


class GateSpec(StrictModel):
    """One declarative gate record (G1). Retuning is editing this, not code.

    severity defaults to WARN for any gate without provenance (G7):
    a gate earns BLOCK only through measured history (G6).
    """

    name: str                        # e.g. "contact.penetration"
    pack: str = "core-geometry"      # G4: packs are versioned collections
    pack_version: int = 1
    predicate: str = Field(description="engine predicate id, e.g. 'mesh_penetration'")
    args: dict[str, Any] = Field(default_factory=dict)
    threshold: Optional[float] = None
    scope: Optional[str] = None      # selector id this gate watches
    severity: Severity = Severity.WARN
    enabled: bool = True
    provenance: Optional[str] = Field(
        default=None,
        description="G7: the failure story that justifies this gate. "
        "No story => severity may never be promoted to BLOCK.",
    )


class GateOutcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WAIVED = "waived"      # an override covered this run
    NOT_APPLICABLE = "na"


class GateResult(StrictModel):
    """Bounded report: worst offenders only, one line each (5.2)."""

    gate: str
    outcome: GateOutcome
    severity: Severity
    value: Optional[float] = None
    worst_frame: Optional[int] = None
    worst_subject: Optional[str] = None
    detail: Optional[str] = Field(default=None, max_length=200)
    overridden_by: Optional[str] = None


class OverrideEntry(StrictModel):
    """G3: overrides are first-class ledger entries. The gate LEARNS the
    user's need; the need changed, the record follows it."""

    gate: str
    old_threshold: Optional[float]
    new_threshold: Optional[float] = None
    new_severity: Optional[Severity] = None
    scope: str = "plan"             # plan | project | permanent
    reason: str
    timestamp: float = Field(default_factory=time.time)


class HealthStats(StrictModel):
    """G6: per-gate self-audit. High override rate + low caught-defect
    rate => the gate is flagged redundant and PROPOSED for demotion
    (never auto-applied)."""

    gate: str
    fired: int = 0
    passed: int = 0
    failed: int = 0
    waived: int = 0
    caught_defects: int = 0         # measured by defect injection at test time


class GatePack(StrictModel):
    """G4: versioned pack; plans declare pack+version; migration explicit."""

    name: str
    version: int
    gates: Sequence[GateSpec]


CORE_GEOMETRY_PACK = GatePack(
    name="core-geometry",
    version=1,
    gates=[
        GateSpec(
            name="topology.manifold",
            predicate="mesh_manifold",
            severity=Severity.BLOCK,
            provenance="sculta: silent non-manifold booleans exported broken "
            "geometry with no exception; downstream tools found it too late.",
        ),
        GateSpec(
            name="topology.normals",
            predicate="mesh_normals_outward",
            severity=Severity.WARN,
            provenance="loopcut's fix-normals task class: flipped normals are "
            "the most common silent delivery defect.",
        ),
    ],
)

CONTACT_PACK = GatePack(
    name="contact",
    version=1,
    gates=[
        GateSpec(
            name="contact.penetration",
            predicate="mesh_penetration",
            threshold=0.0,
            severity=Severity.BLOCK,
            provenance="BOT_1: position metrics read 2-50mm 'success' while "
            "renders showed the claw flat on the floor and the cube inside "
            "the linkage.",
        ),
        GateSpec(
            name="contact.touch_band",
            predicate="mesh_distance_band",
            threshold=5.0,
            severity=Severity.WARN,
            provenance="Octet production: hand-on-mug contact measured 0-5mm "
            "frame by frame before rendering.",
        ),
        GateSpec(
            name="motion.continuity",
            predicate="controller_path_continuity",
            threshold=5.0,
            severity=Severity.BLOCK,
            provenance="BOT_1: every position metric passed while poses "
            "flickered 148 deg/frame; continuity must be in the objective.",
        ),
    ],
)
