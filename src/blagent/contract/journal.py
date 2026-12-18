"""Journal + snapshots: the transaction spine (SD §7).

The journal IS the model's history: fixed-size context frame reads it,
old plans compress to one line each. The user's .blend is never written
without allow_save AND passing gates (binding law 2).
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Optional, Sequence

from pydantic import Field

from .common import ExitCode, StrictModel
from .gates import GateResult
from .observation import Observation


class SnapshotRef(StrictModel):
    snapshot_id: str
    state_hash: str
    ts: float = Field(default_factory=time.time)
    label: Optional[str] = None


class OpRecord(StrictModel):
    index: int
    op: str
    ok: bool
    ms: float = 0.0
    observation: Optional[Observation] = None
    error: Optional[str] = Field(default=None, max_length=200)


class PlanStatus(str, Enum):
    RUNNING = "running"
    PASSED = "passed"
    ROLLED_BACK = "rolled_back"     # BLOCK gate failed; scene restored
    ESCALATED = "escalated"         # retry budget exhausted, evidence attached
    REFUSED = "refused"             # validation refused before mutation


class PlanJournal(StrictModel):
    plan_intent: str
    snapshot: Optional[SnapshotRef] = None
    status: PlanStatus = PlanStatus.RUNNING
    ops: list[OpRecord] = Field(default_factory=list)
    gate_results: list[GateResult] = Field(default_factory=list)
    exit_code: ExitCode = ExitCode.OK
    saved: bool = False             # only true when allow_save and gates passed
    turns_used: int = 0
    retries: int = 0
    ts: float = Field(default_factory=time.time)

    def one_line(self) -> str:
        """The compressed form old plans take in the context frame (SD §9)."""
        return (
            f"[{self.status.value}] {self.plan_intent[:60]} "
            f"ops={len(self.ops)} gates_f={sum(1 for g in self.gate_results if g.outcome == 'fail')} "
            f"hash={(self.snapshot.state_hash if self.snapshot else '-')[:8]}"
        )


class JournalLedger(StrictModel):
    """Append-only plan history for one session."""

    session: str = "default"
    plans: list[PlanJournal] = Field(default_factory=list)
