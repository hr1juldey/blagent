"""A results row from a run folder: OSA's output/report.json plus our ledger.jsonl, never typed by hand.
Usage: python -m hitch.smith.results <run-folder> --tier T0 --input village --engine osa-replay [--actor osa]
                                     [--table docs/results/RESULTS.md] [--reading name=value ...]
The row is printed as JSON and, with --table, appended as one markdown line to the results table.
The line (spec section 1): the row carries its actor, and needs_decision is read from the ledger, never typed.
"""
import argparse
import json
import time
from pathlib import Path

from hitch.smith import ledger

COLUMNS = ('date', 'tier', 'input', 'engine', 'minutes', 'out tokens', 'readings', 'accepted', 'kept', 'proxies left',
           'findings', 'evidence', 'actor', 'needs decision')


def _readings(ledger_path: Path) -> dict:
    """The last value of every named reading: a row of the line gives its readings by name ({step, readings}),
    a row from before the line ({step, value}) gives one under its step's name; broken lines are skipped."""
    out = {}
    if not ledger_path.exists():
        return out
    for d in ledger.rows(ledger_path):
        if 'step' not in d:
            continue
        if 'value' in d:
            out[str(d['step'])] = d['value']
        elif isinstance(d.get('readings'), dict):
            out.update(d['readings'])
    return out


def reading(run: Path, name: str, value, actor='hermes-agent') -> dict:
    """one typed reading in the run's ledger, through the line (who typed it is the actor); returns the row"""
    return ledger.append(Path(run) / 'ledger.jsonl',
                         ledger.row(Path(run).name, name, 'reading', actor=actor, readings={name: value}))


def row(run: Path, tier: str, input: str, engine: str, actor='hitch', output='output', **extra) -> dict:
    """the results row of a run folder; output: the folder OSA wrote into (section 3: output/; the evidence folders
    before the spec name it osa/)"""
    run = Path(run)
    rep = {}
    rp = run / output / 'report.json'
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
        'actor': actor,
        'needs_decision': ledger.needs_decision(run / 'ledger.jsonl'),
    }
    ledger.validate({'actor': r['actor'], 'status': 'ok'})          # the line: an actor outside it is refused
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
        table.write_text('| ' + ' | '.join(COLUMNS) + ' |\n')
    rd = r.get('readings') or {}
    readings = ' '.join(f'{k}={_cell(v)}' for k, v in rd.items()) if rd else '-'
    line = (f"| {_cell(r['date'])} | {_cell(r['tier'])} | {_cell(r['input'])} | {_cell(r['engine'])} | "
            f"{_cell(r.get('minutes'))} | {_cell(r.get('output_tokens'))} | {readings} | {_cell(r.get('accepted'))} | "
            f"{_cell(r.get('kept'))} | {_cell(len(r.get('proxies_left') or []))} | {_cell(r.get('findings_total'))} | "
            f"{_cell(r['evidence'])} | {_cell(r['actor'])} | {_cell(str(bool(r.get('needs_decision'))).lower())} |\n")
    with table.open('a') as f:
        f.write(line)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run', type=Path)
    ap.add_argument('--tier', required=True)
    ap.add_argument('--input', required=True)
    ap.add_argument('--engine', required=True)
    ap.add_argument('--actor', default='hitch', help='the row\'s actor: ' + ' | '.join(ledger.ACTORS))
    ap.add_argument('--output', default='output', help='OSA\'s folder inside the run folder (default output)')
    ap.add_argument('--table', type=Path, default=None, help='append the row to this markdown table')
    ap.add_argument('--reading', action='append', default=[],
                    help='name=value, written to the ledger first (actor: the one typing it, --reading-actor)')
    ap.add_argument('--reading-actor', default='hermes-agent', help='who types the --reading rows (default hermes-agent)')
    a = ap.parse_args()
    for item in a.reading:
        name, _, value = item.partition('=')
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            pass
        reading(a.run, name, value, a.reading_actor)
    r = row(a.run, a.tier, a.input, a.engine, actor=a.actor, output=a.output)
    print(json.dumps(r, indent=1, default=str))
    if a.table:
        append_markdown(r, a.table)
        print(f'appended to {a.table}')
