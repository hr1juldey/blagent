"""Contract primitives shared by every layer.

Laws encoded here (from docs/design/SYSTEM_DESIGN.md §3 and
WORKFLOWS_AND_GATES.md §5):

- Nothing is silent: every failure is a typed Refusal with a code, a
  path, a message, and (when possible) a fix suggestion naming the
  valid candidates (did-you-mean).
- Unknown fields refuse at parse time: every model is strict.
- IDs are opaque strings, never list indices.
"""
from __future__ import annotations

import difflib
from enum import Enum
from typing import Any, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Base for every wire/intent model: unknown fields are refused."""

    model_config = ConfigDict(extra="forbid")


class Severity(str, Enum):
    """G2: gates are BLOCK / WARN / NOTE, never bare booleans."""

    BLOCK = "block"
    WARN = "warn"
    NOTE = "note"


class ExitCode(int, Enum):
    """Wire-level exit codes (vork contract: exit 3 = invalid payload)."""

    OK = 0
    INVALID = 3          # payload refused before any mutation
    GATE_FAILED = 4      # a BLOCK gate failed; scene rolled back
    REFUSED = 5          # op-level refusal (bad selector, dead channel...)
    INTERNAL = 6         # unexpected engine error; scene state safe
    ESCALATED = 7        # retry budget exhausted; escalated with evidence


class Refusal(StrictModel):
    """The only failure shape in the system. Never a bare string."""

    code: ExitCode
    op: Optional[str] = None
    path: Optional[str] = None
    message: str
    fix: Optional[str] = None
    candidates: Sequence[str] = Field(default_factory=tuple)
    n_candidates: int = 0


class RefusalError(Exception):
    """Raised inside the engine; always carries a Refusal payload."""

    def __init__(self, refusal: Refusal):
        self.refusal = refusal
        super().__init__(refusal.message)


def did_you_mean(word: str, valid: Sequence[str], n: int = 5) -> tuple[tuple[str, ...], str]:
    """Return (top-n candidates, human fix line) for a wrong token.

    vork's measured refusal shape: one line, exact path, did-you-mean,
    a count of the full valid set. Weak models can spell; the contract
    remembers the vocabulary for them.
    """
    pool = [v for v in valid if v]
    if not pool:
        return (), ""
    close = difflib.get_close_matches(word, pool, n=n)
    fix = ""
    if close:
        fix = f"did you mean '{close[0]}'? nearest valid names ({len(close)} of {len(pool)}): " + ", ".join(close)
    else:
        fix = f"no close match in {len(pool)} valid names: " + ", ".join(pool[:n])
    return tuple(close), fix


def require_enum(value: Any, valid: Sequence[str], path: str, op: Optional[str] = None) -> str:
    """Validate a token against a vocabulary or refuse with the fix."""
    if value in valid:
        return value
    cands, fix = did_you_mean(str(value), valid)
    raise RefusalError(
        Refusal(
            code=ExitCode.INVALID,
            op=op,
            path=path,
            message=f"unknown value '{value}' at {path}",
            fix=fix or None,
            candidates=cands,
            n_candidates=len(valid),
        )
    )
