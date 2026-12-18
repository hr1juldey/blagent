"""Observations: the ~100-token truth channel that replaces screenshots.

Scene state NEVER serializes wholesale into model context (SD §2);
the model sees Digest summaries and DELTAS only.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional, Sequence

from pydantic import Field

from .common import StrictModel

# Hard budgets (SD §2/§9): sculta's proven channel sizes.
OBSERVATION_TOKEN_BUDGET = 100
DIGEST_SUMMARY_TOKEN_BUDGET = 300


class DigestLevel(str, Enum):
    """Hierarchical: each level summable to one line (SD §4)."""

    SCENE = "scene"        # counts, hash, one line per object kind
    OBJECT = "object"      # one object, full record
    CHANNEL = "channel"    # one modifier/material/constraint expanded


class DigestSummary(StrictModel):
    """Level-1 scene summary. Hard-capped representation."""

    state_hash: str
    n_objects: int
    n_rigs: int
    n_cameras: int
    objects: Sequence[str] = Field(default_factory=tuple, max_length=24)
    note: Optional[str] = Field(default=None, max_length=120)


class Delta(StrictModel):
    """What changed since the previous state_hash — the default view."""

    field: str                       # e.g. "Cube.location", "Mesh.verts"
    change: str = Field(max_length=120)   # "-0.30 -> 0.10"
    frame: Optional[int] = None


class Observation(StrictModel):
    """The unit the model actually reads. Bounded by construction."""

    state_hash: str
    scope: str
    level: DigestLevel = DigestLevel.OBJECT
    summary: str = Field(max_length=400)
    deltas: Sequence[Delta] = Field(default_factory=tuple, max_length=12)
    units: str = "m"
