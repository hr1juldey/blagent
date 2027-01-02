"""L1, the runner (docs/design/HITCH_HERMES_SPEC.md section 5.4): T1 to T9 as the spec numbers them, with a fake
keeper (no card) and step functions that stand for real ones. Every step runs in a child process group."""
import json
import os
import signal
import subprocess
import sys
import threading
import time
import types

import pytest

from hitch.smith import card, ledger, runner


class FakeKeeper:
    def __init__(self, safe=True, busy=False):
        self.calls, self.safe_ok, self.busy = [], safe, busy

    def acquire(self, tenant, mb, need='gpu', timeout=180):
        self.calls.append(('acquire', tenant, mb, need))
        if self.busy:
            raise card.CardBusy('blender-owner holds the card')
        return types.SimpleNamespace(tenant=tenant, gpu=need == 'gpu', mb=mb, pid=os.getpid())

    def release(self, lease):
        self.calls.append(('release', lease.tenant))

    def safe(self):
        self.calls.append(('safe',))
        return {'safe': self.safe_ok, 'free_mb': 11000 if self.safe_ok else 800}

    def say(self, text):
        pass


# ---- step functions (module level: the child process runs them after a fork)
def ok_step(ctx):
    return {'x': 1, 'scale': ctx.scale, 'frames': len(ctx.frames), 'timeout': ctx.timeout, 'threads': ctx.threads}


def tokens_step(ctx):
    return {'tokens': {'prompt': 120, 'completion': 7}, 'instances': 3}


def oom_always(ctx):
    raise RuntimeError('CUDA out of memory. Tried to allocate 700.00 MiB')


def oom_until_half(ctx):
    if ctx.scale > 0.5:
        raise RuntimeError('CUDA out of memory')
    return {'half': True}


def fifty_three_once(ctx):
    if ctx.attempt == 1:
        raise RuntimeError('Error code: 503 - Local inference service is starting')
    return {'recovered': True}


def slow_once(ctx):
    time.sleep(3.0 if ctx.attempt == 1 else 0.05)
    return {'woke': True}


def crash_once(ctx):
    if ctx.attempt == 1:
        raise ValueError('boom')
    return {'second': True}


def killed_worker(ctx):
    """E5 at the runner level: the step's own worker (a model call standing in) is killed by hand mid-step; the step
    sees it end, fails, and the rule runs it once more with a fresh worker"""
    if ctx.attempt == 1:
        p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        (ctx.run_dir / 'worker.pid').write_text(str(p.pid))
        code = p.wait()
        raise RuntimeError(f'the worker ended with exit {code}')
    return {'worker': 'restarted'}


def stubborn_tree(ctx):
    """a child that ignores SIGTERM, and its child; the group must die by SIGKILL"""
    p = subprocess.Popen([sys.executable, '-c',
                          'import signal, sys, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)'])
    (ctx.run_dir / 'stubborn.pid').write_text(str(p.pid))
    time.sleep(60)


def _rows(run_dir):
    return ledger.rows(run_dir / 'ledger.jsonl', strict=True)


def _state(run_dir):
    return json.loads((run_dir / 'state.json').read_text())


def _dead(pid, wait=3.0):
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def box(tmp_path):
    run_dir = tmp_path / '2027-01-02-T3-room-osa'
    run_dir.mkdir()
    (run_dir / 'frames').mkdir()
    frames = sorted((run_dir / 'frames').glob('*.png'))
    k = FakeKeeper()
    lines = []
    r = runner.Runner(runs_dir=tmp_path, keeper=k, log=lines.append, term_grace=0.5)
    r.box = dict(run_dir=run_dir, frames=[f'f{i}.png' for i in range(16)], keeper=k, lines=lines)
    return r


