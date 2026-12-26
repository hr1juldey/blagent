"""owner 26 Dec 2026: the README "is not real, it is still talking about EIDO", is outdated in its architecture, uses
white on green and a Mermaid diagram too deep to scroll. It is written last, under one name, and kept true here:
the name, the commands (each one the CLI really offers), the paths and images it names, and its shape."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT = open(os.path.join(ROOT, 'README.md'), encoding='utf-8').read()


def _commands():
    p = subprocess.run([sys.executable, '-m', 'blagent.smith', '--help'], cwd=ROOT,
                       env=dict(os.environ, PYTHONPATH='src'), capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr[-300:]
    return set(re.search(r'\{([a-z,]+)\}', p.stdout).group(1).split(','))


def test_one_name_and_no_retired_ones():
    assert TEXT.startswith('# Hitch'), TEXT[:60]
    for retired in ('Eido', 'EIDO', 'scenesmith', 'blagent.run', 'blagent.cli'):
        assert retired not in TEXT, retired


def test_every_command_in_the_readme_is_real():
    used = re.findall(r'(?:uv run )?python -m blagent\.smith ([a-z]+)', TEXT)
    assert used, 'the README shows no command'
    assert set(used) <= _commands(), set(used) - _commands()


def test_every_path_and_image_named_exists():
    named = [rel for rel in re.findall(r'\]\(([^)#\s]+)\)', TEXT) if not rel.startswith('http')]
    assert named, 'the README names no file of its own'
    for rel in named:
        assert os.path.exists(os.path.join(ROOT, rel)), rel


def test_plain_and_short():
    assert not re.search(r'<(?:div|p|img|h\d|table|span|details)\b', TEXT), 'no HTML: GitHub markdown only'
    blocks = re.findall(r'```mermaid\n(.*?)```', TEXT, re.S)
    assert sum(b.count('\n') for b in blocks) <= 12, 'at most one small diagram'
    assert TEXT.count('\n') <= 150, TEXT.count('\n')
