"""The ledger (docs/design/HITCH_HERMES_SPEC.md sections 1 and 3): one JSON object a line in runs/<run-id>/ledger.jsonl,
and the line: every row names its actor. The runner is the only writer inside a run (section 5.3); results.reading
writes a typed reading through here too, so no row exists without its actor. A row without an actor is invalid (tested).

Row: {"t": "2027-01-02T17:20:50Z", "run": "...", "step": "observe.sam3", "kind": "sam3", "actor": "hitch",
      "status": "ok|failed|stopped|needs-decision", "seconds": 63.0, "attempt": 1, "gpu": true, "threads": 8,
      "tokens": {"prompt": 0, "completion": 0}, "readings": {"instances": 14}, "error": null}
The rows before the line ({step, value}, 2 Jan 2027) stay readable: results._readings reads them on purpose.
"""
import json
import time
from pathlib import Path

ACTORS = ('hermes-agent', 'hitch', 'osa', 'qwen4-local')
STATUSES = ('ok', 'failed', 'stopped', 'needs-decision')
FIELDS = ('t', 'run', 'step', 'kind', 'actor', 'status', 'seconds', 'attempt', 'gpu', 'threads', 'tokens',
          'readings', 'error')


class LedgerError(ValueError):
    """a row that is not a row: no actor, an actor outside the line, a status outside the four."""


def now() -> str:
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def row(run, step, kind, actor='hitch', status='ok', seconds=0.0, attempt=1, gpu=False, threads=8,
        tokens=None, readings=None, error=None, t=None) -> dict:
    """one row of section 3, in the section's order; validate() runs before it is returned"""
    r = {'t': t or now(), 'run': str(run), 'step': step, 'kind': kind, 'actor': actor, 'status': status,
         'seconds': round(float(seconds), 3), 'attempt': int(attempt), 'gpu': bool(gpu), 'threads': threads,
         'tokens': dict(tokens if tokens is not None else {'prompt': 0, 'completion': 0}),
         'readings': dict(readings or {}), 'error': error}
    return validate(r)


def validate(r: dict) -> dict:
    if not isinstance(r, dict):
        raise LedgerError(f'a ledger row is an object, got {type(r).__name__}')
    if 'actor' not in r:
        raise LedgerError(f'a ledger row without an actor is invalid: {json.dumps(r, default=str)[:200]}')
    if r['actor'] not in ACTORS:
        raise LedgerError(f'actor {r["actor"]!r} is not one of {ACTORS}')
    if r.get('status') not in STATUSES:
        raise LedgerError(f'status {r.get("status")!r} is not one of {STATUSES}')
    return r


def append(path, r: dict) -> dict:
    """validate, then one line in one write (a reader never sees half a row); the folder is made when missing"""
    validate(r)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as f:
        f.write(json.dumps(r, default=str) + '\n')
    return r


def rows(path, strict=False) -> list:
    """every row that parses; a broken line is skipped (strict: the first row without its actor refuses)"""
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict):
            out.append(validate(d) if strict else d)
    return out


def needs_decision(path) -> bool:
    """true when any row of this ledger stopped the run for a human (section 5.2: the same class twice)"""
    return any(r.get('status') == 'needs-decision' for r in rows(path))