def test_t1_a_passing_step_writes_ok_and_its_readings(box):
    r = box
    s = runner.Step('observe.colmap', 'observe.colmap', ok_step, need='cpu')
    state = r.run([s], r.box['run_dir'], frames=r.box['frames'])
    row = _rows(r.box['run_dir'])[0]
    assert row['status'] == 'ok' and row['actor'] == 'hitch' and row['step'] == 'observe.colmap'
    assert row['readings'] == {'x': 1, 'scale': 1.0, 'frames': 16, 'timeout': 900, 'threads': 8}
    assert row['gpu'] is False and row['attempt'] == 1 and row['error'] is None
    assert state['steps'] == [{'name': 'observe.colmap', 'status': 'ok', 'attempts': 1}] and state['next'] is None
    assert state['safe'] is True and r.box['keeper'].calls == [('acquire', 'colmap', None, 'cpu'), ('release', 'colmap')]
    assert not (r.box['run_dir'] / '.step.json').exists()


def test_t1b_tokens_come_out_of_the_readings_into_the_row(box):
    r = box
    s = runner.Step('model.owner', 'model.owner', tokens_step, need='gpu', gpu_mb=11500, actor='qwen4-local', tenant='magnitude')
    r.run([s], r.box['run_dir'])
    row = _rows(r.box['run_dir'])[0]
    assert row['tokens'] == {'prompt': 120, 'completion': 7} and row['readings'] == {'instances': 3}
    assert row['actor'] == 'qwen4-local' and row['gpu'] is True


def test_t2_an_oom_is_retried_at_half_and_then_needs_decision(box):
    r = box
    s = runner.Step('observe.sam3', 'observe.sam3', oom_always, gpu_mb=9000, timeout=10)
    state = r.run([s], r.box['run_dir'], frames=r.box['frames'])
    rows = _rows(r.box['run_dir'])
    assert [x['status'] for x in rows] == ['failed', 'failed', 'needs-decision']
    assert all(x['error'].startswith('oom') for x in rows[:2]) and 'oom' in rows[2]['error'] and 'twice' in rows[2]['error']
    assert [x['attempt'] for x in rows] == [1, 2, 2]
    assert state['steps'][0]['status'] == 'needs-decision' and state['steps'][0]['attempts'] == 2
    assert state['next'] == 'observe.sam3' and state['safe'] is True
    assert r.box['keeper'].calls.count(('safe',)) == 2, 'the safe stance after every failure'
    acquires = [c for c in r.box['keeper'].calls if c[0] == 'acquire']
    assert acquires == [('acquire', 'sam3', 9000, 'gpu'), ('acquire', 'sam3', 4500, 'gpu')], 'the mb halved on retry'
    assert ledger.needs_decision(r.box['run_dir'] / 'ledger.jsonl') is True


def test_t2b_the_halved_retry_passes_with_half_the_frames(box):
    r = box
    s = runner.Step('observe.sam3', 'observe.sam3', oom_until_half, gpu_mb=9000)
    state = r.run([s], r.box['run_dir'], frames=r.box['frames'])
    rows = _rows(r.box['run_dir'])
    assert [x['status'] for x in rows] == ['failed', 'ok'] and rows[1]['readings'] == {'half': True}
    assert state['steps'][0] == {'name': 'observe.sam3', 'status': 'ok', 'attempts': 2} and state['next'] is None


def test_t3_a_503_is_awaited_and_passes_on_retry(box):
    r = box
    s = runner.Step('model.author', 'model.author', fifty_three_once, tenant='magnitude')
    state = r.run([s], r.box['run_dir'])
    rows = _rows(r.box['run_dir'])
    assert [x['status'] for x in rows] == ['failed', 'ok'] and rows[0]['error'].startswith('503')
    calls = r.box['keeper'].calls
    assert calls.index(('safe',)) < calls.index(('acquire', 'magnitude', None, 'gpu'), 1), 'awaited ready before the retry'
    assert state['steps'][0]['attempts'] == 2


