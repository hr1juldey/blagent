"""F1: the CLI agent backend (its own login; the card goes in on stdin, one JSON object comes out)."""
import shlex, sys
import pytest
from blagent.smith import models

IMAGE_NOTE = ' with your file reading tool. Reply with ONE JSON object only.'


def test_cli_backend_parses_the_card_and_raises(tmp_path):
    # the committed fake agent: stdin read, `{"result": "..."}` printed
    assert models.CLI('bash tests/smith/fake_cli.sh')(dict(text='t', image=None)) == {'a': 1}
    # a CLI that answers like a model: a think block and a fence around the object (parse strips both)
    raw = tmp_path / 'raw_cli.sh'
    raw.write_text("#!/bin/sh\ncat > /dev/null\nprintf '%s\\n' '<think>looking</think>' '```json' '{\"b\": 2}' '```'\n")
    assert models.CLI(f'bash {raw}')(dict(text='t', image=None)) == {'b': 2}
    # the card text, the rejection reason and the image instruction reach the agent on stdin
    echo = tmp_path / 'echo_cli.py'
    echo.write_text('import json, sys\nprint(json.dumps({"result": json.dumps({"got": sys.stdin.read()})}))\n')
    cmd = f'{shlex.quote(sys.executable)} {shlex.quote(str(echo))}'
    out = models.CLI(cmd)(dict(text='CARD', image=None), error='bad box')
    assert out == {'got': 'CARD\nYour last reply was rejected: bad box'}
    out = models.CLI(cmd)(dict(text='CARD', image='/tmp/crop.png'), error=None)
    assert out == {'got': 'CARD\nBefore answering, load the image file /tmp/crop.png' + IMAGE_NOTE}
    # a failing CLI: RuntimeError carrying stderr's tail; a hanging one: RuntimeError on the timeout
    dead = tmp_path / 'dead_cli.sh'
    dead.write_text('#!/bin/sh\ncat > /dev/null\necho boom >&2\nexit 1\n')
    with pytest.raises(RuntimeError, match='boom'):
        models.CLI(f'bash {dead}')(dict(text='t', image=None))
    with pytest.raises(RuntimeError, match='timed out'):
        models.CLI('sleep 2', timeout=0.3)(dict(text='t', image=None))
