"""L1, the runner (docs/design/HITCH_HERMES_SPEC.md section 5): steps with kinds, ledger.jsonl, state.json, resume,
the failure table, needs-decision. The runner is the only writer of ledger and state. Nothing here decides: it
executes the rules.

A step (Step) runs its fn(ctx) in a child process that is a session of its own, so a kill reaches its children.
The child writes one result file (runs/<run-id>/steps/<step>.<attempt>.json); the parent classifies: ok, or the
class from the keeper (oom | 503 | timeout | crash), or stopped (the human's Stop). On a failure: safe(), then the
step's retry rule once (oom: halve the frames and the mb; 503: the stance awaited ready, then once; timeout: once
at 1.5x; crash: once); the same class twice, or a stance not reached: the step is needs-decision, the run stops,
state.safe says whether the card is safe, and the ledger row says why. Resume continues at the first step not ok.

Stop: runs/<run-id>/.stop (any process may write it) plus the kill of the step's process group recorded in
runs/<run-id>/.step.json (SIGTERM, then SIGKILL after the grace: a child that ignores SIGTERM dies within 3 s).
One active run per machine: runs/.runner.lock (flock); a second run is refused (RunActive).
"""
import fcntl
import json
import os
import signal
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from hitch.smith import card, ledger

RULES = ('halve', 'wait', 'x1.5', 'once')
DEFAULT_RETRY = {'oom': 'halve', '503': 'wait', 'timeout': 'x1.5', 'crash': 'once'}
THREAD_VARS = ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')


class RunActive(RuntimeError):
    """another run holds the machine's lock (section 2: one active run per machine)"""


def child_main(step, ctx, result_path):
    """the step's process (spawned: a fresh interpreter, then a session of its own): run fn(ctx), write one result
    file, exit. A failure carries its class from the keeper's patterns."""
    os.setsid()
    for var in THREAD_VARS:
        os.environ[var] = str(ctx.threads)
    t0 = time.time()
    result = {'ok': False, 'readings': {}, 'tokens': None, 'cls': 'crash', 'error': None}
    try:
        out = dict(step.fn(ctx) or {})
        tokens = out.pop('tokens', None)
        result.update(ok=True, cls='ok', readings=out, tokens=tokens)
    except BaseException as e:
        tb = traceback.format_exc()
        cls = card.classify(tb, 1)
        result.update(cls=cls, error=f'{cls}: {type(e).__name__}: {str(e)[:300]}')
    result['seconds'] = round(time.time() - t0, 3)
    Path(result_path).write_text(json.dumps(result, default=str))
    os._exit(0)


@dataclass
class Step:
    name: str
    kind: str
    fn: object                                      # fn(ctx) -> dict of readings (a 'tokens' key goes to the row)
    need: str = 'gpu'                               # gpu | cpu | either
    timeout: float = 900
    gpu_mb: int = 0
    threads: int = 8
    actor: str = 'hitch'
    retry: dict = field(default_factory=dict)
    tenant: str = None                              # the card's tenant; default from the kind

    def __post_init__(self):
        if self.actor not in ledger.ACTORS:
            raise ledger.LedgerError(f'step {self.name}: actor {self.actor!r} is not one of {ledger.ACTORS}')
        if self.need not in card.NEEDS:
            raise card.CardError(f'step {self.name}: need {self.need!r} is not one of {card.NEEDS}')
        r = dict(DEFAULT_RETRY)
        r.update(self.retry or {})
        bad = [k for k, v in r.items() if v not in RULES]
        if bad:
            raise ValueError(f'step {self.name}: retry rules {bad} are not among {RULES}')
        self.retry = r
        if not self.tenant:
            head, _, tail = self.kind.partition('.')
            self.tenant = {'model': 'magnitude', 'judge': 'magnitude', 'comfy': 'comfyui'}.get(head, tail or head)


@dataclass
class Context:
    """what a step's fn gets: the run folder, the lease and the frames; the retry rules change scale, frames, mb"""
    run_dir: Path
    lease: object
    frames: list
    scale: float = 1.0
    threads: int = 8
    timeout: float = 900
    attempt: int = 1
    step: str = ''
    gpu_mb: int = 0


