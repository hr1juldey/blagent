"""hitch: the command line of the machinery (docs/design/HITCH_HERMES_SPEC.md). Commands grow a phase at a time.

  hitch card status                       the card: tenant, lease age, free MB, magnitude, comfyui, blender
  hitch card acquire TENANT [--mb N] [--need gpu|cpu|either] [--timeout S] [--hold S]
                                          take the lease by rule (the keeper evicts, waits or refuses), hold it
                                          until Enter (or --hold seconds), then release
  hitch card release                      drop the lease on disk (a stale one is swept; a live one is the human's word)
  hitch card safe                         bring the card to the safe stance; exit 1 when it is not reached
Run from anywhere: the project is found from this file (uv run --project ... hitch ...).
"""
import argparse
import json
import sys
import time
from pathlib import Path


def card_status(k, out=print):
    s = k.status()
    if s['tenant']:
        out(f"card: tenant {s['tenant']} pid {s['lease_pid']} age {s['lease_age']} s "
            f"{'gpu' if s['lease_gpu'] else 'cpu'} {s['lease_mb']} MB")
    else:
        out('card: no lease')
    if s['free_mb'] is not None:
        out(f"free {s['free_mb']} MB of {s['total_mb']}")
    else:
        out('free: nvidia-smi gave no reading')
    if s['magnitude_model']:
        out(f"magnitude: {s['magnitude_model']}, answering; {s['magnitude_mb']} MB on the card")
    else:
        out(f"magnitude: not answering; {s['magnitude_mb'] or 0} MB on the card")
    others = [f'{proc} {mb} MB' for proc, mb in s['holders'] if 'magnitude' not in proc.lower()]
    if others:
        out('on the card: ' + '; '.join(others))
    out(f"comfyui: {'up' if s['comfyui_up'] else 'down'}")
    out(f"blender: {'running (the owner has the card)' if s['blender_running'] else 'not running'}")
    return s


def safe_row(ledger_path, result: dict) -> str:
    """the stance as a ledger row (actor hitch: the keeper measured it); returns the row's line"""
    from hitch.smith import ledger
    p = Path(ledger_path)
    row = ledger.append(p, ledger.row(p.parent.name, 'card.safe', 'card', actor='hitch',
                                      status='ok' if result.get('safe') else 'failed',
                                      seconds=result.get('seconds', 0.0), gpu=True,
                                      readings={k: v for k, v in result.items() if k not in ('safe', 'reason', 'seconds')},
                                      error=None if result.get('safe') else result.get('reason')))
    return json.dumps(row, default=str)


def card_cli(a):
    from hitch.smith import card
    card.KEEPER.log = lambda s: print(s, file=sys.stderr, flush=True)     # the keeper's lines: stderr; stdout is data
    if a.card_cmd == 'status':
        card_status(card.KEEPER)
        return 0
    if a.card_cmd == 'release':
        with card.KEEPER._lock():
            lease = card.KEEPER.read_lease()
            if lease:
                card.KEEPER.lease_path.unlink(missing_ok=True)
                card.KEEPER.say(f'release {lease.tenant} pid {lease.pid}: released by hand')
                print(f'released {lease.tenant} (pid {lease.pid})')
            else:
                print('no lease')
        return 0
    if a.card_cmd == 'safe':
        r = card.KEEPER.safe()
        print(json.dumps(r))
        if a.ledger:
            print(f'ledger: {safe_row(a.ledger, r)}')
        return 0 if r['safe'] else 1
    lease = card.KEEPER.acquire(a.tenant, a.mb, a.need, a.timeout)
    try:
        print(json.dumps(lease.dict()))
        if a.hold:
            time.sleep(a.hold)
        else:
            input('Enter releases the lease... ')
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        card.KEEPER.release(lease)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog='hitch', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('card', help='the card keeper (L0)')
    cs = c.add_subparsers(dest='card_cmd', required=True)
    cs.add_parser('status', help='the card in plain lines')
    ac = cs.add_parser('acquire', help='take the lease by rule and hold it')
    ac.add_argument('tenant')
    ac.add_argument('--mb', type=int, default=None, help='GPU MB needed (default: the tenant\'s)')
    ac.add_argument('--need', choices=('gpu', 'cpu', 'either'), default='gpu')
    ac.add_argument('--timeout', type=float, default=180)
    ac.add_argument('--hold', type=float, default=0, help='hold for this many seconds instead of until Enter')
    cs.add_parser('release', help='drop the lease on disk')
    sf = cs.add_parser('safe', help='bring the card to the safe stance')
    sf.add_argument('--ledger', help='append the stance as a ledger row (actor hitch) to this ledger.jsonl')
    a = ap.parse_args(argv)
    if a.cmd == 'card':
        return card_cli(a)
    ap.error(f'no command {a.cmd!r}')


if __name__ == '__main__':
    sys.exit(main())
