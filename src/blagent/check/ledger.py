"""The transaction ledger: base revisions, read and write sets, and the commutation
rule. This is the piece that makes twenty to thirty agents safe on one live scene.
A transaction commits only if nothing it read or wrote has changed since its base.
Two transactions may land in either order when their write sets are disjoint from
each other's read-plus-write. The ledger is append-only; an undo is itself a revision.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

@dataclass
class Txn:
    rev: int                 # the revision this transaction commits at
    base: int                # the revision the agent started from
    agent: str
    reads: frozenset = frozenset()
    writes: frozenset = frozenset()
    reason: str = ""

    def covers(self, other: "Txn") -> bool:
        """Commutation: other may land before or after self when self's writes are
        disjoint from other's read-plus-write, and vice versa."""
        return not (self.writes & (other.reads | other.writes)) and \
               not (other.writes & (self.reads | self.writes))

    def stale(self, since_base: set) -> bool:
        """True when something in the agent's read or write set has changed
        between its base revision and now."""
        return bool(self.reads & since_base or self.writes & since_base)

class Ledger:
    """Append-only. Each commit records the transaction and the set of paths it
    dirtied, so the next transaction's staleness check is a set intersection."""
    def __init__(self) -> None:
        self._rev = 0
        self._log: list[Txn] = []

    @property
    def rev(self) -> int:
        return self._rev

    def commit(self, txn: Txn) -> dict:
        """Returns {'ok': True, 'rev': n} or {'ok': False, 'reason': ..., 'conflict': ...}.
        A transaction is atomic: either it lands at the next revision, or the state
        is unchanged and the agent gets back exactly the conflicting paths."""
        if txn.base < self._rev:
            # paths changed since this agent's base revision
            since = set()
            for t in self._log:
                if t.rev > txn.base:
                    since |= t.writes
            conflicted = txn.reads & since or txn.writes & since
            if conflicted:
                diff = sorted(conflicted)
                return {"ok": False, "reason": "stale", "conflict": diff,
                        "head": self._rev}
        self._rev += 1
        txn = Txn(rev=self._rev, base=txn.base, agent=txn.agent,
                  reads=txn.reads, writes=txn.writes, reason=txn.reason)
        self._log.append(txn)
        return {"ok": True, "rev": self._rev}

    def undo(self, rev: int) -> dict:
        """Undo is itself a revision: append-only, auditable, can be redone.
        Refuses when any later transaction READ a path that this revision wrote —
        that means something now depends on the new value, so rolling back would
        silently change a dependent. The blocked paths are returned, not rolled."""
        if rev not in {t.rev for t in self._log}:
            return {"ok": False, "reason": "unknown revision"}
        target = next(t for t in self._log if t.rev == rev)
        later = [t for t in self._log if t.rev > rev]
        blocked = {p for t in later for p in target.writes if p in t.reads}
        if blocked:
            return {"ok": False, "reason": "later transactions read these paths",
                    "blocked": sorted(blocked)}
        self._rev += 1
        self._log.append(Txn(rev=self._rev, base=rev, agent="undo",
                              reads=target.writes, writes=frozenset(),
                              reason=f"undo r{rev}"))
        return {"ok": True, "rev": self._rev}

    def log(self) -> list[dict]:
        return [{"rev": t.rev, "base": t.base, "agent": t.agent,
                 "reads": sorted(t.reads), "writes": sorted(t.writes),
                 "reason": t.reason} for t in self._log]