class Runner:
    def __init__(self, runs_dir=None, keeper=None, log=print, term_grace=2.0):
        self.runs_dir = Path(runs_dir or card.RUNS_DIR)
        self.keeper = keeper or card.KEEPER
        self.log = log or (lambda s: None)
        self.term_grace = term_grace
        self.safe = True

    def say(self, text: str) -> None:
        self.log(f'[run {time.strftime("%H:%M:%S")}] {text}')

    # ---- files
    @property
    def lock_path(self) -> Path:
        return self.runs_dir / '.runner.lock'

    def _lock(self):
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        f = open(self.lock_path, 'a+')
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            f.close()
            raise RunActive('another run is active on this machine (runs/.runner.lock is held)')
        return f

    @staticmethod
    def _stop_requested(run_dir) -> bool:
        return (Path(run_dir) / '.stop').exists()

    @staticmethod
    def _marker(run_dir):
        try:
            return json.loads((Path(run_dir) / '.step.json').read_text())
        except (OSError, ValueError):
            return None

    def _write_marker(self, run_dir, step, pid, attempt) -> None:
        (Path(run_dir) / '.step.json').write_text(json.dumps(
            {'step': step, 'pid': pid, 'pgid': pid, 'attempt': attempt, 'since': ledger.now(), 'runner': os.getpid()}))

    # ---- the parent
    def _group_alive(self, pgid) -> bool:
        try:
            os.killpg(pgid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False

    def _signal_group(self, pgid, sig, wait=1.0) -> bool:
        """signal every process in the group; the child's setsid may still be pending, so retry a moment"""
        t0 = time.time()
        while True:
            try:
                os.killpg(pgid, sig)
                return True
            except ProcessLookupError:
                if time.time() - t0 > wait:
                    return False
                time.sleep(0.02)
            except PermissionError:
                return False

    def kill_group(self, pgid, proc=None) -> str:
        """SIGTERM the group, wait the grace, SIGKILL what is left; returns the signal that ended it. proc: our own
        child, joined as we go so its zombie does not read as a live member of the group"""
        self._signal_group(pgid, signal.SIGTERM)
        t0 = time.time()
        while time.time() - t0 < self.term_grace:
            if proc is not None:
                proc.join(timeout=0.05)
            if not self._group_alive(pgid):
                return 'SIGTERM'
            time.sleep(0.02)
        self._signal_group(pgid, signal.SIGKILL, wait=0)
        if proc is not None:
            proc.join(timeout=3)
        t0 = time.time()
        while time.time() - t0 < 1.0 and self._group_alive(pgid):
            time.sleep(0.02)
        return 'SIGKILL'

    def _execute(self, step, ctx, run_dir, timeout):
        import multiprocessing as mp
        result_path = Path(run_dir) / 'steps' / f'{step.name}.{ctx.attempt}.json'
        result_path.parent.mkdir(exist_ok=True)
        result_path.unlink(missing_ok=True)
        p = mp.get_context('spawn').Process(target=child_main, args=(step, ctx, str(result_path)))
        p.start()
        self._write_marker(run_dir, step.name, p.pid, ctx.attempt)
        t0 = time.time()
        timed_out = stopped = False
        try:
            while p.is_alive():
                if self._stop_requested(run_dir):
                    stopped = True
                    self.kill_group(p.pid, p)
                    break
                if time.time() - t0 > timeout:
                    timed_out = True
                    self.say(f'{step.name}: timeout after {timeout:.0f} s')
                    self.kill_group(p.pid, p)
                    break
                time.sleep(0.05)
            p.join(timeout=10)
        finally:
            (Path(run_dir) / '.step.json').unlink(missing_ok=True)
        try:
            result = json.loads(result_path.read_text())
        except (OSError, ValueError):
            result = None
        wall = round(time.time() - t0, 3)
        res = {'ok': False, 'status': 'failed', 'cls': 'crash', 'error': None, 'readings': {}, 'tokens': None,
               'seconds': round(float(result['seconds']), 3) if result and 'seconds' in result else wall}
        if stopped or self._stop_requested(run_dir):
            res.update(status='stopped', cls='stopped', error='stopped by hand', seconds=wall)
        elif timed_out:
            res.update(cls='timeout', status='failed', error=f'timeout: the step did not finish in {timeout:.0f} s',
                       seconds=wall)
        elif result is None:
            code = p.exitcode
            res.update(cls='crash', error=f'crash: the step process ended without a result (exit {code})', seconds=wall)
        elif result['ok']:
            res.update(ok=True, status='ok', cls='ok', readings=result['readings'], tokens=result.get('tokens'))
        else:
            res.update(cls=result['cls'], error=result['error'])
        return res

    # ---- one step with its retry rules
    def _row(self, run_dir, step, status, attempt, lease, res, error=None):
        return ledger.append(Path(run_dir) / 'ledger.jsonl',
                             ledger.row(Path(run_dir).name, step.name, step.kind, actor=step.actor, status=status,
                                        seconds=res.get('seconds', 0.0), attempt=attempt,
                                        gpu=bool(lease and getattr(lease, 'gpu', False)), threads=step.threads,
                                        tokens=res.get('tokens'), readings=res.get('readings') or {}, error=error))

    def _run_step(self, step, entry, frames, run_dir) -> None:
        attempt, scale, fr, mb, timeout, applied = 0, 1.0, list(frames), int(step.gpu_mb or 0), float(step.timeout), set()
        last = {'readings': {}, 'seconds': 0.0, 'tokens': None}
        while True:
            if self._stop_requested(run_dir):
                (Path(run_dir) / '.stop').unlink(missing_ok=True)
                self._row(run_dir, step, 'stopped', attempt, None, last, error='stopped by hand before the step ran')
                entry.update(status='stopped')
                self.say(f'{step.name}: stopped')
                return
            attempt += 1
            try:
                lease = self.keeper.acquire(step.tenant, mb or None, step.need)
            except card.CardBusy as e:
                self._row(run_dir, step, 'needs-decision', attempt - 1, None, last, error=f'card busy: {e}')
                entry.update(status='needs-decision', attempts=attempt - 1)
                self.say(f'{step.name}: needs-decision (card busy: {e})')
                return
            ctx = Context(Path(run_dir), lease, fr, scale, step.threads, timeout, attempt, step.name, mb)
            self.say(f'{step.name}: attempt {attempt} (need {step.need}, {mb} MB, timeout {timeout:.0f} s)')
            res = self._execute(step, ctx, run_dir, timeout)
            self.keeper.release(lease)
            last = res
            if res['ok']:
                self._row(run_dir, step, 'ok', attempt, lease, res)
                entry.update(status='ok', attempts=attempt)
                self.say(f'{step.name}: ok in {res["seconds"]} s {res["readings"]}')
                return
            if res['status'] == 'stopped':
                (Path(run_dir) / '.stop').unlink(missing_ok=True)
                self._row(run_dir, step, 'stopped', attempt, lease, res, error=res['error'])
                entry.update(status='stopped', attempts=attempt)
                s = self.keeper.safe()
                self.safe = bool(s.get('safe'))
                self.say(f'{step.name}: stopped; safe {self.safe}')
                return
            s = self.keeper.safe()                               # the stance after every failure
            self.safe = bool(s.get('safe'))
            self._row(run_dir, step, 'failed', attempt, lease, res, error=res['error'])
            self.say(f'{step.name}: {res["error"]} (safe {self.safe})')
            if not self.safe:
                why = f'the safe stance was not reached after {res["cls"]}: {s.get("reason")}'
            else:
                rule = step.retry.get(res['cls'], 'once')
                if res['cls'] in applied:
                    why = f'{res["cls"]} twice (the rule {rule} was applied once): needs a human'
                else:
                    applied.add(res['cls'])
                    if rule == 'halve':
                        scale, fr, mb = scale / 2, fr[::2], mb // 2
                    elif rule == 'x1.5':
                        timeout *= 1.5
                    self.say(f'{step.name}: rule {res["cls"]} -> {rule}')
                    continue
            self._row(run_dir, step, 'needs-decision', attempt, lease, res, error=why)
            entry.update(status='needs-decision', attempts=attempt)
            self.say(f'{step.name}: needs-decision ({why})')
            return

    # ---- the run
    def _load_state(self, run_dir, steps, resume) -> dict:
        p = Path(run_dir) / 'state.json'
        state = {'run': Path(run_dir).name, 'steps': [], 'next': None, 'safe': True}
        if resume and p.exists():
            try:
                state = json.loads(p.read_text())
            except ValueError:
                state = {'run': Path(run_dir).name, 'steps': [], 'next': None, 'safe': True}
        by = {s['name']: s for s in state.get('steps', [])}
        state['steps'] = [by.get(s.name, {'name': s.name, 'status': 'pending', 'attempts': 0}) if resume
                          else {'name': s.name, 'status': 'pending', 'attempts': 0} for s in steps]
        state['run'] = Path(run_dir).name
        return state

    def _save(self, run_dir, state) -> None:
        state['next'] = next((s['name'] for s in state['steps'] if s['status'] != 'ok'), None)
        tmp = Path(run_dir) / 'state.json.tmp'
        tmp.write_text(json.dumps(state, indent=1))
        os.replace(tmp, Path(run_dir) / 'state.json')

    def run(self, steps, run_dir, resume=True, frames=None) -> dict:
        run_dir = Path(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        lock = self._lock()
        run_marker = self.runs_dir / '.run.json'
        run_marker.write_text(json.dumps({'run': run_dir.name, 'pid': os.getpid(), 'since': ledger.now()}))
        try:
            state = self._load_state(run_dir, steps, resume)
            self.safe = True
            self._save(run_dir, state)
            for step in steps:
                entry = next(s for s in state['steps'] if s['name'] == step.name)
                if resume and entry['status'] == 'ok':
                    self.say(f'{step.name}: ok already, skipped')
                    continue
                self._run_step(step, entry, frames or [], run_dir)
                state['safe'] = self.safe
                self._save(run_dir, state)
                if entry['status'] in ('needs-decision', 'stopped'):
                    break
            return state
        finally:
            run_marker.unlink(missing_ok=True)
            lock.close()

    # ---- stop
    def _runner_alive(self) -> bool:
        try:
            m = json.loads((self.runs_dir / '.run.json').read_text())
            return card._alive(int(m['pid']))
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def stop(self, run_dir, timeout=5.0) -> dict:
        """the human's Stop (the button outranks every rule): the active step's process group dies, the runner marks
        the step stopped and reaches the stance; from any process. With no run active: nothing to stop."""
        run_dir = Path(run_dir)
        t0 = time.time()
        marker = self._marker(run_dir)
        if not marker and not self._runner_alive():
            return {'stopped': False, 'seconds': round(time.time() - t0, 2), 'reason': 'no active run'}
        (run_dir / '.stop').write_text(ledger.now())
        if marker:
            self.kill_group(int(marker['pgid']))
        while time.time() - t0 < timeout:
            try:
                st = json.loads((run_dir / 'state.json').read_text())
                if any(s['status'] == 'stopped' for s in st['steps']) and not self._marker(run_dir):
                    break
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.05)
        return {'stopped': True, 'seconds': round(time.time() - t0, 2)}


def status(run_dir) -> dict:
    """state.json plus the last ledger row and the active step marker"""
    run_dir = Path(run_dir)
    try:
        state = json.loads((run_dir / 'state.json').read_text())
    except (OSError, ValueError):
        state = None
    rows = ledger.rows(run_dir / 'ledger.jsonl')
    return {'run': run_dir.name, 'state': state, 'last': rows[-1] if rows else None, 'step': Runner._marker(run_dir),
            'stop': Runner._stop_requested(run_dir)}
