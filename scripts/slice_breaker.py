"""Slice circuit breaker: one verdict line for a running delegation.

Usage: uv run python scripts/slice_breaker.py <deleg_id> <cap_min> [cycle_json] [--stall 3]

Reads ~/.hermes/cache/delegation/live/<deleg_id>/task-0.log for its start time and last
activity, and (if given) the cycle JSON for the gate line of the last runs.  Prints one line:
  BREAKER <deleg_id> elapsed MM:SS cap MM last_activity SS ago | gate: <last gate line> | stall N | VERDICT STOP|CONTINUE <reason>
Rules (owner, 20 Dec 2026, 'yes create the circuit breaker'):
  STOP  when elapsed > cap (the slice must report where it stands, not keep iterating)
  STOP  when the gate line is unchanged over the last --stall cycles (no movement = stop and think)
  STOP  when no activity for 10 minutes (hung on a model response)
  otherwise CONTINUE.
Exit code 0 = CONTINUE, 1 = STOP, 2 = cannot read.
"""
import json
import os
import re
import sys
import time

HOME = os.path.expanduser("~")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    deleg, cap_min = sys.argv[1], float(sys.argv[2])
    cycle_json = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else None
    stall_n = 3
    if "--stall" in sys.argv:
        stall_n = int(sys.argv[sys.argv.index("--stall") + 1])
    log = f"{HOME}/.hermes/cache/delegation/live/{deleg}/task-0.log"
    if not os.path.exists(log):
        print(f"BREAKER {deleg} no log at {log}")
        return 2
    with open(log, "rb") as f:
        first = f.read(4096).decode("utf-8", "replace")
    m = re.search(r"(\d{2}):(\d{2}):(\d{2})", first)
    now = time.time()
    if m:
        start = time.localtime()
        start_ts = time.mktime((start.tm_year, start.tm_mon, start.tm_mday, int(m.group(1)), int(m.group(2)), int(m.group(3)), 0, 0, -1))
        if start_ts > now:
            start_ts -= 86400
    else:
        start_ts = os.stat(log).st_ctime
    elapsed = now - start_ts
    idle = now - os.stat(log).st_mtime
    gate_lines = []
    if cycle_json and os.path.exists(cycle_json):
        try:
            d = json.load(open(cycle_json))
            exact = d.get("exact")
            n_exact = len(exact) if isinstance(exact, list) else exact
            dcf = d.get("declared_contact_failures")
            fl = d.get("floating_make")
            gate_lines.append(f"exact {n_exact} declared_fail {len(dcf) if isinstance(dcf, list) else dcf} floating {len(fl) if isinstance(fl, (list, dict)) else fl}")
        except Exception as e:  # the breaker must never be the thing that breaks
            gate_lines.append(f"cycle json unreadable: {e!r}"[:60])
    hist = f"{HOME}/.hermes/cache/scratch/make/breaker_gate_history_{deleg}.txt"
    cur = gate_lines[-1] if gate_lines else ""
    try:
        prev = open(hist).read().splitlines() if os.path.exists(hist) else []
        if not prev or prev[-1] != cur:
            prev.append(cur)
            open(hist, "w").write("\n".join(prev[-20:]) + "\n")
        stall = 0
        if prev:
            last = prev[-1]
            for line in reversed(prev):
                if line == last:
                    stall += 1
                else:
                    break
    except Exception:
        stall = 0
    reason = ""
    verdict = "CONTINUE"
    if elapsed > cap_min * 60:
        verdict, reason = "STOP", f"cap {int(cap_min)} min exceeded"
    elif idle > 600:
        verdict, reason = "STOP", "no activity for 10 min (hung)"
    elif stall >= stall_n and cur:
        verdict, reason = "STOP", f"gate line unchanged over {stall} cycles (no movement)"
    gate = gate_lines[-1] if gate_lines else "-"
    print(f"BREAKER {deleg} elapsed {int(elapsed // 60):02d}:{int(elapsed % 60):02d} cap {int(cap_min):02d} last_activity {int(idle)}s ago | gate: {gate} | stall {stall} | VERDICT {verdict} {reason}")
    return 0 if verdict == "CONTINUE" else 1


if __name__ == "__main__":
    sys.exit(main())