def test_t4_a_timeout_is_retried_once_at_one_and_a_half(box):
    r = box
    s = runner.Step('assemble.osa', 'assemble.osa', slow_once, need='cpu', timeout=0.6)
    t0 = time.time()
    state = r.run([s], r.box['run_dir'])
    rows = _rows(r.box['run_dir'])
    assert [x['status'] for x in rows] == ['failed', 'ok']
    assert rows[0]['error'].startswith('timeout') and rows[1]['readings'] == {'woke': True}
    assert state['steps'][0]['attempts'] == 2 and time.time() - t0 < 4


def test_t5_resume_skips_ok_steps_and_continues_at_the_first_not_ok(box):
    r = box
    a = runner.Step('observe.colmap', 'observe.colmap', ok_step, need='cpu')
    b = runner.Step('observe.sam3', 'observe.sam3', crash_once, need='cpu')
    first = r.run([a, b], r.box['run_dir'], frames=r.box['frames'])
    assert first['steps'][0]['status'] == 'ok' and first['steps'][1]['status'] == 'ok' and first['next'] is None
    r.box['keeper'].calls.clear()
    again = r.run([a, b], r.box['run_dir'], frames=r.box['frames'], resume=True)
    assert again['steps'][0]['attempts'] == 1 and [c for c in r.box['keeper'].calls if c[0] == 'acquire'] == []
    assert len(_rows(r.box['run_dir'])) == 3, 'nothing ran again'


def test_t5b_a_crash_twice_is_needs_decision_and_the_run_stops(box):
    r = box
    a = runner.Step('observe.sam3', 'observe.sam3', oom_always, need='cpu')
    b = runner.Step('assemble.osa', 'assemble.osa', ok_step, need='cpu')
    state = r.run([a, b], r.box['run_dir'], frames=r.box['frames'])
    assert state['steps'][0]['status'] == 'needs-decision' and state['steps'][1]['attempts'] == 0
    assert state['next'] == 'observe.sam3' and state['safe'] is True
    assert [x['step'] for x in _rows(r.box['run_dir'])] == ['observe.sam3'] * 3, 'the run stopped at the first step'


def test_t6_stop_kills_the_group_and_marks_stopped(box):
    r = box
    s = runner.Step('assemble.osa', 'assemble.osa', stubborn_tree, need='cpu', timeout=60)
    t = threading.Thread(target=r.run, args=([s], r.box['run_dir'], r.box['frames']))
    t.start()
    pid_file = r.box['run_dir'] / 'stubborn.pid'
    t0 = time.time()
    while not pid_file.exists() and time.time() - t0 < 10:
        time.sleep(0.05)
    assert pid_file.exists(), 'the step started'
    stubborn = int(pid_file.read_text())
    time.sleep(0.3)
    t1 = time.time()
    out = r.stop(r.box['run_dir'])
    t.join(timeout=10)
    assert out['stopped'] is True and out['seconds'] < 3 and time.time() - t1 < 3
    assert _dead(stubborn), 'the SIGTERM-ignoring grandchild died by SIGKILL within 3 s'
    state = _state(r.box['run_dir'])
    assert state['steps'][0]['status'] == 'stopped' and state['safe'] is True
    rows = _rows(r.box['run_dir'])
    assert rows[-1]['status'] == 'stopped' and rows[-1]['step'] == 'assemble.osa'
    assert r.box['keeper'].calls[-1] == ('safe',) and not (r.box['run_dir'] / '.step.json').exists()


def test_t6b_stop_with_no_active_run_stops_nothing(box):
    r = box
    out = r.stop(r.box['run_dir'])
    assert out['stopped'] is False and 'no active run' in out['reason'] and not (r.box['run_dir'] / '.stop').exists()
    state = r.run([runner.Step('observe.colmap', 'observe.colmap', ok_step, need='cpu')], r.box['run_dir'])
    assert state['steps'][0]['status'] == 'ok' and not (r.runs_dir / '.run.json').exists()


