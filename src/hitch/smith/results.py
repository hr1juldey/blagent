"""A results row from a run folder: OSA's output/report.json plus our ledger.jsonl, never typed by hand.
Usage: python -m hitch.smith.results <run-folder> --tier T0 --input village --engine osa-replay [--table docs/results/RESULTS.md]
The row is printed as JSON and, with --table, appended as one markdown line to the results table.
"""
import argparse
import json
import time
from pathlib import Path


def _readings(ledger: Path) -> dict:
    """The last value of every named step in the ledger (one JSON object a line)."""
    out = {}
    if not ledger.exists():
        return out
    for line in ledger.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if 'step' in d and 'value' in d:
            out[str(d['step'])] = d['value']
    return out


def row(run: Path, tier: str, input: str, engine: str, **extra) -> dict:
    run = Path(run)
    rep = {}
    rp = run / 'output' / 'report.json'
    if rp.exists():
        try:
            rep = json.loads(rp.read_text())
        except json.JSONDecodeError:
            rep = {}
    usage = rep.get('usage') or {}
    history = rep.get('history') or []
    findings = rep.get('findings') or {}
    r = {
        'date': time.strftime('%Y-%m-%d %H:%M'),
        'tier': tier, 'input': input, 'engine': engine,
        'minutes': rep.get('minutes'),
        'calls': sum(int(u.get('calls', 0)) for u in usage.values() if isinstance(u, dict)),
        'input_tokens': sum(int(u.get('input_tokens', 0)) for u in usage.values() if isinstance(u, dict)),
        'output_tokens': sum(int(u.get('output_tokens', 0)) for u in usage.values() if isinstance(u, dict)),
        'accepted': sum(1 for h in history if h.get('accepted')),
        'kept': sum(1 for h in history if not h.get('accepted')),
        'proxies_left': rep.get('proxies_left') or [],
        'findings_total': sum(len(v) for v in findings.values() if isinstance(v, list)),
        'readings': _readings(run / 'ledger.jsonl'),
        'evidence': str(run),
    }
    r.update(extra)
    return r


def _cell(v) -> str:
    if isinstance(v, (dict, list)):
        v = json.dumps(v, separators=(',', ':'))
    return str(v).replace('|', '/')


def append_markdown(r: dict, table: Path) -> None:
    table = Path(table)
    if not table.exists():
        table.parent.mkdir(parents=True, exist_ok=True)
        table.write_text('| date | tier | input | engine | minutes | out tokens | readings | accepted | kept | '
                         'proxies left | findings | evidence |\n')
    rd = r.get('readings') or {}
    readings = ' '.join(f'{k}={_cell(v)}' for k, v in rd.items()) if rd else '-'
    line = (f"| {_cell(r['date'])} | {_cell(r['tier'])} | {_cell(r['input'])} | {_cell(r['engine'])} | "
            f"{_cell(r.get('minutes'))} | {_cell(r.get('output_tokens'))} | {readings} | {_cell(r.get('accepted'))} | "
            f"{_cell(r.get('kept'))} | {_cell(len(r.get('proxies_left') or []))} | {_cell(r.get('findings_total'))} | "
            f"{_cell(r['evidence'])} |\n")
    with table.open('a') as f:
        f.write(line)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('run', type=Path)
    ap.add_argument('--tier', required=True)
    ap.add_argument('--input', required=True)
    ap.add_argument('--engine', required=True)
    ap.add_argument('--table', type=Path, default=None, help='append the row to this markdown table')
    ap.add_argument('--reading', action='append', default=[], help='name=value, written to the ledger first')
    a = ap.parse_args()
    if a.reading:
        with (a.run / 'ledger.jsonl').open('a') as f:
            for item in a.reading:
                name, _, value = item.partition('=')
                try:
                    value = json.loads(value)
                except json.JSONDecodeError:
                    pass
                f.write(json.dumps({'step': name, 'value': value}) + '\n')
    r = row(a.run, a.tier, a.input, a.engine)
    print(json.dumps(r, indent=1, default=str))
    if a.table:
        append_markdown(r, a.table)
        print(f'appended to {a.table}')
