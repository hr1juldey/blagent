"""owner, 26 Dec 2026: "I have told you not to ever use relative import ... from dot import features, you don't do
that. That is a bad way of coding in Python. It will break anytime and every time." Absolute imports only
(`from blagent.smith import features`), everywhere under src/."""
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2] / 'src'
RELATIVE = re.compile(r'^\s*from \.+[\w.]*\s+import\s|^\s*import \.+')


@pytest.mark.parametrize('path', sorted(ROOT.rglob('*.py')), ids=lambda p: str(p.relative_to(ROOT)))
def test_no_relative_imports_anywhere(path):
    bad = [f'{i + 1}: {l.rstrip()}' for i, l in enumerate(path.read_text().split('\n')) if RELATIVE.match(l)]
    assert bad == [], f'{path.relative_to(ROOT)}: relative imports break under every launcher but one:\n' + '\n'.join(bad)
