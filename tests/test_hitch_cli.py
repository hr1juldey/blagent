"""Phase 1.3: the keeper's CLI (docs/design/HITCH_HERMES_SPEC.md section 4.8): hitch card status | acquire | release | safe,
as `python -m hitch` and as the `hitch` script pyproject installs. No GPU work: status reads, release drops a lease,
acquire takes one on a CPU need and holds it for a moment."""
import json
import os
import subprocess
import sys

from hitch.smith import card

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, PYTHONPATH='src')


def _run(*args, env=None, timeout=90):
    return subprocess.run([sys.executable, '-m', 'hitch', *args], cwd=ROOT, env=env or ENV,
                          capture_output=True, text=True, timeout=timeout)


def test_the_script_entry_is_installed():
    from importlib.metadata import entry_points
    eps = [e for e in entry_points(group='console_scripts') if e.name == 'hitch']
    assert eps and eps[0].value == 'hitch.__main__:main', eps


def test_status_prints_plain_lines_and_exits_zero():
    p = _run('card', 'status')
    assert p.returncode == 0, p.stderr[-400:]
    lines = p.stdout.splitlines()
    assert lines[0].startswith('card: ') and any(l.startswith('free ') or l.startswith('free:') for l in lines)
    assert any(l.startswith('magnitude: ') for l in lines) and lines[-1].startswith('blender: ')


def test_release_without_a_lease_says_so(tmp_path):
    p = _run('card', 'release', env=dict(ENV, HITCH_RUNS=str(tmp_path / 'runs')))
    assert p.returncode == 0 and p.stdout.strip() == 'no lease'


def test_acquire_on_a_cpu_need_holds_and_releases(tmp_path):
    p = _run('card', 'acquire', 'colmap', '--need', 'cpu', '--hold', '0.2', env=dict(ENV, HITCH_RUNS=str(tmp_path)))
    assert p.returncode == 0, p.stderr[-400:]
    lease = json.loads(p.stdout.splitlines()[0])
    assert lease['tenant'] == 'colmap' and lease['gpu'] is False and lease['pid'] != os.getpid()
    assert not (tmp_path / '.card.json').exists(), 'released on exit'


def test_an_unknown_tenant_or_need_is_refused(tmp_path):
    p = _run('card', 'acquire', 'nobody', env=dict(ENV, HITCH_RUNS=str(tmp_path)))
    assert p.returncode != 0 and 'unknown tenant' in p.stderr
    p = _run('card', 'acquire', 'colmap', '--need', 'maybe')
    assert p.returncode != 0


def test_help_names_the_card_commands():
    p = _run('--help')
    assert p.returncode == 0 and 'hitch card status' in p.stdout and 'hitch card safe' in p.stdout
    assert card.classify('', 0) == 'ok'


def test_card_safe_writes_its_stance_as_a_ledger_row(tmp_path, monkeypatch, capsys):
    import hitch.__main__ as cli
    run = tmp_path / '2027-01-02-P1-keeper'
    run.mkdir()
    monkeypatch.setattr(card.KEEPER, 'safe', lambda: {'safe': True, 'free_mb': 11700, 'magnitude_ready_s': 48.5,
                                                       'ping_tokens': 1, 'attempt': 1, 'seconds': 61.0,
                                                       'blender_running': False})
    assert cli.main(['card', 'safe', '--ledger', str(run / 'ledger.jsonl')]) == 0
    from hitch.smith import ledger
    row = ledger.rows(run / 'ledger.jsonl', strict=True)[0]
    assert row['step'] == 'card.safe' and row['actor'] == 'hitch' and row['status'] == 'ok' and row['gpu'] is True
    assert row['readings'] == {'free_mb': 11700, 'magnitude_ready_s': 48.5, 'ping_tokens': 1, 'attempt': 1,
                               'blender_running': False} and row['seconds'] == 61.0
    assert 'ledger: ' in capsys.readouterr().out
    monkeypatch.setattr(card.KEEPER, 'safe', lambda: {'safe': False, 'reason': 'free 800 MB < 9000', 'attempt': 2,
                                                       'seconds': 2.0, 'blender_running': False})
    assert cli.main(['card', 'safe', '--ledger', str(run / 'ledger.jsonl')]) == 1
    row = ledger.rows(run / 'ledger.jsonl', strict=True)[1]
    assert row['status'] == 'failed' and row['error'] == 'free 800 MB < 9000' and ledger.needs_decision(run / 'ledger.jsonl') is False