def test_t7_the_safe_stance_is_reached_after_a_failure(box):
    r = box
    s = runner.Step('observe.sam3', 'observe.sam3', crash_once, need='cpu')
    r.run([s], r.box['run_dir'])
    assert ('safe',) in r.box['keeper'].calls and _state(r.box['run_dir'])['safe'] is True
    r.box['run_dir'].joinpath('ledger.jsonl').unlink()
    r.box['keeper'].safe_ok = False                          # the stance not reached: the run stops for a human
    state = r.run([runner.Step('observe.sam3', 'observe.sam3', oom_always, need='cpu')], r.box['run_dir'], resume=False)
    assert state['safe'] is False and state['steps'][0]['status'] == 'needs-decision'
    assert 'safe stance' in _rows(r.box['run_dir'])[-1]['error'] and _state(r.box['run_dir'])['safe'] is False


def test_t8_the_actor_is_in_every_row_and_a_row_without_it_is_rejected(box):
    r = box
    with pytest.raises(ledger.LedgerError):
        runner.Step('x', 'x', ok_step, actor='nobody')
    with pytest.raises(card.CardError):
        runner.Step('x', 'x', ok_step, need='maybe')
    r.run([runner.Step('observe.program', 'observe.program', ok_step, need='cpu', actor='qwen4-local'),
           runner.Step('model.judge', 'model.judge', crash_once, need='cpu', actor='qwen4-local', tenant='magnitude')],
          r.box['run_dir'])
    rows = _rows(r.box['run_dir'])
    assert rows and all(x['actor'] == 'qwen4-local' for x in rows)
    assert ledger.rows(r.box['run_dir'] / 'ledger.jsonl', strict=True) == rows


def test_t9_a_second_run_is_refused_while_the_first_is_active(box):
    r = box
    s = runner.Step('assemble.osa', 'assemble.osa', slow_once, need='cpu', timeout=30)
    t = threading.Thread(target=r.run, args=([s], r.box['run_dir']))
    t.start()
    time.sleep(0.5)
    other = runner.Runner(runs_dir=r.runs_dir, keeper=FakeKeeper(), log=lambda s: None)
    with pytest.raises(runner.RunActive):
        other.run([s], r.box['run_dir'] / 'other')
    r.stop(r.box['run_dir'])
    t.join(timeout=10)
    assert other.run([runner.Step('observe.colmap', 'observe.colmap', ok_step, need='cpu')],
                     r.box['run_dir'] / 'other')['steps'][0]['status'] == 'ok'


def test_e5_at_the_runner_level_a_killed_worker_is_recovered_by_rule(box):
    r = box
    s = runner.Step('model.owner', 'model.owner', killed_worker, tenant='magnitude', timeout=30)
    t = threading.Thread(target=r.run, args=([s], r.box['run_dir']))
    t.start()
    pid_file = r.box['run_dir'] / 'worker.pid'
    t0 = time.time()
    while not pid_file.exists() and time.time() - t0 < 10:
        time.sleep(0.05)
    time.sleep(0.3)
    os.kill(int(pid_file.read_text()), signal.SIGKILL)      # kill -9 of the worker mid-step
    t.join(timeout=30)
    rows = _rows(r.box['run_dir'])
    assert [x['status'] for x in rows] == ['failed', 'ok'], 'the failure in the ledger, then the recovery by rule'
    assert 'exit -9' in rows[0]['error'] and rows[0]['error'].startswith('crash')
    assert rows[1]['readings'] == {'worker': 'restarted'} and rows[1]['attempt'] == 2
    assert r.box['keeper'].calls.count(('safe',)) == 1, 'the stance after the failure, once'
    assert _state(r.box['run_dir'])['steps'][0]['status'] == 'ok'


def test_a_card_busy_step_is_needs_decision_without_running(box):
    r = box
    r.box['keeper'].busy = True
    s = runner.Step('observe.sam3', 'observe.sam3', ok_step, gpu_mb=9000)
    state = r.run([s], r.box['run_dir'])
    row = _rows(r.box['run_dir'])[0]
    assert row['status'] == 'needs-decision' and 'blender-owner' in row['error'] and row['attempt'] == 0
    assert state['steps'][0]['status'] == 'needs-decision' and state['safe'] is True
