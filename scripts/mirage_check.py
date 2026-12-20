"""Cactus check (owner law, 19 Dec 2026): CHECKING goes through Cactus Mirage first, every time; semantic judgment is mine.

usage: uv run python mirage_check.py IMAGE '{"field": {"enum": [...]}, "n": {"integer": [0, 9]}}'
The bridge still comes from look.py (review.frame); this only asks Mirage the closed questions.
"""
import json
import sys
import time

from cactus import Mirage

image, form = sys.argv[1], json.loads(sys.argv[2])
t = time.time()
m = Mirage()
r = m.extract(image, form=form)
print(json.dumps(r), f"{time.time() - t:.2f}s")
