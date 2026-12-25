"""F2: --calib fills spec.camera from the photo size with no model call, so `next` opens on the room card;
--backend builds the openai / cli / blind backends (a key is read from a NAMED environment variable, never given)."""
import json, subprocess, sys
from argparse import Namespace
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]       # the repo root: the subprocess must find the package and the fake CLI
PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
CAMERA = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)


def smith(*args):
    r = subprocess.run([sys.executable, '-m', 'blagent.smith', *args], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
    return r.stdout


def test_calib_flag_fills_the_camera_and_backend_flag_builds(tmp_path, monkeypatch):
    p = tmp_path / 'p'
    assert smith('new', str(p), PHOTO, '--calib', '850,325,390,1.35').startswith('created')
    assert json.load(open(p / 'project.json'))['spec']['camera'] == CAMERA      # no calibrate card, no model call
    assert 'STEP room' in smith('next', str(p)).splitlines()               # so the first card is the room
    # (a line, not a prefix: after any in-process `import bpy` in the suite, the subprocess's bpy inherits OCIO and
    # prints `color_management | Using config from OCIO: ...` on stdout before Python's buffered output)
    # --backend: the three forms build without a network call; the key is read from the NAMED variable, never given
    from blagent.smith import __main__ as cli
    base = dict(url='http://localhost:11434/v1', model='local', blind=False, eyes_url=None, eyes_model=None)
    brain, eyes = cli.backends(Namespace(backend='cli:bash tests/smith/fake_cli.sh', **base))
    assert brain is eyes and brain.vision is True and brain.cmd == 'bash tests/smith/fake_cli.sh'
    monkeypatch.setenv('SMITH_TEST_KEY', 'k')
    brain, eyes = cli.backends(Namespace(backend='openai:http://localhost:11434/v1:qwen2.5-vl:7b:SMITH_TEST_KEY', **base))
    assert brain is eyes and brain.vision is True
    assert (brain.url, brain.model, brain.key) == ('http://localhost:11434/v1', 'qwen2.5-vl:7b', 'k')
    assert cli.backends(Namespace(backend='blind', **base))[0].vision is False
    with pytest.raises(SystemExit, match='SMITH_NO_SUCH_KEY'):
        cli.backends(Namespace(backend='openai:http://localhost:11434/v1:local:SMITH_NO_SUCH_KEY', **base))
