"""owner 26 Dec 2026: "don't call the same thing in different names all the places". The CLI's help used to print
`python -m scenesmith`, a command that does not exist; the true one is `python -m blagent.smith` until the rename."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _help():
    p = subprocess.run([sys.executable, '-m', 'blagent.smith', '--help'], cwd=ROOT,
                       env=dict(os.environ, PYTHONPATH='src'), capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr[-400:]
    return p.stdout + p.stderr


def test_the_help_names_the_command_that_runs():
    out = _help()
    assert 'scenesmith' not in out, [l for l in out.splitlines() if 'scenesmith' in l][:3]
    assert re.search(r'usage: python -m blagent\.smith ', out), out[:200]


def test_the_help_lists_the_real_commands():
    m = re.search(r'\{([a-z,]+)\}', _help())
    assert m and m.group(1).split(',') == ['new', 'next', 'answer', 'human', 'build', 'say', 'run', 'check', 'damage', 'shots'], \
        m and m.group(1)
