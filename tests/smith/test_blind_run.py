"""R4b: the blind run end to end on a fresh project through the real CLI, stdin closed (new with --calib, then run
--backend blind --approve): it reaches the build (report.json with gates and compare), no rejection line is silent,
and a stop at the human card comes only from a question the harness queued AFTER the build (never a failed card)."""
import json, subprocess, sys
from pathlib import Path

from blagent.smith.examples import reference_answers as ra

ROOT = Path(__file__).resolve().parents[2]       # the repo root: the subprocess must find the package
PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'


def test_blind_run_reaches_the_build_with_no_silent_rejection(tmp_path):
    p = tmp_path / 'exam'

    def smith(*args):
        return subprocess.run([sys.executable, '-m', 'blagent.smith', *args], cwd=ROOT, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=1200)

    r = smith('new', str(p), PHOTO, '--calib', '850,325,390,1.35')
    assert r.returncode == 0 and 'created' in r.stdout, r.stderr[-500:]
    r = smith('run', str(p), '--backend', 'blind', '--approve')
    out = r.stdout + '\n' + r.stderr
    tail = out[-2000:]
    # the build ran: its report with the gate rows and the compare numbers
    rep = json.load(open(p / 'report.json'))
    assert 'gates' in rep and 'compare' in rep and rep['gate_line'], tail
    assert f'built {len(ra.ITEMS)} items' in out and rep['objects'] == len(ra.ITEMS) and rep['errors'] == {}, tail
    # every rejection names its reason (a StopIteration or a ValueError('') printed an empty one)
    rejected = [l for l in out.splitlines() if l.startswith('rejected ')]
    assert all(len(l.split()) >= 3 for l in rejected), rejected
    assert 'I failed 3 times' not in out, tail
    # the run ends in `done`, or at the human card (EOF on the closed stdin) for a question the harness queued
    # AFTER the build: the build's report is already there and the question is not a failed card
    d = json.load(open(p / 'project.json'))
    if r.returncode != 0 or 'QUESTION FOR THE HUMAN' in out:
        assert 'EOFError' in out and d['questions'] and all('failed 3 times' not in q['q'] for q in d['questions']), tail
        assert (p / 'render.png').exists() and (p / 'compare.png').exists()
    else:
        assert 'done:' in out, tail
    assert d['tile'] == len(ra.TILES) and len(d['spec']['items']) == len(ra.ITEMS) and '_' not in {i['id'] for i in d['spec']['items']}
