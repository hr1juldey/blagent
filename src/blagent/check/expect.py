"""expect=: a selector carries an expected count, and a topology change that breaks
the expectation fails loudly at check time, instead of beveling or cutting the wrong
edges. This is the single rule that answers the failure mode the jet test exposed:
an agent bevels 'the sharp edges' and the topology has already moved. The count is
the guard.

An expect entry is:
  {"path": "gearbox.g3", "sel": "edges(sharp>30deg)", "expect": 4, "on_break": "fail"}
The checker reads the current evaluated count from Blender and compares it.
The re-evaluation diff then knows, for any edited part, whether its selectors
still hold, and refuses the transaction if one does not.
"""
from __future__ import annotations

from dataclasses import dataclass

@dataclass
class Expectation:
    path: str
    sel: str          # the selector expression, e.g. 'edges(sharp>30deg)'
    expect: int       # the count that must hold
    on_break: str = "fail"   # 'fail' refuses the transaction; 'warn' flags it

    def check(self, actual: int) -> dict:
        ok = actual == self.expect
        if not ok and self.on_break == "fail":
            return {"path": self.path, "sel": self.sel, "ok": False,
                    "expected": self.expect, "actual": actual, "verdict": "fail"}
        return {"path": self.path, "sel": self.sel, "ok": ok,
                "expected": self.expect, "actual": actual,
                "verdict": "warn" if not ok else "pass"}

def check_all(expectations, counts) -> list:
    """counts: {(path, sel) -> actual count}. Returns one verdict per expectation."""
    out = []
    for e in expectations:
        actual = counts.get((e.path, e.sel), -1)
        out.append(e.check(actual))
    return out

def driver_rule_ok(body: str) -> bool:
    """The x*x rule: a driver body that uses '**' needs Python auto-run to evaluate.
    Rewriting it as x*x keeps the driver a Blender 'simple expression', which runs
    without enabling script auto-run. The checker rejects '**' in driver bodies for
    that reason, and names the fix."""
    return "**" not in body
