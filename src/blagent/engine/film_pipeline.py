"""The gate machine (owner law 18 Dec): stage by stage, gate by gate
— no later stage runs until the cheap repetitive stage before it is
FULLY LOCKED (the invideo open-source pattern).

A Stage is a named check over the film project (the VAULT). When its
check passes, a lock file lands in the vault (.locks/<stage>.lock)
carrying the check's evidence. The pipeline refuses any stage whose
predecessors are not all locked — a typed refusal, not a warning.
The FILM stays in the vault; this module only enforces order.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

STAGES = ["story", "audio", "blockout", "passes", "keyframes",
          "interpolation", "upscale", "encode"]


class GateVerdict(BaseModel, extra="forbid"):
    stage: str
    ok: bool
    evidence: dict = Field(default_factory=dict)
    message: str = ""
    at: float = Field(default_factory=time.time)


class StageRefusal(Exception):
    def __init__(self, stage, missing):
        self.stage = stage
        self.missing = missing
        super().__init__(
            f"stage '{stage}' refused: predecessors not locked: "
            f"{', '.join(missing)}")


def _predecessors(stage: str) -> list[str]:
    i = STAGES.index(stage)
    return STAGES[:i]


def locks_dir(vault: Path) -> Path:
    return Path(vault) / ".locks"


def is_locked(vault: Path, stage: str) -> bool:
    return (locks_dir(vault) / f"{stage}.lock").exists()


def run_stage(vault: Path, stage: str, check: Callable[[Path], dict]):
    """Run one stage's check; write the lock ONLY on pass. Refuses
    (StageRefusal) if any predecessor is unlocked."""
    if stage not in STAGES:
        raise ValueError(f"unknown stage '{stage}'; valid: {STAGES}")
    missing = [p for p in _predecessors(stage) if not is_locked(vault, p)]
    if missing:
        raise StageRefusal(stage, missing)
    raw = dict(check(Path(vault)) or {})
    ok = bool(raw.pop("ok", True))
    message = str(raw.pop("message", ""))
    verdict = GateVerdict(stage=stage, ok=ok, evidence=raw,
                          message=message)
    if ok:
        locks_dir(vault).mkdir(exist_ok=True)
        (locks_dir(vault) / f"{stage}.lock").write_text(
            verdict.model_dump_json())
    return verdict


def read_locks(vault: Path) -> dict:
    out = {}
    d = locks_dir(vault)
    if d.exists():
        for f in sorted(d.glob("*.lock")):
            out[f.stem] = json.loads(f.read_text())
    return out


def stage_report(vault: Path) -> list[dict]:
    locks = read_locks(vault)
    return [{"stage": s, "locked": s in locks} for s in STAGES]


def reset_locks(vault: Path, from_stage: str | None = None) -> list[str]:
    """Re-open gates: drop this stage and everything after it (a
    re-edit upstream invalidates downstream locks)."""
    d = locks_dir(vault)
    if not d.exists():
        return []
    start = STAGES.index(from_stage) if from_stage else 0
    dropped = []
    for s in STAGES[start:]:
        p = d / f"{s}.lock"
        if p.exists():
            p.unlink()
            dropped.append(s)
    return dropped
