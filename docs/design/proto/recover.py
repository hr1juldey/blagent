"""Q4 prototype: failure -> action. Pure Python, for src/blagent/smith/recover.py."""
import hashlib
import json
from dataclasses import asdict, dataclass, field

ACTIONS = ('solve', 'recalibrate', 'reask', 'change_part', 'second_view', 'ask_human', 'placeholder')
#             tokens  seconds  p(fix) prior
COST = {'solve':       (0,    0.1, 0.70),
        'recalibrate': (0,    1.0, 0.60),
        'reask':       (1500, 8.0, 0.45),
        'change_part': (900,  6.0, 0.35),
        'second_view': (1500, 8.0, 0.80),
        'ask_human':   (0,   60.0, 0.90),
        'placeholder': (0,    0.1, 1.00)}
LADDER = {'room':      ('recalibrate', 'reask', 'second_view', 'ask_human'),
          'placement': ('solve', 'reask', 'second_view', 'ask_human', 'placeholder'),
          'geometry':  ('reask', 'change_part', 'second_view', 'ask_human', 'placeholder'),
          'material':  ('reask', 'second_view', 'ask_human', 'placeholder')}
RANK = {'room': 0, 'geometry': 1, 'placement': 2, 'material': 3}      # upstream first
BUDGET = dict(rounds=3, tokens=30000, seconds=300.0, questions=3)   # rounds: model or human actions per failure
FREE = ('solve', 'recalibrate', 'placeholder')                       # code only: not counted as a round
SEC_PER_TOKEN = 0.004                                               # exchange rate that puts tokens in seconds


@dataclass
class Failure:
    cls: str                 # room | placement | geometry | material
    item: str                # item id, or surface name for class room
    code: str
    value: float             # the gate's number
    bar: float               # what it had to reach
    conf: float = 1.0        # how sure the DETECTOR is (0..1), not the model
    evidence: dict = field(default_factory=dict)

    def key(s):
        return f'{s.cls}:{s.item}:{s.code}'

    def sig(s):
        """same evidence -> same sig: an action is never repeated on an unchanged input"""
        return hashlib.sha1(json.dumps(s.evidence, sort_keys=True).encode()).hexdigest()[:10]

    def excess(s):
        return abs(s.value - s.bar) / max(abs(s.bar), 1e-9)


def p_fix(action, cls, ledger):
    """the prior, pulled toward what this ledger saw (prior weighted as 4 trials)"""
    rows = [x for x in ledger if x['action'] == action and x['cls'] == cls and x.get('outcome') in ('fixed', 'still')]
    return (4 * COST[action][2] + sum(x['outcome'] == 'fixed' for x in rows)) / (4 + len(rows))


def price(action, cls, ledger):
    """expected seconds-equivalent per fix: lower goes first"""
    tok, sec, _ = COST[action]
    return (sec + SEC_PER_TOKEN * tok) / p_fix(action, cls, ledger)


def choose(f, tried, spent, budget=BUDGET, available=ACTIONS, ledger=()):
    """next action for f. tried: {(action, sig)} already spent on this failure."""
    allowed = ('ask_human',) if f.conf < 0.5 else tuple(a for a in LADDER[f.cls] if a != 'placeholder')
    rounds = sum(1 for a, _ in tried if a not in FREE)
    for a in sorted(allowed, key=lambda a: price(a, f.cls, ledger)):
        tok, sec, _ = COST[a]
        if a not in available or (a, f.sig()) in tried:
            continue
        if a not in FREE and rounds >= budget['rounds'] and a != 'ask_human':
            continue
        if sum(1 for x, _ in tried if x == a) >= (2 if a == 'reask' else 1):
            continue
        if a == 'ask_human' and spent['questions'] >= budget['questions']:
            continue
        if spent['tokens'] + tok > budget['tokens'] or spent['seconds'] + sec > budget['seconds']:
            continue
        return a
    return 'placeholder' if f.cls != 'room' and ('placeholder', f.sig()) not in tried else None


def recover(detect, execute, ledger, budget=BUDGET, available=ACTIONS):
    """detect() -> [Failure] (cheap: no render). execute(action, failure) -> dict(tokens=, ...). One action per
    round per failure; upstream classes first, then largest excess. Every action is appended to `ledger`."""
    spent = dict(tokens=0, seconds=0.0, questions=0)
    tried, parked = {}, {}
    fails = detect()
    for row in ledger:                       # an earlier run: do not repeat what did not work on the same evidence
        if row.get('outcome') == 'still':
            tried.setdefault(f"{row['cls']}:{row['item']}:{row['code']}", set()).add((row['action'], row['sig']))
    for rnd in range(1, budget['rounds'] * len(RANK) + 1):
        live = [f for f in fails if f.key() not in parked]
        if not live:
            break
        rank = min(RANK[f.cls] for f in live)
        for f in sorted((f for f in live if RANK[f.cls] == rank), key=lambda f: -f.excess()):
            t = tried.setdefault(f.key(), set())
            a = choose(f, t, spent, budget, available, ledger)
            if a is None:
                parked[f.key()] = 'open'
                continue
            r = execute(a, f) or {}
            t.add((a, f.sig()))
            tok, sec, _ = COST[a]
            spent['tokens'] += r.get('tokens', tok)
            spent['seconds'] += r.get('seconds', sec)
            spent['questions'] += a == 'ask_human'
            ledger.append(dict(round=rnd, action=a, sig=f.sig(), tokens=r.get('tokens', tok),
                               seconds=r.get('seconds', sec), **{k: v for k, v in asdict(f).items() if k != 'evidence'}))
            if a == 'placeholder':
                parked[f.key()] = 'degraded'
        after = detect()
        now = {f.key(): f for f in after}
        for row in ledger:
            if row.get('round') == rnd and 'outcome' not in row:        # rows of earlier runs have one
                key = f"{row['cls']}:{row['item']}:{row['code']}"
                row['outcome'] = ('degraded' if row['action'] == 'placeholder' else
                                  'fixed' if key not in now else 'still')
                row['after'] = now[key].value if key in now else None
        fails = after
    open_ = [f for f in fails if parked.get(f.key()) != 'degraded']
    return dict(open=open_, degraded=[k for k, v in parked.items() if v == 'degraded'], spent=spent)
