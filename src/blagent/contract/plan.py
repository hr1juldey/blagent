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
    # Eido assembler chain fields: set by compile_to_subplans() when a
    # program over the 30-op cap is split into sub-plans that run in
    # sequence against ONE shared scene store.  chain_total=1 marks the
    # single-plan (unchanged) case.  All default None: plans from other
    # sources are unaffected.
    chain_id: Optional[str] = None
    chain_index: Optional[int] = Field(default=None, ge=0)
    chain_total: Optional[int] = Field(default=None, ge=1)

    @field_validator("ops")
    @classmethod
    def _no_duplicate_op_objects(cls, v: Sequence[Op]) -> Sequence[Op]:
        """Refuse a plan that repeats the SAME op with the SAME args more than
        8 times (a sign the model is looping). Repeated ops with *different*
        args are legitimate (e.g. Eido-compiled plans with multiple part
        instantiations) and pass."""
        from collections import Counter
        # count (op_name, frozen_args) pairs; POSITIONAL ops (eido.use
        # materialises the op before it) are keyed by index too: identical
        # `use` ops on different parts are structure, not a loop.
        def key(o: Op, i: int) -> tuple:
            try:
                import json
                args_repr = json.dumps(o.args, sort_keys=True, default=str)
            except Exception:
                args_repr = repr(o.args)
            if o.op.split(".")[-1] == "use":
                return (o.op, args_repr, i)
            return (o.op, args_repr)
        counts = Counter(key(o, i) for i, o in enumerate(v))
        over = [k for k, c in counts.items() if c > 8]
        if over:
            sample = over[0]
            raise ValueError(
                f"plan repeats op '{sample[0]}' with identical args "
                f"{counts[sample]} times; factor into one op with list args"
            )
        return v
