"""Plan and Op: the typed intent language (one model turn = one Plan)."""
from __future__ import annotations

from typing import Any, Optional, Sequence

from pydantic import Field, field_validator

from .common import StrictModel

MAX_OPS_PER_PLAN = 30  # W-6 plan size cap; larger intents are split upstream


class Selector(StrictModel):
    """Semantic selector — never a raw index (sculta law).

    Resolves against EVALUATED state at op time, so upstream edits that
    renumber topology cannot silently redirect a later op.
    """

    kind: str = Field(description="named | kind | selection | children | tag | material")
    value: Optional[str] = None
    tag: Optional[str] = None        # semantic face/edge tags: top_rim, vertical...
    of: Optional[str] = Field(default=None, description="parent selector id, for children()")


class Op(StrictModel):
    """A single allowlisted operation call. No free Python."""

    op: str = Field(description="catalog name, e.g. 'transform.set_location'")
    args: dict[str, Any] = Field(default_factory=dict)
    when: Optional[str] = None       # frame or condition for time-scoped ops


class Plan(StrictModel):
    """The unit of model output: a list of ops plus declared gates.

    Gates are declared BEFORE mutation (TDD for 3D, SD §6). A plan that
    adds scene objects without adding them to declared gate pairs is
    refused (BOT_1 law, structural).
    """

    intent: str = Field(max_length=200, description="one line, for the journal")
    ops: Sequence[Op] = Field(min_length=1, max_length=MAX_OPS_PER_PLAN)
    gates: Sequence[str] = Field(default_factory=list, description="gate pack entries to enforce")
    frame_range: Optional[str] = None
    allow_save: bool = False         # the user's .blend is never written without this

    @field_validator("ops")
    @classmethod
    def _no_duplicate_op_objects(cls, v: Sequence[Op]) -> Sequence[Op]:
        names = [o.op for o in v]
        if len(names) != len(set(names)) and len(names) > 8:
            raise ValueError("plan repeats ops suspiciously; factor into one op with list args")
        return v
